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
        spanish = dict(re.findall(r'^L\["(.*?)"\] = "(.*)"$', wow.read("Locales", "es.lua"), re.M))
        self.assertGreater(len(said), 20)
        # (and the ports and lands the docks' tips name, from the tables)
        named = set(re.findall(r'"([^"]+)"', wow.read("Data", "Points.lua"))) | {"Alliance", "Horde"}
        self.assertEqual(said - set(spanish), set())
        self.assertEqual(set(spanish) - said - named, set())
        docks = re.findall(r'\{ "(?:boat|zeppelin)", .*?, "(.*?)", "(.*?)", \d+ \}', wow.read("Data", "Points.lua"))
        same = {"Orgrimmar", "Unu'pe", "Kamagua", "Auberdine", "Valgarde", "Durotar", "Mulgore", "Teldrassil", "Feralas"}     # (in Spanish too)
        self.assertEqual({n for d in docks for n in d} - set(spanish) - same, set())
        for text, there in spanish.items():
            self.assertEqual(re.findall(r"%[\d.]*\w", text), re.findall(r"%[\d.]*\w", there), text)


class Settings(wow.Game):
    def test_defaults(self):
        self.start()
        self.assertEqual([self.ns.Get(k) for k in ("unexplored", "openAt", "terrain", "placeNames", "showLevels", "showCoords", "scale", "mapAddon")],
                         ["show", "player", True, False, True, True, 1, "openmap"])
        on = {k.key for k in self.ns.Townsfolk.KINDS.values() if self.ns.Get("folk_" + k.key)}
        self.assertEqual(on, {"innkeeper", "mailbox", "portal"})

    def test_damaged_saves_fall_back(self):
        self.start("""OpenMapDB = { unexplored = 5, openAt = "moon", terrain = "yes", scale = 0/0, mapAddon = {}, names = 3, old = 1 }
            OpenMapCharDB = { explored = { Elwynn = 7 }, window = { x = 0/0, y = "a", w = -5 }, last = { x = 1e9 }, full = "no" }""")
        self.assertEqual([self.ns.Get(k) for k in ("unexplored", "openAt", "terrain", "scale", "mapAddon")], ["show", "player", True, 1, "openmap"])
        self.do("T.units.player.x, T.units.player.y = 0, 0")
        self.open()
        self.assertEqual((self.W.frame.w, self.W.frame.h), (1200, 700))
        self.assertFalse(self.W.IsFull())

    def test_icons_keep_their_size_when_the_scale_changes(self):
        self.start("OpenMapDB = { iconSize = 0.75 }")               # (as 0.3.3 saved it)
        self.assertAlmostEqual(self.ns.Get("iconSize"), 1)
        self.start("OpenMapDB = { iconSize = 0.75, iconsFrom100 = true }")
        self.assertEqual(self.ns.Get("iconSize"), 0.75)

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
            self.assertEqual(self.ns.L["Find me"], "Mi posición")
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

    def test_no_player_in_an_instance(self):                        # (Northrend: test_northrend.py)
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

    def test_a_far_group_is_looked_for_where_it_was(self):
        self.start(self.GROUP)
        self.ns.Position.Group(True)
        before = self.T.selects
        found, _ = self.ns.Position.Group(True)
        self.assertEqual(set(found), {"raid%d" % i for i in range(1, 38)})
        self.assertLessEqual(self.T.selects - before, 3)            # (two continents, and the map put back)

    def test_scan(self):
        self.start()
        seen = []
        self.ns.Position.Scan(seen.append)
        for _ in range(10):
            self.tick()
            self.assertEqual(self.T.SelectedFile(), "Elwynn")
        self.assertEqual(seen, ["AzuremystIsle", "Barrens", "Durotar", "Ogrimmar", "Elwynn", "EversongWoods", "SilvermoonCity", "Stormwind", "Westfall", "Hellfire", "Dragonblight"])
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
        lands = set(self.ns.Lands)                                  # (Hyjal: one level, for show)
        self.assertEqual(levels, zones - cities | lands)
        for name, (low, high) in ((n, tuple(v.values())) for n, v in self.ns.Levels.items()):
            self.assertTrue(1 <= low <= high <= 80 and (low < high or name in lands), name)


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

    def test_a_quests_progress_selects_no_map(self):
        self.start("ERR_ZONE_EXPLORED = 'Discovered: %s'; ERR_ZONE_EXPLORED_XP = 'Discovered %s: %d experience gained'")
        self.open()
        for text, more in (("Wolf Meat: 3/8", 0), ("Discovered: Goldshire", 1), ("Discovered Goldshire: 80 experience gained", 1)):
            before = self.T.selects
            self.T.Fire("UI_INFO_MESSAGE", text)
            self.tick(1)
            self.assertEqual(self.T.selects, before + more, text)

    def test_a_zone_all_explored_isnt_read_again(self):
        self.start()
        self.do("T.explored.Elwynn = { %s }" % ", ".join("{ %s }" % k.replace(":", ",") for k in self.pieces("Elwynn")))
        self.open()
        self.tick(1)
        self.assertTrue(self.ns.Explored.All("Elwynn"))
        self.assertFalse(self.ns.Explored.All("Westfall"))
        before = self.T.selects
        self.T.Fire("ZONE_CHANGED")
        self.tick(1)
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
        for before in ("T.instance = 'pvp'; T.where = { file = 'WarsongGulch' }", "T.instance = true; T.where = { file = 'ScarletEnclave' }",
                       "T.where = { file = 'ScarletEnclave' }"):
            self.start(before)
            self.assertEqual(self.bound(), {}, before)
            self.g.OpenMap_Toggle()                 # (still OpenMap's if it couldn't be given back in combat)
            self.assertTrue(self.blizzard(), before)
            self.g.OpenMap_Toggle()
            self.assertFalse(self.blizzard())

    def test_the_key_follows_the_player(self):
        self.start()
        self.do("T.where = { file = 'ScarletEnclave' }")
        self.T.Fire("ZONE_CHANGED_NEW_AREA")
        self.assertEqual(self.bound(), {})
        for continent in (3, 4):
            self.do("T.where = { c = %d, z = 1 }" % continent)
            self.T.Fire("ZONE_CHANGED_NEW_AREA")
            self.assertEqual(self.bound(), {"M": "OPENMAP_TOGGLE"})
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

    def test_another_maps_addon_doesnt_get_the_key_unless_its_said_so(self):
        for addon in ("{ name = 'Mapster', title = 'Mapster' }", "{ name = 'NewMap', title = 'New Map', category = 'Map' }"):
            self.start("T.addons = { %s }" % addon)
            self.assertEqual((len(self.T.popups), self.bound()), (0, {"M": "OPENMAP_TOGGLE"}))
        self.ns.Set("mapAddon", "other")
        self.assertEqual(self.bound(), {})
        self.start("OpenMapDB = { mapAddon = 'other' }; " + self.MAPSTER)
        self.assertEqual((len(self.T.popups), self.bound()), (0, {}))
        self.ns.Set("mapAddon", "openmap")
        self.assertEqual(self.bound(), {"M": "OPENMAP_TOGGLE"})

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
        self.do("WorldMapFrame:Hide(); T.where = { file = 'ScarletEnclave' }; T.units.player.file = 'ScarletEnclave'; T.units.player.c = nil")
        self.T.Fire("PLAYER_ENTERING_WORLD")
        self.tick(2)
        self.assertFalse(self.ns.Units.arrow.shown)
        self.assertFalse(self.ns.Search.FindMe())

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

    def test_close_up_the_arrow_moves_in_every_frame(self):
        self.start()
        self.open()
        x, y = self.ns.Units.PlayerPlace()
        for following in (False, True):
            self.look(x, y, 60, 1)
            self.W.Follow(following)
            self.tick(0.5)
            steps = []
            for i in range(30):
                before = self.ns.Units.PlayerPlace()[0], self.W.view.x
                self.do("T.units.player.x = T.units.player.x + 0.0002")
                self.tick()
                steps.append([b - a for a, b in zip(before, (self.ns.Units.PlayerPlace()[0], self.W.view.x), strict=True)])
            arrow, view = zip(*steps, strict=True)
            self.assertGreater(min(arrow), 0)
            self.assertLess(max(view) * 60, 2)                       # (the map under it goes as smoothly: px)
            self.assertEqual(sum(view) > 0, following)

    def test_the_players_body(self):
        self.start('T.corpse = { file = "Elwynn", x = 0.4, y = 0.6, c = 2 }')
        self.open()
        mark = self.ns.Units.corpse
        self.assertTrue(mark.shown)
        sx, sy = self.W.view.ToScreen(self.W.view, *self.zone("Elwynn", 0.4, 0.6))
        self.near(self.place(mark), (sx, -sy))
        self.T.cursor = self.lua.table(sx, 900 - sy)
        self.tick()
        self.assertEqual(list(self.T.tooltip.values()), ["|cffff2020Corpse|r"])
        self.do("T.corpse = { file = 'Durotar', c = 1, cx = 0.6, cy = 0.45 }")       # (they've come far: the continent's map has it)
        self.tick(2.1)
        self.assertTrue(mark.shown)
        self.near((mark.x, mark.y), self.ns.Geometry.FromZone("Kalimdor", 0.6, 0.45))
        self.assertEqual(self.T.SelectedFile(), "Elwynn")
        self.do("T.corpse = nil")
        self.tick(2.1)
        self.assertFalse(mark.shown)

    def cursor(self, x, y):
        """over that spot of the map (the stand-in has the map's corner at the screen's)"""
        sx, sy = self.W.view.ToScreen(self.W.view, x, y)
        self.T.cursor = self.lua.table(sx, 900 - sy)
        self.tick(0.1)

    def test_the_zone_and_its_levels_are_at_the_top(self):
        self.start()
        self.open()
        I = self.ns.Info
        self.cursor(*self.zone("Elwynn", 0.421, 0.653))
        self.assertRegex(I.title.GetText(I.title), r"^Elwynn Forest \|cff[0-9a-f]{6}\(1-10\)\|r$")
        self.assertEqual((I.cursor.GetText(I.cursor), I.cursor.at.GetText(I.cursor.at)), ("Elwynn Forest", "42.1, 65.3"))
        self.assertEqual(I.player.at.GetText(I.player.at), "50.0, 50.0")
        self.ns.Set("showLevels", False)
        self.ns.Set("showCoords", False)
        self.tick(0.1)
        self.assertEqual(I.title.GetText(I.title), "Elwynn Forest")
        self.assertFalse(I.bar.shown)
        self.T.cursor = self.lua.table(5000, 5000)
        self.tick(0.1)
        self.assertEqual(I.title.GetText(I.title), "")

    def test_a_level_range_has_its_difficultys_colour(self):
        self.start()
        self.T.level = 5
        above = self.ns.Info.Levels("Barrens")
        self.T.level = 60
        self.assertNotEqual(above, self.ns.Info.Levels("Barrens"))
        self.assertEqual(self.ns.Info.Levels("Stormwind"), "")

    def test_the_path_at_the_top(self):
        """Cosmic > world > continent > zone, as far in as the map is; each goes there"""
        self.start()
        self.open()
        crumbs = lambda: [c.text.GetText(c.text) for c in self.ns.Info.crumbs.values() if c.shown]
        v = self.W.view
        self.look(*self.zone("Elwynn"), v.MinScale(v))
        self.assertEqual(crumbs(), ["Cosmic", "Azeroth"])
        self.look(*self.zone("Elwynn"), v.MinScale(v) * 3)
        self.assertEqual(crumbs(), ["Cosmic", "Azeroth", "Eastern Kingdoms"])
        self.look(*self.zone("Elwynn"), v.MinScale(v) * 8)
        self.assertEqual(crumbs(), ["Cosmic", "Azeroth", "Eastern Kingdoms", "Elwynn Forest"])
        for x in (375, 500, 625):
            self.look(x, 120, v.MinScale(v) * 3)
            self.assertEqual(crumbs(), ["Cosmic", "Azeroth", "Northrend"], x)
        self.look(*self.zone("Elwynn"), v.MinScale(v) * 8)
        self.script(self.ns.Info.crumbs[3], "OnClick")
        self.tick(2)
        self.assertEqual(crumbs(), ["Cosmic", "Azeroth", "Eastern Kingdoms"])
        self.script(self.ns.Info.crumbs[2], "OnClick")
        self.tick(2)
        self.assertEqual(crumbs(), ["Cosmic", "Azeroth"])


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
        self.assertFalse(self.ns.Search.list.shown)
        self.tick(1.5)
        self.near((self.W.view.x, self.W.view.y), self.zone("Ogrimmar"))
        self.assertTrue(self.ns.Search.ring.shown)
        self.tick(3)
        self.assertFalse(self.ns.Search.ring.shown)
        box.SetText(box, "zzz")
        self.script(box, "OnEnterPressed")
        self.assertFalse(self.ns.Search.list.shown)

    def test_find_me(self):
        self.start()
        self.open()
        self.look(300, 300, 3)
        self.assertTrue(self.ns.Search.FindMe())
        self.tick(2)
        self.near((self.W.view.x, self.W.view.y, self.W.view.scale), (*self.zone("Elwynn"), 12))


