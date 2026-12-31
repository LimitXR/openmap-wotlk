import os
import re
import sys
import unittest

import numpy as np
from PIL import Image
from scipy import ndimage

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import bake  # noqa: E402

WORK = os.environ.get("OPENMAP_WORK")       # (the folder the set there is was baked from)


def table(name):
    with open(os.path.join(bake.DATA, name + ".lua"), encoding="utf-8") as f:
        return f.read()


def rects():
    return {n: tuple(map(float, r.split(","))) for n, r in
            re.findall(r"^\t(\w+) = \{ \d+, ([\d.]+, [\d.]+, [\d.]+, [\d.]+)", table("Zones"), re.M)}


@unittest.skipUnless(WORK, "OPENMAP_WORK: the work folder of the baked set")
class BakedTilesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.near = {}
        for name in os.listdir(os.path.join(WORK, "near")):
            i, j = map(int, name[:-4].split("_"))
            cls.near[i, j] = np.asarray(Image.open(os.path.join(WORK, "near", name)))

    def alpha(self, x, y):
        i, j = int(x // bake.SIZE), int(y // bake.SIZE)
        tile = self.near.get((i, j))
        return 0 if tile is None else int(tile[int((y - j * bake.SIZE) * 16) + 1, int((x - i * bake.SIZE) * 16) + 1, 3])

    def test_near_tiles_join(self):
        checked = 0
        for (i, j), a in self.near.items():
            for b, mine, theirs in ((self.near.get((i + 1, j)), a[:, 510:], lambda t: t[:, :2]),
                                    (self.near.get((i, j + 1)), a[510:], lambda t: t[:2])):
                if b is not None:
                    shown = [p.astype(float) * np.dstack([p[..., 3:] / 255] * 3 + [np.ones(p.shape[:2])]) for p in (mine, theirs(b))]
                    self.assertLess(np.abs(shown[0] - shown[1]).max(), 2, (i, j))
                    checked += 1
        self.assertGreater(checked, 100)

    def test_land_is_opaque(self):
        # every square Owner.lua gives a zone; its squares are coarse, so a few along the coast are water
        rows = re.findall(r'^\t"(.*)",$', table("Owner"), re.M)
        land = bake.unpack_rows(rows, 501) > 0
        inner = land.copy()
        for dy in range(-3, 4):
            for dx in range(-3, 4):
                inner &= np.roll(land, (dy, dx), (0, 1))
        ys, xs = np.nonzero(inner)
        coast = ndimage.distance_transform_edt(bake.lands(WORK)[0]) / bake.PLANE_PX < 5
        holes = [(int(x) * 2 + 1, int(y) * 2 + 1) for x, y in zip(xs, ys) if self.alpha(x * 2 + 1, y * 2 + 1) < 250]
        self.assertEqual([(x, y) for x, y in holes if not coast[y * 2, x * 2]], [])
        self.assertLess(len(holes), 20)

    def test_around_orgrimmar_is_opaque(self):      # half of its map lies past Durotar's
        x0, y0, x1, y1 = rects()["Ogrimmar"]
        inland = ndimage.distance_transform_edt(bake.lands(WORK)[0]) / bake.PLANE_PX > 5       # (its north east is the sea)
        points = 0
        for x in np.linspace(x0, x1, 12):
            for y in np.linspace(y0, y1, 9):
                if inland[int(y * 2), int(x * 2)]:
                    self.assertGreater(self.alpha(x, y), 250, (x, y))
                    points += 1
        self.assertGreater(points, 80)

    def test_open_sea_is_clear(self):
        for x, y in ((450, 330), (560, 500), (20, 600), (960, 300), (500, 60)):
            self.assertEqual(self.alpha(x, y), 0, (x, y))
        self.assertTrue(all(t[..., 3].any() for t in self.near.values()))

    def test_where_nobody_can_go_there_are_mountains(self):
        """Behind the Greymane Wall, Hyjal, south of Ahn'Qiraj, the north of the Plaguelands: drawn, and with relief (not bare paper)"""
        for x, y in ((694, 290), (262, 262), (155, 585)):
            i, j = int(x // bake.SIZE), int(y // bake.SIZE)
            self.assertGreater(self.alpha(x, y), 250, (x, y))
            px, py = int((x - i * bake.SIZE) * 16), int((y - j * bake.SIZE) * 16)
            a = self.near[i, j][max(0, py - 60):py + 60, max(0, px - 60):px + 60, :3].astype(float).mean(2)
            self.assertGreater(a.std(), 10, (x, y))

    def test_close_up_only_finished_ground_shows(self):
        """the shore, over the terrain: solid over the sea and over what the game never finished, clear elsewhere"""
        def cover(x, y):
            i, j = int(x // bake.SIZE), int(y // bake.SIZE)
            path = os.path.join(bake.MEDIA, "Shore", "%d_%d.blp" % (i, j))
            if not os.path.exists(path):
                return 0
            a = np.asarray(Image.open(path).convert("RGBA"))[..., 3]
            return a[int((y - j * bake.SIZE) * 16) + 1, int((x - i * bake.SIZE) * 16) + 1] / 255
        for name, x, y in (("south of Un'Goro", 215, 565), ("east of Feralas", 205, 497), ("west of Stonetalon", 145, 340),
                           ("Dire Maul", 170, 465), ("south of Dun Morogh", 740, 415), ("the sea off Ratchet", 300, 405), ("Gilneas, which the game hasn't got", 690, 318), ("the sea off Darkshore", 170, 225)):
            self.assertGreater(cover(x, y), 0.97, name)
        self.assertLess(cover(292, 412), 0.03, "Fray Island")
        self.assertLess(cover(262, 262), 0.03, "Hyjal, which is finished")
        self.assertGreater(cover(254, 291), 0.97, "Hyjal's south, which isn't")
        self.assertLess(cover(686.7, 522.3), 0.5, "the Westfall lighthouse's rock")
        for zone in ("Barrens", "Elwynn", "Winterspring", "Tanaris", "UngoroCrater", "Desolace", "EversongWoods", "DunMorogh"):
            x0, y0, x1, y1 = rects()[zone]
            self.assertLess(cover((x0 + x1) / 2, (y0 + y1) / 2), 0.03, zone)

    def test_the_far_view_has_no_gap(self):
        far = os.path.join(bake.MEDIA, "Far")
        names = os.listdir(far)
        self.assertEqual(len(names), 48)
        for n in names:
            self.assertEqual(np.asarray(Image.open(os.path.join(far, n)).convert("RGBA"))[..., 3].min(), 255, n)

    def test_only_these_tiles_are_listed(self):
        keys = re.search(r"near = \{.*?list = \{([\d, ]*)\}", table("Tiles")).group(1)
        self.assertEqual({divmod(int(k), 256) for k in keys.split(",")}, set(self.near))


class TablesTest(unittest.TestCase):
    """the tables as they are in the addon"""
    def test_a_place_has_its_zone(self):
        ids = {n: int(i) for n, i in re.findall(r"^\t(\w+) = \{ (\d+),", table("Zones"), re.M)}
        grid = bake.unpack_rows(re.findall(r'^\t"(.*)",$', table("Owner"), re.M), 501)

        def at(zone, mx, my):
            x0, y0, x1, y1 = rects()[zone]
            return grid[int((y0 + (y1 - y0) * my) / 2), int((x0 + (x1 - x0) * mx) / 2)]
        self.assertEqual(at("Elwynn", 0.42, 0.65), ids["Elwynn"])               # Goldshire
        self.assertEqual(at("Durotar", 0.52, 0.42), ids["Durotar"])             # Razor Hill
        self.assertEqual(at("Barrens", 0.52, 0.30), ids["Barrens"])             # the Crossroads
        self.assertEqual(at("EversongWoods", 0.44, 0.71), ids["EversongWoods"])   # Fairbreeze Village
        self.assertEqual(at("AzuremystIsle", 0.48, 0.52), ids["AzuremystIsle"])   # Azure Watch
        self.assertEqual(at("Ogrimmar", 0.5, 0.5), ids["Ogrimmar"])
        self.assertEqual(at("Sunwell", 0.5, 0.35), ids["Sunwell"])              # (on no continent's own map)
        self.assertEqual(at("Sunwell", 0.1, 0.5), 0)                            # its sea
        self.assertEqual(grid[165, 225], 0)                                      # the sea between the continents

    def test_unexplored_land_is_evenly_dark(self):
        # all the shades of the map laid over each other: a bright spot is one no zone has
        import preview
        plain = np.asarray(preview.draw(WORK, 501, 334, 2, 2004, 1336)).astype(float).mean(2)
        dark = np.asarray(preview.draw(WORK, 501, 334, 2, 2004, 1336, fog=True)).astype(float).mean(2)
        kept = ndimage.uniform_filter(dark / np.maximum(plain, 1), 4)
        rows = re.findall(r'^\t"(.*)",$', table("Owner"), re.M)
        zone = np.kron(bake.unpack_rows(rows, 501), np.ones((4, 4), int))[:1336]
        inland = ndimage.distance_transform_edt(zone > 0) / 2 > 4       # (units in from the coast)
        self.assertLess((kept[inland] > 0.6).mean(), 0.003)
        for name, i in re.findall(r"^\t(\w+) = \{ (\d+),", table("Zones"), re.M):
            if name in table("Fog"):
                self.assertLess(np.median(kept[inland & (zone == int(i))]), 0.5, name)

    test_unexplored_land_is_evenly_dark = unittest.skipUnless(WORK, "OPENMAP_WORK")(test_unexplored_land_is_evenly_dark)

    def test_fog_has_every_piece_and_no_more(self):
        with open(os.path.join(WORK, "data", "Reveal.lua"), encoding="utf-8") as f:
            text = f.read()
        ids = dict(re.findall(r"^\t(\w+) = \{ (\d+),", table("Zones"), re.M))
        want = {i: set(re.findall(r'\["([\d:]+)"\]', body)) for i, body in re.findall(r"^\t\[(\d+)\] = \{(.*)\},$", text, re.M)}
        have = {ids[n]: set(re.findall(r'\["([\d:]+)"\]', body)) for n, body in re.findall(r"^\t(\w+) = \{ (.*) \},$", table("Fog"), re.M)}
        self.assertEqual(have, want)
        self.assertEqual(len(have), 45)

    test_fog_has_every_piece_and_no_more = unittest.skipUnless(WORK, "OPENMAP_WORK")(test_fog_has_every_piece_and_no_more)


if __name__ == "__main__":
    unittest.main()
