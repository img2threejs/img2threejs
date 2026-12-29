#!/usr/bin/env python3
"""Accept only passing likenesses: no flagged defect and either SAME or SIMILAR
with a sufficient mean score. Before the cap, a failure opens another generation.
At the cap, choose the best passing generation or hard-stop without a delivery.
Jev means take precedence among passing candidates; an independently bound pick
can break a close tie only among likenesses from its own decider.
"""
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:] = [p for p in sys.path if os.path.abspath(p or os.getcwd()) != _HERE]
sys.path.append(_HERE)

import argparse  # noqa: E402
from pathlib import Path  # noqa: E402

import _common as C  # noqa: E402
import _chain as chain  # noqa: E402

sys.path.append(os.path.join(os.path.dirname(_HERE), "_shared"))
from workflow_state import (  # noqa: E402
    WorkflowStateError, load_verified_state, save_state, status_payload, textured_apply_decision,
)
from console import use_utf8_output  # noqa: E402

DEFAULT_ACCEPT_MEAN = 2.4
TIE_MARGIN = 0.15  # Jev run-to-run noise measured on the vesper run


def load_likeness(workspace, generation):
    path = chain.likeness_path(workspace, generation)
    return C.read_json(path) if path.is_file() else None


def passes(summary, accept_mean):
    verdict = summary["overall"]["verdict"]
    mean = summary["meanScore"]
    return not summary["flaggedDefects"] and (
        verdict == "same" or (verdict == "similar" and mean is not None and mean >= accept_mean))


def best_generation(workspace, generations, pick=None, *, accept_mean=DEFAULT_ACCEPT_MEAN):
    """Rank only passing candidates; Jev-decided rows outrank model-decided ones."""
    rows = []
    for generation in generations:
        record = load_likeness(workspace, generation)
        if record is not None and passes(record["summary"], accept_mean):
            rows.append((generation, record["summary"]["meanScore"] or 0.0, record["presentedAsJev"], record["decider"]))
    if not rows:
        return None, "no-passing-likeness"
    pool = [row for row in rows if row[2]] or rows
    top = max(row[1] for row in pool)
    close = [row for row in pool if top - row[1] <= TIE_MARGIN]
    basis = "jev" if pool[0][2] else "model"
    if pick:
        comparable = {row[0] for row in close if row[3] == pick["decider"]}
        if len(comparable & set(pick["gens"])) > 1 and pick["winner"] in comparable:
            return pick["winner"], basis + "-pick"
    return min(close, key=lambda row: (-row[1], row[0]))[0], basis + "-mean"


def decide(workspace, state, accept_mean=DEFAULT_ACCEPT_MEAN):
    block = state["textured"]
    generation = block["generation"]
    record = load_likeness(workspace, generation)
    if record is None:
        raise C.TexturedError(f"gen-{generation}/likeness.json is missing; run the likeness step first")
    summary = record["summary"]
    verdict = summary["overall"]["verdict"]
    flagged = summary["flaggedDefects"]
    mean = summary["meanScore"]
    attempts = C.generation_receipts(workspace)
    limits = [row.get("generationLimit") for row in attempts]
    if any(type(limit) is not int or limit < 1 for limit in limits):
        raise C.TexturedError("generation cap is not bound in an existing receipt; reconcile legacy receipts before deciding")
    cap = min([block["maxGenerations"], *limits])
    remaining = max(generation, len(attempts)) < cap
    evidence = [C.workspace_relative(workspace, chain.likeness_path(workspace, generation))]
    decider = record["decider"]
    if remaining and passes(summary, accept_mean):
        return "accept", generation, f"verdict {verdict}, mean {mean}, no flagged defect ({decider})", evidence
    if remaining:
        why = f"verdict {verdict}, mean {mean}" + (f", flagged {flagged}" if flagged else "")
        return "regenerate", generation, f"{why} ({decider}); change model, scenario, prompt or input before generation {generation + 1}", evidence
    best, basis = best_generation(workspace, range(1, generation + 1), chain.current_pick(workspace),
                                  accept_mean=accept_mean)
    if best is None:
        evidence = [C.workspace_relative(workspace, chain.likeness_path(workspace, g))
                    for g in range(1, generation + 1) if load_likeness(workspace, g) is not None]
        return "stop", generation, "generation cap reached; no candidate passed likeness review", evidence
    if best != generation:
        evidence.append(C.workspace_relative(workspace, chain.likeness_path(workspace, best)))
    return "accept", best, f"generation cap reached; best passing generation {best} by {basis}", evidence


def build_parser():
    parser = argparse.ArgumentParser(description="Record the textured accept/regenerate/stop decision")
    parser.add_argument("--workspace", default=".")
    parser.add_argument("--state", default=None)
    parser.add_argument("--accept-mean", type=float, default=DEFAULT_ACCEPT_MEAN)
    parser.add_argument("--dry-run", action="store_true", help="print the decision without recording it")
    return parser


def main(argv):
    args = build_parser().parse_args(argv)
    workspace = C.resolve_workspace(args.workspace)
    state_path = C.workspace_state(workspace, args.state)
    try:
        state = load_verified_state(state_path)
        # The selection algorithm is pure; the CLI validates every possible input first.
        validated = {}
        for generation in range(1, state["textured"]["generation"] + 1):
            if load_likeness(workspace, generation) is not None:
                validated[generation] = chain.judged(workspace, generation)
        outcome, chosen, reason, evidence = decide(workspace, state, args.accept_mean)
        if any(C.sha256_file(chain.likeness_path(workspace, generation)) != binding["likenessSha256"]
               for generation, binding in validated.items()):
            raise C.TexturedError("likeness changed during the decision; rerun decide.py")
        description = f"decide: {outcome} (generation {chosen}): {reason}"
        if args.dry_run:
            print(description)
            return 3 if outcome == "stop" else 0
        textured_apply_decision(state, outcome=outcome, generation=state["textured"]["generation"], evidence=evidence,
                                reason=reason, accepted_generation=chosen if outcome == "accept" else None)
        if outcome == "accept":
            accepted = chain.judged(workspace, chosen)
            if accepted != validated.get(chosen):
                raise C.TexturedError("likeness changed during the decision; rerun decide.py")
            state["textured"]["acceptedBinding"] = accepted
        save_state(state_path, state)
        print(description)
    except WorkflowStateError as error:
        raise C.TexturedError(str(error)) from None
    payload = status_payload(state)
    print(f"next: {payload['nextCommand'] or payload['status']}")
    return 3 if outcome == "stop" else 0


if __name__ == "__main__":
    use_utf8_output()
    C.run_cli(main)