class WelcomeTest(wow.Game):
    """what's asked the first time"""
    HERE = "T.addons = { { name = 'OpenMap_Places', title = 'Places', enabled = true } }\n"

    def step(self):
        w = self.ns.Welcome
        return w.title.GetText(w.title)

    def rows(self):
        return {b.row.id: bool(b.checked) for b in self.ns.Welcome.boxes.values() if b.shown}

    def next(self):
        self.script(self.ns.Welcome.after, "OnClick")

    def test_it_comes_once_and_only_the_first_time(self):
        self.start(self.HERE)
        self.assertFalse(self.ns.Welcome.frame.shown)
        self.start(self.HERE, fresh=True)
        w = self.ns.Welcome
        self.assertTrue(w.frame.shown)
        self.script(w.skip, "OnClick")
        self.T.Fire("PLAYER_ENTERING_WORLD")
        self.assertFalse(w.frame.shown)
        self.assertIsNone(self.g.OpenMapDB.welcome.pending)
        self.g.SlashCmdList.OPENMAP("welcome")
        self.assertTrue(w.frame.shown)
        self.script(w.close, "OnClick")
        self.assertFalse(w.frame.shown)

    def test_it_waits_for_a_fights_end(self):
        self.start(self.HERE + "T.combat = true", fresh=True)
        self.assertFalse(self.ns.Welcome.frame.shown)
        self.do("T.combat = false")
        self.T.Fire("PLAYER_REGEN_ENABLED")
        self.assertTrue(self.ns.Welcome.frame.shown)

    def test_its_steps_have_what_it_would_be_anyway_ticked(self):
        self.start(self.HERE, fresh=True)
        w = self.ns.Welcome
        self.assertEqual(self.ns.Get("style"), "forever")
        seen = {}
        while w.frame.shown:
            seen[self.step()] = self.rows()
            self.next()
        self.assertEqual(list(seen), ["Welcome to OpenMap", "The map", "Buttons on the map", "Places", "NPCs", "More"])     # (no GatherMate)
        on = {title: {k for k, v in rows.items() if v} for title, rows in seen.items()}
        self.assertEqual(on["The map"], {"hoverHighlight", "showLevels", "showCoords", "terrain", "caves"})
        self.assertEqual(on["Buttons on the map"], {"railCorner.bottomright"})
        self.assertEqual(on["Places"], {"dungeonMap", "boats", "zeppelins", "folk_portal", "flightMasters"})
        self.assertEqual(on["NPCs"], {"folk_innkeeper", "folk_mailbox"})
        self.assertEqual(on["More"], {"openAt.player", "minimapButton"})
        self.assertEqual(self.errors(), [])

    def test_whats_ticked_is_set(self):
        self.start(self.HERE, fresh=True)
        w = self.ns.Welcome
        self.script(w.cards[2], "OnClick")
        self.assertEqual((self.ns.Get("style"), self.ns.Look.IsDark()), ("dark", True))      # (the welcome's own look with it)
        self.next()
        box = next(b for b in w.boxes.values() if b.shown and b.row.id == "placeNames")
        box.Click(box)
        self.assertTrue(self.ns.Get("placeNames"))
        self.next()
        box = next(b for b in w.boxes.values() if b.shown and b.row.id == "railCorner.topleft")
        box.Click(box)
        self.assertEqual({k for k, v in self.rows().items() if v}, {"railCorner.topleft"})
        self.assertTrue(w.little.shown)
        self.assertEqual(w.little.icons[1].points[1][1], "TOPLEFT")
        self.script(w.before, "OnClick")
        self.assertEqual((self.step(), bool(w.little.shown)), ("The map", False))
        self.assertTrue(self.rows()["placeNames"])


