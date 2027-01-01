import math
import os
import struct
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import caves  # noqa: E402
import wow  # noqa: E402


def chunk(name, body):
    return name[::-1] + struct.pack("<I", len(body)) + body


class Making(unittest.TestCase):
    def test_a_building_by_its_number(self):
        names = b"World\\wmo\\a.wmo\0World\\wmo\\Mine.wmo\0"
        put = [struct.pack("<2I12f4H", n % 2, n, *range(n * 100, n * 100 + 12), 0, 0, 0, 0) for n in (1, 2, 3)]
        found = caves.buildings(chunk(b"MWMO", names) + chunk(b"MWID", struct.pack("<2I", 0, 16)) + chunk(b"MODF", b"".join(put)))
        self.assertEqual(found[3], ("World\\wmo\\Mine.wmo", [300, 301, 302], [303, 304, 305]))      # (two of the same one)
        self.assertEqual(found[1][1], [100, 101, 102])

    def test_which_buildings_are_caves(self):
        for path, cave in (("World\\wmo\\Dungeon\\MD_Goldmine\\MD_Goldmine.wmo", True), ("World\\wmo\\Northrend\\HowlingFjord\\DaggercapCave.wmo", True),
                           ("World\\wmo\\Dungeon\\GM_Dungeon\\GMDungeon.wmo", False), ("World\\wmo\\Azeroth\\Buildings\\Inn\\Inn.wmo", False)):
            self.assertEqual(caves.is_cave(path), cave, path)

    def test_the_ground_a_turned_building_takes(self):
        place, turn = (caves.inside.CORNER - 50, 0, caves.inside.CORNER - 100), (0, -90, 0)
        got = caves.extent([(0, 0, 0, 10, 4, 1), (0, 0, 0, 99, 99, 1)], [0], place, turn)
        for g, w in zip(got, (96, 50, 100, 60), strict=True):
            self.assertAlmostEqual(g, w)

    def test_a_room_under_the_ground(self):
        spot = caves.spots((0, 10, 0), (0, 0, 0))
        for ground, deep in ((30, True), (12, False), (None, False)):
            self.assertEqual(caves.under(lambda n, w: ground, (0, 10, 0), (0, 0, 0, 20, 20, 5), spot), deep)

    def test_the_grounds_heights(self):
        rows = np.arange(145, dtype="<f4")
        head = bytearray(128)
        struct.pack_into("<2I", head, 4, 2, 1)
        struct.pack_into("<I", head, 0x14, 136)
        struct.pack_into("<f", head, 0x70, 100)
        grid = caves.heights(chunk(b"MCNK", bytes(head) + chunk(b"MCVT", rows.tobytes())))
        self.assertEqual((grid[8, 16], grid[8, 17], grid[9, 16]), (100, 101, 117))

    def test_tunnels_pieces_are_one_cave_but_not_a_whole_range_of_them(self):
        near = caves.joined([(0, "a", (0, 0, 100, 100)), (0, "b", (105, 0, 200, 100)), (0, "c", (500, 0, 600, 100)), (1, "d", (0, 0, 100, 100))])
        self.assertEqual(sorted((w, sorted(g), b) for w, g, b in near),
                         [(0, ["a", "b"], (0, 0, 200, 100)), (0, ["c"], (500, 0, 600, 100)), (1, ["d"], (0, 0, 100, 100))])
        self.assertGreater(len(caves.joined([(0, i, (i * 300, 0, i * 300 + 300, 300)) for i in range(8)])), 3)

    def test_a_room_all_but_black_is_lit(self):
        def room(light):
            rgb = np.tile(np.linspace(0.5, 1.5, 8, dtype=np.float32)[None, :, None] * light, (8, 1, 3)) * np.array((1, 0.8, 0.5), np.float32)
            return {(0, 0): np.dstack([rgb, np.ones((8, 8), np.float32)]).astype(np.float32)}
        art = {0: room(0.02), 1: room(0.4)}
        got = caves.lift(art)
        self.assertIs(got[1], art[1])                               # (one that can be seen is left as it is)
        dark = got[0][0, 0][..., :3] @ np.array((0.3, 0.59, 0.11))
        self.assertAlmostEqual(dark.mean(), caves.DARKEST, delta=0.02)
        self.assertTrue((np.diff(dark[0]) > 0).all())
        self.assertGreater(got[0][0, 0][0, 0, 0], got[0][0, 0][0, 0, 2])      # (in the other's tone)

    def test_its_pieces_make_the_whole_again(self):
        sheet = np.random.default_rng(1).random((900, 133, 4)).astype(np.float32)
        parts, back = caves.pieces(sheet), np.zeros_like(sheet)
        down, across = caves.cuts(900), caves.cuts(133)
        for (i, j), part in parts.items():
            self.assertTrue(all(64 <= v <= 512 and v & (v - 1) == 0 for v in part.shape[:2]))
            (y, h, _), (x, w, _) = down[j], across[i]
            back[y:y + h, x:x + w] = part[1:h + 1, 1:w + 1]
        self.assertTrue((back == sheet).all())
        x, y = across[0][1], down[0][1]
        self.assertTrue((parts[0, 1][0, 1:20] == sheet[y - 1, :19]).all())               # (the neighbour's px, or there'd be a seam)


