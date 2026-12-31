"""The places' icons, the dungeons' maps and Questie's townsfolk, on the stand-in client."""
import os
import sys
import unittest

import numpy as np

import wow

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import points  # noqa: E402

INSIDE = """T.instance, T.inside = 'party', 'Deadmines'
T.where = { file = 'TheDeadmines', floor = 2 }
T.units.player = { name = 'Me', class = 'MAGE', file = 'TheDeadmines', floor = 2, x = 0.4, y = 0.3 }
T.units.party1 = { name = 'Bo', class = 'WARRIOR', file = 'TheDeadmines', floor = 2, x = 0.5, y = 0.6 }
T.units.party2 = { name = 'Ana', class = 'MAGE', file = 'TheDeadmines', floor = 1, x = 0.5, y = 0.6 }"""

QUESTIE = """T.addons = { { name = 'Questie-335', title = 'Questie' } }
local FLAGS = { TRAINER = 16, VENDOR = 128, REPAIR = 4096, SPIRIT_HEALER = 16384, INNKEEPER = 65536, BANKER = 131072, AUCTIONEER = 2097152,
	STABLEMASTER = 4194304 }
T.npcs = {
	[295] = { name = 'Farley', npcFlags = 65536 + 128, friendlyToFaction = 'A', spawns = { [12] = { { 40, 60 } }, [999] = { { 1, 1 } } } },
	[3934] = { name = 'Boorand', npcFlags = 65536, friendlyToFaction = 'H', spawns = { [12] = { { 40, 60 } } } },
	[328] = { name = 'Zaldimar', subName = 'Mage Trainer', npcFlags = 16, friendlyToFaction = 'A', spawns = { [12] = { { 43, 66 } } } },
	[377] = { name = 'Josetta', subName = 'Priest Trainer', npcFlags = 16, friendlyToFaction = 'A', spawns = { [12] = { { 43, 65 } } } },
	[514] = { name = 'Argus', subName = 'Expert Blacksmith', npcFlags = 16, friendlyToFaction = 'A', spawns = { [12] = { { 41, 65 } } } },
	[471] = { name = 'Mother Fang', npcFlags = 0, rank = 4, spawns = { [12] = { { 60, 50 }, { 61, 50 }, { 62, 50 }, { 63, 50 }, { 64, 50 }, { 65, 50 }, { 66, 50 } } } },
}
local modules = { QuestieDB = { npcFlags = FLAGS, NPCPointers = T.npcs, QueryNPCSingle = function(id, k) return T.npcs[id][k] end,
	QueryItemSingle = function(id) return id == 2512 and { 295 } or nil end, QueryObjectSingle = function() return { [12] = { { 42, 65 } } } end },
	ZoneDB = { GetUiMapIdByAreaId = function(_, area) return area == 12 and 1429 or nil end }, Townsfolk = { GetMailboxes = function() return { 1 } end } }
QuestieLoader = { ImportModule = function(_, name) return modules[name] or {} end }"""


class Cursors(unittest.TestCase):
    def test_the_pointer_comes_out_and_the_art_is_centred(self):
        pointer, picture = np.zeros((32, 32, 4), np.uint8), np.zeros((32, 32, 4), np.uint8)
        pointer[:6, :6] = 255
        picture[:6, :6] = 255
        picture[12:32, 20:30] = (9, 8, 7, 255)
        out = points.unpointed(picture, pointer)
        ys, xs = np.nonzero(out[..., 3])
        self.assertEqual((ys.min(), ys.max(), xs.min(), xs.max()), (6, 25, 11, 20))
        self.assertEqual(set(map(tuple, out[ys, xs].tolist())), {(9, 8, 7, 255)})