class UpdateTest(wow.Game):
    """word of a newer version, from other players'"""
    NOW = "T.version = '0.4.0'; T.released = '0.4.0'; T.guild = true\n"

    def hear(self, version, channel="GUILD", who="Someone"):
        self.T.Fire("CHAT_MSG_ADDON", "OpenMap", "V:" + version, channel, who)

    def said(self):
        return [t for t in self.T.chat.values() if "is out" in t]

    def test_its_said_once_and_the_settings_say_it_the_first_time(self):
        self.start(self.NOW)
        line, scroll = self.ns.Update.line, self.ns.Panel.scroll
        self.tick(9)                                                # (nothing's said on the way in)
        for version in ("0.3.9", "0.4.0", "x", "9999.1.1", "0.4.1|cff", "0.4.1"):
            self.hear(version)
            self.tick(1.2)
            self.assertEqual(len(self.said()), version == "0.4.1", version)
        self.hear("0.4.1", who="Another")
        self.tick(10)
        self.assertEqual(len(self.said()), 1)
        self.assertIn("version 0.4.1 is out (you have 0.4.0)", self.said()[0])
        tall = scroll.h
        self.ns.Panel.SetOpen(True)
        self.assertTrue(line.shown)
        self.assertLess(scroll.h, tall)
        self.assertEqual(line.text.GetText(line.text), "Version 0.4.1 is out, you have 0.4.0.")
        self.script(line, "OnClick")
        self.assertEqual(self.T.popups[1][1], "OPENMAP_UPDATE")
        self.ns.Panel.SetOpen(False)
        self.ns.Panel.SetOpen(True)
        self.assertEqual((bool(line.shown), scroll.h), (False, tall))

    def test_the_chats_link_opens_the_address(self):
        self.start(self.NOW)
        self.hear("0.4.1")
        self.tick(9)
        self.T.chatClick(None, "item:6948", "", "LeftButton")
        self.assertEqual(len(self.T.popups), 0)
        self.T.chatClick(None, re.search(r"\|H(.-?[^|]*)\|h", self.said()[0]).group(1), "", "LeftButton")
        self.assertEqual(len(self.T.popups), 1)

    def test_its_known_at_the_next_login_but_not_said_again_at_a_reload(self):
        saved = "OpenMapDB = { update = { version = '0.4.1', heard = T.now + 100 - %d, told = '0.4.1', seen = '0.4.1', left = T.now + 100 - %d } }"
        for ago, left, says in ((3600, 3600, 1), (3600, 10, 0), (40 * 86400, 3600, 0)):
            self.start(self.NOW + saved % (ago, left))
            self.tick(13)
            self.assertEqual(len(self.said()), says, (ago, left))
            self.ns.Panel.SetOpen(True)
            self.assertEqual(bool(self.ns.Update.line.shown), bool(says))
        self.start(self.NOW.replace("0.4.0", "0.4.1") + saved % (3600, 3600))        # (they've updated)
        self.tick(13)
        self.assertEqual(self.said(), [])

    def test_they_tell_each_other(self):
        self.start(self.NOW)
        self.tick(13)
        mine = "GUILD OpenMap V:0.4.0"
        self.assertEqual(list(self.T.sent.values()), [mine])
        self.hear("0.3.9")
        self.tick(7)
        self.assertEqual(len(self.T.sent), 1)                       # (it's only just said it)
        self.tick(60)
        self.hear("0.3.9")
        self.hear("0.4.0", who="Another")                           # (somebody else has answered)
        self.tick(7)
        self.assertEqual(len(self.T.sent), 1)
        self.tick(60)
        self.hear("0.3.9")
        self.tick(7)
        self.assertEqual(list(self.T.sent.values()), [mine, mine])

    def test_one_thats_being_tried_isnt_told_of(self):
        self.start("T.version = '0.4.1'; T.guild = true")
        self.tick(13)
        self.hear("0.4.0")
        self.tick(10)
        self.assertEqual(list(self.T.sent.values()), ["GUILD OpenMap V:0.0.0"])      # (it asks, no more)
        self.hear("0.4.2")
        self.tick(1.2)
        self.assertEqual(len(self.said()), 1)


class PanelTest(wow.Game):
    """the menu, as upstream's Map/Panel.lua"""
    def begin(self, before=""):
        self.start(before)
        self.open()
        self.P = self.ns.Panel
        self.P.SetOpen(True)

    def rows(self, tab):
        self.script(next(b for b in self.P.tabs.values() if b.key == tab), "OnClick")
        return {b.row.id: b for b in self.P.boxes.values() if b.shown}

    def sliders(self):
        return {s.key for s in self.P.sliderRows.values() if s.shown}

    def test_the_quests_name_says_whose_they_are(self):
        self.begin()
        def name():
            return self.rows("show")["questie"].row[1]
        self.assertEqual(name(), "Quests")
        self.assertTrue(self.ns.Get("questie"))                    # (marked without having to ask)
        self.do("T.addons = { { name = 'Questie-335', title = 'Questie', loaded = true } }; T.loaded = { ['Questie-335'] = true }")
        self.rows("look")
        self.assertEqual(name(), "Questie's quests")

    def test_its_tabs_have_upstreams_rows(self):
        self.begin()
        self.do("T.addons = { { name = 'OpenMap_Places', title = 'Places', enabled = true } }")
        places = ["dungeonMap", "boats", "zeppelins", "folk_portal", "flightMasters", "strongholds", "folk_spirit", "folk_rare"]
        self.assertEqual(list(self.rows("show")), places + ["playerArrow", "group", "questLog", "questie"])
        self.assertFalse(set(places) & set(self.rows("people")))
        self.assertLessEqual({"unexplored.dark", "unexplored.hide", "showLevels", "showCoords", "terrain", "placeNames",
                              "style.forever", "style.dark", "fadeMoving"}, set(self.rows("look")))
        self.assertEqual(self.sliders(), set())
        self.assertEqual(self.rows("sizes"), {})
        self.assertEqual(self.sliders(), {"closest", "iconSize", "scale", "arrowSize", "questText", "railSize", "menuSize"})
        self.assertLessEqual({"openAt.player", "openAt.last", "locked", "mapAddon.openmap", "mapAddon.other"}, set(self.rows("more")))
        self.assertEqual(self.sliders(), set())

    def test_every_setting_is_in_it(self):
        self.begin()
        self.do('T.addons = { { name = "Questie-335", title = "Questie" } }')
        ids = {i.split(".")[0] for tab in ("show", "look", "sizes", "more") for i in self.rows(tab)} | {s.key for s in self.P.sliderRows.values()}
        settings = set(re.findall(r"^\t(\w+) = ", wow.read("Core", "Settings.lua").split("local DEFAULTS = {")[1].split("\n}")[0], re.M))
        self.assertEqual(ids, settings | {"folk_spirit"})

    def test_a_box_changes_its_setting(self):
        self.begin()
        self.rows("look")["unexplored.hide"].Click(self.rows("look")["unexplored.hide"])
        self.assertEqual(self.ns.Get("unexplored"), "hide")
        box = self.rows("look")
        self.assertEqual((box["unexplored.dark"].checked, box["unexplored.hide"].checked), (False, True))
        box["unexplored.hide"].Click(box["unexplored.hide"])
        self.assertEqual(self.ns.Get("unexplored"), "show")
        box = self.rows("more")["mapAddon.other"]
        box.Click(box)
        self.assertEqual(dict(self.T.override.items()), {})

    def test_sliders(self):
        self.begin()
        self.rows("sizes")
        row = {s.key: s for s in self.P.sliderRows.values()}
        row["scale"].slider.SetValue(row["scale"].slider, 0.8001)
        self.assertEqual((self.ns.Get("scale"), self.W.frame.scale), (0.8, 0.8))
        self.assertEqual(row["scale"].value.GetText(row["scale"].value), "80%")
        self.script(self.P.defaults, "OnClick")
        self.assertEqual((self.ns.Get("scale"), row["scale"].slider.value), (1, 1))

    def buttons(self):
        return {b.entry.id: b for b in self.P.rail.buttons.values() if b.shown}

    def test_three_buttons_over_the_maps_own_and_the_arrow_folds_them(self):
        self.begin()
        self.assertEqual(list(self.buttons()), ["find", "questLog", "fadeMoving"])
        self.script(self.P.rail.arrow, "OnClick")
        self.assertEqual(self.buttons(), {})
        self.W.Close()
        self.W.Open()
        self.assertEqual(self.buttons(), {})
        self.assertTrue(self.P.rail.arrow.shown and self.P.rail.main.shown)
        self.script(self.P.rail.arrow, "OnClick")
        self.assertEqual(len(self.buttons()), 3)

    def test_the_maps_buttons_go_to_any_corner_at_any_size(self):
        self.begin()
        rail = self.P.rail
        points = lambda b: list(b.points[1].values())
        self.assertEqual(points(rail.hold)[0], "BOTTOMRIGHT")
        for corner in ("topright", "topleft", "bottomleft", "bottomright"):
            box = self.rows("look")["railCorner." + corner]
            box.Click(box)
            self.assertEqual((points(rail.hold)[0], len(rail.hold.points)), (corner.upper(), 1))
            top = "top" in corner
            self.assertEqual([p if isinstance(p, str) else None for p in points(rail.arrow)][:3:2], ["TOP", "BOTTOM"] if top else ["BOTTOM", "TOP"])
            self.assertIn("Arrow-Up" if top else "Arrow-Down", rail.arrow.icon.file)
        self.ns.Set("railSize", 1.5)
        self.assertEqual(rail.hold.scale, 1.5)
        self.assertEqual(points(rail.hold)[3] * 1.5, -6)
        self.ns.Set("railCorner", "middle")
        self.assertEqual(self.ns.Get("railCorner"), "bottomright")

    def test_the_maps_buttons_turn_their_setting_on_and_off(self):
        self.begin()
        for key in ("questLog", "fadeMoving"):
            first = self.ns.Get(key)
            for want in (not first, first):
                self.script(self.buttons()[key], "OnClick", "LeftButton")
                self.assertEqual(self.ns.Get(key), want)
                self.assertEqual(self.buttons()[key].state, "on" if want else "off")
                self.assertIn("On: click to turn it off" if want else "Off: click to turn it on", list(self.T.tooltip.values()))
            self.script(self.buttons()[key], "OnClick", "RightButton")
            self.assertEqual(self.ns.Get(key), first)

    def test_it_is_always_the_same_size(self):
        self.begin("T.addons = { { name = 'Questie-335', title = 'Questie' } }")
        size = self.P.menu.w, self.P.menu.h
        for tab in ("show", "people", "look", "sizes", "more"):
            self.rows(tab)
            self.assertEqual((self.P.menu.w, self.P.menu.h), size)
            self.assertTrue(self.P.scroll.bar.shown == (self.P.scroll.body.h > self.P.scroll.h + 1))
        self.ns.Set("menuSize", 0.8)
        self.assertEqual((self.P.menu.scale, self.P.menu.w), (0.8, size[0]))

    def test_it_needs_no_map(self):
        self.start()
        self.P = self.ns.Panel
        self.P.SetOpen(True)
        for tab in ("show", "people", "look", "sizes", "more"):
            for i in list(self.rows(tab)):
                self.rows(tab)[i].Click(self.rows(tab)[i])
        self.assertEqual(self.errors(), [])
        self.assertFalse(self.W.IsOpen())
        self.assertTrue(self.P.menu.shown)
        self.script(self.P.place, "OnClick")
        self.open()
        self.assertEqual(self.errors(), [])

    def test_the_ways_to_it(self):
        self.begin()
        self.script(self.P.rail.main, "OnClick", "LeftButton")
        self.assertFalse(self.P.menu.shown)
        self.assertIsNone(self.P.rail.main.state)
        self.script(self.P.rail.main, "OnClick", "LeftButton")
        self.assertEqual((bool(self.P.menu.shown), self.P.rail.main.state), (True, "on"))
        self.P.menu.Hide(self.P.menu)                               # (Escape)
        self.assertIsNone(self.P.rail.main.state)
        self.assertIn("OpenMapMenu", list(self.g.UISpecialFrames.values()))
        self.W.Close()
        button = self.g.OpenMapMinimapButton
        self.script(button, "OnClick", "LeftButton")
        self.assertTrue(self.P.menu.shown)
        self.script(button, "OnClick", "LeftButton")
        self.assertFalse(self.P.menu.shown)
        page, = self.T.categories.values()
        self.assertEqual(page.name, "OpenMap")
        self.g.InterfaceOptionsFrame.shown = self.g.GameMenuFrame.shown = True
        self.script(page.open, "OnClick")
        self.assertTrue(self.P.menu.shown)
        self.assertFalse(self.g.InterfaceOptionsFrame.shown or self.g.GameMenuFrame.shown)

    def test_the_minimaps_button_goes_round_it_and_away(self):
        self.start()
        b = self.g.OpenMapMinimapButton
        self.T.cursor[1], self.T.cursor[2] = 1500, 900              # (right over its middle)
        self.script(b, "OnDragStart")
        self.T.Tick()
        self.script(b, "OnDragStop")
        self.near(list(b.point.values())[3:], (0, 80))
        self.do("function GetMinimapShape() return 'SQUARE' end")
        self.T.cursor[1], self.T.cursor[2] = 1600, 850
        self.script(b, "OnDragStart")
        self.T.Tick()
        self.near(list(b.point.values())[3:], (80, 40))
        self.ns.Set("minimapButton", False)
        self.assertFalse(b.shown)
        self.assertEqual(self.errors(), [])

    def test_damaged_saves(self):
        self.begin("OpenMapDB = { menu = { favorites = { 5 }, place = { 0/0, 'x' }, tab = 7, list = 3 }, minimap = { angle = 'x' } }")
        self.assertEqual(list(self.P.menu.point.values())[0], "CENTER")
        self.assertIsNone(self.g.OpenMapDB.menu.favorites)
        self.assertTrue(self.rows("show"))

    def test_find_me_follows_with_the_right_button(self):
        self.begin()
        find = self.buttons()["find"]
        self.script(find, "OnClick", "RightButton")
        self.tick(1)
        self.do("T.units.player.x = 0.7")
        self.tick(0.5)
        self.near((self.W.view.x, self.W.view.y), self.zone("Elwynn", 0.7, 0.5), 0.2)
        self.T.down = True
        self.script(self.W.area, "OnMouseDown", "LeftButton")
        self.T.cursor[1] = 200
        self.tick(0.1)
        self.assertFalse(self.W.following)

    def test_texts_fit(self):
        for locale in ("enUS", "esES"):
            self.begin("T.locale = '%s'; T.addons = { { name = 'Questie-335', title = 'Questie' } }" % locale)
            for tab in self.P.tabs.values():
                self.assertLess(tab.text.GetStringWidth(tab.text), tab.w - 36, tab.text.GetText(tab.text))
            for s in self.P.sliderRows.values():
                self.assertLess(s.label.GetStringWidth(s.label), s.w - 80, s.label.GetText(s.label))


