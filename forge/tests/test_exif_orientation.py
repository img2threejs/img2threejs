#!/usr/bin/env python3
"""A phone photo stored sideways is read the way a viewer shows it, by every loader."""

from __future__ import annotations

import base64
import hashlib
import importlib.util
import shutil
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT.parent))
for folder in ("_shared", "stage1_intake", "stage4_review"):
    sys.path.insert(0, str(ROOT / folder))

import probe_image  # noqa: E402
from check_reference_admission import check_admission  # noqa: E402
from diagnose_render import run_tier1  # noqa: E402
from exif_orientation import read_orientation, turn_upright  # noqa: E402
from forge.stage0_route.images import admit_reference, png, prepare_reference  # noqa: E402
from forge.stage0_route.storage import RouteError  # noqa: E402
from forge.stage1_intake import camera_image_helpers  # noqa: E402
from forge.stage6_compose.measure import _image as compose_image  # noqa: E402
from jpeg import decode_jpeg  # noqa: E402

LOADERS = ("extract_pbr_evidence", "extract_landmarks", "build_detail_inventory", "delight_albedo",
           "make_comparison_sheet")

# 24x16 greyscale JPEG of six flat 8x8 blocks, each another grey: a b c over d e f.
BLOCKS_JPEG = base64.b64decode(
    "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAMCAgMCAgMDAwMEAwMEBQgFBQQEBQoHBwYIDAoMDAsKCwsNDhIQDQ4RDgsLEBYQ"
    "ERMUFRUVDA8XGBYUGBIUFRT/wAALCAAQABgBAREA/8QAFQABAQAAAAAAAAAAAAAAAAAABwn/xAAUEAEAAAAAAAAAAAAAAAAA"
    "AAAA/9oACAEBAAA/AJvms1Gs1mp//9k=")
GREYS = {20: "a", 60: "b", 100: "c", 140: "d", 180: "e", 220: "f"}
UPRIGHT = {1: "abc def", 2: "cba fed", 3: "fed cba", 4: "def abc",
           5: "ad be cf", 6: "da eb fc", 7: "fc eb da", 8: "cf be ad"}

# 160x128 greyscale JPEG: a dark L on white.
L_SHAPE_JPEG = base64.b64decode(
    "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAMCAgMCAgMDAwMEAwMEBQgFBQQEBQoHBwYIDAoMDAsKCwsNDhIQDQ4RDgsLEBYQ"
    "ERMUFRUVDA8XGBYUGBIUFRT/wAALCACAAKABAREA/8QAFgABAQEAAAAAAAAAAAAAAAAAAAoJ/8QAFBABAAAAAAAAAAAAAAAA"
    "AAAAAP/aAAgBAQAAPwDVMAAAAAAAAAAAAAAT7gCggAAAAE+4AoIAAAABPuAKCAAAAAT7gCggAAAAE+4AoIAAAABPuAKCAAAA"
    "AT7gCggAAAAE+4AoIAAAABPuAAACggAAT7gAAAoIAAE+4AAAKCAABPuAAACggAAAAAAAAAAAAAAf/9k=")


def orientation_tiff(value: int, endian: str = ">") -> bytes:
    return ((b"MM" if endian == ">" else b"II") + struct.pack(endian + "HIH", 42, 8, 1)
            + struct.pack(endian + "HHIHHI", 274, 3, 1, value, 0, 0))


def jpeg_with_exif(data: bytes, tiff: bytes) -> bytes:
    payload = b"Exif\0\0" + tiff
    return data[:2] + b"\xff\xe1" + struct.pack(">H", len(payload) + 2) + payload + data[2:]


def png_with_exif(data: bytes, tiff: bytes) -> bytes:
    """The picture of a JPEG as a PNG whose eXIf chunk comes before the pixels."""
    width, height, pixels = decode_jpeg(data)
    plain = png(width, height, 3, bytes(channel for pixel in pixels for channel in pixel[:3]))
    chunk = struct.pack(">I", len(tiff)) + b"eXIf" + tiff + struct.pack(">I", zlib.crc32(b"eXIf" + tiff))
    return plain[:33] + chunk + plain[33:]


