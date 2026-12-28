import os
import re
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import extract  # noqa: E402
import minimap  # noqa: E402


def flat(*rgb):
    return np.full((8, 8, 3), rgb)


class MinimapTest(unittest.TestCase):
    def test_names(self):
        text = "dir: Azeroth\nAzeroth\\map30_41.blp\tabc123.blp\nWMO\\Dungeon\\x_000_00_00.blp\tdef.blp\nKalimdor\\map5_07.blp\tfed.blp\n"
        self.assertEqual(minimap.names(text), {"azeroth": {(30, 41): "abc123"}, "kalimdor": {(5, 7): "fed"}})

    def test_kinds(self):
        self.assertEqual(minimap.kind(flat(0, 29, 40)), "sea")
        for filler in ((0, 0, 0), (66, 66, 66), (240, 240, 240), (31, 36, 55)):
            self.assertEqual(minimap.kind(flat(*filler)), "blank", filler)
        self.assertEqual(minimap.kind(flat(74, 146, 143)), "drawn")             # (Tanaris' shallows)
        self.assertEqual(minimap.kind(np.random.default_rng(1).integers(0, 255, (8, 8, 3))), "drawn")

    def test_the_sea_fills_what_is_missing_but_not_land(self):
        land = np.zeros((1336, 2004), bool)
        land[:, 1000:1200] = True                                               # units 500 to 600
        above = minimap.Grid(900, 0, 50, (0, 1), (0, 1), {}, set())             # covers 900-1000, 0-100
        g = minimap.main_grid({(1, 1): "a", (4, 4): "s", (5, 5): "b"}, {"a": "drawn", "s": "sea", "b": "blank"}, (500, 0, 50), land, 500, 1000, above)
        self.assertEqual(g.tiles, {(1, 1): "a"})
        self.assertIn((0, 3), g.none)                                           # land the client has no tile of
        self.assertNotIn((4, 4), g.none)
        self.assertNotIn((5, 5), g.none)                                        # a filler in the sea: sea
        self.assertIn((8, 0), g.none)                                           # under the grid above


class TableTest(unittest.TestCase):
    """the table as it is in the addon"""
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(extract.DATA, "Minimap.lua"), encoding="utf-8") as f:
            text = f.read()
        cls.grids = []
        for left, top, size, rest in re.findall(r"left = ([-\d.]+), top = ([-\d.]+), size = ([\d.]+),(.*?)\n\t\t\} \},", text, re.S):
            tiles = {int(k): n for k, n in re.findall(r'\[(\d+)\] = "(\w+)"', rest)}
            cls.grids.append((float(left), float(top), float(size), "above = true" in rest, tiles))
        with open(extract.ZONES, encoding="utf-8") as f:
            cls.rects = {n: tuple(map(float, r.split(","))) for n, r in
                         re.findall(r"^\t(\w+) = \{ \d+, ([\d.]+, [\d.]+, [\d.]+, [\d.]+)", f.read(), re.M)}

    def cells(self, zone, mx, my):
        x0, y0, x1, y1 = self.rects[zone]
        x, y = x0 + (x1 - x0) * mx, y0 + (y1 - y0) * my
        return [(i, int((x - g[0]) // g[2]) * 100 + int((y - g[1]) // g[2])) for i, g in enumerate(self.grids)
                if int((x - g[0]) // g[2]) * 100 + int((y - g[1]) // g[2]) in g[4]]

    def test_a_place_is_on_its_own_tile(self):
        # the Crossroads: 437 yards south and 2596 east of its game map's middle
        want = int(32 + 2596 / minimap.TILE) * 100 + int(32 + 437 / minimap.TILE)
        self.assertEqual([c for _, c in self.cells("Barrens", 0.52, 0.30)], [want])

    def test_moved_zones_have_their_own_tiles(self):
        for zone in ("EversongWoods", "Ghostlands", "Sunwell", "AzuremystIsle", "BloodmystIsle"):
            self.assertTrue(any(self.grids[i][3] for i, _ in self.cells(zone, 0.5, 0.5)), zone)

    def test_every_tile_has_its_tint(self):
        with open(os.path.join(extract.DATA, "Minimap.lua"), encoding="utf-8") as f:
            names = re.findall(r'\[\d+\] = "(\w+)"', f.read())
        self.assertGreater(len(names), 500)
        self.assertEqual([n for n in names if not re.fullmatch(r"[0-9a-f]{38}", n)], [])

    def test_a_tint_leans_to_the_zones_colour(self):
        green, plain = minimap.tint((60, 120, 40)), minimap.tint((255, 255, 255))
        self.assertGreater(green[1] / green[0], plain[1] / plain[0])
        self.assertTrue((green <= 1).all() and (green > 0.5).all())

    def test_every_zone_has_terrain_in_its_middle(self):
        self.assertEqual([z for z in self.rects if not self.cells(z, 0.5, 0.5)], [])


if __name__ == "__main__":
    unittest.main()