class QuestList(wow.Game):
    LOG = """T.quests = { { "Elwynn Forest", header = true }, { "Wolves Across the Border", level = 5, id = 33, goals = { { "Tough Wolf Meat: 3/8" }, { "Seen", 1 } },
            asked = "Bring meat.", story = "I hate wolves!", money = 250, xp = 90, choices = { { "Boots", "x", 1 }, { "Gloves", "x", 1 } }, given = { { "Bread", "x", 5 } } },
        { "Report to Gryan", level = 10, id = 109, complete = 1 }, { "Westfall", header = true, collapsed = true }, { "Red Bandanas", level = 15, id = 153 } }"""

    def shown(self):
        return [r.text.GetText(r.text) for r in self.ns.Quests.rows.values() if r.shown]

    def test_beside_the_map(self):
        self.start(self.LOG)
        self.open()
        got = self.shown()
        self.assertEqual(len(got), 6)
        self.assertEqual((got[0], got[5]), ("Elwynn Forest", "Westfall"))
        self.assertIn("[5] Wolves Across the Border", got[1])
        self.assertEqual(got[2:4], ["- 3/8 Tough Wolf Meat", "- Seen"])
        self.assertEqual(self.ns.Quests.rows[5].tag.text_, "(Complete)")
        w = self.W.view.w
        self.ns.Set("questLog", False)
        self.assertGreater(self.W.view.w, w + 200)
        self.assertFalse(self.ns.Quests.panel.shown)

    def test_a_quests_page(self):
        self.start(self.LOG)
        self.do("T.entry = 5")
        self.open()
        quests = self.ns.Quests
        self.script(quests.rows[2], "OnClick", "LeftButton")
        self.assertTrue(quests.page.shown)
        self.assertFalse(quests.list.shown)
        said = [t.text_ for t in quests.texts.values() if t.shown]
        for text in ("Wolves Across the Border", "Bring meat.", "Level 5  \u2022  Elwynn Forest", "\u2022 3/8 Tough Wolf Meat", "\u2022 Seen (Complete)", "I hate wolves!", "0g 2s 50c", "Experience:"):
            self.assertIn(text, said)
        self.assertEqual([b.name.text_ for b in quests["items"].values() if b.shown], ["Boots", "Gloves", "Bread"])
        self.assertEqual(self.T.entry, 5)                           # (the game's own log is as it was)
        self.assertEqual([t.text_ for t in quests.texts.values() if t.font[1] == "Fonts\\MORPHEUS.TTF"], ["Wolves Across the Border", "Description", "Rewards"])
        self.assertEqual((quests.xp.shown, quests.xp.text_), (True, "90"))
        self.script(quests["items"][2], "OnEnter")
        self.assertEqual(list(self.T.tooltip.values()), ["choice:2"])
        self.script(quests.track, "OnClick")
        self.assertEqual(dict(self.T.watched), {33: 1})
        self.script(quests.back, "OnClick")
        self.assertEqual((quests.page.shown, quests.list.shown, len(self.shown())), (False, True, 6))

    def test_a_quest_is_shared_tracked_or_abandoned_on_its_page(self):
        self.start(self.LOG + " T.quests[2].pushable = true; T.entry = 5")
        self.open()
        quests = self.ns.Quests
        self.script(quests.rows[2], "OnClick", "LeftButton")
        self.assertFalse(quests.share.enabled)                      # (there's nobody to share it with)
        self.do("T.units.party1 = { name = 'Bo', class = 'MAGE' }; T.Fire('PARTY_MEMBERS_CHANGED')")
        self.tick()
        self.assertTrue(quests.share.enabled)
        quests.share.Click(quests.share)
        self.assertEqual(list(self.T.shared.values()), [33])
        quests.abandon.Click(quests.abandon)
        self.assertEqual([list(p.values()) for p in self.T.popups.values()], [["ABANDON_QUEST", "Wolves Across the Border"]])
        quests.track.Click(quests.track)
        self.assertEqual((dict(self.T.watched), quests.track.text_), ({33: 1}, "Untrack"))
        self.assertEqual(self.T.entry, 5)

    def test_a_right_click_on_the_list_offers_the_same(self):
        self.start(self.LOG)
        self.open()
        quests = self.ns.Quests
        self.script(quests.rows[1], "OnClick", "RightButton")       # (a zone has none)
        self.assertFalse(quests.menu.shown)
        self.script(quests.rows[2], "OnClick", "RightButton")
        rows = [r for r in quests.menu.rows.values() if r.shown]
        self.assertEqual([r.text.text_ for r in rows], ["Share", "Track", "Abandon"])
        self.script(rows[0], "OnClick")
        self.assertEqual((len(self.T.shared), quests.menu.shown), (0, True))
        self.script(rows[1], "OnClick")
        self.assertEqual((dict(self.T.watched), quests.menu.shown, quests.away.shown), ({33: 1}, False, False))
        self.script(quests.rows[2], "OnClick", "RightButton")
        self.script(rows[2], "OnClick")
        self.assertEqual(self.T.popups[1][1], "ABANDON_QUEST")
        self.script(quests.rows[2], "OnClick", "RightButton")
        self.script(quests.away, "OnClick")                         # (a click anywhere else)
        self.assertFalse(quests.menu.shown)
        self.assertTrue(quests.list.shown)

    def test_its_the_quest_pointed_at_though_the_log_has_changed_since(self):
        self.start(self.LOG + " T.quests[4].collapsed = nil")
        self.open()
        quests = self.ns.Quests
        row = next(r for r in quests.rows.values() if r.shown and "Red Bandanas" in (r.text.text_ or ""))
        self.script(row, "OnClick", "RightButton")
        self.do("table.remove(T.quests, 2)")                        # (one before it is handed in, with the menu open)
        menu = [r for r in quests.menu.rows.values() if r.shown]
        self.script(menu[2], "OnClick")
        self.assertEqual(self.T.popups[1][2], "Red Bandanas")
        self.do("table.remove(T.quests, 1)")                        # (and now with its row not written again yet)
        row = next(r for r in quests.rows.values() if r.shown and "Red Bandanas" in (r.text.text_ or ""))
        self.script(row.box, "OnClick")
        self.assertEqual(dict(self.T.watched), {153: 1})
        row = next(r for r in quests.rows.values() if r.shown and "Red Bandanas" in (r.text.text_ or ""))
        self.do("table.remove(T.quests, #T.quests)")                # (gone: nothing's done to another)
        self.script(row, "OnClick", "RightButton")
        self.script(row.box, "OnClick")
        self.assertEqual((dict(self.T.watched), quests.menu.shown), ({153: 1}, False))

    def test_a_pages_bar_is_there_only_with_more_to_read(self):
        self.start(self.LOG)
        self.open()
        quests = self.ns.Quests
        self.script(quests.rows[2], "OnClick", "LeftButton")
        wide = quests.texts[1].w
        self.assertFalse(quests.page.bar.shown)
        self.do("T.quests[2].story = string.rep('wolves ', 900)")
        self.script(quests.back, "OnClick")
        self.script(quests.rows[5], "OnClick", "LeftButton")
        self.script(quests.back, "OnClick")
        self.script(quests.rows[2], "OnClick", "LeftButton")
        self.assertTrue(quests.page.bar.shown)
        self.assertEqual(quests.texts[1].w, wide)

    def test_a_page_goes_with_its_quest(self):
        self.start(self.LOG)
        self.open()
        self.script(self.ns.Quests.rows[2], "OnClick", "LeftButton")
        self.do("table.remove(T.quests, 2); T.Fire('QUEST_LOG_UPDATE')")
        self.tick()
        self.assertFalse(self.ns.Quests.page.shown)
        self.assertTrue(self.ns.Quests.list.shown)

    def test_headers_fold_and_shift_tracks(self):
        self.start(self.LOG)
        self.open()
        self.script(self.ns.Quests.rows[6], "OnClick", "LeftButton")
        self.assertIn("Red Bandanas", self.shown()[-1])
        self.T.shift = True
        self.script(self.ns.Quests.rows[2], "OnClick", "LeftButton")
        self.assertEqual(dict(self.T.watched), {33: 1})
        self.script(self.ns.Quests.rows[2], "OnClick", "LeftButton")
        self.assertEqual(dict(self.T.watched), {})

    def test_a_box_tracks_a_quest(self):
        self.start(self.LOG)
        self.open()
        self.script(self.ns.Quests.rows[2].box, "OnClick")
        self.assertEqual(dict(self.T.watched), {33: 1})
        self.assertTrue(self.ns.Quests.list.shown)

    def test_the_search(self):
        self.start(self.LOG)
        self.open()
        find = self.ns.Quests.find
        for words, left in (("wolf", ["Elwynn Forest", "[5] Wolves Across the Border", "- 3/8 Tough Wolf Meat", "- Seen"]),
                            ("GRYAN", ["Elwynn Forest", "[10] Report to Gryan"]), ("nothing", [])):
            find.SetText(find, words)
            self.tick()
            self.assertEqual(self.shown(), left)
        self.assertTrue(self.ns.Quests.empty.shown)
        self.script(find, "OnEscapePressed")
        self.tick()
        self.assertEqual(len(self.shown()), 6)

    def test_its_letters_grow(self):
        self.start(self.LOG)
        self.open()
        row = self.ns.Quests.rows[2]
        size, high = row.text.font[2], row.h
        self.ns.Set("questText", 1.6)
        self.tick()
        self.assertEqual(row.text.font[2], int(size * 1.6 + 0.5))
        self.assertGreater(row.h, high)

    def test_the_list_is_as_tall_as_the_window(self):
        self.start(self.LOG)
        self.open()
        self.assertGreater(self.ns.Quests.list.h, 600)

    def test_a_burst_of_events_fills_it_once(self):
        self.start(self.LOG)
        self.ns.Set("questie", False)                               # (Goals.lua reads the log too: its own test's below)
        self.open()
        self.tick(2)
        self.do("local f = GetNumQuestLogEntries; T.reads = 0; function GetNumQuestLogEntries() T.reads = T.reads + 1; return f() end")
        for _ in range(20):
            self.T.Fire("QUEST_LOG_UPDATE")
        self.tick()
        self.assertEqual(self.T.reads, 1)

    def test_an_empty_log(self):
        self.start()
        self.open()
        self.assertTrue(self.ns.Quests.empty.shown)

    def test_a_small_window_gives_the_map_the_room(self):
        self.start("OpenMapCharDB = { window = { x = 0, y = 0, w = 700, h = 500 } }")
        self.open()
        self.assertFalse(self.ns.Quests.panel.shown)
        self.assertEqual(self.W.view.w, 684)


