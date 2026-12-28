import os
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import bake  # noqa: E402


class FarTest(unittest.TestCase):
    def test_a_far_pixel_is_the_mean_of_its_sixteen(self):
        # global pixel (x, y)'s red is x's place in its block of four, its green the block's number
        def near(i, j):
            xs = np.arange(512) - 1 + i * 510
            out = np.zeros((512, 512, 4), np.uint8)
            out[..., 0], out[..., 1], out[..., 3] = xs % 4 * 20, xs // 4 % 200, 255
            return out
        far = bake.far_tile(0, 0, near)
        self.assertEqual(far.shape, (512, 512, 4))
        self.assertTrue((far[:, 1:, 0] == 30).all())
        self.assertEqual(far[5, 1:6, 1].tolist(), [0, 1, 2, 3, 4])      # (its first px is the tile before's last)

    def test_clear_neighbours_dont_darken(self):
        def near(i, j):
            out = np.zeros((512, 512, 4), np.uint8)
            out[:, ::2] = (200, 100, 50, 255)
            return out
        r, g, b, a = bake.far_tile(0, 0, near)[8, 8]
        self.assertEqual((r, g, b), (200, 100, 50))
        self.assertAlmostEqual(int(a), 128, delta=1)

    def test_nothing_there_is_no_tile(self):
        self.assertIsNone(bake.far_tile(0, 0, lambda i, j: None))


class UnderTest(unittest.TestCase):
    def test_paper_shows_only_through_what_is_clear(self):
        top = np.zeros((1, 3, 4), np.uint8)
        top[0, 0], top[0, 1] = (10, 20, 30, 255), (100, 100, 100, 128)
        paper = np.full((1, 3, 4), (200, 200, 200, 255), np.uint8)
        out = bake.over(top, paper)
        self.assertEqual(out[0, 0].tolist(), [10, 20, 30, 255])
        self.assertEqual(out[0, 2].tolist(), [200, 200, 200, 255])
        self.assertAlmostEqual(int(out[0, 1, 0]), 150, delta=1)


class OwnerTest(unittest.TestCase):
    def test_rows_go_there_and_back(self):
        grid = np.array([[0, 0, 1411, 1411, 1454], [0] * 5, [1429] * 5])
        rows = bake.pack_rows(grid)
        self.assertEqual(rows[1], "")
        self.assertEqual(rows[2], "5:1429")
        self.assertEqual(rows[0], "2:0 2:1411 1:1454")
        self.assertTrue((bake.unpack_rows(rows, 5) == grid).all())


class BorderTest(unittest.TestCase):
    def test_borders_even_the_shade_out(self):
        rng = np.random.default_rng(2)
        pieces = rng.uniform(0.38, 1, (20, 30))         # what the zones' pieces let through, all of them dark
        land = np.ones((20, 30))
        land[:, 25:] = 0                                # sea: no shade there
        near = {1: np.tile(np.linspace(1, 0, 30), (20, 1)), 2: np.tile(np.linspace(0, 1, 30), (20, 1))}
        shades = bake.border_shades(pieces, land, near, 0.62)
        through = pieces * (1 - shades[1]) * (1 - shades[2])
        self.assertTrue(np.allclose(through[:, :25], 0.38))
        self.assertTrue(np.allclose(through[:, 25:], pieces[:, 25:]))
        self.assertGreater(shades[1][0, 1], shades[2][0, 1])


class PublishTest(unittest.TestCase):
    def test_interrupted_bake_keeps_the_old_set(self):
        with tempfile.TemporaryDirectory() as d:
            final = os.path.join(d, "Tiles")
            with bake.new_set(final) as folder:
                open(os.path.join(folder, "1.blp"), "w").close()
            with self.assertRaises(KeyboardInterrupt), bake.new_set(final) as folder:
                open(os.path.join(folder, "2.blp"), "w").close()
                raise KeyboardInterrupt
            self.assertEqual(os.listdir(final), ["1.blp"])
            with bake.new_set(final) as folder:
                open(os.path.join(folder, "3.blp"), "w").close()
            self.assertEqual(os.listdir(final), ["3.blp"])
            self.assertEqual(os.listdir(d), ["Tiles"])


class SeaTest(unittest.TestCase):
    def test_tiles_without_a_seam(self):
        rng = np.random.default_rng(1)
        patch = np.clip(0.5 + rng.normal(0, 0.05, (300, 300, 3)), 0, 1).astype(np.float32)
        tile = bake.sea_tile(patch, (0.4, 0.5, 0.5), 128)
        self.assertEqual(tile.shape, (128, 128, 4))
        inside = np.abs(np.diff(tile[..., 0].astype(int), axis=1)).mean()
        seam = np.abs(tile[:, 0, 0].astype(int) - tile[:, -1, 0]).mean()
        self.assertLess(seam, inside * 1.5)
        self.assertTrue(np.allclose(tile[..., :3].reshape(-1, 3).mean(0) / 255, (0.4, 0.5, 0.5), atol=0.02))


if __name__ == "__main__":
    unittest.main()
