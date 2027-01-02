#!/usr/bin/env python3
"""Low-resolution behaviour of the shared pHash grid (#171), and the hashes that must not move."""

from __future__ import annotations

import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "_shared"))

import image_hash  # noqa: E402
from image_hash import hamming, phash_from_image, to_grayscale_downsampled  # noqa: E402

GRID = 32


def image(width, height, value_at):
    return [(v, v, v, 255) for y in range(height) for x in range(width) for v in (value_at(x, y),)]


def halves(width, height):
    return image(width, height, lambda x, _y: 30 if x < width // 2 else 220)


def quadrants(side):
    """Four different tones on a side divisible by 4, so every even size shows the same scene."""
    return image(side, side, lambda x, y: ((40, 200), (120, 250))[y >= side // 4][x >= side // 2])


def one_cell_per_pixel_grid(width, height, pixels, size=GRID):
    """The assignment used when persisted reference hashes were written."""
    out = [[0.0] * size for _ in range(size)]
    counts = [[0] * size for _ in range(size)]
    for index, (r, g, b, _a) in enumerate(pixels):
        x, y = index % width, index // width
        if y >= height:
            break
        out[y * size // height][x * size // width] += 0.2126 * r + 0.7152 * g + 0.0722 * b
        counts[y * size // height][x * size // width] += 1
    return [[v / c if c else v for v, c in zip(vs, cs)] for vs, cs in zip(out, counts)]


class SmallImageTest(unittest.TestCase):
    def test_flat_small_image_has_no_invented_cells(self):
        for width, height in ((1, 1), (1, 5), (5, 1), (1, 40), (40, 1), (16, 16), (31, 31), (64, 16), (16, 64)):
            with self.subTest(size=(width, height)):
                grid = to_grayscale_downsampled(width, height, image(width, height, lambda _x, _y: 220))
                for row in grid:
                    for value in row:
                        self.assertAlmostEqual(value, 220.0, places=9)

    def test_same_scene_at_half_resolution_hashes_the_same(self):
        for scene in (lambda side: halves(side, side), quadrants):
            self.assertEqual(phash_from_image(16, 16, scene(16)), phash_from_image(32, 32, scene(32)))

    def test_non_integer_ratio_stays_close_to_the_large_image(self):
        for side in (20, 24, 28):
            with self.subTest(side=side):
                distance = hamming(
                    phash_from_image(side, side, quadrants(side)), phash_from_image(64, 64, quadrants(64))
                )
                self.assertLessEqual(distance, 4)

    def test_single_row_and_column_keep_their_gradient(self):
        row = to_grayscale_downsampled(4, 1, image(4, 1, lambda x, _y: 10 + 60 * x))
        column = to_grayscale_downsampled(1, 4, image(1, 4, lambda _x, y: 10 + 60 * y))
        for cell in range(GRID):
            expected = 10 + 60 * (cell // 8)
            self.assertAlmostEqual(row[GRID // 2][cell], expected, places=9)
            self.assertAlmostEqual(column[cell][GRID // 2], expected, places=9)

    def test_long_axis_is_still_averaged_when_the_other_axis_is_small(self):
        # One-pixel stripes: sampling the long axis instead of averaging it returns one stripe only.
        wide = to_grayscale_downsampled(64, 16, image(64, 16, lambda x, _y: 255 * (x % 2)))
        tall = to_grayscale_downsampled(16, 64, image(16, 64, lambda _x, y: 255 * (y % 2)))
        for grid in (wide, tall):
            for row in grid:
                for value in row:
                    self.assertAlmostEqual(value, 127.5, places=9)

    def test_partial_overlap_is_weighted_by_area(self):
        # 2 px onto 3 cells: the middle cell takes half of its area from each pixel.
        self.assertEqual(image_hash.axis_cells(2, 3), [[(0, 2), (1, 1)], [(1, 1), (2, 2)]])
        for length in range(1, GRID):
            totals = [0] * GRID
            for i, cells in enumerate(image_hash.axis_cells(length, GRID)):
                self.assertEqual(sum(weight for _cell, weight in cells), GRID, (length, i))
                for cell, weight in cells:
                    self.assertGreater(weight, 0)
                    totals[cell] += weight
            self.assertEqual(totals, [length] * GRID)

    def test_truncated_small_payload_fills_only_the_supplied_rows(self):
        grid = to_grayscale_downsampled(16, 16, image(16, 8, lambda _x, _y: 220))
        for y, row in enumerate(grid):
            for value in row:
                self.assertAlmostEqual(value, 220.0 if y < GRID // 2 else 0.0, places=9)

    def test_empty_input_is_unchanged(self):
        for args in ((0, 4, [(1, 1, 1, 1)]), (4, 0, [(1, 1, 1, 1)]), (4, 4, [])):
            self.assertEqual(to_grayscale_downsampled(*args), [[0.0] * GRID for _ in range(GRID)])


class PersistedHashTest(unittest.TestCase):
    """Reference hashes are stored in admission records, so opaque images of 32 px and up must not move."""

    def test_grid_is_bit_identical_at_or_above_the_grid_size(self):
        rng = random.Random(171)
        sizes = [(32, 32), (32, 33), (33, 32), (64, 64), (32, 150)]
        sizes += [(rng.randint(32, 110), rng.randint(32, 110)) for _ in range(15)]
        for width, height in sizes:
            pixels = [(*(rng.randrange(256) for _ in range(3)), 255) for _ in range(width * height)]
            for payload in (pixels, pixels[: width * height // 2 + 7], pixels + pixels[:9]):
                with self.subTest(size=(width, height), pixels=len(payload)):
                    self.assertEqual(
                        to_grayscale_downsampled(width, height, payload),
                        one_cell_per_pixel_grid(width, height, payload),
                    )

    def test_recorded_hashes(self):
        # Written by the code before #171.
        def scene(width, height):
            return image(width, height, lambda x, y: (x * x // 7 + 3 * y + (90 if 9 < x < 25 < y else 0)) % 256)

        recorded = {
            (32, 32): 0xFFABAAAAA808B0B1,
            (47, 33): 0xFBFFD1DA0228E090,
            (64, 64): 0xE7FFFF0D9D060000,
            (100, 40): 0xFDFF3FDCCE000040,
        }
        for (width, height), expected in recorded.items():
            with self.subTest(size=(width, height)):
                self.assertEqual(phash_from_image(width, height, scene(width, height)), expected)


if __name__ == "__main__":
    unittest.main(verbosity=2)