class QuestieIcons(wow.Game):
    """Questie's own list of its icons, drawn on this map; none of its frames are touched"""
    SETUP = r"""
        T.addons = { { name = "Questie-335", title = "Questie" } }
        QuestieCompat = { HBDPins = { worldmapPins = {} }, SetupTooltip = function() return GameTooltip end, UiMapData = {
            [1429] = { 3470, 2314, 1535, -7939, instance = 0 }, [1411] = { 5287, 3525, -1962, 1808, instance = 1 }, [113] = { 100, 100, 0, 0, instance = 571 },
            [461] = { 1350, 900, -3641, 0, instance = 1 } } }
        Questie = { db = { profile = { enabled = true, enableMapIcons = true, globalScale = 1 } } }
        T.tips = {}
        QuestieLoader = { ImportModule = function(_, name) return name == "MapIconTooltip" and
            { ShowOnTooltip = function(icon, tip, owner, icons) T.tips[#T.tips + 1] = { icon, tip, owner, #icons } end } or {} end }
        function T.Icon(map, x, y, data, more)
            local d = QuestieCompat.UiMapData[map]
            local f = CreateFrame("Button", nil, UIParent)
            f.texture = f:CreateTexture()
            f.texture.file, f.texture.r, f.texture.g, f.texture.b, f.texture.a = "Interface\\Icons\\" .. data.Type, 1, 1, 1, 1
            f.overlayTexture = f:CreateTexture()
            f.overlayTexture.shown = false
            f.data = data
            f:SetScript("OnLeave", function() T.left = f end)
            f:SetScript("OnClick", function(_, b) T.clicked = b end)
            for k, v in pairs(more or {}) do f[k] = v end
            QuestieCompat.HBDPins.worldmapPins[f] = { instanceID = d.instance, uiMapID = map, x = d[3] - d[1] * x, y = d[4] - d[2] * y, worldMapShowFlag = 2 }
            return f
        end
    """

    def begin(self, pins, scale=12):
        self.start(self.SETUP)
        self.do(pins)
        self.open()
        self.look(*self.zone("Elwynn"), scale, 2)

    def drawn(self):
        return sorted(b.texture.file.rsplit("\\", 1)[1] for b in self.ns.Questie.pins.values() if b.shown)

    def test_a_quests_tint_doesnt_darken_its_icons(self):
        self.begin('T.a = T.Icon(1429, 0.4, 0.6, { Type = "monster", Id = 5 }); T.a.texture.r, T.a.texture.g = 0.1, 0.4')
        pin = next(b for b in self.ns.Questie.pins.values() if b.shown)
        self.assertEqual(list(pin.texture.colour.values())[:3], [1, 1, 1])

    def test_where_questie_says(self):
        self.begin('T.a = T.Icon(1429, 0.4, 0.6, { Type = "available", Id = 5 })')
        pin = next(b for b in self.ns.Questie.pins.values() if b.shown)
        sx, sy = self.W.view.ToScreen(self.W.view, *self.zone("Elwynn", 0.4, 0.6))
        self.near(list(pin.point.values())[3:], (sx, -sy))
        self.assertTrue(self.do("return T.a.parent == UIParent"))

    def test_only_what_questie_shows(self):
        self.begin("""T.Icon(1429, 0.4, 0.6, { Type = "available" }); T.Icon(1429, 0.5, 0.6, { Type = "gone" }, { hidden = true })
            T.faded = T.Icon(1429, 0.5, 0.5, { Type = "faded" }); T.faded.texture.a = 0
            T.Icon(113, 0.5, 0.5, { Type = "northrend" }); T.Icon(1411, 0.5, 0.5, { Type = "durotar" })""")
        self.assertEqual(self.drawn(), ["available"])
        self.do("Questie.db.profile.enableMapIcons = false")
        self.tick(2)
        self.assertEqual(self.drawn(), [])
        self.do("Questie.db.profile.enableMapIcons = true")
        self.tick(2)
        self.ns.Set("questie", False)
        self.tick(0.1)
        self.assertEqual(self.drawn(), [])

    def test_none_from_far_out(self):
        self.begin('T.Icon(1429, 0.4, 0.6, { Type = "available" })', 0)
        self.assertEqual(self.drawn(), [])

    def test_a_starting_areas_own_map(self):
        """Questie has maps of its own for these, inside the zone's"""
        self.begin('T.Icon(461, 0.5, 0.5, { Type = "cactus" })')
        mx, my = (-1962 - (-3641 - 675)) / 5287, (1808 + 450) / 3525
        self.look(*self.zone("Durotar", mx, my), 12, 2)
        self.assertEqual(self.drawn(), ["cactus"])
        pin = next(b for b in self.ns.Questie.pins.values() if b.shown)
        self.near(list(pin.point.values())[3:], (self.W.view.w / 2, -self.W.view.h / 2), 0.5)

    def pin(self):
        return next(b for b in self.ns.Questie.pins.values() if b.shown)

    def test_they_stay_over_a_raised_window(self):
        self.begin('T.Icon(1429, 0.4, 0.6, { Type = "one" })')
        self.W.frame.SetFrameLevel(self.W.frame, 60)
        self.W.Redraw()
        self.tick(0.1)
        self.assertGreater(self.pin().level, max(t.parent.level for t in self.textures("\\Media\\")))

    PEOPLE = """QuestieLoader = { ImportModule = function(_, name) return name == "QuestieMap" and
            { manualFrames = { Mailbox = { { "Box" } }, ["Flight Master"] = { { "Flyer" } }, instanceRaid = { { "Way" } }, [171] = { { "Brewer" } } } } or {} end }
        for i, name in ipairs({ "Box", "Flyer", "Way", "Brewer" }) do
            local f = T.Icon(1429, 0.3 + i / 10, 0.6, { Type = "manual", Id = 5 })
            f.name, f.texture.file = name, name
        end"""

    def people(self):
        self.tick(2)
        return sorted(p.texture.file for p in self.ns.Questie.pins.values() if p.shown)

    def test_its_people_are_shown_once(self):
        """those picked in its own menu, but what this map marks itself"""
        self.begin(self.PEOPLE)
        self.assertEqual(self.people(), [])                         # (off to begin with)
        self.ns.Set("questiePlaces", True)
        self.assertEqual(self.people(), ["Box", "Brewer"])
        self.ns.Set("flightMasters", False)
        self.assertEqual(self.people(), ["Box", "Brewer", "Flyer"])
        self.ns.Set("questie", False)                               # (its quests are another option)
        self.assertEqual(self.people(), ["Box", "Brewer", "Flyer"])
        self.ns.Set("questiePlaces", False)
        self.assertEqual(self.people(), [])

    def test_its_people_are_ours_where_weve_them(self):
        self.start(self.SETUP)
        self.do(self.PEOPLE + """
            T.addons[2] = { name = 'OpenMap_Places', asleep = true, Load = function() OpenMap_Places = { mailbox = { { 730, 469 } } } end }""")
        self.ns.Set("folk_mailbox", True)
        self.ns.Set("questiePlaces", True)
        self.open()
        self.look(*self.zone("Elwynn"), 12, 2)
        self.assertEqual(self.people(), ["Brewer"])

    def test_the_mark_of_a_quest_a_thing_starts(self):
        self.begin('T.a = T.Icon(1429, 0.4, 0.6, { Type = "available" }); local b = T.a:CreateTexture(); b:SetTexture("quest"); T.a.texture.questBadge = b')
        self.assertEqual(self.pin().texture.file, "quest")
        self.do("T.a.texture.questBadge = nil")
        self.W.Redraw()
        self.tick(0.1)
        self.assertEqual(self.pin().texture.file, "Interface\\Icons\\available")

    def test_the_icon_entered_is_the_one_left(self):
        self.begin('T.a = T.Icon(1429, 0.4, 0.6, { Type = "one" })')
        self.script(self.pin(), "OnEnter")
        self.do("QuestieCompat.HBDPins.worldmapPins[T.a] = nil; T.b = T.Icon(1429, 0.4, 0.6, { Type = 'two' })")
        self.tick(2)
        self.assertTrue(self.do("return T.left == T.a"))
        self.do("T.left = nil")
        self.script(self.pin(), "OnLeave")
        self.assertIsNone(self.T.left)

    def test_a_vendors_number_is_no_quests(self):
        self.start(self.SETUP)
        self.do('T.Icon(1411, 0.2, 0.3, { Type = "manual", Id = 33 })')
        self.open()
        x = self.W.view.x
        self.ns.Questie.GoTo(33)
        self.tick(1)
        self.assertEqual(self.W.view.x, x)

    def test_its_paths_are_no_icons(self):
        self.begin('T.Icon(1429, 0.4, 0.6, { Type = "path" }, { type = "line" })')
        self.assertEqual(self.drawn(), [])

    def test_only_zones_if_it_or_the_icon_says_so(self):
        self.begin('T.a = T.Icon(1429, 0.4, 0.6, { Type = "all" }); T.b = T.Icon(1429, 0.4, 0.5, { Type = "zone" }); QuestieCompat.HBDPins.worldmapPins[T.b].worldMapShowFlag = -1')
        v = self.W.view
        self.assertEqual(self.drawn(), ["all", "zone"])
        self.look(*self.zone("Elwynn"), v.MinScale(v) * 4)
        self.assertEqual(self.drawn(), ["all"])
        self.do("Questie.db.profile.hideIconsOnContinents = true")
        self.look(*self.zone("Elwynn"), v.MinScale(v) * 3.9)
        self.assertEqual(self.drawn(), [])

    def test_new_and_finished_ones(self):
        self.begin('T.a = T.Icon(1429, 0.4, 0.6, { Type = "one" })')
        self.do('T.Icon(1429, 0.5, 0.6, { Type = "two" })')
        self.tick(2)
        self.assertEqual(self.drawn(), ["one", "two"])
        self.do("QuestieCompat.HBDPins.worldmapPins[T.a] = nil")
        self.tick(2)
        self.assertEqual(self.drawn(), ["two"])

    def test_questies_own_tooltip_and_clicks(self):
        self.begin('T.a = T.Icon(1429, 0.4, 0.6, { Type = "one", Id = 5 }); T.b = T.Icon(1429, 0.401, 0.6, { Type = "two" })')
        pin = next(b for b in self.ns.Questie.pins.values() if b.shown)
        self.script(pin, "OnEnter")
        self.assertEqual(self.T.tips[1][4], 2)
        self.assertTrue(self.do("return T.tips[1][2] == GameTooltip"))
        self.script(pin, "OnLeave")
        self.assertIsNotNone(self.T.left)
        self.script(pin, "OnClick", "LeftButton")
        self.assertEqual(self.T.clicked, "LeftButton")
        was = self.W.view.scale
        self.script(pin, "OnClick", "RightButton")
        self.tick(2)
        self.assertLess(self.W.view.scale, was)

    def test_a_questie_that_changed_does_no_harm(self):
        self.begin('T.a = T.Icon(1429, 0.4, 0.6, { Type = "one", Name = "Marshal" }); QuestieLoader = nil')
        pin = next(b for b in self.ns.Questie.pins.values() if b.shown)
        self.script(pin, "OnEnter")
        self.assertEqual(list(self.T.tooltip.values()), ["Marshal"])
        for broken in ("QuestieCompat.HBDPins = 5", "QuestieCompat = nil", "Questie = nil"):
            self.do(broken)
            self.tick(2)
            self.assertEqual(self.drawn(), [])

    def test_a_quest_in_the_log_goes_to_its_icons(self):
        self.start(self.SETUP + QuestList.LOG)
        self.do('T.Icon(1411, 0.2, 0.3, { Type = "kill", Id = 33 })')
        self.open()
        self.script(self.ns.Quests.rows[2], "OnClick", "LeftButton")
        self.tick(2)
        self.near((self.W.view.x, self.W.view.y), self.zone("Durotar", 0.2, 0.3), 0.5)

    def test_without_questie(self):
        self.start()
        self.open()
        self.tick(2)
        self.assertEqual(self.drawn(), [])


