"""Outland beside Azeroth on the plane, and the cosmic map between them."""
import os
import re
import sys
import unittest

import wow

sys.path.insert(0, os.path.dirname(wow.HERE))
import outland  # noqa: E402

THERE = """T.where = { c = 3, z = 1 }; T.sel = { c = 3, z = 1 }
local p = T.units.player; p.file, p.c, p.x, p.y = 'Hellfire', 3, 0.5, 0.5
"""


class Outland(wow.Game):
    def click(self, button, x, y):
        sx, sy = self.W.view.ToScreen(self.W.view, x, y)
        self.T.cursor = self.lua.table(sx, 900 - sy)
        self.script(self.W.area, "OnMouseDown", button)
        self.script(self.W.area, "OnMouseUp", button)
        self.tick(2)

    def out(self):
        self.click("RightButton", self.W.view.x, self.W.view.y)

    def crumbs(self):
        self.tick(0.1)
        return [c.text.GetText(c.text) for c in self.ns.Info.crumbs.values() if c.shown]

    def bounds(self, world):
        return list(self.ns.Geometry.WORLDS[world].values())

    def whole(self, world):
        v = self.W.view
        self.assertEqual(self.W.World(), world)
        self.assertAlmostEqual(v.scale, v.MinScale(v), 3)

    def test_the_map_opens_on_the_players_world(self):
        self.start(THERE)
        self.open()
        self.assertEqual(self.W.World(), "outland")
        x, y, _ = self.ns.Position.Player(True)
        self.assertEqual(self.ns.Geometry.ZoneAt(x, y), "Hellfire")
        self.assertTrue(self.ns.Units.arrow.shown)
        self.assertEqual(self.crumbs(), ["Cosmic", "Outland", "Hellfire Peninsula"])

    def test_the_last_place_only_in_the_players_world(self):
        self.start()
        self.ns.Set("openAt", "last")
        self.open()
        self.look(*self.zone("Westfall"), 9)
        self.ns.Window.Close()
        self.do(THERE)
        self.T.Fire("PLAYER_ENTERING_WORLD")
        self.open()
        self.whole("outland")
        self.look(*self.zone("Nagrand"), 9)
        self.ns.Window.Close()
        self.open()
        self.near((self.W.view.x, self.W.view.y, self.W.view.scale), (*self.zone("Nagrand"), 9))

    def test_the_map_stays_in_its_world(self):
        self.start(THERE)
        self.open()
        v = self.W.view
        for dx, dy in ((9e4, 0), (-9e4, 0), (0, 9e4), (0, -9e4)):
            v.Pan(v, dx, dy)
            x0, y0, x1, y1 = self.bounds("outland")
            self.assertTrue(x0 <= v.x <= x1 and y0 <= v.y <= y1)
        for _ in range(40):
            self.script(self.W.area, "OnMouseWheel", -1)
            self.tick(0.1)
        self.whole("outland")
        self.assertFalse(self.ns.Cosmic.IsOpen())                  # (the wheel never opens it)
        self.assertFalse(self.textures("\\Media\\World\\"))
        self.assertTrue(self.textures("\\Media\\Outland\\Lands\\"))

    def test_nothing_of_the_other_world_is_loaded(self):
        self.start(THERE)
        self.open()
        for scale in (1, 5, 12, 20):
            self.look(*self.zone("TerokkarForest"), scale, 3)
        files = {t.file for t in self.textures("\\Media\\") if not re.search(r"Media.(Outland|Marks|Names.en_7|Caves.Expansion01)", t.file)}
        self.assertEqual(files, set())
        self.assertEqual(self.ns.Layers.failed, 0)
        for world, prefix in (("Elwynn", ""), ("Hellfire", "Outland\\")):
            self.look(*self.zone(world), 8, 3)
            if world == "Hellfire":
                self.assertFalse(self.textures("Outland\\Far"))
            shown = {t.file for t in self.textures("\\Media\\") if t.shown and re.search(r"\\(Tiles|Far)\\", t.file)}
            self.assertTrue(shown, world)
            self.assertEqual({"Outland" in s for s in shown}, {bool(prefix)})

    def test_sharp_from_the_first_step_in(self):
        self.start(THERE)
        self.open()
        v = self.W.view
        x0, y0, x1, y1 = self.bounds("outland")
        for steps in (1, 2, 3):
            self.look((x0 + x1) / 2, (y0 + y1) / 2, v.MinScale(v) * 1.25 ** steps, 3)
            fine = [t for t in self.textures("Outland\\Tiles\\") if t.shown]
            self.assertTrue(fine, steps)
            self.assertTrue(all(t.alpha == 1 for t in fine), steps)
            self.assertFalse([t for t in self.textures("Outland\\Lands\\") if t.shown], steps)     # (nor the whole map through them)

    def test_out_from_a_zone_to_the_cosmic_map(self):
        self.start(THERE)
        self.open()
        self.W.ShowZone("Nagrand")
        self.tick(2)
        self.out()
        self.whole("outland")
        self.assertFalse(self.ns.Cosmic.IsOpen())
        self.out()
        self.assertTrue(self.ns.Cosmic.IsOpen())
        self.assertFalse(self.W.canvas.shown)
        self.assertEqual(self.crumbs(), ["Cosmic"])

    def test_from_azeroth_there_and_back(self):
        self.start()
        self.open()
        v = self.W.view
        self.look(501, 334, v.MinScale(v))
        self.out()
        self.assertTrue(self.ns.Cosmic.IsOpen())
        button = self.ns.Cosmic.buttons.outland
        self.script(button, "OnEnter")
        self.assertTrue(button.light.shown)
        self.assertEqual(self.ns.Cosmic.title.GetText(self.ns.Cosmic.title), "Outland")
        self.script(button, "OnClick", "LeftButton")
        self.tick(2)
        self.assertFalse(self.ns.Cosmic.IsOpen())
        self.assertTrue(self.W.canvas.shown)
        self.whole("outland")
        self.assertEqual(self.crumbs(), ["Cosmic", "Outland"])
        self.script(self.ns.Info.crumbs[1], "OnClick")
        self.assertTrue(self.ns.Cosmic.IsOpen())
        self.script(self.ns.Cosmic.buttons.azeroth, "OnClick", "LeftButton")
        self.tick(2)
        self.whole("azeroth")

    def test_closing_the_window_closes_it(self):
        self.start()
        self.open()
        self.ns.Cosmic.Open()
        self.assertTrue(all(t.file for t in self.ns.Cosmic.pieces.values()))
        self.ns.Window.Close()
        self.assertFalse(self.ns.Cosmic.IsOpen())
        self.open()
        self.assertTrue(self.W.canvas.shown)

    def test_a_dungeon_over_the_cosmic_map(self):
        self.start()
        self.open()
        self.ns.Cosmic.Open()
        self.ns.DungeonMap.Open(540)
        self.assertFalse(self.ns.Cosmic.IsOpen())
        self.assertEqual(self.crumbs()[:2], ["Cosmic", "Outland"])
        self.ns.Cosmic.Open()
        self.assertIsNone(self.ns.DungeonMap.Shown()[0] if isinstance(self.ns.DungeonMap.Shown(), tuple) else self.ns.DungeonMap.Shown())

    def test_the_search_goes_to_the_other_world(self):
        self.start()
        self.open()
        found = self.ns.Search.Find("shattrath")
        self.assertEqual(found[1].kind, "city")
        self.ns.Search.Go(found[1])
        self.tick(2)
        self.assertEqual(self.W.World(), "outland")
        self.assertEqual(self.ns.Geometry.ZoneAt(self.W.view.x, self.W.view.y), "ShattrathCity")
        self.assertTrue(self.ns.Search.FindMe())
        self.tick(2)
        self.assertEqual(self.W.World(), "azeroth")
        self.near((self.W.view.x, self.W.view.y), self.zone("Elwynn"))

    def test_the_path_makes_room(self):
        self.start(THERE)
        self.open()
        self.W.view.w = 260
        self.assertEqual(self.crumbs()[0], "...")
        self.W.view.w = 1000
        self.assertEqual(self.crumbs()[0], "Cosmic")

    def test_every_zones_middle_is_its_own(self):
        self.start()
        for name in ("Hellfire", "Zangarmarsh", "Nagrand", "TerokkarForest", "BladesEdgeMountains", "Netherstorm", "ShadowmoonValley", "ShattrathCity"):
            self.assertEqual(self.ns.Geometry.ZoneAt(*self.zone(name, 0.5, 0.5)), name)
            self.assertTrue(name == "ShattrathCity" or self.ns.Levels[name], name)

    def test_zones_are_where_the_client_has_them(self):
        """as much of a yard to a unit as Azeroth, and Outland's own map round them all"""
        self.start()
        x0, y0, x1, y1 = self.bounds("outland")
        self.assertGreater(x0, 1002 + 100)
        for name in ("Hellfire", "ShadowmoonValley", "Netherstorm"):
            a = list(self.ns.Geometry.Rect(name))
            self.assertTrue(x0 <= a[0] < a[2] <= x1 + 1 and y0 <= a[1] < a[3] <= y1 + 1, name)
        a = list(self.ns.Geometry.Rect("Hellfire"))
        self.assertAlmostEqual((a[2] - a[0]) / (5539.58 - 375), outland.SCALE, 4)


if __name__ == "__main__":
    unittest.main()
