"""Print results on a console, or into a pipe, whose encoding cannot hold them.

The spec packs hold Vietnamese and Chinese text, and several help texts hold signs such as an arrow. A
default Windows pipe is cp1252, so print() raised UnicodeEncodeError half way through the output and the
mandatory spec search ended with exit 1 (#107, #139).
"""

from __future__ import annotations

import sys


def use_utf8_output() -> None:
    """Send this process's output as UTF-8, whatever the console says.

    Call it from the `__main__` block, so that importing a script leaves the caller's streams alone.
    `backslashreplace` keeps an undecodable byte of an argument from ending the run; in JSON it is a
    valid escape.
    """
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
        except (AttributeError, OSError, ValueError):   # replaced, detached or closed stream
            continue
