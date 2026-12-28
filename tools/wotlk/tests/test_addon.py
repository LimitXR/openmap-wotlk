"""The addon's settings, places, exploring and key, on the stand-in client."""
import math
import os
import re
import unittest

import wow

BANNED = (r"\bC_[A-Z]\w*|CreateMaskTexture|AddMaskTexture|SetClipsChildren|SetAtlas|SetColorTexture|SetShown|SetSize\b|\bgoto\b"
          r"|SetDesaturation|RegisterUnitEvent|SetPropagateKeyboardInput|GetFileID|\bMixin\b|hooksecurefunc")


class Files(unittest.TestCase):
    def sources(self):
        for folder, _, names in os.walk(wow.ADDON):
            for n in names:
                if n.endswith(".lua"):
                    path = os.path.relpath(os.path.join(folder, n), wow.ADDON).replace(os.sep, "/")
                    yield path, wow.read(*path.split("/"))

    def test_the_toc_lists_every_file(self):
        self.assertIn("## Interface: 30300", wow.read("OpenMap.toc").splitlines())
        self.assertEqual(sorted(wow.modules()), sorted(p for p, _ in self.sources()))

    def test_only_what_the_client_has(self):
        for path, text in self.sources():
            self.assertIsNone(re.search(BANNED, text), path)

    def test_only_position_selects_maps(self):
        for path, text in self.sources():
            if path != "Map/Position.lua":
                self.assertIsNone(re.search(r"SetMapZoom|SetMapToCurrentZone|SetDungeonMapLevel", text), path)

    def test_every_text_is_translated(self):
        said = {t for p, text in self.sources() if not p.startswith("Locales/") and p != "Core/Locale.lua" for t in re.findall(r'\bL\["(.*?)"\]', text)}
        said |= set(re.findall(r'text = "(.*?)"', wow.read("Data", "Labels.lua")))        # (the seas)
        spanish = dict(re.findall(r'^L\["(.*?)"\] = "(.*)"$', wow.read("Locales", "es.lua"), re.M))
        self.assertGreater(len(said), 20)
        self.assertEqual(said, set(spanish))
        for text, there in spanish.items():
            self.assertEqual(re.findall(r"%[\d.]*\w", text), re.findall(r"%[\d.]*\w", there), text)


class Settings(wow.Game):
    def test_defaults(self):
        self.start()
        self.assertEqual([self.ns.Get(k) for k in ("unexplored", "openAt", "terrain", "showLevels", "showCoords", "scale", "mapAddon")],
                         ["show", "player", True, True, True, 1, None])

    def test_damaged_saves_fall_back(self):
        self.start("""OpenMapDB = { unexplored = 5, openAt = "moon", terrain = "yes", scale = 0/0, mapAddon = {}, names = 3, old = 1 }
            OpenMapCharDB = { explored = { Elwynn = 7 }, window = { x = 0/0, y = "a", w = -5 }, last = { x = 1e9 }, full = "no" }""")
        self.assertEqual([self.ns.Get(k) for k in ("unexplored", "openAt", "terrain", "scale", "mapAddon")], ["show", "player", True, 1, None])
        self.do("T.units.player.x, T.units.player.y = 0, 0")
        self.open()
        self.assertEqual((self.W.frame.w, self.W.frame.h), (1000, 700))
        self.assertFalse(self.W.IsFull())

    def test_saves_that_are_not_tables(self):
        self.start("OpenMapDB, OpenMapCharDB = 'x', 4")
        self.open()

    def test_a_change_is_told_once(self):
        self.start()
        told = []
        self.ns.OnSetting("unexplored", told.append)
        self.ns.Set("unexplored", "hide")
        self.ns.Set("unexplored", "hide")
        self.ns.Set("unexplored", "nonsense")
        self.assertEqual(told, ["hide"])
        self.assertEqual(self.g.OpenMapDB.unexplored, "hide")

    def test_spanish(self):
        for locale in ("esES", "esMX"):
            self.start("T.locale = '%s'" % locale)
            self.assertEqual(self.ns.L["Find me"], "Encuéntrame")
        self.start()
        self.assertEqual(self.ns.L["Find me"], "Find me")

    def test_slices(self):
        self.start()
        self.do("batches, finished, ok = {}, 0, true")
        self.lua.eval("function(ns) ns.Slice({1,2,3,4,5}, 2, function(b) batches[#batches+1] = #b end, function() finished = finished + 1 end, function() return ok end) end")(self.ns)
        self.tick()
        self.do("ok = false")
        self.tick(0.1)
        self.assertEqual(list(self.g.batches.values()), [2])
        self.do("ok = true")
        self.tick(0.1)
        self.assertEqual((list(self.g.batches.values()), self.g.finished), ([2, 2, 1], 1))