class Fading(wow.Game):
    """the map while its player moves"""

    def begin(self, before=""):
        self.start("OpenMapDB = { fadeMoving = true, movingAlpha = 0.4 }\n" + before)
        self.open()
        self.look(*self.zone("Elwynn"), 6, 3)

    def seen(self):
        """how much of what's behind the map its middle hides"""
        through = 1
        for f in self.T.frames.values():
            if f.kind == "Texture" and f.shown and isinstance(f.file, str) and f.w and f.w > 100:
                alpha, p = f.alpha, f.parent
                while p:
                    alpha, p = alpha * (p.alpha if p.shown else 0), p.parent
                through *= 1 - alpha
        return 1 - through

    def test_off_to_begin_with(self):
        self.start("T.speed = 7")
        self.open()
        self.tick(1)
        self.assertEqual(self.ns.Fade.at, 1)

    def test_fades_while_moving_and_comes_back(self):
        self.begin()
        self.assertEqual(self.ns.Fade.at, 1)
        self.T.speed = 7
        self.tick(0.1)
        self.assertTrue(0.4 < self.ns.Fade.at < 1)                  # (not all at once)
        self.tick(1)
        self.assertAlmostEqual(self.ns.Fade.at, 0.4)
        self.ns.Set("fadeMoving", False)
        self.tick(1)
        self.assertEqual(self.ns.Fade.at, 1)
        self.ns.Set("fadeMoving", True)
        self.tick(1)
        self.T.speed = 0
        self.tick(1)
        self.assertEqual(self.ns.Fade.at, 1)

    def test_not_on_a_flight(self):
        self.begin("T.speed, T.taxi = 30, true")
        self.tick(1)
        self.assertEqual(self.ns.Fade.at, 1)

    def test_a_layers_share(self):
        for at in (0.2, 0.5, 0.9, 1):
            for parts in ((0.5, 0.5), (0.2, 0.8), (1,)):
                through = 1
                for part in parts:
                    through *= 1 - at * self.lua_share(at, part)
                self.assertAlmostEqual(1 - through, at)

    def lua_share(self, at, part):
        self.start()
        return self.ns.Fade.Share(at, part)

    def test_the_menus_slider_is_there_when_its_on(self):
        self.start()
        self.open()
        P = self.ns.Panel
        P.SetOpen(True)
        self.script(next(t for t in P.tabs.values() if t.key == "look"), "OnClick")
        row = next(s for s in P.sliderRows.values() if s.key == "movingAlpha")
        self.assertFalse(row.shown)
        self.ns.Set("fadeMoving", True)
        self.assertTrue(row.shown)
        row.slider.SetValue(row.slider, 0.3)
        self.assertAlmostEqual(self.ns.Get("movingAlpha"), 0.3)
        self.ns.Set("fadeMoving", False)
        self.assertFalse(row.shown)


