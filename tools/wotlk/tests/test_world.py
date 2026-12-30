"""The world map without its names, and where it's plain sea."""
import os
import re
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import lettering  # noqa: E402
import names  # noqa: E402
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


class Moved(unittest.TestCase):
    def test_the_seas_waves_stay_straight_where_land_is_moved(self):
        rgb = np.full((world.H, world.W, 3), (0.5, 0.5, 0.42), np.float32)
        rgb[::6] *= 0.6                                                          # (waves)
        rgb[300:360, 400:480] = (0.85, 0.5, 0.1)
        pairs = (((440, 330), (400, 300)), ((0, 0), (0, 0)), ((1001, 0), (1001, 0)), ((0, 667), (0, 667)), ((1001, 667), (1001, 667)), ((600, 330), (600, 330)))
        got = world.moved(rgb, pairs)
        light = got.mean(2)
        for x in (300, 520, 700):                                                # every row off the land is one colour
            self.assertLess(np.abs(light[:, x * 2] - light[:, 1700]).max(), 0.02)
        self.assertGreater(got[600, 800, 0], 0.75)                               # the land's where it was sent
        self.assertLess(np.abs(light[640:720, 940] - light[640:720, 1700]).max(), 0.05)     # and sea where it was


class Northrend(unittest.TestCase):
    """it's in the middle, between Kalimdor's east coast by it and the Eastern Kingdoms' west"""
    KALIMDOR, EAST = 325, 671                            # units

    def test_on_the_world_map(self):
        (west, _), (east, _) = world.placed([(363, 152), (663, 205)])
        self.assertLess(abs((west - self.KALIMDOR) - (self.EAST - east)), 6)
        self.assertGreater(min(west - self.KALIMDOR, self.EAST - east), 25)

    def test_on_its_own_map_and_in_the_same_place(self):
        left, _, wide, _ = world.NORTHREND
        west, east = left + 0.08 * wide, left + 0.875 * wide                   # (its land's, on its map)
        self.assertLess(abs((west - self.KALIMDOR) - (self.EAST - east)), 6)
        self.assertLess(abs(world.placed([(363, 152)])[0][0] - west), 5)
        self.assertLess(abs(world.placed([(663, 205)])[0][0] - east), 5)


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


