from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, TextIO


_STAGE3 = str(Path(__file__).resolve().parent.parent / "stage3_build")


def _pipeline(spec: dict[str, Any] | None) -> tuple[str, int, str, str]:
    if not isinstance(spec, dict):
        return "unknown", 0, "spec not loaded", "forge/next.py <spec>"
    pipeline = spec.get("sculptPipeline")
    if not isinstance(pipeline, dict):
        return "unknown", 0, "sculptPipeline is missing", "forge/next.py <spec>"
    # Imported here because orchestrate_passes imports this module at load time.
    if _STAGE3 not in sys.path:
        sys.path.append(_STAGE3)
    from orchestrate_passes import completed_passes, current_pass, pass_order

    # The stored pipeline is a cache that can be stale or hand-edited; the ledger is the authority.
    ids = pass_order(spec)
    completed = completed_passes(spec, ids)
    current = current_pass(ids, completed)
    count = len(completed)
    if pipeline.get("currentPass") == current:
        reason = str(pipeline.get("blockedReason") or "none")
    else:
        reason = "all build passes completed" if current == "complete" else "none"
    next_command = "none (pipeline complete)" if current == "complete" else "forge/next.py <spec>"
    return current, count, reason, next_command


def emit_status(spec: dict[str, Any] | None = None, *, next_command: str | None = None, stream: TextIO = sys.stdout) -> None:
    current, count, reason, default_next = _pipeline(spec)
    print(f"STATUS pass={current} completed={count} blocked={reason} next={next_command or default_next}", file=stream)


def load_optional_spec(path: str | Path | None) -> dict[str, Any] | None:
    if not path:
        return None
    try:
        payload = json.loads(Path(path).expanduser().read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return payload if isinstance(payload, dict) else None