class Under(wow.Game):
    def begin(self, before=""):
        self.start(before)
        self.open()
        self.cave = next(c for c in self.ns.Caves.values() if c[2] == "Azeroth210351")
        self.at = (self.cave[3] + self.cave[5]) / 2, (self.cave[4] + self.cave[6]) / 2

    def shown(self):
        return sorted({t.file.rsplit("\\", 1)[1].split("_")[0] for t in self.textures("\\Caves\\")})

    def closest(self, x, y):
        view = self.W.view
        self.look(x, y, 20)
        for _ in range(30):
            view.ZoomAt(view, 1.3, view.w / 2, view.h / 2)
        self.tick(3)
        return view.scale

    def test_each_is_in_its_zone(self):
        self.begin()
        where = {c[2]: self.ns.Geometry.ZoneAt((c[3] + c[5]) / 2, (c[4] + c[6]) / 2) for c in self.ns.Caves.values()}
        self.assertEqual([where[n] for n in ("Azeroth71448", "Azeroth210351", "Azeroth71446", "Azeroth16632", "Kalimdor176000", "Kalimdor173805", "Kalimdor398759")],
                         ["Elwynn", "Elwynn", "Elwynn", "Westfall", "Durotar", "Teldrassil", "Tanaris"])

    def test_the_pieces_are_the_scripts(self):
        self.start()
        for px in (1, 62, 63, 126, 190, 285, 510, 511, 1133, 2115):
            self.assertEqual([tuple(c.values()) for c in self.ns.Under.Cuts(px).values()], caves.cuts(px))

    def test_up_close_it_comes_up_and_sinks_again(self):
        self.begin()
        self.look(*self.at, 15, 2)
        self.assertEqual(self.shown(), [])
        self.look(*self.at, 200, 2)
        self.assertEqual(self.shown(), ["Azeroth210351"])
        self.look(*self.at, 15, 2)
        self.assertEqual(self.shown(), [])

    def test_none_comes_up_within_the_maps_own_zoom(self):
        self.begin()
        view = self.W.view
        for cave in self.ns.Caves.values():
            self.assertEqual(self.ns.Under.Scale(view, *((cave[3] + cave[5]) / 2, (cave[4] + cave[6]) / 2)) > view.Most(view), True, cave[2])
        big = next(c for c in self.ns.Caves.values() if c[2] == "Kalimdor398759")
        x, y = (big[3] + big[5]) / 2, (big[4] + big[6]) / 2
        self.look(x, y, view.Most(view), 2)
        self.assertEqual(self.shown(), [])
        for _ in range(2):                                          # (two more turns of the wheel)
            view.ZoomAt(view, 1.25, view.w / 2, view.h / 2)
        self.tick(2)
        self.assertIn("Kalimdor398759", self.shown())
        self.assertGreater(self.ns.Under.Alpha(view, big), 0.99)

    def test_the_zoom_goes_on_till_each_is_all_up(self):
        self.begin()
        view = self.W.view
        for cave in self.ns.Caves.values():
            x, y = (cave[3] + cave[5]) / 2, (cave[4] + cave[6]) / 2
            self.assertGreaterEqual(self.ns.Under.Closest(view, x, y), self.ns.Under.Scale(view, x, y), cave[2])

    def test_only_over_one_the_zoom_goes_on(self):
        self.begin()
        normal = self.closest(*self.zone("Elwynn", 0.6, 0.4))
        over = self.closest(*self.at)
        self.assertGreater(over, normal * 2)
        self.W.view.Pan(self.W.view, 3000, 0)                       # (moved off it, the next turn in doesn't throw it out)
        self.W.view.ZoomAt(self.W.view, 1.3, 10, 10)
        self.tick(2)
        self.assertAlmostEqual(self.W.view.scale, over, delta=0.01)
        self.ns.Set("caves", False)
        self.assertAlmostEqual(self.closest(*self.at), normal, delta=0.01)
        self.assertEqual(self.shown(), [])

    def test_not_under_hidden_land(self):
        self.begin()
        self.ns.Set("unexplored", "hide")
        self.look(*self.at, 200, 2)
        self.assertEqual(self.shown(), [])

    def test_the_map_opens_on_the_one_youre_in(self):
        self.begin()
        g, rect = self.ns.Geometry, self.ns.Geometry.Rect("Elwynn")
        x, y = (self.at[0] - rect[0]) / (rect[2] - rect[0]), (self.at[1] - rect[1]) / (rect[3] - rect[1])
        self.near(g.FromZone("Elwynn", x, y), self.at)
        for indoors, want in (("true", ["Azeroth210351"]), ("false", [])):      # (or on the hill over it)
            self.W.Close()
            self.do("T.units.player.x, T.units.player.y, T.indoors = %f, %f, %s" % (x, y, indoors))
            self.open()
            self.assertEqual(self.shown(), want)


if __name__ == "__main__":
    unittest.main()
