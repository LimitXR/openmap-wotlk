import os
import struct
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import ground  # noqa: E402
import made  # noqa: E402

F = made.F


def chunk(ix, iy, layers=2, doodads=3, wmos=0, area=17, base=10.0, heights=None):
    head = bytearray(128)
    struct.pack_into("<5I", head, 0, 0, ix, iy, layers, doodads)
    struct.pack_into("<I", head, 0x14, 136)                                     # (from the piece's name on)
    struct.pack_into("<2I", head, 0x34, area, wmos)
    struct.pack_into("<3f", head, 0x68, 0, 0, base)
    body = bytes(head) + b"TVCM" + struct.pack("<I", 580) + np.asarray(heights if heights is not None else np.zeros(145), "<f4").tobytes()
    return b"KNCM" + struct.pack("<I", len(body)) + body


class Files(unittest.TestCase):
    def test_a_tile_is_read(self):
        rows = np.concatenate([np.full(17, r, float) for r in range(9)])[:145]
        t = made.parse(b"REVM" + struct.pack("<2I", 4, 18) + chunk(3, 1, layers=1, doodads=0, wmos=2, area=0, base=5, heights=rows) + chunk(0, 0))
        self.assertEqual((t.area[1, 3], t.layers[1, 3], t.things[1, 3]), (0, 1, 2))
        self.assertEqual((t.area[0, 0], t.layers[0, 0], t.things[0, 0]), (17, 2, 3))
        self.assertEqual(t.height.shape, (128, 128))
        np.testing.assert_allclose(t.height[8:16, 24], np.arange(8) + 5)
        self.assertEqual(t.height[8, 23], made.NOTHING)                         # (a piece that isn't there)


class Ground(unittest.TestCase):
    def setUp(self):
        self.shape = 80 * F, 80 * F
        self.things = np.zeros(self.shape, bool)
        self.things[::6, ::6] = True
        self.bare, self.void, self.ocean = (np.zeros(self.shape, bool) for _ in range(3))

    def finished(self):
        return made.finished(self.things, self.bare, self.void, self.ocean)

    def test_ground_with_things_on_it_is_finished(self):
        self.assertTrue(self.finished()[20 * F:60 * F, 20 * F:60 * F].all())

    def test_a_plate_with_nothing_on_it_is_not(self):
        box = slice(30 * F, 50 * F), slice(30 * F, 50 * F)
        self.things[box], self.bare[box] = False, True
        got = self.finished()
        self.assertFalse(got[33 * F:47 * F, 33 * F:47 * F].any())
        self.assertTrue(got[20 * F:27 * F, 20 * F:60 * F].all())

    def test_nor_ground_of_no_zone(self):
        self.void[:, 40 * F:] = True
        self.assertFalse(self.finished()[:, 42 * F:].any())

    def test_a_hill_with_nothing_on_it_stays(self):
        self.things[33 * F:45 * F, 33 * F:45 * F] = False
        self.assertTrue(self.finished()[34 * F:44 * F, 34 * F:44 * F].all())

    def test_a_strip_of_hills_past_the_plates_is_not_finished(self):
        self.things[:, 40 * F:] = False
        self.bare[:, 42 * F:60 * F], self.ocean[:, 68 * F:] = True, True
        got = self.finished()
        self.assertFalse(got[:, 44 * F:].any())
        self.assertTrue(got[10 * F:70 * F, 5 * F:38 * F].all())

    def test_the_sea_reaches_in_from_the_edge_but_a_crater_is_no_sea(self):
        high = np.full(self.shape, 20.0)
        high[:, :20 * F], high[40 * F:50 * F, 40 * F:50 * F] = -30, -30
        sea = made.ocean(high)
        self.assertTrue(sea[:, :19 * F].all())
        self.assertFalse(sea[:, 21 * F:].any())