class Position(wow.Game):
    def select(self, c, z):
        self.do("T.sel = { c = %d, z = %d }" % (c, z))

    def test_player_in_silvermoon(self):
        self.start("T.where = { c = 2, z = 3 }; local p = T.units.player; p.file, p.x, p.y = 'SilvermoonCity', 0.6, 0.6")
        x, y, _ = self.ns.Position.Player(True)
        x0, y0, x1, y1 = self.ns.Geometry.Rect("EversongWoods")
        self.assertTrue(x0 < x < x1 and y0 < y < y1)
        self.assertTrue(self.ns.Position.InWorld())

    def test_no_player_in_outland_or_an_instance(self):
        self.start("T.where = { c = 3, z = 1 }; local p = T.units.player; p.file, p.c = 'Hellfire', 3")
        self.assertIsNone(self.ns.Position.Player(True))
        self.assertFalse(self.ns.Position.InWorld())
        self.start("T.instance = true; T.where = { file = 'Stratholme' }; T.units.player.file = 'Stratholme'")
        self.assertIsNone(self.ns.Position.Player(True))
        self.assertFalse(self.ns.Position.InWorld())
        self.start("T.instance = true")                             # (one without a map of its own: the zone's outside)
        self.assertFalse(self.ns.Position.InWorld())

    def test_other_selections_are_put_back(self):
        self.start()
        self.select(1, 3)
        self.near(self.ns.Position.Player(True)[:2], self.zone("Elwynn"))
        self.assertEqual((self.T.sel.c, self.T.sel.z), (1, 3))
        self.select(1, 0)                                           # a whole continent
        self.ns.Position.Player(True)
        self.assertEqual((self.T.sel.c, self.T.sel.z), (1, 0))

    def test_changing_zone_keeps_the_new_map(self):
        self.start()
        self.do("T.where = { c = 2, z = 5 }; local p = T.units.player; p.file, p.x = 'Westfall', 0.6")
        self.T.Fire("ZONE_CHANGED_NEW_AREA")
        self.assertEqual(self.T.SelectedFile(), "Westfall")
        before = self.T.selects
        for k in range(30):                                         # (read as often as asked, without selecting)
            self.do("T.units.player.x = %f" % (0.6 + k / 1000))
            self.near(self.ns.Position.Player()[:2], self.zone("Westfall", 0.6 + k / 1000))
        self.assertEqual(self.T.selects, before)

    def test_blizzards_map_open(self):
        self.start()
        self.select(1, 3)
        self.do("WorldMapFrame:Show()")
        self.T.Fire("ZONE_CHANGED_NEW_AREA")
        self.assertIsNone(self.ns.Position.Player(True))
        self.ns.Explored.Start()
        self.open(3)
        self.assertIsNone(self.T.touched)
        self.do("WorldMapFrame:Hide()")
        self.assertEqual(self.T.SelectedFile(), "Elwynn")           # (caught up with)

    GROUP = """local function Add(i, file, c, x, more)
        local u = { name = "R" .. i, class = i % 2 == 0 and "MAGE" or "WARRIOR", file = file, x = x, y = 0.4, c = c, cx = 0.3 + i / 1000, cy = 0.5 }
        for k, v in pairs(more or {}) do u[k] = v end
        T.units["raid" .. i] = u
    end
    for i = 1, 15 do Add(i, "Elwynn", 2, i / 40) end
    for i = 16, 25 do Add(i, "Westfall", 2, i / 40) end
    for i = 26, 37 do Add(i, "Durotar", 1, i / 40) end
    Add(38, "Durotar", 1, 0.5, { offline = true })
    Add(39, "Stratholme", nil, 0.5)
    Add(40, "Elwynn", 2, 0.5, { name = "Me" })"""

    def test_group_across_zones(self):
        self.start(self.GROUP)
        found, _ = self.ns.Position.Group(False)
        self.assertEqual(set(found), {"raid%d" % i for i in range(1, 16)})
        found, _ = self.ns.Position.Group(True)
        self.assertEqual(set(found), {"raid%d" % i for i in range(1, 38)})
        self.near(list(found["raid3"].values()), self.zone("Elwynn", 3 / 40, 0.4))
        self.near(list(found["raid30"].values()), self.zone("Kalimdor", 0.33, 0.5))
        self.assertEqual(self.T.SelectedFile(), "Elwynn")

    def test_scan(self):
        self.start()
        seen = []
        self.ns.Position.Scan(seen.append)
        for _ in range(10):
            self.tick()
            self.assertEqual(self.T.SelectedFile(), "Elwynn")
        self.assertEqual(seen, ["AzuremystIsle", "Barrens", "Durotar", "Ogrimmar", "Elwynn", "EversongWoods", "SilvermoonCity", "Stormwind", "Westfall"])
        self.assertEqual(self.ns.Geometry.Name("Ogrimmar"), "Orgrimmar")

    def test_scan_restores_after_an_error(self):
        self.start()
        self.ns.Position.Scan(self.lua.eval("function() error('oops') end"))
        for _ in range(10):
            self.T.Tick(1 / 60)
            self.assertEqual(self.T.SelectedFile(), "Elwynn")
        self.assertIn("oops", self.errors()[0])

    def test_names_in_spanish(self):
        self.start("T.locale = 'esES'; T.world[2][1][2] = 'Bosque de Elwynn'")
        self.open()
        self.assertEqual(self.ns.Geometry.Name("Elwynn"), "Bosque de Elwynn")
        self.assertEqual(self.g.OpenMapDB.names.esES.Elwynn, "Bosque de Elwynn")