class Points(wow.Game):
    def pins(self, key):
        return [p for p in self.ns.Points.pins.values() if p.shown and p.set.key == key]

    def at(self, times):
        """times the whole map, as a scale"""
        return self.W.view.MinScale(self.W.view) * times

    def test_every_crossing_goes_both_ways(self):
        self.start()
        docks = self.ns.Docks
        self.assertEqual(len(docks), 32)
        for i, dock in docks.items():
            other = docks[dock[7]]
            self.assertEqual((other[7], other[1], other[2]), (i, dock[1], dock[2]))
            self.assertTrue(0 < dock[3] < 1002 and 0 < dock[4] < 668)

    def test_places_are_where_the_game_has_them(self):
        self.start()
        zones = {d[5]: self.ns.Geometry.ZoneAt(d[3], d[4]) for d in self.ns.Docks.values()}
        self.assertEqual([zones[p] for p in ("Ratchet", "Orgrimmar", "Undercity", "Grom'gol Base Camp")],
                         ["Barrens", "Durotar", "Tirisfal", "Stranglethorn"])
        ways = {i: self.ns.Geometry.ZoneAt(e[1], e[2]) for e in self.ns.Entrances.values() for i in e[3].values()}
        self.assertEqual([ways[i] for i in (36, 33, 43, 189, 389, 249, 532)],
                         ["Westfall", "Silverpine", "Barrens", "Tirisfal", "Ogrimmar", "Dustwallow", "DeadwindPass"])

    def test_a_dock_takes_you_to_its_other_end(self):
        self.start()
        self.open()
        ratchet, booty = self.ns.Docks[1], self.ns.Docks[2]
        self.look(ratchet[3], ratchet[4], self.at(8))
        pin, = [p for p in self.pins("boats") if p.marks[1].dock[5] == "Ratchet"]
        self.script(pin, "OnEnter")
        self.assertIn("To Booty Bay, Stranglethorn Vale", list(self.T.tooltip.values()))
        pin.Click(pin)
        self.tick(3)
        self.near((self.W.view.x, self.W.view.y), (booty[3], booty[4]), 0.5)

    def test_places_come_in_by_their_zoom_and_option(self):
        self.start()
        self.open()
        for times in (1, 2, 4):                                     # (none from outside a zone)
            self.look(725, 220, self.at(times))
            self.assertEqual([p for p in self.ns.Points.pins.values() if p.shown], [])
        self.look(725, 220, self.at(4.6))
        self.assertTrue(self.pins("dungeons"))
        pin, = [p for p in self.pins("zeppelins") if p.marks[1].dock[5] == "Undercity"]     # (its three, as one)
        pin.Click(pin)
        self.assertTrue(self.ns.Points.chooser.shown)
        self.assertEqual(len([r for r in self.ns.Points.chooser.rows.values() if r.shown]), 3)
        self.look(725, 220, self.at(8))
        self.assertFalse(self.ns.Points.chooser.shown)
        for key in ("zeppelins", "flightMasters", "boats"):
            self.ns.Set(key, False)
        self.tick()
        self.assertEqual({p.set.key for p in self.ns.Points.pins.values() if p.shown}, {"dungeons"})       # (always there)

    def test_ways_in_that_overlap_stand_side_by_side(self):
        self.start()
        self.open()
        x, y = next((e[1], e[2]) for e in self.ns.Entrances.values() if len(e[3]) > 1)
        def places():
            return {p.marks[1].id: (p.points[1][4], p.points[1][5]) for p in self.pins("dungeons")}
        self.look(x, y, self.at(6))
        at = places()
        self.assertGreater(len(at), 1)
        for a in at:
            for b in at:
                if a < b:
                    self.assertGreater(((at[a][0] - at[b][0]) ** 2 + (at[a][1] - at[b][1]) ** 2) ** 0.5, 26 * 0.8)
        self.look(x + 5, y, self.at(6))                             # (moving the map moves them all alike)
        shift = {(round(at[i][0] - p[0]), round(at[i][1] - p[1])) for i, p in places().items() if i in at}
        self.assertEqual(len(shift), 1)

    def test_places_look_as_in_openmap(self):
        self.start()
        self.assertEqual(self.ns.Points.FLIGHT.texture, "Interface\\Minimap\\Tracking\\FlightMaster")
        self.assertEqual((self.ns.Points.DUNGEON.texture, self.ns.Points.RAID.texture),
                         ("Interface\\AddOns\\OpenMap\\Media\\Marks\\Dungeon", "Interface\\AddOns\\OpenMap\\Media\\Marks\\Raid"))
        self.assertEqual(self.ns.Points.ZEPPELIN.texture, "Interface\\Minimap\\Vehicle-Air-Horde")
        self.assertEqual(self.ns.Points.BOAT.texture, "Interface\\AddOns\\OpenMap\\Media\\Marks\\Boat")
        self.assertEqual({s.key: s.size for s in self.ns.Points.sets.values() if s.key in ("flightMasters", "zeppelins", "boats")},
                         {"flightMasters": 16.5, "zeppelins": 30, "boats": 30})

    def test_only_your_sides_flight_masters(self):
        for side, other in (("Alliance", "Orgrimmar"), ("Horde", "Stormwind")):
            self.start("T.faction = '%s'" % side)
            self.open()
            names = [m.name for s in self.ns.Points.sets.values() if s.key == "flightMasters" for m in s.marks.values()]
            self.assertIn("Ratchet", names)
            self.assertNotIn(other, names)

    def test_a_way_in_opens_its_map(self):
        self.start()
        self.open()
        x, y = next((e[1], e[2]) for e in self.ns.Entrances.values() if e[3][1] == 36)
        self.look(x, y, self.at(6))
        pin, = [p for p in self.pins("dungeons") if p.marks[1].id == 36]
        pin.Click(pin)
        self.tick()
        self.assertEqual(self.ns.DungeonMap.Shown(), (36, 1))
        self.assertFalse(self.W.canvas.shown)
        self.assertEqual(self.ns.DungeonMap.pieces[1].file, "Interface\\AddOns\\OpenMap\\Media\\Dungeons\\TheDeadmines1_1")
        self.ns.DungeonMap.Show(2)
        self.assertEqual([p.boss for p in self.ns.DungeonMap.pins.values() if p.shown], [3, 4, 5, 6, 7])
        self.script(self.ns.DungeonMap.sheet, "OnMouseUp", "RightButton")
        self.assertIsNone(self.ns.DungeonMap.Shown()[0])
        self.assertTrue(self.W.canvas.shown)
        self.near((self.W.view.x, self.W.view.y), (x, y), 1)        # (the map as it was left)

    def test_every_dungeon_opens_on_every_floor(self):
        self.start()
        self.open()
        for i, d in self.ns.Dungeons.items():
            self.ns.DungeonMap.Open(i)
            for f in range(1, len(d.floors) + 1):
                self.ns.DungeonMap.Show(f)
            for boss in d.bosses.values():
                self.assertTrue(boss[2] is None or boss[2] <= len(d.floors), (d.name, boss[1]))
        self.assertEqual(self.errors(), [])

    def test_the_search_finds_dungeons(self):
        self.start()
        self.open()
        found = self.ns.Search.Find("karaz")[1]
        self.assertEqual((found.name, found.kind), ("Karazhan", "raid"))
        self.ns.Search.Go(found)
        self.assertEqual(self.ns.DungeonMap.Shown()[0], 532)
        self.W.ShowZone("Elwynn")                                   # (going anywhere on the map leaves it)
        self.assertIsNone(self.ns.DungeonMap.Shown()[0])

    def test_inside_the_map_key_shows_you_on_your_floor(self):
        self.start(INSIDE)
        self.T.Press("M")
        self.tick()
        self.assertTrue(self.W.IsOpen())
        self.assertEqual(self.ns.DungeonMap.Shown(), (36, 2))
        self.near((self.ns.DungeonMap.arrow.x, self.ns.DungeonMap.arrow.y), (0.4, 0.3))
        self.assertTrue(self.ns.DungeonMap.arrow.shown)
        self.assertEqual([d.name for d in self.ns.DungeonMap.dots.values()], ["Bo"])      # (Ana is a floor up)
        self.do("T.where.floor, T.units.player.floor = 1, 1")
        self.tick(1.5)
        self.assertEqual(self.ns.DungeonMap.Shown(), (36, 1))
        self.assertEqual([d.name for d in self.ns.DungeonMap.dots.values()], ["Ana"])
        self.ns.DungeonMap.Show(2)                                  # (a floor picked is kept to)
        self.tick(1.5)
        self.assertEqual(self.ns.DungeonMap.Shown(), (36, 2))
        self.assertFalse(self.ns.DungeonMap.arrow.shown)
        self.T.Press("M")
        self.assertFalse(self.W.IsOpen())

    def test_inside_the_map_can_be_the_worlds(self):
        self.start(INSIDE)
        self.ns.Set("dungeonMap", False)
        self.T.Press("M")
        self.tick()
        self.assertTrue(self.W.IsOpen())
        self.assertIsNone(self.ns.DungeonMap.Shown()[0])
        self.assertEqual(self.ns.Geometry.ZoneAt(self.W.view.x, self.W.view.y), "Westfall")       # (at its way in)
        self.ns.Set("dungeonMap", True)
        self.assertEqual(self.ns.DungeonMap.Shown()[0], 36)

    def test_inside_without_the_clients_map_theres_ours_without_you(self):
        self.start("T.instance, T.inside = 'party', 'Deadmines'; T.where = { file = nil, c = -1, z = 0 }")
        self.T.Press("M")
        self.tick(1.5)
        self.assertEqual(self.ns.DungeonMap.Shown(), (36, 1))
        self.assertFalse(self.ns.DungeonMap.arrow.shown)

    def test_the_map_isnt_selected_under_blizzards(self):
        self.start(INSIDE)
        self.T.Press("M")
        self.tick()
        self.g.WorldMapFrame.shown = True
        before = self.T.selects
        self.tick(3)
        self.assertEqual(self.T.selects, before)

    def folk(self, key):
        kind = next(k for k in self.ns.Townsfolk.KINDS.values() if k.key == key)
        return [m.info.name for m in kind.set.marks.values()]

    def test_townsfolk_wait_for_their_option(self):
        self.start(QUESTIE)
        self.open()
        self.assertEqual(self.ns.Townsfolk.State(), "none")
        self.ns.Set("folk_innkeeper", True)
        self.tick(0.5)
        self.assertEqual(self.ns.Townsfolk.State(), "read")
        self.assertEqual(self.folk("innkeeper"), ["Farley"])        # (the Horde's isn't yours; nor a place that's on no map)
        self.assertEqual(self.folk("class"), ["Zaldimar"])
        self.assertEqual(self.folk("blacksmithing"), ["Argus"])
        self.assertEqual(self.folk("other"), [])
        self.assertEqual(self.folk("ammo"), ["Farley"])
        self.assertEqual(self.folk("rare"), ["Mother Fang"])        # (one who walks about is one icon)
        self.assertEqual(self.folk("mailbox"), ["Mailbox"])
        self.look(*self.zone("Elwynn", 0.4, 0.6), self.at(10))
        self.assertEqual(len(self.pins("folk_innkeeper")), 1)
        self.assertEqual(self.pins("folk_rare"), [])

    def test_what_the_games_makers_left_isnt_marked(self):
        self.start(QUESTIE + " T.npcs[7] = { name = '[DND] TAR Pedestal - Gems', npcFlags = 4096, friendlyToFaction = 'AH', spawns = { [12] = { { 40, 60 } } } }"
                   " T.npcs[8] = { name = 'Smith', npcFlags = 4096, friendlyToFaction = 'A', spawns = { [12] = { { 40, 60 } } } }"
                   " T.npcs[9] = { name = 'Armourer', npcFlags = 4096, friendlyToFaction = 'A', spawns = { [12] = { { 40.1, 60 } } } }")
        self.ns.Set("folk_repair", True)
        self.open(6)
        self.assertEqual(sorted(self.folk("repair")), ["Armourer", "Smith"])
        self.look(*self.zone("Elwynn", 0.4, 0.6), self.at(8))
        pin, = self.pins("folk_repair")                             # (side by side: one icon that says both)
        self.script(pin, "OnEnter")
        self.assertEqual(set(self.T.tooltip.values()), {"Repair", "Armourer", "Smith"})

    def test_spirit_healers_need_no_questie(self):
        self.start()
        self.ns.Set("folk_spirit", True)
        self.open(6)
        grave = next(g for g in self.ns.Graves.values() if self.ns.Geometry.ZoneAt(g[1], g[2]) == "Elwynn")
        self.look(grave[1], grave[2], self.at(8))
        self.assertTrue(self.pins("folk_spirit"))

    def test_without_questie_the_rest_are_none(self):
        self.start()
        self.ns.Set("folk_vendor", True)
        self.open(6)
        self.assertEqual((self.ns.Townsfolk.State(), self.ns.Townsfolk.IsHere()), ("none", False))


if __name__ == "__main__":
    unittest.main()
