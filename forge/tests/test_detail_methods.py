"""Execute the section handoff from the guide without requiring Blender in CI."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

GUIDE = Path(__file__).resolve().parents[2] / "grimoire" / "build" / "detail_construction.md"
IDENTITY = ((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))
DATUM_WORLD = ((1, 0, 0, 4), (0, 1, 0, -5), (0, 0, 1, 7), (0, 0, 0, 1))


def section_bench() -> dict:
    match = re.search(r"^```python\n(# section_bench\.py\n.*?)^```$",
                      GUIDE.read_text(encoding="utf-8"), re.MULTILINE | re.DOTALL)
    if match is None:
        raise AssertionError("The guide must supply a copyable section_bench.py")
    bench = {"__name__": "section_bench"}
    exec(compile(match[1], "section_bench.py", "exec"), bench)
    return bench


def section_witness() -> list[dict]:
    # Closed, unequal diamond rings in Blender world coordinates. No source vertices
    # lie at the interior station, so a nearby-vertex/binning probe cannot recover it.
    vertices = [(9, -7, 8), (5, -4, 8), (1, -7, 8), (5, -10, 8),
                (7.2, -7, 12), (5, -6, 12), (2.8, -7, 12), (5, -8, 12)]
    edges = [(base + i, base + (i + 1) % 4) for base in (0, 4) for i in range(4)]
    edges += [(i, i + 4) for i in range(4)]
    bench = section_bench()
    datum = bench["bench_datum"](IDENTITY, DATUM_WORLD)
    points = [bench["to_three"](vertex, datum) for vertex in vertices]
    return [bench["section_station"](points, edges, y) for y in (1, 2.5, 5)]


class DetailMethodsTest(unittest.TestCase):
    def test_datum_relative_axis_map_preserves_chirality(self) -> None:
        bench = section_bench()
        datum = bench["bench_datum"](IDENTITY, DATUM_WORLD)
        self.assertEqual(datum, (4, -5, 7))
        convert = bench["to_three"]
        self.assertEqual(convert((5, -7, 10), datum), (1, 3, 2))
        ex, ey, ez = [convert(p, datum) for p in ((5, -5, 7), (4, -4, 7), (4, -5, 8))]
        self.assertEqual((ex, ey, ez), ((1, 0, 0), (0, 0, -1), (0, 1, 0)))
        determinant = sum(ex[i] * (ey[j] * ez[k] - ey[k] * ez[j])
                          for i, j, k in ((0, 1, 2), (1, 2, 0), (2, 0, 1)))
        self.assertEqual(determinant, 1)

    def test_section_intersects_edges_at_interior_and_boundary_stations(self) -> None:
        for station, (y, rx, rz) in zip(section_witness(), [(1, 3, 4), (2.5, 2.25, 3.325), (5, 1, 2.2)],
                                       strict=True):
            with self.subTest(y=y):
                self.assertEqual(station["position"], [1, y, 2])
                self.assertAlmostEqual(station["rx"], rx)
                self.assertAlmostEqual(station["rz"], rz)
                self.assertEqual(station["twist"], 0)

    def test_missing_or_collapsed_section_cannot_supply_radii(self) -> None:
        section = section_bench()["section_station"]
        # The triangle crosses the requested plane in a line and ends in a point.
        points = [(1, 3, 2), (0, 1, 2), (2, 1, 2)]
        edges = [(0, 1), (1, 2), (2, 0)]
        for y in (0.99, 1, 1.7, 3, 3.01):
            with self.subTest(y=y), self.assertRaisesRegex(ValueError, "section"):
                section(points, edges, y)

    def test_mesh_and_datum_reject_transforms_that_would_change_the_section(self) -> None:
        datum = section_bench()["bench_datum"]
        translated = ((1, 0, 0, 0.25), *IDENTITY[1:])
        scaled = ((2, 0, 0, 0), *IDENTITY[1:])
        rotated = ((0, -1, 0, 4), (1, 0, 0, -5), *DATUM_WORLD[2:])
        for cage in (translated, scaled):
            with self.subTest(cage=cage), self.assertRaisesRegex(ValueError, "ShellCage"):
                datum(cage, DATUM_WORLD)
        for frame in (scaled, rotated):
            with self.subTest(frame=frame), self.assertRaisesRegex(ValueError, "Datum"):
                datum(IDENTITY, frame)


if __name__ == "__main__":
    unittest.main()