class Seams(unittest.TestCase):
    def test_a_straight_change_of_hue_is_found_and_one_of_light_is_not(self):
        x = np.mgrid[0:60 * F, 0:60 * F][1]
        green, rust, snow, rock = (0.2, 0.25, 0.15), (0.45, 0.25, 0.12), (0.9, 0.9, 0.85), (0.4, 0.4, 0.37)
        for a, b, found in ((green, rust, True), (snow, rock, False)):
            got = made.seams(np.where((x < 30 * F)[..., None], a, b).astype(np.float32))
            self.assertEqual(got[:, 30 * F - 1:30 * F + 1].min() > 0.6, found)
            self.assertLess(got[:, :26 * F].max(), 0.05)

    def test_only_where_two_zones_meet(self):
        zones = np.where(np.mgrid[0:60 * F, 0:60 * F][1] < 30 * F, 14, 17)
        near = made.meeting(zones)
        self.assertTrue(near[:, 30 * F - 1:30 * F + 1].all())
        self.assertFalse(near[:, :20 * F].any() or near[:, 40 * F:].any())

    def test_mountains_lie_along_a_rim_with_no_straight_edge(self):
        got = made.rims((60 * F, 60 * F), ((30, 10, 30, 50, 1.5),))
        self.assertGreater(got[12 * F:48 * F, 30 * F - 1:30 * F + 1].min(), 0.95)
        self.assertEqual(got[:, :26 * F].max(), 0)
        self.assertEqual(got[:7 * F].max(), 0)
        ends = (got[12 * F:48 * F] > 0.5).argmax(1)
        self.assertGreater(np.ptp(ends), F // 2)

    def test_the_colours_either_side_of_it_run_into_each_other_in_bends(self):
        x = np.mgrid[0:60 * F, 0:60 * F][1]
        two = np.where((x < 30 * F)[..., None], (0.2, 0.25, 0.15), (0.45, 0.25, 0.12)).astype(np.float32)
        got = made.wandering(two, made.rims((60 * F, 60 * F), ((30, 0, 30, 60, 2),)))
        ends = (got[..., 0] > 0.32).argmax(1)
        self.assertGreater(np.ptp(ends), F)
        np.testing.assert_array_equal(got[:, :24 * F], two[:, :24 * F])

    def test_painted_ground_takes_the_colours_of_the_terrain_by_it(self):
        paint, terrain = np.full((1, 3, 3), (0.6, 0.4, 0.1), np.float32), np.full((1, 3, 3), (0.3, 0.3, 0.25), np.float32)
        got = ground.matched(paint * 1.1, paint, terrain, np.array([[0, 30, 1000]], np.float32))[0]
        np.testing.assert_allclose(got[0], terrain[0, 0] * 1.1, rtol=1e-5)
        np.testing.assert_allclose(got[2], paint[0, 0] * 1.1, rtol=1e-5)
        self.assertTrue(got[0, 0] < got[1, 0] < got[2, 0])

    def test_what_is_shown_is_the_tinted_terrain_in_paler_colours(self):
        rgb = np.full((2, 2, 3), (0.2, 0.8, 0.2), np.float32)
        got = made.shown(rgb, np.ones((2, 2, 3), np.float32))[0, 0]
        self.assertLess(got[1] - got[0], 0.6)
        self.assertGreater(got[1], got[0])

    def test_a_step_in_the_coast_goes_as_painted(self):
        F = made.F
        x = np.broadcast_to((np.arange(40 * F) + 0.5) / F, (40 * F, 40 * F))
        painted = 20 - x                                  # (the painted coast is straight, at 20)
        land = x < 14
        land[:20 * F] = x[:20 * F] < 20                   # (the terrain's drops back 6 units at row 20)
        got = made.as_painted(land, painted, ((10, 30, 20, 32),)).sum(1) / F
        self.assertEqual((got[0], got[-1]), (20, 14))
        self.assertLess(np.abs(np.diff(got)).max(), 0.6)
        self.assertTrue((made.as_painted(land, painted, ()) == land).all())

    def test_a_bay_is_seen_as_far_as_its_floor_goes(self):
        F = made.F
        height = np.full((40 * F, 60 * F), -20.0, np.float32)
        height[:, 40 * F:] = -400                         # (past there swimmers tire)
        got = made.bays(height, (((5, 5), (55, 5), (55, 35), (5, 35)),))
        self.assertTrue(np.allclose((got[20 * F, 30 * F], got[20 * F, 45 * F], got[20 * F, 2 * F]), (1, 0, 0), atol=0.01))
        self.assertEqual(made.ground.covered(np.array([-9.0]), np.array([0]), np.array([255]))[0], 0)
        self.assertEqual(made.ground.covered(np.array([-9.0]), np.array([0]), np.array([0]))[0], 1)


if __name__ == "__main__":
    unittest.main()
