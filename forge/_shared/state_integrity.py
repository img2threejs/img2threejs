"""Integrity record that makes a hand-edited workflow state file detectable (#175).

``workflow_state.save_state`` stores ``integrity = {seq, history, digest}`` inside the state it
writes. ``history`` keeps one summary row per write (step, status, completed count), so the
order of transitions survives the run. ``digest`` covers the sequence number, that history
and every other field, so a ``state.json`` edited without the state tools
no longer matches its own digest.

This makes a direct edit detectable; it cannot make one impossible. The digest is unkeyed and lives
in the job directory, so an agent that recomputes it is not caught, and a file whose record was
deleted reads as a state written before #175. Restoring an older sealed file is not detected, and
history keeps the latest HISTORY_LIMIT rows only.
"""
from __future__ import annotations

from typing import Any, Final

from decision_control import DecisionError, canonical_digest

FIELD: Final = "integrity"
HISTORY_LIMIT: Final = 200
VERIFIED: Final = "verified"
UNRECORDED: Final = "unrecorded"
RESEAL: Final = "reseal"


class StateTamperedError(ValueError):
    """The state file was changed outside the state tools."""


def _digest(record: dict[str, Any], state: dict[str, Any]) -> str:
    body = {key: value for key, value in state.items() if key != FIELD}
    signed = {key: record.get(key) for key in ("seq", "history")}
    try:
        return canonical_digest({"record": signed, "state": body})
    except DecisionError as error:
        raise StateTamperedError(f"its content is not canonical JSON ({error})") from error


def _transition(seq: int, state: dict[str, Any]) -> dict[str, Any]:
    checklist = state.get("checklist") or []
    return {
        "seq": seq,
        "status": state.get("status"),
        "currentStep": state.get("currentStep"),
        "done": sum(1 for entry in checklist if entry.get("status") == "done"),
    }


def sealed(state: dict[str, Any]) -> dict[str, Any]:
    """Return the integrity record for the next write of ``state``."""
    previous = state.get(FIELD)
    if isinstance(previous, dict) and isinstance(previous.get("seq"), int) \
            and isinstance(previous.get("history"), list):
        seq, history = previous["seq"] + 1, previous["history"]
    else:
        seq, history = 0, []
    record = {"seq": seq,
              "history": [*history, _transition(seq, state)][-HISTORY_LIMIT:]}
    record["digest"] = _digest(record, state)
    return record


def resealed(state: dict[str, Any]) -> dict[str, Any]:
    """Return a fresh integrity record that re-seals ``state`` from scratch.

    The prior record is discarded rather than chained: reseal exists to recover a file already
    reported as tampered, so its sequence and history are no longer trusted. The new history
    starts with one row marked ``reseal`` so the recovery is visible in later writes' history.
    """
    row = {**_transition(0, state), RESEAL: True}
    record = {"seq": 0, "history": [row]}
    record["digest"] = _digest(record, state)
    return record


def verify(state: dict[str, Any]) -> str:
    """Return VERIFIED, or UNRECORDED for a state written before #175; raise StateTamperedError."""
    record = state.get(FIELD)
    if record is None:
        return UNRECORDED
    if not isinstance(record, dict) or record.get("digest") != _digest(record, state):
        raise StateTamperedError("it was edited outside forge/state.py "
                                 "(its integrity digest does not match its content)")
    return VERIFIED
