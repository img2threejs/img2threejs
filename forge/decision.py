#!/usr/bin/env python3
"""Integrated routed-child decisions are unsupported in this release (routing only)."""
from __future__ import annotations

import argparse
from dataclasses import replace
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "_shared"))
from decision_control import DecisionError
from workflow_decisions import WorkflowPolicy
from routing_release import FALLBACK_DISABLED, ROUTING_ONLY, add_fallback_flags, fallback_requested, refuse
from host_policy import pinned_policy_module


def load_policy(module_path, sha256, *, workspace, state_path, excluded_roots=()):
    """Load host-approved workflow policy and recheck its pin on authorization."""
    with pinned_policy_module(module_path, sha256, workspace=workspace,
                              excluded_roots=excluded_roots) as (module, pin):
        factory = getattr(module, "build_policy", None)
        if not callable(factory):
            raise DecisionError("workflow-policy-required")
        policy = factory(Path(workspace), state_path)
        if type(policy) is not WorkflowPolicy:
            raise DecisionError("workflow-policy-required")
        authorize = policy.authorize
        def live_authorize(*args):
            pin()
            result = authorize(*args)
            pin()
            return result
        return replace(policy, authorize=live_authorize)


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("strategy-spec", "strategy-build", "quality", "repair"))
    parser.add_argument("--workspace", type=Path)
    parser.add_argument("--run-id")
    parser.add_argument("--child-state")
    parser.add_argument("--request")
    parser.add_argument("--policy-module", type=Path)
    parser.add_argument("--policy-sha256")
    parser.add_argument("--harness-root", type=Path)
    parser.add_argument("--harness-sha")
    parser.add_argument("--harness-executable", type=Path)
    parser.add_argument("--harness-sha256")
    add_fallback_flags(parser)
    parser.add_argument("--no-jev-account", action="store_true")
    parser.add_argument("--image")
    parser.add_argument("--model-answers")
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    return refuse(FALLBACK_DISABLED if fallback_requested(args) else ROUTING_ONLY,
                  kind="img2.workflow-decision-command", version=1)


if __name__ == "__main__":
    raise SystemExit(main())
