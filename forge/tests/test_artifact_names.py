from __future__ import annotations

import json
import ntpath
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from unittest import mock

FORGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FORGE / "stage1_intake"))
sys.path.insert(0, str(FORGE))

import build_detail_inventory  # noqa: E402
import material_region_analysis  # noqa: E402
from extract_pbr_evidence import extract, slugify, write_png_rgb  # noqa: E402
from material_region_analysis import analyze_manifest  # noqa: E402

HOSTILE = ("..", "../../evil", "/etc/evil", "..\\..\\..\\evil", "C:\\evil", "paint:stream", "a\nb\x07", "nul\x00x")
LONG = ("x" * 300, "漆" * 100)


def small_maps(args, *rest, **options):
    args.size = 256  # Only the file names matter here; 512-pixel maps make this module four times slower.
    return extract(args, *rest, **options)


def windows_stays_inside(name: str) -> bool:
    base = "C:\\work\\out"
    return ntpath.dirname(ntpath.normpath(ntpath.join(base, name))) == base and ":" not in name


class ArtifactNameTest(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory(prefix="img2threejs-artifact-names-")
        self.addCleanup(temporary.cleanup)
        self.tmp = Path(temporary.name)
        self.image = self.tmp / "source.png"
        pixels = bytes(c for y in range(32) for x in range(32) for c in (60 + x * 4, 80 + y * 4, 120))
        write_png_rgb(self.image, 32, 32, pixels)
        self.out = self.tmp / "deep" / "er" / "out"

    def assert_nothing_outside(self) -> None:
        files = {path for path in self.tmp.rglob("*") if path.is_file()}
        outside = {path for path in files if self.out not in path.parents}
        self.assertLessEqual(outside, {self.image, self.tmp / "regions.json"})

    def analyze(self, *regions: dict) -> list[dict]:
        manifest = self.tmp / "regions.json"
        box = {"x": 0, "y": 0, "width": 32, "height": 32}
        manifest.write_text(json.dumps({"regions": [
            {"componentId": "body", "sourceImage": "source.png", "bbox": box, **region} for region in regions
        ]}), encoding="utf-8")
        with mock.patch("material_region_analysis.extract", small_maps):
            result = analyze_manifest(manifest, self.out)["regions"]
        self.assert_nothing_outside()
        return result

    def region_names(self, region: dict) -> tuple[str, str]:
        crop, maps = Path(region["crop"]["path"]), Path(region["maps"]["albedo"]["path"])
        self.assertTrue(crop.is_file() and maps.is_file())
        self.assertEqual((crop.parent, maps.parent.parent), (self.out.resolve(), self.out.resolve()))
        return crop.name, maps.parent.name

    def zones(self, *names: str) -> list[dict]:
        spec = ";".join(f"{name}:0,0,1,1" for name in names)
        details = build_detail_inventory.build_inventory(self.image, "component-zones", self.out, 1, spec)["details"]
        self.assertEqual([detail["id"] for detail in details], list(names))
        self.assert_nothing_outside()
        return details

    def test_hostile_region_ids_name_one_component_on_every_host(self) -> None:
        for region_id in HOSTILE:
            with self.subTest(region_id=region_id):
                region, = self.analyze({"regionId": region_id})
                self.assertEqual(region["regionId"], region_id)
                for name in self.region_names(region):
                    self.assertTrue(windows_stays_inside(name), name)
                    self.assertTrue(name.isprintable(), name)

    def test_long_region_and_material_ids_do_not_fail(self) -> None:
        for long_id in LONG:
            with self.subTest(long_id=long_id[:3]):
                by_region, by_material = self.analyze(
                    {"regionId": long_id}, {"regionId": "paint", "materialSpecId": long_id})
                self.assertEqual((by_region["regionId"], by_material["materialSpecId"]), (long_id, long_id))
                self.region_names(by_region)
                self.region_names(by_material)
        self.assertNotEqual(slugify("x" * 300), slugify("x" * 301))

    def test_an_id_utf8_cannot_hold_leaves_an_existing_report_intact(self) -> None:
        manifest, report = self.tmp / "regions.json", self.tmp / "analysis.json"
        report.write_text("earlier report", encoding="utf-8")
        manifest.write_text(json.dumps({"regions": [{
            "regionId": "\ud800x", "componentId": "body", "sourceImage": "source.png",
            "bbox": {"x": 0, "y": 0, "width": 32, "height": 32},
        }]}), encoding="utf-8")
        with mock.patch("material_region_analysis.extract", small_maps), redirect_stderr(StringIO()) as errors:
            code = material_region_analysis.main([
                "--manifest", str(manifest), "--out-dir", str(self.out), "--out", str(report)])
        self.assertEqual(code, 1)
        self.assertIn("surrogates not allowed", errors.getvalue())
        self.assertEqual(report.read_text(encoding="utf-8"), "earlier report")

    def test_ids_that_clean_up_to_the_same_text_stay_separate(self) -> None:
        regions = self.analyze(*({"regionId": item} for item in ("a/b", "a b", "a-b", "a\\b")))
        self.assertEqual(len({self.region_names(region) for region in regions}), 4)

    def test_ordinary_region_and_material_ids_keep_their_file_names(self) -> None:
        # Literal names produced before the shared helper existed.
        expected = {
            "paint": "paint", "Left Arm/trim": "Left-Arm-trim", "v1.2_edge": "v1.2_edge", "../x": "..-x",
            "sơn đỏ bóng": "sơn-đỏ-bóng", "红色油漆": "红色油漆", "y" * 240: "y" * 240,
        }
        regions = self.analyze(*({"regionId": item} for item in expected))
        for index, (region, name) in enumerate(zip(regions, expected.values())):
            self.assertEqual(self.region_names(region), (f"{index:02d}-{name}.png", f"pbr-{index:02d}-{name}"))
        self.assertEqual([slugify(item) for item in ("Armor Paint", "sơn đỏ", "红色", "../..", "z" * 240)],
                         ["armor-paint", "sơn-đỏ", "红色", "material", "z" * 240])

    def test_zone_names_cannot_leave_the_output_directory(self) -> None:
        absolute = str(self.tmp / "absolute")
        for name in ("..", "../../evil", absolute, "a\\..\\..\\evil", "x" * 300):
            with self.subTest(name=name):
                detail, = self.zones(name)
                crop = Path(detail["evidenceRef"])
                self.assertTrue(crop.is_file())
                self.assertEqual(crop.resolve().parent, self.out.resolve())
                self.assertTrue(windows_stays_inside(crop.name), crop.name)
        crops = {detail["evidenceRef"] for detail in self.zones("a/b", "a-b", "a\\b")}
        self.assertEqual(len(crops), 3)

    def test_ordinary_zone_names_keep_their_file_names(self) -> None:
        names = ("upper", "left eye", "mắt trái", "左眼", "v1.2")
        self.assertEqual([Path(detail["evidenceRef"]).name for detail in self.zones(*names)],
                         [f"{name}.png" for name in names])


if __name__ == "__main__":
    unittest.main()
