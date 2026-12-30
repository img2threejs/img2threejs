#!/usr/bin/env python3
"""Run an optional vision adapter without adding dependencies to forge."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PYTHON = ROOT / "integrations" / "vision" / ".venv" / "bin" / "python"
ADAPTER = ROOT / "integrations" / "vision" / "reference_vision.py"


def resolve_python(explicit: str | None) -> Path:
    configured = explicit or os.environ.get("IMG2THREEJS_VISION_PYTHON")
    # Do not resolve(): a virtual environment's python links to the base interpreter,
    # which cannot see the packages installed in that environment.
    return Path(configured).expanduser().absolute() if configured else DEFAULT_PYTHON


def build_command(python: Path, forwarded: list[str]) -> list[str]:
    return [str(python), str(ADAPTER), *forwarded]


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vision-python", help="Override the isolated adapter interpreter")
    parser.add_argument("adapter_args", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    python = resolve_python(args.vision_python)
    if not python.exists():
        parser.error(
            f"optional vision interpreter not found at {python}; "
            "run `uv sync --project integrations/vision --python 3.11`"
        )
    if not args.adapter_args:
        parser.error("provide an adapter command: health, prefetch, segment, depth, or landmarks")
    completed = subprocess.run(build_command(python, args.adapter_args), check=False)
    return int(completed.returncode)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