def layout(width: int, height: int, pixels) -> str:
    """The blocks' letters, row by row. Checks every pixel, so a block cannot be turned inside out."""
    rows = []
    for top in range(0, height, 8):
        row = ""
        for left in range(0, width, 8):
            block = {min(GREYS, key=lambda grey: abs(grey - pixels[y * width + x][0]))
                     for y in range(top, top + 8) for x in range(left, left + 8)}
            row += GREYS[block.pop()] if len(block) == 1 else "?"
        rows.append(row)
    return " ".join(rows)


class ExifOrientationTest(unittest.TestCase):
    def setUp(self):
        self.directory = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.directory)

    def write(self, name: str, data: bytes) -> Path:
        path = self.directory / name
        path.write_bytes(data)
        return path

    def test_every_loader_turns_all_eight_orientations_upright(self):
        for value, expected in UPRIGHT.items():
            for endian in "<>":
                tiff = orientation_tiff(value, endian)
                for path in (self.write("photo.jpg", jpeg_with_exif(BLOCKS_JPEG, tiff)),
                             self.write("photo.png", png_with_exif(BLOCKS_JPEG, tiff))):
                    for name in LOADERS:
                        with self.subTest(loader=name, orientation=value, endian=endian, file=path.name):
                            self.assertEqual(layout(*__import__(name).load_image(path)[:3]), expected)
                    with self.subTest(loader="stage6 measure", orientation=value, endian=endian, file=path.name):
                        mask = {"width": 16 if value >= 5 else 24, "height": 24 if value >= 5 else 16,
                                "mask": [True] * 384}
                        self.assertEqual(layout(*compose_image(path.read_bytes(), path.name, mask)[:3]), expected)

    def test_probe_and_camera_helper_report_the_upright_size(self):
        for value in UPRIGHT:
            expected = (16, 24) if value >= 5 else (24, 16)
            tiff = orientation_tiff(value)
            for path in (self.write("photo.jpg", jpeg_with_exif(BLOCKS_JPEG, tiff)),
                         self.write("photo.png", png_with_exif(BLOCKS_JPEG, tiff))):
                with self.subTest(orientation=value, file=path.name):
                    report = probe_image.probe(path)
                    self.assertEqual((report["width"], report["height"]), expected)
                    self.assertEqual(camera_image_helpers.detect_size(path.read_bytes()), expected)

    def test_malformed_or_missing_exif_leaves_the_picture_as_stored(self):
        good = orientation_tiff(6)
        entry = good[10:22]
        cases = {
            "no exif": None,
            "orientation 0": orientation_tiff(0),
            "orientation 9": orientation_tiff(9),
            "empty": b"",
            "byte order says II, data is MM": b"II" + good[2:],
            "unknown byte order": b"XX" + good[2:],
            "directory offset past the end": good[:4] + struct.pack(">I", 0xFFFFFFF0) + good[8:],
            "directory offset inside the header": good[:4] + struct.pack(">I", 2) + good[8:],
            "huge entry count": good[:8] + b"\xff\xff" + good[10:],
            "huge value count": good[:14] + b"\xff\xff\xff\xff" + good[18:],
            "wrong value type": good[:12] + struct.pack(">H", 2) + good[14:],
            "two orientation tags": good[:8] + struct.pack(">H", 2) + entry + entry + b"\0" * 4,
            "cut in the entry": good[:15],
        }
        for reason, tiff in cases.items():
            jpeg = BLOCKS_JPEG if tiff is None else jpeg_with_exif(BLOCKS_JPEG, tiff)
            files = [self.write("photo.jpg", jpeg)]
            if tiff is not None:
                files.append(self.write("photo.png", png_with_exif(BLOCKS_JPEG, tiff)))
            for path in files:
                with self.subTest(reason, file=path.name):
                    self.assertEqual(read_orientation(path.read_bytes()), 1)
                    self.assertEqual(probe_image.probe(path)["width"], 24)
                    for name in LOADERS:
                        self.assertEqual(layout(*__import__(name).load_image(path)[:3]), UPRIGHT[1])

    def test_damaged_containers_never_raise(self):
        for data in (jpeg_with_exif(BLOCKS_JPEG, orientation_tiff(6)),
                     png_with_exif(BLOCKS_JPEG, orientation_tiff(6))):
            for cut in range(len(data)):
                self.assertIn(read_orientation(data[:cut]), (1, 6))
            for index in range(80):
                for value in (0x00, 0xFF):
                    self.assertIn(read_orientation(data[:index] + bytes([value]) + data[index + 1:]), range(1, 9))

    @unittest.skipUnless(importlib.util.find_spec("PIL"), "the optional vision adapter needs Pillow")
    def test_the_vision_adapter_turns_a_photo_exactly_as_forge_does(self):
        path = ROOT.parent / "integrations" / "vision" / "reference_vision.py"
        spec = importlib.util.spec_from_file_location("reference_vision", path)
        adapter = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(adapter)
        tiffs = {value: orientation_tiff(value) for value in UPRIGHT}
        tiffs["a tag type that Pillow accepts and forge does not"] = (
            orientation_tiff(6)[:12] + struct.pack(">HII", 4, 1, 6) + b"\0" * 4)
        for name, tiff in tiffs.items():
            photo = self.write("photo.jpg", jpeg_with_exif(BLOCKS_JPEG, tiff))
            image = adapter._load_image(photo)
            pixels = list(zip(*[iter(image.tobytes())] * 3))
            with self.subTest(name):
                self.assertEqual(layout(*image.size, pixels),
                                 layout(*__import__("extract_pbr_evidence").load_image(photo)[:3]))

    def test_route_stage_turns_once_and_its_upright_copy_is_not_turned_again(self):
        for value, expected in UPRIGHT.items():
            with self.subTest(orientation=value):
                data = jpeg_with_exif(BLOCKS_JPEG, orientation_tiff(value))
                (width, height, channels, pixels), transform = prepare_reference(data)
                grouped = [pixels[i:i + channels] for i in range(0, len(pixels), channels)]
                self.assertEqual(layout(width, height, grouped), expected)
                self.assertEqual(transform["exifOrientation"], value)
                self.assertEqual(transform["sourceSize"], [24, 16])
                self.assertEqual(transform["uprightSize"], [width, height])
                workspace = self.directory / str(value)
                workspace.mkdir()
                source = {"role": "reference", "path": "photo.jpg", "sha256": hashlib.sha256(data).hexdigest()}
                _, record = admit_reference(workspace.resolve(), source, data)
                copy = workspace / record["uprightReference"]["path"]
                self.assertEqual(layout(*__import__("extract_pbr_evidence").load_image(copy)[:3]), expected)

    def test_route_stage_still_refuses_malformed_exif(self):
        for tiff, reason in ((orientation_tiff(9), "unsupported-reference-orientation"),
                             (b"XX", "invalid-reference-exif")):
            with self.subTest(reason), self.assertRaises(RouteError) as caught:
                prepare_reference(jpeg_with_exif(BLOCKS_JPEG, tiff))
            self.assertEqual(caught.exception.reason_code, reason)

    def test_a_sideways_phone_photo_matches_its_upright_render(self):
        width, height, pixels = turn_upright(*decode_jpeg(L_SHAPE_JPEG), 6)
        render = self.write("render.png", png(width, height, 3, bytes(c for pixel in pixels for c in pixel[:3])))
        photo = self.write("photo.jpg", jpeg_with_exif(L_SHAPE_JPEG, orientation_tiff(6)))
        report = run_tier1(photo, render)
        self.assertGreater(report["checks"]["silhouetteIoU"], 0.99)
        self.assertTrue(report["passed"], report["failures"])
        provenance = check_admission(photo)["provenance"]
        self.assertEqual((provenance["width"], provenance["height"]), (128, 160))
        self.assertEqual(provenance["pHash"], check_admission(render)["provenance"]["pHash"])

        # Without the tag the stored picture is what a viewer shows, so the same render is wrong.
        untagged = self.write("stored.jpg", L_SHAPE_JPEG)
        self.assertFalse(run_tier1(untagged, render)["passed"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
