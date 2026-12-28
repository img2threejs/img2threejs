"""Local JSON and validation primitives for the director's command-line gates."""
from __future__ import annotations

import json
import math
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile


class GateError(ValueError):
    """Well-formed input did not meet the gate."""


def require(condition, message: str) -> None:
    if not condition:
        raise GateError(message)


def only_fields(row: dict, allowed, label: str) -> None:
    unknown = row.keys() - allowed
    if unknown:
        raise GateError(f"{label}: unknown field(s): {', '.join(sorted(unknown))}")


def protect_inputs(outputs, inputs) -> None:
    """Refuse output/input aliases (including symlinks and existing hard links)."""
    used = {path.resolve() for path in inputs if path is not None}
    identities = None
    for output in outputs:
        target = output.resolve()
        if target in used:
            raise ValueError(f"output path aliases an input or another output: {output}")
        if target.exists():
            if identities is None:
                identities = set()
                for path in used:
                    if path.exists():
                        st = path.stat()
                        identities.add((st.st_dev, st.st_ino))
            st = target.stat()
            identity = (st.st_dev, st.st_ino)
            if identity in identities:
                raise ValueError(f"output path aliases an input or another output: {output}")
            identities.add(identity)
        used.add(target)


def text(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def number(value) -> bool:
    return type(value) is int or (type(value) is float and math.isfinite(value))


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _reject_constant(constant):
    raise ValueError(f"invalid JSON constant: {constant}")


def parse_json(data: bytes, path: Path) -> dict:
    value = json.loads(data.decode("utf-8"), object_pairs_hook=_unique_object, parse_constant=_reject_constant)
    if not isinstance(value, dict):
        raise ValueError(f"{path}: expected a JSON object")
    return value


def read_json(path: Path) -> dict:
    return parse_json(path.read_bytes(), path)


def write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        try:
            json.dump(value, handle, ensure_ascii=False, allow_nan=False, indent=2)
            handle.write("\n")
            handle.close()
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


def run(main) -> int:
    try:
        return main()
    except GateError as exc:
        print(exc, file=sys.stderr)
        return 1
    except (OSError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 2
