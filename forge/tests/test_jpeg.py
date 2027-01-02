#!/usr/bin/env python3
"""Tests for the pure-stdlib baseline JPEG decoder.

The fixture is embedded rather than generated so these run identically on Linux
CI, where the macOS `sips` converter this decoder replaces does not exist.
"""

from __future__ import annotations

import base64
import shutil
import struct
import subprocess
import sys
import tempfile
import tracemalloc
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "_shared"))
sys.path.insert(0, str(ROOT / "stage1_intake"))
sys.path.insert(0, str(ROOT / "stage4_review"))

from check_reference_admission import check_admission  # noqa: E402
from jpeg import UnsupportedJpeg, decode_jpeg, is_jpeg  # noqa: E402

# 32x32 baseline JPEG: left half red (200,30,40), right half blue (30,60,200).
FIXTURE_B64 = (
    "/9j/4AAQSkZJRgABAQAASABIAAD/4QBMRXhpZgAATU0AKgAAAAgAAYdpAAQAAAABAAAAGgAAAAAA"
    "A6ABAAMAAAABAAEAAKACAAQAAAABAAAAIKADAAQAAAABAAAAIAAAAAD/7QA4UGhvdG9zaG9wIDMu"
    "MAA4QklNBAQAAAAAAAA4QklNBCUAAAAAABDUHYzZjwCyBOmACZjs+EJ+/8AAEQgAIAAgAwEiAAIR"
    "AQMRAf/EAB8AAAEFAQEBAQEBAAAAAAAAAAABAgMEBQYHCAkKC//EALUQAAIBAwMCBAMFBQQEAAAB"
    "fQECAwAEEQUSITFBBhNRYQcicRQygZGhCCNCscEVUtHwJDNicoIJChYXGBkaJSYnKCkqNDU2Nzg5"
    "OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6g4SFhoeIiYqSk5SVlpeYmZqio6Slpqeo"
    "qaqys7S1tre4ubrCw8TFxsfIycrS09TV1tfY2drh4uPk5ebn6Onq8fLz9PX29/j5+v/EAB8BAAMB"
    "AQEBAQEBAQEAAAAAAAABAgMEBQYHCAkKC//EALURAAIBAgQEAwQHBQQEAAECdwABAgMRBAUhMQYS"
    "QVEHYXETIjKBCBRCkaGxwQkjM1LwFWJy0QoWJDThJfEXGBkaJicoKSo1Njc4OTpDREVGR0hJSlNU"
    "VVZXWFlaY2RlZmdoaWpzdHV2d3h5eoKDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5"
    "usLDxMXGx8jJytLT1NXW19jZ2uLj5OXm5+jp6vLz9PX29/j5+v/bAEMAAgICAgICAwICAwUDAwMF"
    "BgUFBQUGCAYGBgYGCAoICAgICAgKCgoKCgoKCgwMDAwMDA4ODg4ODw8PDw8PDw8PD//bAEMBAgIC"
    "BAQEBwQEBxALCQsQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQ"
    "EBAQEP/dAAQAAv/aAAwDAQACEQMRAD8A+R6KKK/Hz/VA4Oiiiv8AYw/xHP/Q+R6KKK/Hz/VA4Oii"
    "iv8AYw/xHP/Z"
)
FIXTURE = base64.b64decode("".join(FIXTURE_B64.split()))


def segment(marker: int, payload: bytes) -> bytes:
    return struct.pack(">BBH", 0xFF, marker, len(payload) + 2) + payload