class Places(wow.Game):
    def test_zones(self):
        self.start()
        G = self.ns.Geometry
        for zone, mx, my in (("Elwynn", 0.42, 0.65), ("Ogrimmar", 0.5, 0.5), ("Sunwell", 0.5, 0.35), ("AzuremystIsle", 0.48, 0.52)):
            x, y = self.zone(zone, mx, my)
            self.assertEqual(G.ZoneAt(x, y), zone)
            self.near(G.ToZone(zone, x, y), (mx, my), 1e-6)
        for x, y in ((450, 330), (-5, 10), (2000, 10), (10, -3), (10, 5000)):
            self.assertIsNone(G.ZoneAt(x, y))
        self.assertIsNone(G.FromZone("Nowhere", 0.5, 0.5))
        self.assertIsNone(G.FromZone(None, 0.5, 0.5))

    def test_levels(self):
        self.start()
        zones, cities, levels = set(self.ns.Zones), set(self.ns.Cities), set(self.ns.Levels)
        self.assertEqual(levels, zones - cities)
        for low, high in (tuple(v.values()) for v in self.ns.Levels.values()):
            self.assertTrue(1 <= low < high <= 80)


class Exploring(wow.Game):
    def pieces(self, zone):
        return [k for k in self.ns.Fog[zone] if k != "border"]

    def test_only_the_zone_you_are_in_is_read_again(self):
        self.start()
        self.open()
        key = self.pieces("Elwynn")[0]
        self.assertFalse(self.ns.Explored.Has("Elwynn", key))
        self.do("T.explored.Elwynn = { { %s } }" % key.replace(":", ","))
        before = self.T.selects
        self.T.Fire("UI_INFO_MESSAGE", "Discovered: Goldshire")
        self.T.Fire("ZONE_CHANGED")
        self.tick(1)                                                # (its list is only new once it's selected again)
        self.assertTrue(self.ns.Explored.Has("Elwynn", key))
        self.assertTrue(self.ns.Explored.Any("Elwynn"))
        self.assertEqual((self.T.selects, self.T.SelectedFile()), (before + 1, "Elwynn"))
        self.assertTrue(self.g.OpenMapCharDB.explored.Elwynn[key])

    def test_everything_is_read_once(self):
        self.start()
        key = self.pieces("Durotar")[0]
        self.do("T.explored.Durotar = { { %s } }" % key.replace(":", ","))
        self.open()
        self.assertTrue(self.ns.Explored.Has("Durotar", key))
        self.W.Close()
        before = self.T.selects
        self.open()
        self.assertEqual(self.T.selects, before)

    def test_found_while_blizzards_map_shows_another_zone(self):
        self.start()
        key = self.pieces("Elwynn")[0]
        self.do("T.sel = { c = 1, z = 3 }; WorldMapFrame:Show(); T.explored.Elwynn = { { %s } }" % key.replace(":", ","))
        self.T.Fire("ZONE_CHANGED")
        self.tick(2)
        self.assertFalse(self.ns.Explored.Has("Elwynn", key))
        self.do("WorldMapFrame:Hide()")
        self.tick(1)
        self.assertTrue(self.ns.Explored.Has("Elwynn", key))


