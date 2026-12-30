"""Issue #120: surface-pass asked a near-black matte material for highlight detail a normal map cannot give."""

from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

FORGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FORGE / "stage2_spec"))

from new_sculpt_spec import make_spec  # noqa: E402

KEY = math.radians(25)
VIEW = (-0.57, 0.0, 0.82)


def lit_level(albedo_srgb: int, roughness: float, slope: float) -> float:
    """8-bit level of a patch tilted towards a hard key: the Lambert + GGX direct term Three.js uses."""
    def unit(v):
        length = math.sqrt(sum(c * c for c in v))
        return tuple(c / length for c in v)

    def dot(a, b):
        return sum(x * y for x, y in zip(a, b))

    n, light, view = unit((slope, 0, 1)), (math.cos(KEY), 0, math.sin(KEY)), unit(VIEW)
    half = unit(tuple(a + b for a, b in zip(light, view)))
    nl, nv, nh, vh = dot(n, light), dot(n, view), dot(n, half), dot(view, half)
    a2 = roughness**4
    spread = a2 / (math.pi * (nh * nh * (a2 - 1) + 1) ** 2)
    visible = 0.5 / (nl * math.sqrt(a2 + (1 - a2) * nv * nv) + nv * math.sqrt(a2 + (1 - a2) * nl * nl))
    fresnel = 0.04 + 0.96 * 2 ** ((-5.55473 * vh - 6.98316) * vh)
    albedo = ((albedo_srgb / 255 + 0.055) / 1.055) ** 2.4
    linear = 4.2 * nl * (albedo / math.pi + spread * visible * fresnel)
    return 255 * (1.055 * linear ** (1 / 2.4) - 0.055)


class DarkMatteSurfaceAcceptanceTest(unittest.TestCase):
    def setUp(self) -> None:
        passes = make_spec("matte grip", None)["buildPasses"]
        self.acceptance = next(item for item in passes if item["id"] == "surface-pass")["acceptance"]

    def test_a_new_spec_says_how_to_judge_a_dark_rough_material(self) -> None:
        rule = next((line for line in self.acceptance if "dark, rough" in line), "")
        for needed in ("relative to that band's own brightness", "relief-free reference patch", "displacement or geometry"):
            self.assertIn(needed, rule)

    def test_the_grazing_view_is_still_required(self) -> None:
        self.assertTrue(any("does not read as smooth plastic" in line for line in self.acceptance))

    def test_the_guidance_matches_the_shading_maths(self) -> None:
        """A small slope moves a dark patch by a few levels, yet by the same share of its brightness as a light one."""
        def change(albedo: int) -> tuple[float, float]:
            flat, tilted = lit_level(albedo, 0.85, 0.0), lit_level(albedo, 0.85, 0.03)
            return tilted - flat, (tilted - flat) / flat
        dark, light = change(27), change(200)
        self.assertLess(dark[0], 3.0)
        self.assertGreater(light[0], 1.8 * dark[0])
        self.assertAlmostEqual(dark[1], light[1], delta=0.02)


if __name__ == "__main__":
    unittest.main()
