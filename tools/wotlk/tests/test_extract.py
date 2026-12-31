import csv
import json
import os
import re
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import client  # noqa: E402
import extract  # noqa: E402

REAL = os.environ.get("OPENMAP_WOTLK")


class PlaneTest(unittest.TestCase):
    def near(self, got, want):
        for g, w in zip(got, want, strict=True):
            self.assertAlmostEqual(g, w, delta=0.01)

    def test_yards_to_plane(self):     # Elwynn's corners, as its map's table has them
        self.near(extract.to_plane(0, 1535.42, -7939.58), (696.549, 444.846))
        self.near(extract.to_plane(0, -1935.42, -10254.17), (774.372, 496.738))

    def test_kalimdor(self):           # the middle of Orgrimmar's map
        self.near(extract.to_plane(1, (-3680.6 - 5083.21) / 2, (2273.88 + 1338.46) / 2), (292.613, 335.688))


@unittest.skipUnless(REAL, "OPENMAP_WOTLK: a 3.3.5a client's folder")
class PlacedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = client.Client(REAL)
        cls.zones = {z.name: z for z in extract.placed(cls.client)}

    @classmethod
    def tearDownClass(cls):
        cls.client.close()

    def test_inside_plane(self):
        for z in self.zones.values():
            x0, y0, x1, y1 = z.rect
            self.assertTrue(0 <= x0 < x1 <= 1002 and 0 <= y0 < y1 <= 668, z)

    def test_every_open_world_map_is_listed(self):
        self.assertEqual(extract.unlisted(self.client), [])

    def test_a_map_nobody_listed_is_reported(self):
        listed = extract.listed()
        del listed["placed"]["Durotar"], listed["outland"]["Hellfire"], listed["northrend"]["ZulDrak"]
        self.assertEqual(sorted(extract.unlisted(self.client, listed)), ["Durotar", "Hellfire", "ZulDrak"])

    def test_forever_ids_keep_their_zones(self):
        self.assertEqual([self.zones[n].id for n in ("Durotar", "Elwynn", "Hilsbrad", "Winterspring", "Undercity")],
                         [1411, 1429, 1424, 1452, 1458])
        self.assertEqual(self.zones["Hilsbrad"].title, "Hillsbrad Foothills")
        ids = [z.id for z in self.zones.values()]
        self.assertEqual(len(ids), len(set(ids)))

    def fit(self, *names, by=(0, 0)):
        zones = []
        for z in (self.zones[n] for n in names):
            left, right, top, bottom = z.yards
            zones.append(z._replace(yards=(left + by[1], right + by[1], top + by[0], bottom + by[0])))
        return extract.land_fit(self.client, zones)

    def test_blood_elf_zones_match_the_continent(self):
        for name in ("EversongWoods", "Ghostlands", "Sunwell"):
            self.assertGreater(self.fit(name)[0], 0.85, name)

    def test_draenei_isles_match_the_continent(self):
        # (their pieces take in the pale shallows round them, so it's the isles that must lie under the pieces)
        isles = ("AzuremystIsle", "BloodmystIsle")
        self.assertGreater(self.fit(*isles)[1], 0.95)
        self.assertLess(self.fit(*isles, by=(600, 0))[1], 0.95)       # and the check does notice a wrong place

    def test_cities_sit_in_their_zones(self):
        for city, zone in (("SilvermoonCity", "EversongWoods"), ("TheExodar", "AzuremystIsle")):
            c, z = self.zones[city].rect, self.zones[zone].rect
            x, y = (c[0] + c[2]) / 2, (c[1] + c[3]) / 2
            self.assertTrue(z[0] < x < z[2] and z[1] < y < z[3], city)


@unittest.skipUnless(REAL, "OPENMAP_WOTLK: a 3.3.5a client's folder")
class ExtractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.work, cls.data = os.path.join(cls.dir.name, "work"), os.path.join(cls.dir.name, "data")
        extract.run(REAL, cls.work, cls.data)

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def rows(self, name):
        with open(os.path.join(self.work, "db2", name + ".csv"), encoding="utf-8") as f:
            return list(csv.DictReader(f))

    def test_no_zone_has_missing_art(self):
        tiles = {}
        for r in self.rows("UiMapArtTile"):
            tiles.setdefault(r["UiMapArtID"], []).append(r["FileDataID"])
        self.assertEqual({len(t) for t in tiles.values()}, {12})
        self.assertEqual(len(tiles), 55)       # the 53 zones and cities, and the two continents
        with open(os.path.join(self.work, "data", "Reveal.lua"), encoding="utf-8") as f:
            pieces = [i for v in re.findall(r'\] = "([^"]+)"', f.read()) for i in v.split(",")]
        for i in pieces + [i for t in tiles.values() for i in t]:
            self.assertGreater(os.path.getsize(os.path.join(self.work, "cache", i + ".blp")), 0)

    def test_the_world_has_an_empty_map(self):      # (upstream's renderer looks it up)
        self.assertIn("947", [r["UiMapID"] for r in self.rows("UiMapXMapArt")])

    def test_zone_table_for_the_addon(self):
        with open(os.path.join(self.data, "Zones.lua"), encoding="utf-8") as f:
            text = f.read()
        self.assertIn("extract.py", text.splitlines()[0])
        zones, continents = text.split("ns.Continents")
        self.assertEqual(len(re.findall(r"^\t\w+ = \{", zones, re.M)), 53)
        self.assertEqual(re.findall(r"^\t(\w+) = \{", continents, re.M), ["Kalimdor", "Azeroth"])
        self.assertRegex(text, r"\tElwynn = \{ 1429, 696\.55, 444\.85, 774\.37, 496\.74 \}")
        self.assertRegex(text, r"\tOgrimmar = \{ 1454, [\d., ]+, city = true \}")

    def test_committed_zone_table_is_current(self):
        with open(os.path.join(self.data, "Zones.lua"), encoding="utf-8") as a, open(extract.ZONES, encoding="utf-8") as b:
            self.assertEqual(a.read(), b.read())


class ListTest(unittest.TestCase):
    def test_exclusions_say_why(self):
        for name, why in extract.listed()["excluded"].items():
            self.assertGreater(len(why), 10, name)
        self.assertEqual(json.loads(json.dumps(extract.listed()))["moved"].keys(), {"0", "1"})


if __name__ == "__main__":
    unittest.main()
