"""The world map without its names, and where it's plain sea."""
import os
import re
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import lettering  # noqa: E402
import world  # noqa: E402


class Names(unittest.TestCase):
    def setUp(self):
        self.plain = np.full((90, 120, 3), 0.6, np.float32)
        self.plain[::6] = 0.45                           # (waves)
        self.plain[1::6] = 0.45
        self.lettered = self.plain.copy()
        self.lettered[lettering.strokes((90, 120), "K", (50, 33, 70, 56), 3)] = 0.2

    def test_a_letter_is_found_a_little_off_where_its_said_to_be(self):
        hole = lettering.lettering(self.lettered, (("K", ((52, 72),), 34, 34, 57),))
        self.assertTrue(hole[self.lettered[..., 0] == np.float32(0.2)].all())
        self.assertLess(hole.mean(), 0.05)

    def test_the_waves_carry_on_where_it_was(self):
        hole = lettering.lettering(self.lettered, (("K", ((50, 70),), 33, 33, 56),))
        got = lettering.mend(self.lettered, hole)
        self.assertLess(np.abs(got - self.plain).mean(axis=2)[hole].mean(), 0.02)
        np.testing.assert_array_equal(got[~hole], self.lettered[~hole])

    def test_every_letter_of_the_names_can_be_drawn(self):
        for words in lettering.LETTERED.values():
            for word, across, *_ in words:
                self.assertEqual(len(word), len(across))
                self.assertLessEqual(set(word), set(lettering.STROKES))


class Sea(unittest.TestCase):
    def test_land_and_its_shore_are_no_sea(self):
        one = np.full((world.H, world.W, 3), (0.5, 0.49, 0.4), np.float32)
        one[200:300, 300:400] = (0.8, 0.5, 0.1)
        got = world.open_water(one, np.zeros((world.H, world.W), bool))
        self.assertFalse(got[196:304, 296:404].any())
        self.assertTrue(got[400, 600])


class Shores(unittest.TestCase):
    def test_a_continents_paper_takes_the_seas_colour(self):
        rgb = np.full((200, 300, 3), (0.7, 0.45, 0.1), np.float32)              # orange parchment,
        rgb[::6] *= 0.7                                                          # its waves,
        land = np.zeros((200, 300), bool)
        land[80:150, 100:200] = True
        rgb[land] = (0.2, 0.7, 0.2)
        sea = np.full((200, 300, 3), (0.45, 0.5, 0.45), np.float32)
        got = world.at_sea(rgb, land, sea)
        np.testing.assert_array_equal(got[land], rgb[land])
        self.assertLess(np.abs(got[30:50, 100:200].mean((0, 1)) - sea[0, 0]).max(), 0.03)
        self.assertLess(got[30, 150].mean(), got[31, 150].mean() * 0.8)          # (waves still)

    def test_a_continent_never_ends_in_a_cut(self):
        land = np.zeros((200, 300), bool)
        land[10:150, 100:200] = True
        alpha = world.continent(np.zeros((200, 300, 3), np.float32), land)[..., 3]
        self.assertLess(alpha[0].max(), 0.1)
        self.assertEqual(alpha[land].min(), 1)


class LabelsTest(unittest.TestCase):
    def test_every_name_is_on_the_map(self):
        with open(os.path.join(world.bake.DATA, "Labels.lua"), encoding="utf-8") as f:
            lines = [tuple(map(float, m)) for m in re.findall(r"\{ (-?[\d.]+), (-?[\d.]+), ([\d.]+), ([\d.]+) \}", f.read())]
        self.assertEqual(len(lines), 13)
        for left, right, foot, cap in lines:
            self.assertTrue(0 < left < right < world.bake.WIDTH and cap < foot < world.bake.HEIGHT, (left, right))


if __name__ == "__main__":
    unittest.main()
