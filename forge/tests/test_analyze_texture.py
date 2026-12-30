#!/usr/bin/env python3
"""Tests for analyze_texture.py — finish classification + recipe. Pure stdlib, zero token.
Run: python3 forge/tests/test_analyze_texture.py
"""
import json
import struct
import sys
import tempfile
import unittest
import zlib
import io
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "stage1_intake"))
import analyze_texture  # noqa: E402
from analyze_texture import FINISH_FAMILIES, RECIPES, analyze, finish_refusal, main, material_family  # noqa: E402

PNG_SIG = b"\x89PNG\r\n\x1a\n"


def write_png(path, w, h, fn):
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        for x in range(w):
            raw += bytes(fn(x, y))
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    path.write_bytes(PNG_SIG + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))


def cl(v):
    return max(0, min(255, int(v)))


class AnalyzeTextureTest(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.S = 160

    def _mk(self, name, fn):
        p = self.d / name
        write_png(p, self.S, self.S, fn)
        return p

    def test_pigment_dominant_doppler_is_candy_coat(self):
        # doppler-like blue->purple gradient + smoky mottle, NO chrome specular (colour survives
        # into mid-tones) -> candy-coat (dielectric). This is the M9-Doppler case that previously
        # mis-classed as high-metalness gem-metal and rendered blue (env stole the hue).
        def fn(x, y):
            noise = ((x * 5 + y * 9) % 23) - 11  # smoke variance
            return (cl(20 + x * 1.2 + noise), cl(25 + noise), cl(130 + noise))
        r = analyze(self._mk("candy.png", fn))
        self.assertEqual(r["finishClass"], "candy-coat")
        self.assertEqual(r["recipe"]["procedural"], "gradient-smoke")
        self.assertLessEqual(r["recipe"]["metalness"], 0.4)   # dielectric-led → hue survives
        self.assertLessEqual(r["recipe"]["envMapIntensity"], 0.9)
        self.assertEqual(len(r["palette"]), 5)
        # blue-leaning stops (B > R) flagged for hue-survival with a magenta-lean suggestion
        self.assertTrue(r["paletteHueRisk"], "expected blue-collapse flag on blue-leaning stops")
        self.assertEqual(r["paletteHueRisk"][0]["hueRisk"], "blue-collapse")

    def test_chrome_specular_doppler_is_gem_metal(self):
        # same chromatic gradient but WITH bright chrome specular hotspots -> genuinely metallic
        # doppler (gem-metal, high metalness). Bright hotspots on ~6% of pixels (lum > 235).
        def fn(x, y):
            noise = ((x * 5 + y * 9) % 23) - 11
            if (x + y) % 17 == 0:
                return (250, 250, 255)  # chrome specular hotspot
            return (cl(20 + x * 1.2 + noise), cl(25 + noise), cl(130 + noise))
        r = analyze(self._mk("gem.png", fn))
        self.assertEqual(r["finishClass"], "gem-metal")
        self.assertGreaterEqual(r["recipe"]["metalness"], 0.6)

    def test_flat_saturated_is_painted_metal(self):
        img = self._mk("paint.png", lambda x, y: (230, 150, 50))
        r = analyze(img)
        self.assertEqual(r["finishClass"], "painted-metal")
        self.assertAlmostEqual(r["recipe"]["clearcoat"], 1.0)

    def test_mottled_grey_is_worn_composite(self):
        # dark neutral grey with isotropic mottle -> worn composite
        def fn(x, y):
            v = 55 + ((x * 7 + y * 13) % 37) - 18
            return (cl(v), cl(v), cl(v + 2))
        r = analyze(self._mk("worn.png", fn))
        self.assertEqual(r["finishClass"], "worn-composite")
        self.assertAlmostEqual(r["recipe"]["roughness"], 0.9)

    def test_directional_streaks_is_brushed_steel(self):
        # coarse bright horizontal grain (bands vary in Y, survive downsample), neutral -> brushed
        def fn(x, y):
            v = 150 + (38 if (y // 8) % 2 == 0 else -38)
            return (cl(v), cl(v), cl(v))
        r = analyze(self._mk("brushed.png", fn))
        self.assertEqual(r["finishClass"], "brushed-steel")
        self.assertAlmostEqual(r["recipe"]["metalness"], 1.0)
        self.assertAlmostEqual(r["recipe"]["anisotropy"], 1.0)

    def test_apply_to_material_writes_recipe(self):
        from analyze_texture import apply_to_material
        img = self._mk("paint2.png", lambda x, y: (230, 150, 50))
        result = analyze(img)
        mat = {"id": "frame", "roughness": {"base": 0.3, "variation": 0.1}}
        apply_to_material(mat, result)
        self.assertEqual(mat["finishClass"], "painted-metal")
        self.assertEqual(mat["roughness"]["base"], result["recipe"]["roughness"])  # layer shape kept
        self.assertEqual(mat["roughness"]["variation"], 0.1)
        self.assertIn("texturePalette", mat)
        self.assertEqual(mat["clearcoat"]["base"], result["recipe"]["clearcoat"])

    def _spec(self, **material):
        spec = self.d / "spec.json"
        spec.write_text(json.dumps({"materials": [{"id": "m", "roughness": {"base": 0.92, "variation": 0.1}, **material}]}),
                        encoding="utf-8")
        return spec

    def _patch(self, spec, *extra):
        """Run the documented in-place command on a navy crop that classifies as painted-metal."""
        crop = self._mk("navy.png", lambda x, y: (40 + (x * 7 + y * 3) % 9, 48 + (x + y) % 7, 86))
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as stderr:
            code = main([str(crop), "--spec", str(spec), "--material-id", "m", "--in-place", *extra])
        return code, stderr.getvalue(), json.loads(spec.read_text(encoding="utf-8"))["materials"][0]

    def test_a_family_without_a_finish_class_is_refused_and_untouched(self):
        """Issue #137: matte wool was given a painted-metal recipe and lost its roughness of 0.92."""
        for declared in ({"materialFamily": "fabric"}, {"family": "Leather"},
                         {"referenceMaterialId": "wood.unfinished"},
                         {"name": "Wool melton"}, {"id": "m", "name": "rib_knit"}):
            with self.subTest(declared=declared):
                spec = self._spec(**declared)
                before = spec.read_bytes()
                code, stderr, _material = self._patch(spec)
                self.assertEqual(code, 2)
                self.assertIn("no finish class describes", stderr)
                self.assertEqual(spec.read_bytes(), before)

    def test_a_refusal_after_an_earlier_run_says_where_the_authored_values_are(self):
        spec = self._spec(name="Main body")
        self.assertEqual(self._patch(spec)[0], 0)
        code, stderr, _material = self._patch(spec, "--family", "fabric")
        self.assertEqual(code, 2)
        self.assertIn('finishAnalysis.replaced: {"roughness": 0.92', stderr)
        self.assertNotIn("an earlier run", self._patch(self._spec(), "--family", "fabric")[1])

    def test_the_family_flag_decides_over_the_spec(self):
        spec = self._spec()
        self.assertEqual(self._patch(spec, "--family", "fabric")[0], 2)
        spec = self._spec(name="leather")
        code, _stderr, material = self._patch(spec, "--family", "coating")
        self.assertEqual(code, 0)
        self.assertEqual(material["materialFamily"], "coating")

    def test_a_replaced_authored_value_is_recorded_and_reported(self):
        spec = self._spec(materialFamily="coating", metalness=0.4)
        code, stderr, material = self._patch(spec)
        self.assertEqual(code, 0)
        self.assertEqual(material["roughness"]["base"], RECIPES["painted-metal"]["roughness"])
        self.assertEqual(material["finishAnalysis"]["replaced"], {"roughness": 0.92, "metalness": 0.4})
        self.assertIn("roughness 0.92", stderr)
        self.assertNotIn("declares no family", stderr)
        # A second run sees its own numbers, which are not authored ones, and leaves the file as it was.
        before = spec.read_bytes()
        self._patch(spec)
        self.assertEqual(spec.read_bytes(), before)

    def _edit(self, spec, **values):
        payload = json.loads(spec.read_text(encoding="utf-8"))
        payload["materials"][0].update(values)
        spec.write_text(json.dumps(payload), encoding="utf-8")

    def test_a_value_authored_between_two_runs_is_recorded(self):
        """Issue #137: the second run replaced a hand-set roughness with nothing in the record or on stderr."""
        for first in ({}, {"roughness": None}):
            with self.subTest(first=first):
                spec = self._spec(materialFamily="coating", **first)
                self._patch(spec)
                self._edit(spec, roughness={"base": 0.8, "variation": 0.1}, envMapIntensity=2)
                _code, stderr, material = self._patch(spec)
                self.assertEqual(material["roughness"]["base"], RECIPES["painted-metal"]["roughness"])
                self.assertEqual(material["finishAnalysis"]["replaced"], {"roughness": 0.8, "envMapIntensity": 2})
                self.assertIn("roughness 0.8", stderr)
                before = spec.read_bytes()
                self._patch(spec)
                self.assertEqual(spec.read_bytes(), before)

    def test_either_half_of_a_written_ior_counts_as_edited(self):
        for ior in ({"base": 1.33, "value": 1.5}, {"base": 1.5, "value": 1.33}, {"value": 1.33}, 1.33):
            with self.subTest(ior=ior):
                spec = self._spec(materialFamily="coating")
                self._patch(spec)
                self._edit(spec, ior=ior)
                self.assertEqual(self._patch(spec)[2]["finishAnalysis"]["replaced"], {"roughness": 0.92, "ior": 1.33})

    def test_the_record_survives_a_change_of_class(self):
        def run(material, finish):
            recipe = {"finishClass": finish, "recipe": RECIPES[finish], "palette": []}
            return analyze_texture.apply_to_material(material, recipe)["finishAnalysis"]
        # 0.5 is what painted-metal writes too, so the first run replaces nothing and the second one does.
        material = {"id": "m", "roughness": {"base": 0.5}}
        self.assertEqual(run(material, "painted-metal"),
                         {"finishClass": "painted-metal", "replaced": {}, "kept": {"roughness": 0.5}})
        self.assertEqual(run(material, "brushed-steel"),
                         {"finishClass": "brushed-steel", "replaced": {"roughness": 0.5}})
        # Tool-written numbers of any earlier class are never taken for authored ones.
        material = {"id": "m", "roughness": 0.7, "anisotropy": 0.3}
        for finish in ("brushed-steel", "painted-metal", "brushed-steel", "gemstone", "candy-coat", "brushed-steel"):
            self.assertEqual(run(material, finish)["replaced"], {"roughness": 0.7, "anisotropy": 0.3})

    def test_an_undeclared_family_still_gets_the_recipe_with_a_warning(self):
        code, stderr, material = self._patch(self._spec(name="body panel"))
        self.assertEqual(code, 0)
        self.assertEqual(material["finishClass"], "painted-metal")
        self.assertIn("declares no family", stderr)

    def test_a_declared_word_outside_the_registry_is_patched_not_refused(self):
        """Issue #137: 'composite' and 'paint' exited 2 as families no class describes, though they have one."""
        for word in ("paint", "painted-metal", "composite", "steel", "metals", "Polymer", "gem", "metal.steel-brushed"):
            with self.subTest(word=word):
                code, stderr, material = self._patch(self._spec(materialFamily=word))
                self.assertEqual(code, 0, stderr)
                self.assertEqual(material["finishClass"], "painted-metal")
                self.assertNotIn("this recipe is wrong", stderr)
        for word in ("carbon-fibre", "unknown", "knife", "weapon-skin", "leather-look plastic"):
            with self.subTest(word=word):
                code, stderr, material = self._patch(self._spec(materialFamily=word))
                self.assertEqual(code, 0, stderr)
                self.assertEqual(material["finishClass"], "painted-metal")
                self.assertIn(f"declares {word!r}, not a family this tool knows", stderr)
                self.assertEqual(self._patch(self._spec(), "--family", word)[0], 0)

    def test_a_declared_textile_or_leather_word_is_refused(self):
        for word in ("wool", "Denim", "Fabrics", "suede", "woven cotton", "fabric.velvet", "woods"):
            with self.subTest(word=word):
                self.assertEqual(self._patch(self._spec(materialFamily=word))[0], 2)
                self.assertEqual(self._patch(self._spec(), "--family", word)[0], 2)

    def test_an_unknown_declared_word_does_not_hide_what_is_known(self):
        self.assertEqual(self._patch(self._spec(materialFamily="unknown", name="Wool melton"))[0], 2)
        self.assertEqual(self._patch(self._spec(materialFamily="cloths", family="metal"))[0], 2)
        self.assertEqual(self._patch(self._spec(materialFamily="fabric"), "--family", "unknown")[0], 2)
        self.assertEqual(self._patch(self._spec(materialFamily="fabric"), "--family", "composite")[0], 0)

    def test_a_name_only_decides_when_it_is_unambiguous(self):
        for material_id, name, family in (
            ("seat", "Brown leather", "leather"), ("ribKnit", "", "fabric"), ("jacketLeather", "Main", "leather"),
            ("m", "Fabrics", "fabric"), ("coat", "Wool melton", "fabric"), ("m", "wool and leather", "fabric"),
        ):
            with self.subTest(id=material_id, name=name):
                self.assertEqual(material_family({"id": material_id, "name": name}), family)
        for name in ("AK skin", "skin", "Marble Fade", "satin black", "leather-look plastic", "woodland camo",
                     "Leatherman", "steelWool", "Leather brown anodized", "Steel"):
            with self.subTest(name=name):
                self.assertIsNone(material_family({"id": "m", "name": name}))

    def test_analysis_only_reports_no_class_for_such_a_family(self):
        crop = self._mk("navy.png", lambda x, y: (40, 48, 86))
        with redirect_stdout(io.StringIO()) as stdout:
            self.assertEqual(main([str(crop), "--json", "--family", "fabric"]), 0)
        report = json.loads(stdout.getvalue())
        self.assertIsNone(report["finishClass"])
        self.assertIsNone(report["recipe"])
        self.assertEqual(len(report["palette"]), 5)

    def test_every_registry_family_is_either_covered_or_refused_on_purpose(self):
        registry = json.loads((ROOT.parent / "docs/materials/material-reference.json").read_text(encoding="utf-8"))
        families = {profile["family"] for profile in registry["materials"]}
        self.assertEqual(families, FINISH_FAMILIES | analyze_texture.NO_FINISH_FAMILIES)
        self.assertEqual({family for family in families if finish_refusal(family)}, analyze_texture.NO_FINISH_FAMILIES)
        self.assertEqual(analyze_texture.NO_FINISH_FAMILIES,
                         {"fabric", "leather", "skin", "hair", "fur", "wood", "stone", "ceramic"})

    def test_all_recipes_have_required_scalars(self):
        keys = {"metalness", "roughness", "clearcoat", "clearcoatRoughness", "transmission",
                "ior", "envMapIntensity", "anisotropy", "procedural"}
        for name, rec in RECIPES.items():
            self.assertTrue(keys <= set(rec), f"{name} missing keys")

    def test_patch_target_requires_spec_and_material_id_together(self):
        for args in (["missing.png", "--spec", "spec.json"], ["missing.png", "--material-id", "frame"]):
            with self.subTest(args=args), redirect_stderr(io.StringIO()) as stderr:
                with self.assertRaises(SystemExit) as raised:
                    main(args)
            self.assertEqual(raised.exception.code, 2)
            self.assertIn("--spec and --material-id must be used together", stderr.getvalue())

    def test_in_place_requires_patch_target(self):
        with redirect_stderr(io.StringIO()) as stderr:
            with self.assertRaises(SystemExit) as raised:
                main(["missing.png", "--in-place"])
        self.assertEqual(raised.exception.code, 2)
        self.assertIn("--in-place requires --spec and --material-id", stderr.getvalue())


if __name__ == "__main__":
    unittest.main(verbosity=2)
