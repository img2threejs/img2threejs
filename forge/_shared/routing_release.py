"""Refusals for the routing-only integrated release."""
import json

# Release invariant, not a caller-controlled capability or policy flag.
ROUTED_LIFECYCLE_ENABLED = False
ROUTING_ONLY = "routing-only"
FALLBACK_DISABLED = "fallback-disabled"
HOST_SPEND_CAP_UNAVAILABLE = "host-spend-cap-unavailable"
MESSAGES = {
    ROUTING_ONLY: "Integrated build, consultation and completion are unsupported in this release (routing only).",
    FALLBACK_DISABLED: "Executable outage fallback is disabled in this release; outage or Jev consent does not authorize image disclosure to another recipient.",
    HOST_SPEND_CAP_UNAVAILABLE: "Core cannot enforce a host-spend cap. --token-budget limits supplied counters only.",
}


def add_fallback_flags(parser):
    for flag in ("--fallback-command", "--fallback-sha256"):
        parser.add_argument(flag, help="Unsupported: executable outage fallback is disabled in this release")


def fallback_requested(args):
    return args.fallback_command is not None or args.fallback_sha256 is not None


def refusal(reason):
    return {"status": "unsupported", "reasonCode": reason, "message": MESSAGES[reason],
            "executionAuthorized": False, "terminalAcceptance": False, "deliverable": False}


def refuse(reason, **envelope):
    print(json.dumps({**envelope, **refusal(reason)}, sort_keys=True))
    return 3