def flat_block_jpeg(width, height, components, *, separate_scans=False, restart=0, extra=b"", fill=b"") -> bytes:
    """Baseline JPEG whose 8x8 blocks are each one flat value.

    `components` is [(id, h, v, value(bx, by))] with values 0-255. DC categories use
    fixed 4-bit codes and every block ends at once, so the bits are easy to follow."""
    h_max = max(c[1] for c in components)
    v_max = max(c[2] for c in components)
    frame = struct.pack(">BHHB", 8, height, width, len(components))
    frame += b"".join(bytes([cid, h << 4 | v, 0]) for cid, h, v, _ in components)
    out = (b"\xff\xd8" + extra + fill + segment(0xDB, b"\0" + b"\1" * 64) + segment(0xC0, frame)
           + segment(0xC4, b"\x00" + bytes([0, 0, 0, 12] + [0] * 12) + bytes(range(12)))
           + segment(0xC4, b"\x10" + bytes([1] + [0] * 15) + b"\0"))
    if restart:
        out += segment(0xDD, struct.pack(">H", restart))
    for scan in ([[c] for c in components] if separate_scans else [components]):
        out += segment(0xDA, bytes([len(scan)]) + b"".join(bytes([c[0], 0]) for c in scan) + b"\x00\x3f\x00")
        alone = len(scan) == 1
        _, h, v, _ = scan[0]
        if alone:
            units_x, units_y = -(-width * h // (8 * h_max)), -(-height * v // (8 * v_max))
        else:
            units_x, units_y = -(-width // (8 * h_max)), -(-height // (8 * v_max))
        bits, index, markers = "", 0, 0
        last = dict.fromkeys((c[0] for c in scan), 0)
        for my in range(units_y):
            for mx in range(units_x):
                if restart and index and index % restart == 0:
                    out += pack_bits(bits) + fill + bytes([0xFF, 0xD0 + markers % 8])
                    bits, markers, last = "", markers + 1, dict.fromkeys(last, 0)
                index += 1
                for cid, h, v, value in scan:
                    across, down = (1, 1) if alone else (h, v)
                    for by in range(down):
                        for bx in range(across):
                            level = (value(mx * across + bx, my * down + by) - 128) * 8
                            diff, last[cid] = level - last[cid], level
                            size = abs(diff).bit_length()
                            bits += f"{size:04b}"
                            if size:
                                bits += f"{diff if diff > 0 else diff + (1 << size) - 1:0{size}b}"
                            bits += "0"
        out += pack_bits(bits)
    return out + fill + b"\xff\xd9"


def pack_bits(bits: str) -> bytes:
    bits += "1" * (-len(bits) % 8)
    return int(bits, 2).to_bytes(len(bits) // 8, "big").replace(b"\xff", b"\xff\0") if bits else b""


def checker(low: int, high: int):
    return lambda bx, by: high if (bx * 3 + by) % 4 == 0 else low


ADOBE_RGB = segment(0xEE, b"Adobe" + struct.pack(">HHHB", 100, 0, 0, 0))
ADOBE_YCC = segment(0xEE, b"Adobe" + struct.pack(">HHHB", 100, 0, 0, 1))
JFIF = segment(0xE0, b"JFIF\0\1\1\0\0\1\0\1\0\0")


class JpegDecoderTest(unittest.TestCase):
    def test_is_jpeg_detects_signature(self):
        self.assertTrue(is_jpeg(FIXTURE))
        self.assertFalse(is_jpeg(b"\x89PNG\r\n\x1a\n"))
        self.assertFalse(is_jpeg(b""))

    def test_decodes_expected_dimensions(self):
        width, height, pixels = decode_jpeg(FIXTURE)
        self.assertEqual((width, height), (32, 32))
        self.assertEqual(len(pixels), 32 * 32)
        self.assertTrue(all(len(p) == 4 and p[3] == 255 for p in pixels))

    def test_decodes_correct_colours(self):
        # JPEG is lossy, so assert the hue is right rather than exact bytes.
        width, _height, pixels = decode_jpeg(FIXTURE)
        left = pixels[16 * width + 6]
        right = pixels[16 * width + 26]
        self.assertGreater(left[0], 150, f"left half should read red, got {left}")
        self.assertLess(left[2], 100, f"left half should read red, got {left}")
        self.assertGreater(right[2], 150, f"right half should read blue, got {right}")
        self.assertLess(right[0], 100, f"right half should read blue, got {right}")

    def test_chroma_upsampling_places_the_colour_boundary_correctly(self):
        # The fixture is red|blue split exactly down the middle. Chroma is stored at
        # half resolution, so an incorrect upsampling scale still yields "red on the
        # left, blue on the right" while silently moving the boundary — sampling a
        # point well inside each half cannot detect that. Assert the position.
        width, _height, pixels = decode_jpeg(FIXTURE)
        row = [pixels[16 * width + x] for x in range(width)]
        red_majority = sum(1 for p in row if p[0] > p[2])
        self.assertEqual(
            red_majority, width // 2,
            f"colour boundary is misplaced; {red_majority} red px of {width}",
        )

    def test_rejects_non_jpeg(self):
        with self.assertRaises(ValueError):
            decode_jpeg(b"\x89PNG\r\n\x1a\nnot a jpeg")

    def test_progressive_raises_unsupported_not_garbage(self):
        # Flip the SOF0 marker to SOF2 so the decoder must refuse explicitly rather
        # than mis-decode; callers rely on UnsupportedJpeg to fall back cleanly.
        index = FIXTURE.find(b"\xff\xc0")
        self.assertGreater(index, 0, "fixture should contain a baseline SOF0 marker")
        progressive = FIXTURE[:index] + b"\xff\xc2" + FIXTURE[index + 2:]
        with self.assertRaises(UnsupportedJpeg):
            decode_jpeg(progressive)


class CutOffJpegTest(unittest.TestCase):
    """Missing picture data used to be read as zero bits: the lost half of a
    reference came out as a flat area and the file was admitted."""

    WHOLE = flat_block_jpeg(48, 64, [(1, 2, 2, checker(40, 220)), (2, 1, 1, checker(90, 160)),
                                     (3, 1, 1, checker(110, 150))])
    GREY = flat_block_jpeg(64, 64, [(1, 1, 1, checker(40, 220))], restart=3)

    def scan_start(self, data):
        return data.index(b"\xff\xda") + 4

    def test_every_cut_inside_the_picture_data_is_refused(self):
        for data in (FIXTURE, self.WHOLE, self.GREY):
            decode_jpeg(data)
            for cut in range(self.scan_start(data), len(data) - 3):
                with self.subTest(size=len(data), cut=cut), self.assertRaisesRegex(ValueError, "cut off"):
                    decode_jpeg(data[:cut])

    def test_message_counts_the_rows_that_are_there(self):
        start = self.GREY.index(b"\xff\xda")
        row_four = self.GREY.index(b"\xff\xd2", start)  # 3 restarts of 3 blocks: row 1 is complete
        with self.assertRaisesRegex(ValueError, "ends after 8 of 64 rows"):
            decode_jpeg(self.GREY[:row_four])

    def test_an_end_marker_in_the_middle_is_refused(self):
        half = self.WHOLE[:(self.scan_start(self.WHOLE) + len(self.WHOLE)) // 2]
        with self.assertRaisesRegex(ValueError, "cut off"):
            decode_jpeg(half + b"\xff\xd9")

    def test_a_cut_inside_the_header_is_refused(self):
        with self.assertRaisesRegex(ValueError, "cut off"):
            decode_jpeg(self.WHOLE[:60])

    def test_complete_files_with_untidy_endings_keep_their_pixels(self):
        for data in (FIXTURE, self.WHOLE, self.GREY):
            expected = decode_jpeg(data)
            with self.subTest("no end marker"):
                self.assertTrue(decode_jpeg(data[:-2]) == expected)
            with self.subTest("half an end marker"):
                self.assertTrue(decode_jpeg(data[:-1]) == expected)
            with self.subTest("bytes after the end marker"):
                self.assertTrue(decode_jpeg(data + b"\0\0" + data) == expected)

    def test_fill_bytes_before_markers_are_skipped(self):
        filled = flat_block_jpeg(64, 64, [(1, 1, 1, checker(40, 220))], restart=3, fill=b"\xff\xff")
        self.assertTrue(decode_jpeg(filled) == decode_jpeg(self.GREY))

    def test_restart_markers_do_not_change_the_pixels(self):
        plain = flat_block_jpeg(64, 64, [(1, 1, 1, checker(40, 220))])
        self.assertTrue(decode_jpeg(self.GREY) == decode_jpeg(plain))

    def test_admission_rejects_a_cut_off_reference(self):
        # A big dark block on white: admitted when whole, so the rejection is the cut's doing.
        whole = flat_block_jpeg(256, 256, [(1, 1, 1, lambda x, y: 40 if 8 <= x < 24 and 8 <= y < 24 else 255)])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "reference.jpg"
            path.write_bytes(whole)
            self.assertTrue(check_admission(path)["admitted"])
            path.write_bytes(whole[:self.scan_start(whole) + (len(whole) - self.scan_start(whole)) * 2 // 3])
            verdict = check_admission(path)
        self.assertFalse(verdict["admitted"])
        self.assertRegex(verdict["reasons"][0], r"cut off or damaged: its picture data ends after \d+ of 256 rows")


    def test_damaged_bytes_give_a_value_error_and_nothing_else(self):
        for data in (FIXTURE, self.WHOLE):
            for index in range(2, len(data), 3):
                for value in (0x00, 0x01, 0xFF):
                    with self.subTest(size=len(data), index=index, value=value):
                        try:
                            decode_jpeg(data[:index] + bytes([value]) + data[index + 1:])
                        except ValueError:
                            pass

    def test_a_small_file_that_claims_a_huge_size_is_refused_before_it_takes_memory(self):
        frame = FIXTURE.index(b"\xff\xc0") + 5
        huge = FIXTURE[:frame] + b"\xff\xff\xff\xff" + FIXTURE[frame + 4:]
        tracemalloc.start()
        try:
            with self.assertRaisesRegex(ValueError, "cannot hold 65535x65535 pixels"):
                decode_jpeg(huge)
            self.assertLess(tracemalloc.get_traced_memory()[1], 1_000_000)
        finally:
            tracemalloc.stop()

    def test_a_large_flat_picture_is_not_mistaken_for_a_cut_one(self):
        flat = flat_block_jpeg(1024, 512, [(1, 1, 1, lambda x, y: 200)])
        self.assertEqual(decode_jpeg(flat)[:2], (1024, 512))

    def test_a_cached_result_of_older_readers_is_not_used(self):
        shared = Path(tempfile.mkdtemp())
        for source in (ROOT / "_shared").glob("*.py"):
            shutil.copy(source, shared)
        photo = shared / "photo.jpg"
        photo.write_bytes(FIXTURE)
        code = f"import sys; sys.path.insert(0, {str(shared)!r}); from pathlib import Path; import artifact_cache; " \
               f"print(artifact_cache.cache_key(Path({str(photo)!r}), Path({str(photo)!r})))"
        keys = [subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True, check=True).stdout]
        with (shared / "jpeg.py").open("a", encoding="utf-8") as handle:
            handle.write("# changed\n")
        keys.append(subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True, check=True).stdout)
        self.assertNotEqual(*keys)


class JpegColourLayoutTest(unittest.TestCase):
    """Valid baseline files that used to decode to wrong colours without a word."""

    def planes(self, ids=(1, 2, 3)):
        return [(ids[0], 1, 1, lambda x, y: 200), (ids[1], 1, 1, lambda x, y: 60), (ids[2], 1, 1, lambda x, y: 30)]

    def first_pixel(self, data):
        return decode_jpeg(data)[2][0][:3]

    def test_rgb_stored_directly_is_not_converted(self):
        for name, data in {
            "adobe transform 0": flat_block_jpeg(16, 16, self.planes(), extra=ADOBE_RGB),
            "component ids R G B": flat_block_jpeg(16, 16, self.planes(b"RGB")),
        }.items():
            with self.subTest(name):
                self.assertEqual(self.first_pixel(data), (200, 60, 30))

    def test_ycbcr_files_are_still_converted(self):
        expected = self.first_pixel(flat_block_jpeg(16, 16, self.planes()))
        self.assertNotEqual(expected, (200, 60, 30))
        for name, data in {
            "jfif": flat_block_jpeg(16, 16, self.planes(), extra=JFIF),
            "adobe transform 1": flat_block_jpeg(16, 16, self.planes(), extra=ADOBE_YCC),
            "adobe transform 1 with ids R G B": flat_block_jpeg(16, 16, self.planes(b"RGB"), extra=ADOBE_YCC),
            "jfif outranks adobe": flat_block_jpeg(16, 16, self.planes(), extra=JFIF + ADOBE_RGB),
        }.items():
            with self.subTest(name):
                self.assertEqual(self.first_pixel(data), expected)

    def test_one_scan_per_component_reads_every_scan(self):
        for size in ((48, 64), (35, 21)):
            for sampling in (1, 2):
                planes = [(1, sampling, sampling, checker(40, 220)), (2, 1, 1, checker(90, 160)),
                          (3, 1, 1, checker(110, 150))]
                with self.subTest(size=size, sampling=sampling):
                    separate = flat_block_jpeg(*size, planes, separate_scans=True)
                    self.assertTrue(decode_jpeg(separate) == decode_jpeg(flat_block_jpeg(*size, planes)))

    def test_a_missing_component_scan_is_refused(self):
        planes = [(1, 1, 1, checker(40, 220)), (2, 1, 1, checker(90, 160)), (3, 1, 1, checker(110, 150))]
        data = flat_block_jpeg(32, 32, planes, separate_scans=True)
        with self.assertRaisesRegex(ValueError, "cut off: 1 of 3 colour channels"):
            decode_jpeg(data[:data.rindex(b"\xff\xda")])

    def test_greyscale_ignores_its_sampling_factors(self):
        for size in ((64, 64), (35, 21)):
            with self.subTest(size=size):
                plain = decode_jpeg(flat_block_jpeg(*size, [(1, 1, 1, checker(40, 220))]))
                self.assertTrue(decode_jpeg(flat_block_jpeg(*size, [(1, 2, 2, checker(40, 220))])) == plain)


class JpegPortabilityTest(unittest.TestCase):
    """The reason this decoder exists: every load_image() shelled out to macOS
    `sips` for non-PNG input, so a JPEG reference failed hard on Linux/Windows."""

    MODULES = [
        "extract_pbr_evidence",
        "extract_landmarks",
        "build_detail_inventory",
        "delight_albedo",
        "make_comparison_sheet",
    ]

    def test_every_load_image_names_the_real_reason_it_cannot_read_a_jpeg(self):
        path = Path(tempfile.mkdtemp()) / "photo.jpg"
        path.write_bytes(FIXTURE.replace(b"\xff\xc0", b"\xff\xc2", 1))
        real_which = shutil.which
        shutil.which = lambda *a, **k: None
        try:
            for name in self.MODULES:
                with self.subTest(module=name), self.assertRaises(ValueError) as caught:
                    __import__(name).load_image(path)
                self.assertEqual(str(caught.exception), "could not decode photo.jpg: progressive JPEG is not "
                                 "supported by this decoder; re-save it as PNG or baseline JPEG")
        finally:
            shutil.which = real_which

    def test_every_load_image_names_the_file_that_is_cut_off(self):
        path = Path(tempfile.mkdtemp()) / "photo.jpg"
        path.write_bytes(FIXTURE[:-20])
        for name in self.MODULES:
            with self.subTest(module=name), self.assertRaisesRegex(ValueError, r"photo\.jpg: JPEG is cut off"):
                __import__(name).load_image(path)

    def test_every_load_image_reads_jpeg_without_sips(self):
        directory = Path(tempfile.mkdtemp())
        path = directory / "reference.jpg"
        path.write_bytes(FIXTURE)

        real_which = shutil.which
        shutil.which = lambda *a, **k: None  # simulate a machine with no sips
        try:
            for name in self.MODULES:
                module = __import__(name)
                with self.subTest(module=name):
                    result = module.load_image(path)
                    self.assertEqual(result[0], 32)
                    self.assertEqual(result[1], 32)
                    self.assertEqual(len(result[2]), 32 * 32)
        finally:
            shutil.which = real_which


if __name__ == "__main__":
    unittest.main(verbosity=2)