class Style(wow.Game):
    def test_forever_unless_asked(self):
        self.start()
        self.assertFalse(self.ns.Look.IsDark())

    def test_it_changes_and_comes_back(self):
        """the whole addon in the other style and back, with a quest's page open: as it was"""
        def looks():
            return [(f.kind, f.shown, f.alpha, f.file, f.w, f.h, f.colour and list(f.colour.values()), f.ink and list(f.ink.values()),
                     f.backdrop and f.backdrop.bgFile) for f in self.T.frames.values()][:count]
        self.start(QuestList.LOG)
        self.open()
        self.ns.Panel.SetOpen(True)
        self.script(self.ns.Quests.rows[2], "OnClick", "LeftButton")
        self.ns.Set("style", "dark")
        self.tick(1)
        self.ns.Set("style", "forever")
        self.tick(1)
        count = len(list(self.T.frames.values()))
        before = looks()
        self.ns.Set("style", "dark")
        self.tick(1)
        self.assertNotEqual(looks(), before)
        self.ns.Set("style", "forever")
        self.tick(1)
        self.assertEqual(looks(), before)
        self.assertEqual(self.errors(), [])

    def test_its_colour_is_the_interfaces_own(self):
        self.start("OpenMapDB = { style = 'dark' }; HUI = { accent = { 0.77, 0.12, 0.23 } }")
        self.near(list(self.ns.Look.ACCENT.values())[:3], (0.77, 0.12, 0.23), 1e-6)
        self.start("OpenMapDB = { style = 'dark' }; ElvUI = { { media = { rgbvaluecolor = { 0.1, 0.5, 0.9 } } } }")
        self.near(list(self.ns.Look.ACCENT.values())[:3], (0.1, 0.5, 0.9), 1e-6)
        for odd in ("ElvUI = {}", "ElvUI = 5", "HUI = { accent = 'red' }", "ElvUI = { { media = 7 } }"):
            self.start("OpenMapDB = { style = 'dark' }; " + odd)
            self.open()
            self.assertEqual(self.errors(), [])


class ZonesList(wow.Game):
    """the zone under the cursor lit, and the list of them"""
    def setUp(self):
        self.start()
        self.do("function OpenMap_Area() return OpenMapFrame.test_area end")
        self.g.OpenMapFrame.test_area = self.W.area
        self.open()

    def point(self, zone):
        sx, sy = self.W.view.ToScreen(self.W.view, *self.zone(zone))
        self.do("T.at = { %f, %f }; OpenMapCursor = nil" % (sx, sy))
        self.W.Cursor = self.lua.eval("function() return T.at[1], T.at[2] end")
        self.tick()

    def light(self):
        light = self.ns.Glow.light
        return light.shown and light.file.rsplit("\\", 1)[1]

    def test_the_zone_a_click_goes_into_is_lit(self):
        self.look(*self.zone("Elwynn"), self.W.view.Whole(self.W.view) * 2.6, 2)
        self.point("Westfall")
        self.assertEqual(self.light(), "WestfallHighlight")
        self.point("Stormwind")                                     # (the game has no light for a city)
        self.assertFalse(self.light())
        self.point("Elwynn")
        self.assertEqual(self.light(), "ElwynnHighlight")
        self.do("T.focus = UIParent")                               # (on a list over the map)
        self.tick()
        self.assertFalse(self.light())
        self.do("T.focus = nil")
        self.ns.Set("hoverHighlight", False)
        self.tick()
        self.assertFalse(self.light())

    def test_none_once_in_it(self):
        self.W.ShowZone("Elwynn")
        self.tick(3)
        self.point("Elwynn")
        self.assertFalse(self.light())

    def rows(self):
        return [r for r in self.W.drop.rows.values() if r.shown]

    def names(self):
        return [r.text.text_ for r in self.rows()]

    def test_every_zone_is_in_one_list(self):
        found = [z[1] for c in range(1, 5) for z in self.ns.Go.Zones(c).values()]
        self.assertEqual(sorted(found), sorted([*self.ns.Zones, *self.ns.Lands]))
        where = {z[1]: c for c in range(1, 5) for z in self.ns.Go.Zones(c).values()}
        self.assertEqual([where[z] for z in ("Durotar", "AzuremystIsle", "Hyjal", "Westfall", "Ghostlands", "Hellfire", "Dragonblight")],
                         [1, 1, 1, 2, 2, 3, 4])

    def test_a_zone_is_picked_by_its_continent(self):
        button = self.ns.Go.button
        self.look(501, 334, 0)
        self.script(button, "OnClick")
        self.assertEqual(self.names(), ["Kalimdor", "Eastern Kingdoms", "Outland", "Northrend"])
        self.script(self.rows()[1], "OnClick")
        westfall = next(r for r in self.rows() if r.text.text_ in ("Westfall",))
        self.script(westfall, "OnClick")
        self.assertFalse(self.W.drop.shown)
        self.tick(4)
        self.near((self.W.view.x, self.W.view.y), self.zone("Westfall"), 0.5)
        self.script(button, "OnClick")                              # (in a zone: its continent's)
        self.assertIn("Westfall", self.names())
        self.script(self.rows()[0], "OnClick")
        self.assertEqual(len(self.names()), 4)
        self.script(button, "OnClick")
        self.assertFalse(self.W.drop.shown)

    def test_the_list_goes_with_the_map(self):
        self.script(self.ns.Go.button, "OnClick")
        self.W.Press("LeftButton")
        self.assertFalse(self.W.drop.shown)
        self.script(self.ns.Go.button, "OnClick")
        self.W.Close()
        self.assertFalse(self.W.drop.shown)


