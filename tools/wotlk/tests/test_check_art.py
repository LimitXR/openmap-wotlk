import json
import os
import shutil
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import bake  # noqa: E402
import check_art  # noqa: E402

LISTED = {"placed": {"Meadow": 1, "Town": 2}, "excluded": {"Far": "elsewhere, on another map"}, "continents": {}}


def solid(alpha=255, size=512):
    return np.full((size, size, 4), (120, 90, 40, alpha), np.uint8)


class CheckArtTest(unittest.TestCase):
    """a map of one tile, with a zone and its city; then one thing wrong at a time"""
    @classmethod
    def setUpClass(cls):
        cls.made = tempfile.TemporaryDirectory()
        media, data = (os.path.join(cls.made.name, n) for n in ("Media", "Data"))
        for d in ("Tiles", "Far", "Fog", "Cities"):
            os.makedirs(os.path.join(media, d))
        os.makedirs(data)
        bake.blp.write(os.path.join(media, "Tiles", "0_0.blp"), solid())
        bake.blp.write(os.path.join(media, "Far", "0_0.blp"), solid())
        bake.blp.write(os.path.join(media, "Fog", "Meadow_1.blp"), solid(100, 64))
        bake.blp.write(os.path.join(media, "Fog", "Meadow_border.blp"), solid(100, 64))
        bake.blp.write(os.path.join(media, "Sea.blp"), solid())
        for n in range(1, 13):
            bake.blp.write(os.path.join(media, "Cities", "Town_%d.blp" % n), solid(200, 256))
        for name, text in {
                "Zones": "\tMeadow = { 1, 2.00, 2.00, 30.00, 30.00 },\n\tTown = { 2, 10.00, 10.00, 14.00, 14.00, city = true },\n",
                "Tiles": "\tnear = { px = 16, size = 31.875, list = { 0 } },\n\tfar = { px = 4, size = 127.5, list = { 0 } },\n",
                "Fog": '\tMeadow = { border = { "Meadow_border", 1.00, 1.00, 31.00, 31.00 }, ["64:64:0:0"] = { "Meadow_1", 1, 1 } },\n',
                "Cities": "\tTown = { 10.00, 10.00, 14.00, 14.00, cols = 4, rows = 3 },\n"}.items():
            with open(os.path.join(data, name + ".lua"), "w") as f:
                f.write(text)

    @classmethod
    def tearDownClass(cls):
        cls.made.cleanup()

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addon = os.path.join(self.dir.name, "OpenMap")
        shutil.copytree(self.made.name, self.addon)
        self.listed = json.loads(json.dumps(LISTED))

    def tearDown(self):
        self.dir.cleanup()

    def path(self, *names):
        return os.path.join(self.addon, *names)

    def edit(self, name, old, new):
        with open(self.path("Data", name + ".lua")) as f:
            text = f.read()
        self.assertIn(old, text)
        with open(self.path("Data", name + ".lua"), "w") as f:
            f.write(text.replace(old, new))

    def wrong(self, *words):
        found = check_art.check(self.addon, self.listed)
        self.assertEqual(len(found), 1, found)
        for w in words:
            self.assertIn(w, found[0])

    def test_nothing_wrong(self):
        self.assertEqual(check_art.check(self.addon, self.listed), [])

    def test_a_zone_not_placed(self):
        self.listed["placed"]["Marsh"] = 3
        self.wrong("Marsh")

    def test_a_city_in_a_gap(self):
        tile = solid()
        tile[176:208, 176:208, 3] = 0       # (Town's middle: 12 units in, at 16 px)
        bake.blp.write(self.path("Media", "Tiles", "0_0.blp"), tile)
        self.wrong("Town", "gap")

    def test_a_listed_image_that_isnt_there(self):
        os.remove(self.path("Media", "Fog", "Meadow_1.blp"))
        self.wrong("Fog/Meadow_1.blp", "missing")

    def test_a_zone_without_its_border_shade(self):
        self.edit("Fog", 'border = { "Meadow_border", 1.00, 1.00, 31.00, 31.00 }, ', "")
        os.remove(self.path("Media", "Fog", "Meadow_border.blp"))
        self.wrong("Meadow", "border")

    def test_an_image_nothing_lists(self):
        shutil.copyfile(self.path("Media", "Far", "0_0.blp"), self.path("Media", "Far", "3_0.blp"))
        self.wrong("Far/3_0.blp", "not listed")

    def test_too_large_an_image(self):
        bake.blp.write(self.path("Media", "Sea.blp"), solid(255, 1024))
        self.wrong("Sea.blp", "1024")

    def test_a_broken_image(self):
        with open(self.path("Media", "Sea.blp"), "r+b") as f:
            f.write(b"PNG!")
        self.wrong("Sea.blp", "BLP2")

    def test_a_cut_image(self):
        with open(self.path("Media", "Sea.blp"), "r+b") as f:
            f.truncate(5000)
        self.wrong("Sea.blp", "cut short")


if __name__ == "__main__":
    unittest.main()
