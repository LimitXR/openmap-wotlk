"""Mountains and coasts carried on past the zones' maps."""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ground  # noqa: E402
import scenery  # noqa: E402


class Quilting(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(3)
        self.source = (1 + 0.3 * (rng.random((200, 260)) - 0.5)).astype(np.float32)

    def test_the_seam_goes_where_two_pieces_differ_least(self):
        cost = np.ones((6, 5))
        for y, x in enumerate((2, 3, 3, 2, 1, 1)):
            cost[y, x] = 0
        self.assertEqual(list(scenery.seam(cost)), [2, 3, 3, 2, 1, 1])

    def test_only_the_wanted_land_is_covered(self):
        want = np.zeros((400, 500), bool)
        want[:90, :90] = True
        got = scenery.quilt(want, [self.source])
        self.assertGreater(got[:90, :90].std(), 0.05)
        self.assertTrue((got[200:, 200:] == 1).all())

    def test_nothing_is_drawn_new(self):
        """away from the seams every pixel is one of the source's"""
        got = scenery.quilt(np.ones((112, 112), bool), [self.source])
        middle = got[50:60, 50:60]
        found = any(np.allclose(self.source[y:y + 10, x:x + 10], middle, atol=1e-5) for y in range(190) for x in range(250))
        self.assertTrue(found)

    def test_the_same_every_time(self):
        want = np.ones((150, 150), bool)
        np.testing.assert_array_equal(scenery.quilt(want, [self.source]), scenery.quilt(want, [self.source]))


class Ranges(unittest.TestCase):
    def test_nothing_but_mountains_comes_along(self):
        """the camps, names, road and waters by them (px of each map's art)"""
        others = {1417: ((332, 180), (780, 275), (890, 525)), 1425: ((325, 495), (370, 475), (340, 478)), 1437: ((135, 395), (190, 390), (910, 130), (790, 320), (880, 95))}
        for zone, spots in others.items():
            for x, y in spots:
                for x0, y0, x1, y1 in scenery.RANGES[zone]:
                    self.assertFalse(x0 <= x < x1 and y0 <= y < y1, (zone, x, y))


class Paper(unittest.TestCase):
    def test_blank_parchment_is_told_from_drawn_land(self):
        rgb = np.full((300, 600, 3), (0.6, 0.4, 0.15), np.float32)
        rgb[:, 300:] = rgb[:, 300:] * np.where(np.arange(300) // 3 % 4 == 0, 0.6, 1)[None, :, None]      # (ink)
        got = ground.empty_paper(rgb, np.ones((300, 600), bool))
        self.assertTrue(got[100:200, 60:240].all())
        self.assertFalse(got[:, 310:].any())

    def test_a_pond_nearly_cut_off_goes_too(self):
        there = np.ones((300, 300), bool)
        there[130:154, 130:154] = False
        there[140:143, :130] = False                              # (a sliver out to the blank's edge)
        got = ground.empty_paper(np.full((300, 300, 3), (0.6, 0.4, 0.15), np.float32), there)
        self.assertTrue(got[142, 142])

    def test_a_small_clearing_among_mountains_stays(self):
        rgb = np.full((300, 300, 3), (0.6, 0.4, 0.15), np.float32)
        there = np.zeros((300, 300), bool)
        there[140:160, 140:160] = True
        self.assertFalse(ground.empty_paper(rgb, there).any())


class Islets(unittest.TestCase):
    def test_brown_paper_in_the_sea_is_no_island(self):
        rgb = np.full((200, 300, 3), (0.5, 0.42, 0.3), np.float32)
        known, land = np.zeros((200, 300), bool), np.zeros((200, 300), bool)
        known[20:180, 10:100] = True
        land[20:180, 10:104] = land[80:100, 150:170] = land[80:100, 220:240] = True
        rgb[88:93, 228:234] = (0.7, 0.5, 0.15)                   # (a real one, not in the masks: it has ground)
        got = ground.no_land(rgb, land, known)
        self.assertTrue(got[80:100, 150:170].all())
        self.assertFalse(got[:, :110].any() or got[:, 200:].any())


class Meadow(unittest.TestCase):
    def test_a_banners_place_is_filled_with_whats_round_it(self):
        raw, hole = np.full((40, 60, 4), 255, np.uint8), np.zeros((40, 60), np.float32)
        raw[:20, :, :3], raw[20:, :, :3] = (60, 120, 20), (90, 150, 30)
        raw[14:26, 10:50, :3], hole[14:26, 10:50] = (250, 200, 90), 1            # (the banner)
        land = np.full_like(raw[..., :3], 77)
        got = ground.meadow(land, raw, hole)
        np.testing.assert_array_equal(got[14, 30], (60, 120, 20))
        np.testing.assert_array_equal(got[25, 30], (90, 150, 30))
        self.assertLess(got[14:26, 10:50, 0].max(), 91)
        self.assertTrue((got[hole == 0] == 77).all())
        np.testing.assert_array_equal(ground.meadow(land, raw, hole * 0), land)

    def test_only_the_banners_places_are(self):
        raw, hole = np.zeros((60, 30, 4), np.uint8), np.zeros((60, 30), np.float32)
        raw[:, :20], hole[10:16, 5:25], hole[40:46, 5:25] = (60, 120, 20, 255), 1, 1       # (two in a column, and no art past 20)
        got = ground.meadow(np.full((60, 30, 3), 77, np.uint8), raw, hole)
        self.assertTrue((got[16:40] == 77).all())
        self.assertTrue((got[:, 20:] == 77).all())
        self.assertTrue((got[12, 5:20] == (60, 120, 20)).all())


class Inland(unittest.TestCase):
    def test_a_shore_painted_on_dry_land_goes(self):
        dry = ground.inland((668 * ground.F, 1002 * ground.F))
        self.assertTrue(dry[180 * ground.F, 803 * ground.F])         # west of Deatholme,
        self.assertFalse(dry[162 * ground.F, 805 * ground.F])        # not Windrunner Spire
        self.assertLess(dry.mean(), 0.001)


class Colours(unittest.TestCase):
    def test_a_colour_is_carried_on_past_where_its_seen(self):
        rgb, seen = np.zeros((60, 200, 3), np.float32), np.zeros((60, 200), bool)
        rgb[:, :20], seen[:, :20] = (0.8, 0.4, 0.1), True
        got = scenery.spread(rgb, seen, 4)
        np.testing.assert_allclose(got[30, 190], (0.8, 0.4, 0.1), atol=0.01)

    def test_a_drawing_has_no_colour(self):
        flat = np.full((80, 80, 3), (0.6, 0.3, 0.1), np.float32)
        np.testing.assert_allclose(scenery.drawing(flat), 1, atol=1e-4)


class Ponds(unittest.TestCase):
    def test_a_pond_gives_the_land_no_colour(self):
        rgb = np.full((160, 160, 3), (0.6, 0.3, 0.2), np.float32)
        rgb[:, 100:] = (0.75, 0.72, 0.8)                         # (snow: a whole country of it)
        rgb[50:62, 40:52] = (0.4, 0.36, 0.6)
        got = scenery.ponds(rgb, 4)
        self.assertTrue(got[52:60, 42:50].all())
        self.assertFalse(got[:30, :90].any() or got[:, 110:].any())             # (the border itself may be left out)


if __name__ == "__main__":
    unittest.main()