class Opening(wow.Game):
    def blizzard(self):
        return self.g.WorldMapFrame.shown

    def bound(self):
        return dict(self.T.override.items())

    def test_m_opens_openmap_in_the_world(self):
        self.start()
        self.assertEqual(self.bound(), {"M": "OPENMAP_TOGGLE"})
        for combat in (False, True):
            self.T.combat = combat
            self.g.OpenMap_Toggle()
            self.assertTrue(self.W.IsOpen())
            self.g.OpenMap_Toggle()
            self.assertFalse(self.W.IsOpen())
            self.assertFalse(self.blizzard())

    def test_the_key_is_blizzards_elsewhere(self):
        for before in ("T.instance = true; T.where = { file = 'Stratholme' }", "T.where = { c = 3, z = 1 }",
                       "T.where = { c = 4, z = 1 }", "T.where = { file = 'ScarletEnclave' }"):
            self.start(before)
            self.assertEqual(self.bound(), {}, before)
            self.g.OpenMap_Toggle()                 # (still OpenMap's if it couldn't be given back in combat)
            self.assertTrue(self.blizzard(), before)
            self.g.OpenMap_Toggle()
            self.assertFalse(self.blizzard())

    def test_the_key_follows_the_player(self):
        self.start()
        self.do("T.where = { c = 3, z = 1 }")
        self.T.Fire("ZONE_CHANGED_NEW_AREA")
        self.assertEqual(self.bound(), {})
        self.do("T.where = { c = 1, z = 3 }")
        self.T.Fire("PLAYER_ENTERING_WORLD")
        self.assertEqual(self.bound(), {"M": "OPENMAP_TOGGLE"})

    def test_the_key_closes_blizzards_map(self):
        for full in (True, False):
            for combat in ("before", "after", None):
                with self.subTest(full=full, combat=combat):
                    self.start()
                    self.T.full = full
                    if combat == "before":
                        self.T.Fire("PLAYER_REGEN_DISABLED")
                        self.T.combat = True
                    self.ns.Open.Blizzard()
                    if combat == "after":
                        self.T.Fire("PLAYER_REGEN_DISABLED")
                        self.T.combat = True
                    self.assertTrue(self.blizzard())
                    self.T.Press("M")
                    self.assertFalse(self.blizzard())
                    self.assertFalse(self.W.IsOpen())
                    self.T.Press("M")                       # and then opens OpenMap again
                    self.assertTrue(self.W.IsOpen())
                    self.T.Press("M")
                    self.assertFalse(self.W.IsOpen())

    def test_blizzards_map_keeps_its_key_in_combat_if_protected(self):
        self.start("T.protected = true")
        self.ns.Open.Blizzard()
        self.T.Fire("PLAYER_REGEN_DISABLED")
        self.assertEqual(self.bound(), {})

    def test_a_fight_begins_and_ends_with_blizzards_map_open(self):
        self.start()
        self.ns.Open.Blizzard()
        self.assertEqual(self.bound(), {})
        self.T.Fire("PLAYER_REGEN_DISABLED")
        self.T.combat = True
        self.assertEqual(self.bound(), {"M": "OPENMAP_TOGGLE"})
        self.T.combat = False
        self.T.Fire("PLAYER_REGEN_ENABLED")
        self.assertEqual(self.bound(), {})
        self.T.Press("M")
        self.assertFalse(self.blizzard())
        self.assertEqual(self.bound(), {"M": "OPENMAP_TOGGLE"})

    def test_the_zone_is_not_known_yet_at_login(self):
        self.start("T.where = { c = 0, z = 0 }")
        self.assertEqual(self.bound(), {})
        self.do("T.where = { c = 2, z = 1 }")
        self.tick(1.5)
        self.assertEqual(self.bound(), {"M": "OPENMAP_TOGGLE"})
        self.open()
        self.assertTrue(self.ns.Units.arrow.shown)
        self.start("T.where = { c = 0, z = 0 }")                    # a place with no map at all isn't asked about for ever
        self.tick(30)
        self.assertLess(self.T.selects, 20)

    def test_a_map_always_opens(self):
        self.start("T.instance, T.combat, T.protected = true, true, true; T.where = { file = 'Stratholme' }")
        self.g.OpenMap_Toggle()
        self.assertTrue(self.W.IsOpen())
        self.assertFalse(self.blizzard())
        self.tick(1)

    def test_blizzards_map_open_in_combat(self):
        self.start()
        self.do("WorldMapFrame:Show(); T.combat, T.protected = true, true")
        self.g.OpenMap_Toggle()
        self.assertTrue(self.blizzard())
        self.assertIn("combat", self.T.chat[1])

    def test_the_binding_waits_for_combat_to_end(self):
        self.start("T.combat = true")
        self.assertEqual(self.bound(), {})
        self.T.combat = False
        self.T.Fire("PLAYER_REGEN_ENABLED")
        self.assertEqual(self.bound(), {"M": "OPENMAP_TOGGLE"})

    def test_the_users_own_keys(self):
        self.start("T.bindings.TOGGLEWORLDMAP = { 'N', 'SHIFT-M' }")
        self.assertEqual(self.bound(), {"N": "OPENMAP_TOGGLE", "SHIFT-M": "OPENMAP_TOGGLE"})
        self.do("T.bindings.TOGGLEWORLDMAP = { 'K' }")
        self.T.Fire("UPDATE_BINDINGS")
        self.assertEqual(self.bound(), {"K": "OPENMAP_TOGGLE"})
        self.do("T.bindings.TOGGLEWORLDMAP = {}")
        self.T.Fire("UPDATE_BINDINGS")
        self.assertEqual(self.bound(), {})

    MAPSTER = "T.addons = { { name = 'Mapster', title = 'Mapster' } }"

    def test_a_rival_is_asked_about_once(self):
        for addon in ("{ name = 'Mapster', title = 'Mapster' }", "{ name = 'NewMap', title = 'New Map', category = 'Map' }"):
            self.start("T.addons = { %s }" % addon)
            self.assertEqual(len(self.T.popups), 1)
            self.assertEqual(self.bound(), {})                      # (not taken until they say)
            self.g.StaticPopupDialogs.OPENMAP_RIVAL.OnAccept()
            self.assertEqual(self.bound(), {"M": "OPENMAP_TOGGLE"})
            self.T.Fire("PLAYER_ENTERING_WORLD")
            self.assertEqual(len(self.T.popups), 1)
        self.start("OpenMapDB = { mapAddon = 'openmap' }; " + self.MAPSTER)
        self.assertEqual((len(self.T.popups), self.bound()), (0, {"M": "OPENMAP_TOGGLE"}))

    def test_choosing_the_rival(self):
        self.start(self.MAPSTER)
        # (the client's StaticPopup_EscapePressed says "clicked" too, unless told not to)
        self.assertTrue(self.g.StaticPopupDialogs.OPENMAP_RIVAL.noCancelOnEscape)
        cancel = self.g.StaticPopupDialogs.OPENMAP_RIVAL.OnCancel
        cancel(None, None, "override")
        self.assertIsNone(self.ns.Get("mapAddon"))
        cancel(None, None, "clicked")
        self.assertEqual((self.ns.Get("mapAddon"), self.bound()), ("other", {}))

    def test_helpers_are_no_rivals(self):
        self.start("T.addons = { { name = 'HandyNotes', title = 'HandyNotes', category = 'Map' }, { name = 'Questie-335', title = 'Questie', category = 'Map' } }")
        self.assertEqual((len(self.T.popups), self.bound()), (0, {"M": "OPENMAP_TOGGLE"}))

    def test_commands(self):
        self.start()
        slash = self.g.SlashCmdList.OPENMAP
        slash("")
        self.assertTrue(self.W.IsOpen())
        self.tick(1)
        slash(" Status ")
        self.assertRegex(self.T.chat[1], r"version test, \d\d+ images loaded, 0 failed, 60 fps, 2.0 MB")
        slash("")
        self.assertFalse(self.W.IsOpen())

    def test_blizzard_button(self):
        self.start()
        self.open()
        self.ns.Open.Blizzard()
        self.assertTrue(self.blizzard())
        self.assertFalse(self.W.IsOpen())


