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
        for d in ("Tiles", "Far", "Shore", "Lands", "World", "Fog", "Bare", "Cities", "Plain", "Banners", "Names", "Marks", "Dungeons", "Caves"):
            os.makedirs(os.path.join(media, d))
        os.makedirs(data)
        bake.blp.write(os.path.join(media, "Tiles", "0_0.blp"), solid())
        for d in ("Far", "Shore", "Lands", "World"):
            bake.blp.write(os.path.join(media, d, "0_0.blp"), solid())
        bake.blp.write(os.path.join(media, "Bare", "Meadow_1.blp"), solid(100, 64))
        bake.blp.write(os.path.join(media, "Fog", "Meadow_1.blp"), solid(100, 64))
        bake.blp.write(os.path.join(media, "Fog", "Meadow_border.blp"), solid(100, 64))
        bake.blp.write(os.path.join(media, "Stain.blp"), solid())
        for n in (*("Marks/" + m for m in ("Boat", "Vendor", "Dungeon", "Raid", "Spirit", "Rare", "PortalStormwind", "PortalIronForge", "PortalDarnassus", "PortalExodar", "PortalOrgrimmar", "PortalUndercity", "PortalThunderBluff", "PortalSilvermoon", "PortalShattrath", "PortalTheramore", "Quest", "QuestLit", "QuestDone", "QuestDoneLit", "QuestRim")), *("Dungeons/Cave0_%d" % i for i in range(1, 13))):
            bake.blp.write(os.path.join(media, *n.split("/")) + ".blp", solid(64))
        for n in range(1, 13):
            for d in ("Cities", "Plain"):
                bake.blp.write(os.path.join(media, d, "Town_%d.blp" % n), solid(200, 256))
        bake.blp.write(os.path.join(media, "Banners", "Town.blp"), solid(200, 64))
        bake.blp.write(os.path.join(media, "Caves", "OldMine_0_0.blp"), solid(200, 64))
        bake.blp.write(os.path.join(media, "Names", "en_1_0_0.blp"), solid(200, 512))
        for name, text in {
                "Dungeons": '\t[1] = { name = "Cave",\n\t\tfile = "Cave", floors = { 0 }, own = true,\n\t[2] = { name = "Keep",\n\t\tfile = "Keep", floors = { 1, 2 },\n',
                "Caves": '\t{ "Old Mine", "OldMine", 5.000, 5.000, 6.000, 6.000, 60, 130, { [1] = true } },\n',
                "Labels": '\t\t{ "en_1", "land", -2.00, 9.50, 1, 1 },\n',
                "Zones": "\tMeadow = { 1, 2.00, 2.00, 30.00, 30.00 },\n\tTown = { 2, 10.00, 10.00, 14.00, 14.00, city = true },\n",
                "Tiles": "".join("\t%s = { px = %d, size = %s, list = { 0 } },\n" % k for k in (
                    ("near", 16, 31.875), ("far", 4, 127.5), ("shore", 16, 31.875), ("lands", 2, 255), ("world", 2, 255))),
                "Fog": '\tMeadow = { border = { "Meadow_border", 1.00, 1.00, 31.00, 31.00 }, ["64:64:0:0"] = { "Meadow_1", 1, 1 } },\n',
                "Cities": "\tTown = { 10.00, 10.00, 14.00, 14.00, cols = 4, rows = 3,\n\t\tbanner = { 9, 9, 15, 11, 1, 1, zone = \"Meadow\" } },\n"}.items():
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

    def test_a_piece_without_its_blank_map(self):
        os.remove(self.path("Media", "Bare", "Meadow_1.blp"))
        self.wrong("Bare/Meadow_1.blp", "missing")

    def test_a_cave_without_its_picture(self):
        os.remove(self.path("Media", "Caves", "OldMine_0_0.blp"))
        self.wrong("Caves/OldMine_0_0.blp", "missing")

    def test_a_city_without_its_banner(self):
        os.remove(self.path("Media", "Banners", "Town.blp"))
        self.wrong("Banners/Town.blp", "missing")

    def test_a_city_under_the_ground_without_its_inside(self):
        self.edit("Cities", "rows = 3,", "rows = 3, inside = true,")
        os.makedirs(self.path("Media", "Inside"))
        for n in range(2, 13):
            bake.blp.write(self.path("Media", "Inside", "Town_%d.blp" % n), solid(200, 256))
        self.wrong("Inside/Town_1.blp", "missing")

    def test_a_zone_without_its_border_shade(self):
        self.edit("Fog", 'border = { "Meadow_border", 1.00, 1.00, 31.00, 31.00 }, ', "")
        os.remove(self.path("Media", "Fog", "Meadow_border.blp"))
        self.wrong("Meadow", "border")

    def test_an_image_nothing_lists(self):
        shutil.copyfile(self.path("Media", "Far", "0_0.blp"), self.path("Media", "Far", "3_0.blp"))
        self.wrong("Far/3_0.blp", "not listed")

    def test_too_large_an_image(self):
        bake.blp.write(self.path("Media", "Stain.blp"), solid(255, 1024))
        self.wrong("Stain.blp", "1024")

    def test_a_broken_image(self):
        with open(self.path("Media", "Stain.blp"), "r+b") as f:
            f.write(b"PNG!")
        self.wrong("Stain.blp", "BLP2")

    def test_a_cut_image(self):
        with open(self.path("Media", "Stain.blp"), "r+b") as f:
            f.truncate(5000)
        self.wrong("Stain.blp", "cut short")


if __name__ == "__main__":
    unittest.main()
