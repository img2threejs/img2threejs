"""Turn an id read from a manifest or a command line into one file name component."""

from __future__ import annotations

import hashlib
import unicodedata

# Leaves room for callers' prefixes and suffixes ("pbr-00-", "_roughness.png") under the 255-byte limit.
MAX_PART_BYTES = 240
# Windows separators, drive/stream colon and wildcards count on every host, so names stay portable.
_UNSAFE = frozenset('<>:"/\\|?*')


def safe_file_part(value: str) -> str:
    """Return ``value`` unchanged when it is already one safe component, in any script.

    Otherwise replace what is unsafe and append a short hash of the original, so two ids that
    clean up to the same text still get different files. Callers keep the original id in their output.
    """
    cleaned = "".join(
        "-" if char in _UNSAFE or unicodedata.category(char) in {"Cc", "Cs"} else char for char in value
    )
    if cleaned == value and value.strip(" .") and len(value.encode("utf-8")) <= MAX_PART_BYTES:
        return value
    digest = hashlib.sha256(value.encode("utf-8", "surrogatepass")).hexdigest()[:8]
    # "ignore" drops a character cut in half by the byte limit.
    stem = cleaned.encode("utf-8")[:MAX_PART_BYTES - len(digest) - 1].decode("utf-8", "ignore").strip(" .-")
    return f"{stem or 'unnamed'}-{digest}"