class PeopleOnTheMap(wow.Game):
    def place(self, tex):
        return list(tex.point.values())[3:]

    def test_the_arrow(self):
        self.start()
        self.open()
        arrow = self.ns.Units.arrow
        sx, sy = self.W.view.ToScreen(self.W.view, *self.zone("Elwynn"))
        self.near(self.place(arrow), (sx, -sy))
        for facing in (0.1, 0.2, math.pi / 2):
            before = list(arrow.coord.values())
            self.T.facing = facing
            self.T.Tick(1 / 60)
            self.assertNotEqual(list(arrow.coord.values()), before)
        ulx, uly, llx, lly, *_ = arrow.coord.values()
        self.near(((ulx + llx) / 2, (uly + lly) / 2), (0.5, 0))      # west: the left edge shows the picture's top

    def test_the_arrow_goes_with_its_player(self):
        self.start()
        self.open()
        self.do("T.sel = { c = 1, z = 3 }; WorldMapFrame:Show()")
        self.tick(2)
        self.assertTrue(self.ns.Units.arrow.shown)                  # Blizzard's map is on another zone: the last place stands
        self.do("WorldMapFrame:Hide(); T.where = { c = 3, z = 1 }; T.units.player.file = 'Hellfire'; T.units.player.c = 3")
        self.T.Fire("PLAYER_ENTERING_WORLD")
        self.tick(2)
        self.assertFalse(self.ns.Units.arrow.shown)
        self.assertFalse(self.ns.Search.me.enabled)

    def test_group(self):
        self.start("""T.units.party1 = { name = "Ana", class = "MAGE", file = "Elwynn", x = 0.52, y = 0.5, c = 2 }
            T.units.party2 = { name = "Bo", class = "WARRIOR", file = "Durotar", x = 0.5, y = 0.5, c = 1, cx = 0.6, cy = 0.45 }""")
        self.open()
        dots = self.ns.Units.dots
        self.assertEqual(set(dots), {"party1", "party2"})
        self.near(list(dots["party1"].colour.values())[:3] if hasattr(dots["party1"].colour, "values") else [], (0.41, 0.8, 0.94))
        x, y = self.W.view.ToScreen(self.W.view, *self.zone("Elwynn", 0.52, 0.5))
        self.T.cursor = self.lua.table(x, 900 - y)
        self.tick()
        self.assertEqual(list(self.T.tooltip.values()), ["Ana"])
        self.assertTrue(self.g.GameTooltip.shown)
        self.T.cursor = self.lua.table(5, 5)
        self.tick()
        self.assertFalse(self.g.GameTooltip.shown)
        self.tick(2)
        while "party2" not in set(self.ns.Units.dots):
            self.tick()
        self.do("T.units.party2 = nil")
        self.tick(0.6)                                              # (gone at the next look, not when the far are read)
        self.assertEqual(set(self.ns.Units.dots), {"party1"})
        self.do("T.units.party1.offline = true")
        self.tick(1)
        self.assertEqual(set(self.ns.Units.dots), set())
        self.assertEqual(self.T.SelectedFile(), "Elwynn")

    def test_info_line(self):
        self.start()
        self.open()
        text = lambda: self.ns.Info.text.GetText(self.ns.Info.text)
        x, y = self.W.view.ToScreen(self.W.view, *self.zone("Elwynn", 0.421, 0.653))
        self.T.cursor = self.lua.table(x, 900 - y)
        self.tick()
        self.assertEqual(text(), "Elwynn Forest (1-10)  42.1 65.3")
        self.T.cursor = self.lua.table(5000, 5000)                  # outside: the player's
        self.tick()
        self.assertEqual(text(), "Elwynn Forest (1-10)  50.0 50.0")
        self.ns.Set("showLevels", False)
        self.ns.Set("showCoords", False)
        self.tick()
        self.assertEqual(text(), "Elwynn Forest")
        self.assertEqual(self.ns.Info.Line(450, 330), "")
        self.assertNotIn("(", self.ns.Info.Line(*self.zone("Stormwind")))


