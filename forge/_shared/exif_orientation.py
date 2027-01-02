"""EXIF orientation: read the tag and turn decoded pixels upright.

A phone stores a portrait photo sideways and adds a tag that says how to turn it.
Viewers obey the tag, so pixels read without it do not match the picture a person
or an agent sees.
"""
from __future__ import annotations

import struct
from collections.abc import Sequence
from itertools import chain
from typing import Any

__all__ = ["parse_orientation", "read_orientation", "turn_upright", "upright_size"]

_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def parse_orientation(tiff: bytes) -> int:
    """Orientation (1-8) from the TIFF block of an EXIF payload; 1 when it has no such tag.

    Raises ValueError, with a reason code as its text, when the block is malformed."""
    if len(tiff) < 8 or tiff[:2] not in {b"II", b"MM"}:
        raise ValueError("invalid-reference-exif")
    endian = "<" if tiff[:2] == b"II" else ">"

    def number(offset: int, kind: str) -> int:
        size = struct.calcsize(kind)
        if offset < 0 or offset + size > len(tiff):
            raise ValueError("invalid-reference-exif")
        return struct.unpack(endian + kind, tiff[offset:offset + size])[0]

    if number(2, "H") != 42:
        raise ValueError("invalid-reference-exif")
    offset = number(4, "I")
    count = number(offset, "H")
    if offset < 8 or offset + 2 + 12 * count + 4 > len(tiff):
        raise ValueError("invalid-reference-exif")
    orientation = None
    for index in range(count):
        entry = offset + 2 + 12 * index
        if number(entry, "H") == 274:
            if orientation is not None or number(entry + 2, "H") != 3 or number(entry + 4, "I") != 1:
                raise ValueError("invalid-reference-exif")
            orientation = number(entry + 8, "H")
            if orientation not in range(1, 9):
                raise ValueError("unsupported-reference-orientation")
    return orientation or 1


def _exif_block(data: bytes) -> bytes | None:
    """The TIFF block of a JPEG's first EXIF segment or of a PNG's eXIf chunk."""
    if data.startswith(b"\xff\xd8"):
        pos = 2
        while pos + 4 <= len(data) and data[pos] == 0xFF:
            marker = data[pos + 1]
            if marker == 0xFF:  # fill byte
                pos += 1
                continue
            size = int.from_bytes(data[pos + 2:pos + 4], "big")
            if marker == 0xDA or size < 2:
                return None
            if marker == 0xE1 and data[pos + 4:pos + 10] == b"Exif\0\0":
                return data[pos + 10:pos + 2 + size]
            pos += 2 + size
    elif data.startswith(_PNG_SIGNATURE):
        pos = 8
        while pos + 8 <= len(data):
            size = int.from_bytes(data[pos:pos + 4], "big")
            if data[pos + 4:pos + 8] == b"eXIf":
                return data[pos + 8:pos + 8 + size]
            pos += 12 + size
    return None


def read_orientation(data: bytes) -> int:
    """Orientation of a JPEG or PNG file. Absent or malformed EXIF counts as upright (1)."""
    block = _exif_block(data)
    try:
        return parse_orientation(block) if block else 1
    except ValueError:
        return 1


def upright_size(data: bytes, size: tuple[int, int] | None) -> tuple[int, int] | None:
    """Stored (width, height) as it is once the picture is upright."""
    return (size[1], size[0]) if size and read_orientation(data) >= 5 else size


def turn_upright(width: int, height: int, pixels: Sequence[Any], orientation: int) -> tuple[int, int, list[Any]]:
    """Turn row-major `pixels` stored with this orientation into (width, height, pixels) upright."""
    if orientation == 1:
        return width, height, pixels
    if orientation >= 5:  # the stored columns are the upright rows
        lines = [pixels[x::width] for x in range(width)]
        width, height = height, width
    else:
        lines = [pixels[y * width:(y + 1) * width] for y in range(height)]
    if orientation in (3, 4, 7, 8):
        lines.reverse()
    if orientation in (2, 3, 6, 7):
        lines = [line[::-1] for line in lines]
    return width, height, list(chain.from_iterable(lines))