class OwnQuests(wow.Game):
    """the log's quests on the map without Questie, by what the client knows of them"""
    LOG = """T.quests = { { "Elwynn Forest", header = true },
        { "Wolves Across the Border", level = 5, id = 33, goals = { { "Tough Wolf Meat: 3/8" }, { "Seen", 1 } }, place = { 30, "Elwynn", 0.3, 0.4 } },
        { "Report to Gryan", level = 10, id = 109, complete = 1, place = { 39, "Westfall", 0.56, 0.47 } },
        { "Nowhere", level = 10, id = 12, goals = { { "Things: 0/1" } } },
        { "Unplaced", level = 10, id = 13, goals = { { "Things: 0/1" } }, place = { 30, "Elwynn", 0, 0 } } }"""

    def begin(self, before=""):
        self.start(self.LOG + "\n" + before)
        self.open()
        self.look(*self.zone("Elwynn", 0.3, 0.6), 8, 3)

    def marks(self):
        return {p.at.id: p for p in self.ns.Goals.pins.values() if p.shown}

    def pictures(self):
        return {i: p.disc.file.rsplit("\\", 1)[1] for i, p in self.marks().items()}

    def test_the_one_pointed_at_is_lit(self):
        self.begin()
        self.ns.Goals.Point(33)
        self.assertEqual(self.pictures(), {33: "QuestLit", 109: "QuestDone"})
        self.ns.Goals.Point(109)
        self.assertEqual(self.pictures(), {33: "Quest", 109: "QuestDoneLit"})

    def test_each_is_where_the_client_has_it(self):
        self.begin()
        marks = self.marks()
        self.assertEqual(set(marks), {33, 109})
        self.near((marks[33].at.x, marks[33].at.y), self.zone("Elwynn", 0.3, 0.4), 0.01)
        self.near((marks[109].at.x, marks[109].at.y), self.zone("Westfall", 0.56, 0.47), 0.01)
        self.assertEqual(self.pictures(), {33: "Quest", 109: "QuestDone"})

    def test_the_selected_map_is_left_as_it_was(self):
        self.begin()
        self.assertEqual((self.T.sel.c, self.T.sel.z), (2, 1))
        self.assertEqual(self.errors(), [])

    def test_a_click_opens_its_page(self):
        self.begin("OpenMapDB = { questLog = false }")
        pin = self.marks()[33]
        pin.Click(pin)
        self.tick()
        self.assertTrue(self.ns.Quests.panel.shown)
        self.assertIn("Wolves Across the Border", [t.text_ for t in self.ns.Quests.texts.values() if t.shown])

    def test_a_click_in_the_list_goes_there(self):
        self.begin()
        self.look(500, 330, 6, 3)
        self.ns.Goals.GoTo(109)
        self.tick(4)
        self.near((self.W.view.x, self.W.view.y), self.zone("Westfall", 0.56, 0.47), 0.5)

    def test_not_from_afar_nor_switched_off(self):
        self.begin()
        self.look(500, 330, self.W.view.Whole(self.W.view), 3)
        self.assertEqual(self.marks(), {})
        self.look(*self.zone("Elwynn", 0.3, 0.6), 8, 3)
        self.assertEqual(len(self.marks()), 2)
        self.ns.Set("questie", False)
        self.tick(1)
        self.assertEqual(self.marks(), {})

    def test_questies_take_their_place(self):
        self.begin("T.addons = { { name = 'Questie-335', title = 'Questie', loaded = true } }; T.loaded = { ['Questie-335'] = true }")
        self.assertEqual(self.ns.Questie.IsLoaded() and self.marks() or {}, {})

    def test_the_games_own_option_off_hides_none(self):
        """Questie turns it off for good, and the client then knows no quest's place"""
        self.begin("T.cvars.questPOI = '0'")
        self.assertEqual(set(self.marks()), {33, 109})
        self.W.Close()
        self.assertEqual(self.T.cvars.questPOI, "0")                # (as it was)
        self.W.Open()
        self.tick(2)
        self.assertEqual(self.T.cvars.questPOI, "1")
        self.T.Fire("PLAYER_LOGOUT")
        self.assertEqual(self.T.cvars.questPOI, "0")

    def test_the_games_option_is_left_to_questie(self):
        self.begin("T.cvars.questPOI = '0'; T.addons = { { name = 'Questie-335', title = 'Questie' } }")
        self.assertEqual(self.T.cvars.questPOI, "0")

    def test_a_burst_of_events_is_read_once(self):
        self.begin()
        self.tick(16)
        self.do("local f = QuestPOIUpdateIcons; T.reads = 0; function QuestPOIUpdateIcons() T.reads = T.reads + 1 end")
        for _ in range(20):
            self.T.Fire("QUEST_LOG_UPDATE")
        self.tick(3)
        self.assertEqual(self.T.reads, 0)                           # (nothing in it has changed: no map's selected)
        self.do("T.quests[2].goals[1][2] = 1")
        for _ in range(20):
            self.T.Fire("QUEST_LOG_UPDATE")
        self.tick(3)
        self.assertEqual(self.T.reads, 3)                           # (its two maps, and the one put back)
        self.T.Fire("QUEST_POI_UPDATE")                             # (the server has sent places)
        self.tick(3)
        self.assertEqual(self.T.reads, 6)

    AREA = "T.quests[2].area = { 0.3, 0.4, 0.1, 0.15 }"

    def shaded(self):
        return [t for t in self.ns.Areas.strips.values() if t.shown]

    def test_a_click_shades_its_area(self):
        self.begin(self.AREA)
        self.assertEqual(self.shaded(), [])
        pin = self.marks()[33]
        pin.Click(pin)
        self.tick()
        view, strips = self.W.view, self.shaded()
        left, right = min(t.point[4] for t in strips), max(t.point[4] + t.w for t in strips)
        top, bottom = min(-t.point[5] for t in strips), max(-t.point[5] + t.h for t in strips)
        x0, y0 = view.ToScreen(view, *self.zone("Elwynn", 0.2, 0.25))
        x1, y1 = view.ToScreen(view, *self.zone("Elwynn", 0.4, 0.55))
        for got, want in ((left, x0), (right, x1), (top, y0), (bottom, y1)):
            self.assertLess(abs(got - want), 4)
        self.assertEqual((self.T.sel.c, self.T.sel.z), (2, 1))
        self.assertEqual(self.errors(), [])

    def test_a_small_slanted_area_keeps_its_corners(self):
        corners = [(0.46, 0.362), (0.49, 0.350), (0.507, 0.371), (0.478, 0.376)]
        self.begin("T.quests[2].poly = { %s }" % ", ".join("{ %f, %f }" % c for c in corners))
        self.ns.Goals.Point(33)
        self.tick()
        view = self.W.view
        rims = [t for t in self.ns.Areas.rims.values() if t.shown]
        self.assertLessEqual(len(rims), 8)                         # (straight sides are one line each)
        for x, y in corners:
            sx, sy = view.ToScreen(view, *self.zone("Elwynn", x, y))
            self.assertLess(min(max(abs(abs(t.point[4] - sx) - t.w / 2), abs(abs(-t.point[5] - sy) - t.h / 2)) for t in rims), 8)
        for t in self.shaded():
            self.assertLessEqual(t.h, 2)

    def test_its_area_goes_with_its_page(self):
        self.begin(self.AREA)
        self.ns.Quests.Open(33)
        self.tick()
        self.assertTrue(self.shaded())
        asked = self.T.asked
        self.look(*self.zone("Elwynn", 0.35, 0.5), 9, 1)
        self.assertEqual(self.T.asked, asked)                      # (asked once, drawn wherever the map is)
        self.ns.Quests.Open(109)
        self.tick()
        self.assertEqual(self.shaded(), [])                        # (a finished one's is only where it's handed in)

    def test_pointing_at_it_shades_it_too(self):
        self.begin(self.AREA)
        pin = self.marks()[33]
        pin.scripts.OnEnter(pin)
        self.tick()
        self.assertTrue(self.shaded())
        pin.scripts.OnLeave(pin)
        self.tick()
        self.assertEqual(self.shaded(), [])

    def test_the_game_may_need_a_frame_for_an_area(self):
        self.begin(self.AREA)
        self.do("T.late = T.time + 1000")
        self.ns.Goals.Point(33)
        self.assertEqual(self.shaded(), [])
        self.do("T.late = nil")
        self.tick()
        self.assertTrue(self.shaded())

    def test_the_games_frame_for_areas_is_no_part_of_the_map(self):
        self.begin(self.AREA)
        self.ns.Goals.Point(33)
        self.assertIsNone(self.T.areas.parent)                     # (it would lock the map in a fight)

    def test_a_finished_quest_changes_its_mark(self):
        self.begin()
        self.do("T.quests[2].complete = 1")
        self.T.Fire("QUEST_LOG_UPDATE")
        self.tick(2)
        self.assertEqual(self.pictures()[33], "QuestDone")


if __name__ == "__main__":
    unittest.main()