class Searching(wow.Game):
    def names(self, text):
        return [r.name for r in self.ns.Search.Find(text).values()]

    def test_find(self):
        self.start("T.locale = 'esES'; T.world[2][5][2] = 'Páramos de Poniente'")
        self.open()
        self.assertEqual(self.names("ogri"), [])
        self.assertEqual(self.names(" ORGRI "), ["Orgrimmar"])
        for text in ("páramos", "paramos", "PÁRAMOS", "poniente"):
            self.assertEqual(self.names(text), ["Páramos de Poniente"], text)
        for text in ("", "   ", "zzz", "%", "(", None):
            self.assertEqual(self.names(text), [])
        self.assertEqual(self.names("Orgrimmar")[0], "Orgrimmar")
        self.assertEqual(len(self.names("a")), 8)
        self.assertTrue(self.names("d")[0].startswith("D"))

    def test_choosing_a_result(self):
        self.start()
        self.open()
        box = self.ns.Search.box
        box.SetFocus(box)
        box.SetText(box, "orgr")
        self.assertTrue(self.ns.Search.list.shown)
        self.script(box, "OnEnterPressed")
        self.near((self.W.view.x, self.W.view.y), self.zone("Ogrimmar"))
        self.assertFalse(self.ns.Search.list.shown)
        self.tick(0.1)
        self.assertTrue(self.ns.Search.ring.shown)
        self.tick(3)
        self.assertFalse(self.ns.Search.ring.shown)
        box.SetText(box, "zzz")
        self.script(box, "OnEnterPressed")
        self.assertFalse(self.ns.Search.list.shown)

    def test_find_me(self):
        self.start()
        self.open()
        self.assertTrue(self.ns.Search.me.enabled)
        self.look(300, 300, 3)
        self.script(self.ns.Search.me, "OnClick")
        self.near((self.W.view.x, self.W.view.y, self.W.view.scale), (*self.zone("Elwynn"), 12))


