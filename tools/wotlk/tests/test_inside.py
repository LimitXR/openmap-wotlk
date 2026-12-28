import os
import struct
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import inside  # noqa: E402
import places  # noqa: E402


def chunk(name, body):
    return name[::-1] + struct.pack("<I", len(body)) + body


class Inside(unittest.TestCase):
    def test_a_building_is_found_with_its_place_and_turn(self):
        names = b"World\\wmo\\a.wmo\0World\\wmo\\City.wmo\0"
        put = [struct.pack("<2I12f4H", n, 7, *range(n * 100, n * 100 + 12), 0, 0, 0, 0) for n in (0, 1)]
        data = chunk(b"MWMO", names) + chunk(b"MWID", struct.pack("<2I", 0, 16)) + chunk(b"MODF", b"".join(put))
        place, turn, box = inside.stands(data, "World\\wmo\\city.wmo")
        self.assertEqual((list(place), list(turn)), ([100, 101, 102], [103, 104, 105]))
        self.assertIsNone(inside.stands(data, "World\\wmo\\none.wmo"))

    def test_rooms_go_where_they_are_the_higher_on_top(self):
        def room(red):
            return {(0, 0): np.dstack([np.full((20, 20), red), np.zeros((20, 20)), np.zeros((20, 20)), np.ones((20, 20))]).astype(np.float32)}
        boxes = [(0, 0, 10, 10, 10, 12), (5, 0, 0, 15, 10, 2)]                # (yards; the first's the higher)
        y, x = np.mgrid[0:10, 0:20] + 0.5
        rgb, there = inside.compose((10, 20), (x, y), boxes, {0: room(1.0), 1: room(0.5)})
        self.assertTrue(np.allclose(rgb[5, [2, 7, 12], 0], (1, 1, 0.5)))
        self.assertEqual(there[5, 19], 0)

    def test_shaded_round(self):
        there = np.zeros((60, 60), np.float32)
        there[20:40, 20:40] = 1
        out = inside.finish(np.ones((60, 60, 3), np.float32) * there[..., None], there)
        self.assertGreater(out[17, 30, 3], 0.2)
        self.assertLess(out[17, 30, 0], 0.1)
        self.assertLess(out[0, 0, 3], 0.001)


class Places(unittest.TestCase):
    def test_every_citys_names_are_on_its_map(self):
        for city, names in places.CITIES.items():
            self.assertEqual(len({n[0] for n in names}), len(names), city)
            self.assertTrue(all(0 < x < 1002 and 0 < y < 668 for _, x, y in names), city)

    def test_middle_of_where_its_named(self):
        self.assertEqual(places.middle((400, 370, 465, 455)), (412.5, 432.5))  # (Goldshire's)

    def test_a_citys_name_comes_off_its_map(self):
        rng = np.random.default_rng(1)
        paper = np.array((0.6, 0.45, 0.25), np.float32) + rng.normal(0, 0.01, (110, 200, 1)).astype(np.float32)
        paper[:, 98:101] = 0.2                                                # (a street, that carries on)
        art = paper.copy()
        art[52:60, 70:130:6], art[60:62, 70:130] = (0.95, 0.8, 0.3), 0.15
        got = places.unlettered(art, [("Old Town", 100, 56)])
        self.assertGreater(np.abs(art - paper).max(), 0.3)
        self.assertLess(np.abs(got - paper)[52:62].mean(), 0.03)
        self.assertTrue((got[:30] == art[:30]).all())


if __name__ == "__main__":
    unittest.main()
