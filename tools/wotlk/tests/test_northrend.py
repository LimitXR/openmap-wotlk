"""Northrend's zones and Dalaran, on Azeroth's sea."""
import os
import sys
import unittest

import wow

sys.path.insert(0, os.path.dirname(wow.HERE))
import extract  # noqa: E402
import world  # noqa: E402

THERE = """T.where = { c = 4, z = 1 }; T.sel = { c = 4, z = 1 }
local p = T.units.player; p.file, p.c, p.x, p.y = 'Dragonblight', 4, 0.5, 0.5
"""
ZONES = [n for n in extract.listed()["northrend"] if n != "Dalaran"]


class Northrend(wow.Game):
    def shown(self, part):
        return [t for t in self.textures("\\Media\\") if part in t.file]

    def test_the_player_is_there(self):
        self.start(THERE)
        self.open()
        x, y, _ = self.ns.Position.Player(True)
        self.assertTrue(self.ns.Position.InWorld())
        self.near((x, y), self.zone("Dragonblight"))
        self.assertEqual(self.ns.Geometry.ZoneAt(x, y), "Dragonblight")
        self.assertTrue(self.ns.Units.arrow.shown)
        self.assertEqual(self.W.World(), "azeroth")
        self.tick(0.1)
        self.assertEqual([c.text.GetText(c.text) for c in self.ns.Info.crumbs.values() if c.shown],
                         ["Cosmic", "Azeroth", "Northrend", "Dragonblight"])

    def test_each_floor_of_dalaran_has_its_own_bounds(self):
        places = []
        for floor in (1, 2):
            self.start("T.where = { c = 4, z = 2, file = 'Dalaran', floor = %d }; local p = T.units.player; p.file, p.c, p.floor, p.x, p.y = 'Dalaran', 4, %d, 0.2, 0.2" % (floor, floor))
            x, y, _ = self.ns.Position.Player(True)
            places.append((x, y))
        x0, y0, x1, y1 = self.ns.Geometry.Rect("Dalaran")
        self.near(places[0], (x0 + (x1 - x0) * 0.2, y0 + (y1 - y0) * 0.2))
        # (yards, from DungeonMap: west 1052.51 to 222.49 above, 915.87 to 352.65 below)
        yard = (x1 - x0) / (1052.51 - 222.495)
        self.assertAlmostEqual(places[1][0] - x0, (1052.51 - (915.87 - 0.2 * (915.87 - 352.646))) * yard, 1)

    def test_every_zone_has_what_the_others_do(self):
        self.start()
        for name in ZONES:
            x0, y0, x1, y1 = self.ns.Geometry.Rect(name)
            spots = {self.ns.Geometry.ZoneAt(x0 + (x1 - x0) * i / 20, y0 + (y1 - y0) * j / 20) for i in range(20) for j in range(20)}
            self.assertIn(name, spots)
            self.assertTrue(self.ns.Levels[name], name)
        for name in ("Dragonblight", "HowlingFjord", "GrizzlyHills", "ZulDrak", "SholazarBasin", "IcecrownGlacier", "TheStormPeaks", "LakeWintergrasp", "Dalaran"):
            self.assertEqual(self.ns.Geometry.ZoneAt(*self.zone(name)), name)
        # those with nothing to explore are never dark, as on the game's own map
        self.assertEqual({n for n in ZONES if not self.ns.Fog[n]}, {"LakeWintergrasp", "HrothgarsLanding"})

    def test_azeroths_coasts_keep_their_zones(self):
        self.start()
        left, top, right, bottom = self.ns.Northrend.rect.values()
        for name, mx, my in (("Winterspring", 0.6, 0.3), ("Tirisfal", 0.4, 0.5), ("Moonglade", 0.5, 0.4), ("Teldrassil", 0.5, 0.5)):
            self.assertEqual(self.ns.Geometry.ZoneAt(*self.zone(name, mx, my)), name)
        # every spot of Azeroth's own table inside Northrend's square answers as it did
        G, square = self.ns.Geometry, self.ns.Northrend.rect
        spots = [(left + (right - left) * i / 60, top + (bottom - top) * j / 60) for i in range(60) for j in range(60)]
        now = [G.ZoneAt(x, y) for x, y in spots]
        self.ns.Northrend.rect = self.lua.table(-9, -9, -9, -9)
        for (x, y), name in zip(spots, now, strict=True):
            before = G.ZoneAt(x, y)
            if before:
                self.assertEqual(name, before)
        self.ns.Northrend.rect = square

    def test_its_pictures_and_no_others(self):
        self.start(THERE)
        self.open()
        for scale in (6, 9, 20):
            self.look(*self.zone("Dragonblight"), scale, 3)
            self.assertTrue(self.shown("Northrend\\Tiles\\"), scale)
            self.assertEqual(self.ns.Layers.failed, 0)
        self.ns.Set("unexplored", "dark")
        self.look(*self.zone("Dragonblight"), 6, 3)
        self.assertTrue(self.shown("Northrend\\Fog\\"))
        self.look(*self.zone("HowlingFjord"), 22, 3)
        self.assertTrue(self.shown("Northrend\\Shore\\"))
        self.look(*self.zone("Elwynn"), 12, 3)
        self.assertFalse(self.shown("Northrend\\"))

    def test_dalaran_close_up_is_the_games_own_picture(self):
        self.start(THERE)
        self.open()
        self.look(*self.zone("Dalaran"), 12, 3)
        self.assertTrue(self.shown("Northrend\\Plain\\Dalaran") or self.shown("Northrend\\Cities\\Dalaran"))
        self.look(*self.zone("Dalaran"), 40, 3)
        self.assertTrue(self.shown("Northrend\\Inside\\Dalaran"))
        self.assertFalse(self.shown("Northrend\\Cities\\Dalaran"))
        self.assertEqual(self.ns.Layers.failed, 0)

    def test_questies_icons_there(self):
        import test_addon
        self.start(THERE + test_addon.QuestieIcons.SETUP + """
            QuestieCompat.UiMapData[115] = { 5608.33, 3739.58, 3627.08, 5575, instance = 571 }
            T.Icon(115, 0.4, 0.6, { Type = "available" })""")
        self.open()
        self.look(*self.zone("Dragonblight"), 12, 2)
        pin = next(b for b in self.ns.Questie.pins.values() if b.shown)
        sx, sy = self.W.view.ToScreen(self.W.view, *self.zone("Dragonblight", 0.4, 0.6))
        self.near(list(pin.point.values())[3:], (sx, -sy))

    def test_the_continents_map_places_it_too(self):
        """where someone is, by the whole continent's map, is where their zone's has them"""
        self.start()
        left, top, wide, high = world.NORTHREND
        self.near(self.ns.Geometry.Rect("Northrend"), (left, top, left + wide, top + high))
        x0, y0, x1, y1 = self.ns.Geometry.Rect("IcecrownGlacier")
        yard = wide / (9217.15 + 8534.25)
        self.near((x0, y0, x1), (left + (9217.15 - 5443.75) * yard, top + (10593.375 - 9427.08) * yard, left + (9217.15 + 827.08) * yard), 0.05)


if __name__ == "__main__":
    unittest.main()