class MenuTest(wow.Game):
    def test_every_setting_has_its_control(self):
        self.start()
        keys = {c.key for c in self.ns.Menu.controls.values()}
        settings = set(re.findall(r"^\t(\w+) = ", wow.read("Core", "Settings.lua").split("local DEFAULTS = {")[1].split("\n}")[0], re.M))
        self.assertEqual(keys, settings | {"mapAddon"})

    def test_a_click_changes_it(self):
        self.start()
        self.open()
        M = self.ns.Menu
        M.Toggle()
        self.assertTrue(M.outside.shown)
        by = {(c.key, c.value): c for c in M.controls.values()}
        self.assertTrue(by["unexplored", "show"].checked)
        self.script(by["unexplored", "hide"], "OnClick")
        self.assertEqual(self.ns.Get("unexplored"), "hide")
        self.assertEqual((by["unexplored", "show"].checked, by["unexplored", "hide"].checked), (False, True))
        self.script(by["terrain", None], "OnClick")
        self.assertFalse(self.ns.Get("terrain"))
        self.script(by["scale", 0.8], "OnClick")
        self.assertEqual(self.W.frame.scale, 0.8)
        self.script(by["mapAddon", "other"], "OnClick")
        self.assertEqual(dict(self.T.override.items()), {})
        self.script(M.outside, "OnClick")
        self.assertFalse(M.outside.shown)
        M.Toggle()
        self.W.Close()                                              # (Escape hides the window)
        self.assertFalse(M.outside.shown)

    def test_texts_fit(self):
        for locale in ("enUS", "esES"):
            self.start("T.locale = '%s'" % locale)
            for c in self.ns.Menu.controls.values():
                self.assertLessEqual(c.text.GetTextWidth(c.text), c.width - 20, c.text.GetText(c.text))


if __name__ == "__main__":
    unittest.main()
