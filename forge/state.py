#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "_shared"))

from console import use_utf8_output  # noqa: E402
from domains import DomainRegistryError, domain_profile, registered_domains  # noqa: E402
from routing_release import ROUTING_ONLY, refuse
import state_integrity  # noqa: E402
from textured_profile import (  # noqa: E402
    BASE_PROFILES,
    DEFAULT_MAX_GENERATIONS,
    PROCEDURAL_PREFIX,
    TEXTURED_PROFILE,
    default_profile,
    generator_available,
)
from workflow_state import (  # noqa: E402
    WorkflowStateError,
    load_verified_state,
    mark_steps,
    new_state,
    reseal_state,
    save_state,
    status_payload,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Minimal local checklist state for img2threejs")
    commands = parser.add_subparsers(dest="command", required=True)

    init = commands.add_parser("init")
    init.add_argument("--state", type=Path, default=Path(".img2threejs/state.json"))
    init.add_argument("--reference", required=True)
    # Choices come from the registry, so installing a domain makes its profile available here without
    # editing the base CLI. new_state() re-checks and names the available set on a bad value.
    # Guarded: registered_domains() at argparse-construction time is exactly the shape targets.py
    # documents avoiding -- a broken registry (e.g. a duplicate domain id during a half-applied
    # extraction) must degrade THIS parser to generic-only choices, not kill `status`/`mark` for
    # every profile on the machine. new_state() then reports the real registry error.
    try:
        domains = sorted(registered_domains())
    except DomainRegistryError:
        domains = []
    profile_choices = (*BASE_PROFILES, *domains,
                       *(PROCEDURAL_PREFIX + name for name in ("generic", *domains)))
    # With no explicit profile, the same generator check applies to every domain.
    init.add_argument("--profile", choices=profile_choices, default=None,
                      help="default: textured when a generator MCP tool is configured, else procedural for the selected domain")
    init.add_argument("--domain", default="generic",
                      help="registered domain for automatic profile selection, or for an explicit textured profile")
    init.add_argument("--max-generations", type=int, default=DEFAULT_MAX_GENERATIONS,
                      help="textured profile only: generation cap (default 4)")
    init.add_argument("--spec", default="")
    init.add_argument("--max-per-pass", type=int, default=3)
    init.add_argument("--max-total", type=int, default=6)

    status = commands.add_parser("status")
    status.add_argument("--state", type=Path, default=Path(".img2threejs/state.json"))
    status.add_argument("--json", action="store_true")

    mark = commands.add_parser("mark")
    mark.add_argument("step", nargs="+")
    mark.add_argument("--state", type=Path, default=Path(".img2threejs/state.json"))
    mark.add_argument("--status", choices=("done", "skipped", "pending"), default="done")
    mark.add_argument("--evidence", action="append", default=[])
    mark.add_argument("--reason", default="")

    verify = commands.add_parser("verify", help="check that the state file was written only by the state tools")
    verify.add_argument("--state", type=Path, default=Path(".img2threejs/state.json"))
    verify.add_argument("--reseal", action="store_true",
                        help="recover a file reported as tampered: re-derive status/currentStep, "
                             "record the reseal in history, and write a fresh integrity record")

    return parser


def print_status(state: dict, *, as_json: bool = False) -> None:
    payload = status_payload(state)
    if as_json:
        print(json.dumps(payload, ensure_ascii=False))
        return
    loop = payload["loop"]
    print(
        f"STATE status={payload['status']} step={payload['currentStep']} "
        f"pass={payload['currentPass'] or 'none'} "
        f"loop={loop['passCount']}/{loop['maxPerPass']} total={loop['totalCount']}/{loop['maxTotal']}"
    )
    if payload["stopReason"]:
        print(f"STOP: {payload['stopReason']}")
    elif payload["nextCommand"]:
        print(f"next command: {payload['nextCommand']}")
    print("pending mandatory steps:")
    for step_id in payload["pending"]:
        print(f"- {step_id}")


def main(argv: list[str]) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "init":
            if args.state.expanduser().exists():
                raise WorkflowStateError(f"refusing to overwrite existing state: {args.state}")
            profile = args.profile
            domain = args.domain
            if profile is None:
                profile = default_profile()
                if profile == TEXTURED_PROFILE:
                    print(f"starting the textured profile (domain {args.domain})", file=sys.stderr)
                else:
                    domain_profile(domain)  # Accept a domain id, not an explicit profile alias.
                    profile, domain = domain, "generic"
                    print(f"textured profile unavailable ({generator_available()['detail']}); "
                          f"starting the procedural-{profile} profile", file=sys.stderr)
            state = new_state(
                args.reference,
                profile=profile,
                spec=args.spec,
                max_per_pass=args.max_per_pass,
                max_total=args.max_total,
                domain_id=domain,
                max_generations=args.max_generations,
            )
            if profile == TEXTURED_PROFILE and args.domain != "generic" and not any(
                    row["scope"] == "rig" for row in state["checklist"]):
                print(f"note: domain {args.domain!r} contributes no rig rows to the textured profile; "
                      "an installed plugin that declares a rig track names its own domain id", file=sys.stderr)
            save_state(args.state, state)
            print_status(state)
            return 0
        if args.command == "verify" and args.reseal:
            # Load without the integrity check (it would refuse a tampered file) and re-seal.
            state = reseal_state(args.state)
            print(f"resealed: {args.state} re-derived status/currentStep and has a fresh integrity "
                  "record; direct edits are reported as tampering again")
            print_status(state)
            return 3 if state.get("status") == "stopped" else 0
        state = load_verified_state(args.state)
        if args.command == "verify":
            # load_verified_state already ran state_integrity.verify; a surviving state without the
            # record predates #175 rather than being re-verified here.
            if state_integrity.FIELD not in state:
                print(f"{args.state} predates integrity records; the next forge/state.py write adds one, "
                      "after which direct edits are reported as tampering")
            else:
                print(f"verified: {args.state} was written only by the state tools")
            return 0
        if args.command == "status":
            print_status(state, as_json=args.json)
        elif args.command == "mark":
            if "routeChild" in state or "routeDecision" in state:
                return refuse(ROUTING_ONLY, kind="img2.state-command", version=1)
            mark_steps(state, args.step, status=args.status, evidence=args.evidence, reason=args.reason)
            save_state(args.state, state)
            print_status(state)
        return 3 if state.get("status") == "stopped" else 0
    except (OSError, WorkflowStateError, DomainRegistryError) as error:
        print(f"state error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    use_utf8_output()
    raise SystemExit(main(sys.argv[1:]))