class NamesTest(unittest.TestCase):
    def test_words_keep_to_the_arts_lines(self):
        for text, count, want in (("The Veiled Sea", 3, ["The", "Veiled", "Sea"]), ("Mar de la Bruma", 3, ["Mar", "de la", "Bruma"]),
                                  ("Mare Magnum", 3, ["Mare", "Magnum"]), ("Reinos del Este", 2, ["Reinos", "del Este"])):
            self.assertEqual(names.lines(text, count), want)

    @unittest.skipUnless(os.environ.get("OPENMAP_WOTLK"), "needs a client")
    def test_a_word_wider_than_its_line_isnt_cut(self):
        with names.wow.Client(os.environ["OPENMAP_WOTLK"]) as client:
            face = client.read("Fonts\\FRIZQT__.TTF")
        pic, _, _ = names.letter(face, "Mare Magnum", [(10, 30, 40, 16)], "sea")
        self.assertLess(pic[:, [0, 1, -2, -1], 3].max(), 0.2)

    @unittest.skipUnless(os.environ.get("OPENMAP_WOTLK"), "needs a client")
    def test_the_seas_are_lettered_in_the_continents_ink(self):
        with names.wow.Client(os.environ["OPENMAP_WOTLK"]) as client:
            face = client.read("Fonts\\FRIZQT__.TTF")
        inks = []
        for fade in ("land", "sea"):
            pic, _, _ = names.letter(face, "Kalimdor", [(10, 90, 40, 16)], fade)
            inks.append(pic[pic[..., 3] > 0.9][:, :3].mean(0))
            light = pic[(pic[..., 3] > 0.1) & (pic[..., 3] < 0.5)][:, :3].mean(0)
            self.assertGreater(light[0], light[2] * 1.8)                         # (gold, as the paper's: not grey)
        np.testing.assert_allclose(*inks, atol=0.03)

    @unittest.skipUnless(os.environ.get("OPENMAP_WOTLK"), "needs a client")
    def test_a_names_lines_are_set_as_wide_as_each_other(self):
        with names.wow.Client(os.environ["OPENMAP_WOTLK"]) as client:
            face = client.read("Fonts\\FRIZQT__.TTF")
        lines = [(10, 60, 20, 10), (10, 60, 40, 10), (10, 60, 60, 10)]
        pic, left, _ = names.letter(face, "Mar de la Bruma", lines, "sea")
        wide = [np.flatnonzero((pic[int((f - 8) * names.PX):int(f * names.PX), :, 3] > 0.9).any(0)) for f in (names.PAD + 10, names.PAD + 30, names.PAD + 50)]
        across = [np.ptp(w) for w in wide]
        self.assertLess(across[0], across[2] * 0.8)                              # ("Mar" isn't stretched to "Bruma")

    def test_every_name_is_on_the_map(self):
        with open(os.path.join(world.bake.DATA, "Labels.lua"), encoding="utf-8") as f:
            text = f.read()
        size = float(re.search(r"size = ([\d.]+)", text).group(1))
        found = re.findall(r'\{ "(\w+)", "\w+", (-?[\d.]+), (-?[\d.]+), (\d+), (\d+) \}', text)
        self.assertEqual(len(found), 12)
        for name, left, top, cols, _ in found:
            for i in range(int(cols)):
                pic = np.asarray(world.Image.open(os.path.join(world.bake.MEDIA, "Names", "%s_%d_0.blp" % (name, i))).convert("RGBA"))
                xs = np.flatnonzero((pic[..., 3] > 200).any(0))
                if len(xs):
                    at = float(left) + i * size + (xs[[0, -1]] - 1) / names.PX
                    self.assertTrue(0 < at[0] < at[1] < world.bake.WIDTH, (name, at))
            self.assertTrue(-names.PAD < float(top) < world.bake.HEIGHT, name)



class Coasts(unittest.TestCase):
    """the far maps' lands on the game's own coast"""
    def test_the_sea_under_a_land_by_the_papers_edge(self):
        rgb = np.full((60, 200, 3), 0.5, np.float32)
        rgb[:, :12] = 0.05                                          # (the torn edge, dark)
        land = np.zeros((60, 200), bool)
        land[20:40, 30:90] = True
        rgb[land] = 1
        out = world.without(rgb, land)
        self.assertLess(np.abs(out[20:40, 30:90] - 0.5).max(), 0.02)

    def test_a_coast_goes_to_the_games(self):
        y, x = np.mgrid[0:120, 0:120]
        mask, goal = np.hypot(x - 60, y - 60) < 30, np.hypot(x - 64, y - 60) < 32
        here, there = world.coast_moves(mask, goal)
        off = np.abs(np.hypot(there[:, 0] - 64, there[:, 1] - 60) - 32)
        self.assertLess(off.mean(), 1.5)
        self.assertLess(np.linalg.norm(there - here, axis=1).max(), world.NEAR + 1)

    def test_gilneas_is_short_and_off_the_map(self):
        for name, (away, _, _) in world.GILNEAS.items():
            middle = np.mean(away, axis=0).round().astype(int)
            rgb = np.full((668, 1002, 3), 0.3, np.float32)
            rgb[world.drawn_in(away) > 0] = 1
            self.assertLess(world.without_gilneas(rgb, name)[middle[1] + 8, middle[0], 0], 0.5, name)
        gone = world.bake.gone(1)
        self.assertTrue(gone[320, 690])
        self.assertFalse(gone[280, 690] or gone[295, 720])         # (Silverpine, Hillsbrad's islet)


if __name__ == "__main__":
    unittest.main()
