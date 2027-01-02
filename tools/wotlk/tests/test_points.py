"""The places' icons, the dungeons' maps and the townsfolk, on the stand-in client."""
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

PLACES = """T.addons = { { name = 'OpenMap_Places', asleep = true, Load = function() OpenMap_Places = {
	innkeeper = { { 730, 470, 'A', 'Farley', 'Innkeeper', 30, 30, 0 }, { 731, 470, 'H', 'Boorand', 'Innkeeper', 30, 30, 0 } },
	['class Mage'] = { { 730, 471, 'A', 'Zaldimar', 'Mage Trainer', 9, 9, 0 } }, ['class Priest'] = { { 730, 471, 'A', 'Josetta', 'Priest Trainer', 9, 9, 0 } },
	repair = { { 730, 470, 'A', 'Smith', '', 9, 9, 0 }, { 730.01, 470, 'AH', 'Armourer', '', 9, 9, 0 } },
	rare = { { 735, 470, '', 'Mother Fang', '', 10, 10, 4 } }, mailbox = { { 730, 469 } },
	portal = { { 733, 470, 'A', 'Stormwind' }, { 733.5, 470, 'H', 'Ogrimmar' }, { 739, 470, 'AH', 'CavernsOfTime', 298, 558 }, { 733.01, 480, 'A', 'Ironforge' }, { 733.02, 480, 'AH', 'Sunwell', 800, 133 } } } end } }"""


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
        ways = {e[3]: self.ns.Geometry.ZoneAt(e[1], e[2]) for e in self.ns.Entrances.values()}
        self.assertEqual([ways[i] for i in (36, 33, 43, 189, 389, 249, 532)],
                         ["Westfall", "Silverpine", "Barrens", "Tirisfal", "Ogrimmar", "Dustwallow", "DeadwindPass"])

    def test_deep_portals_are_marked_where_you_go_down_to_them(self):
        """the Sunken Temple's is 300 yards from the temple, under the swamp"""
        self.start()
        ways = {e[3]: (e[1], e[2]) for e in self.ns.Entrances.values()}
        for i, zone, mx, my in ((109, "SwampOfSorrows", 0.697, 0.54), (36, "Westfall", 0.425, 0.728), (90, "DunMorogh", 0.243, 0.398),
                                (269, "Tanaris", 0.659, 0.499), (547, "Zangarmarsh", 0.504, 0.408)):
            self.near(ways[i], self.zone(zone, mx, my), 0.6)
        for together in ((269, 534, 560, 595), (545, 546, 547, 548), (615, 724)):
            self.assertEqual(len({ways[i] for i in together}), 1)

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
        for key in ("zeppelins", "flightMasters", "boats", "strongholds"):
            self.ns.Set(key, False)
        self.tick()
        self.assertEqual({p.set.key for p in self.ns.Points.pins.values() if p.shown}, {"dungeons"})       # (always there)

    def test_ways_in_by_one_another_are_one_icon_until_each_has_room(self):
        self.start()
        self.open()
        four = {269, 534, 560, 595}                                 # (the Caverns of Time's)
        gate = next((e[1], e[2]) for e in self.ns.Entrances.values() if e[3] == 269)
        doors = {e[3]: (e[4], e[5]) for e in self.ns.Entrances.values() if e[3] in four}
        def there():
            return [p for p in self.pins("dungeons") if p.marks[1].id in four]
        self.look(*gate, self.at(6))
        pin, = there()
        self.assertEqual({m.id for m in pin.marks.values()}, four)
        self.near((pin.px, pin.py), self.W.view.ToScreen(self.W.view, *gate), 1)
        pin.Click(pin)
        rows = [r for r in self.ns.Points.chooser.rows.values() if r.shown]
        self.assertEqual(len(rows), 4)
        middle = [sum(d[i] for d in doors.values()) / 4 for i in (0, 1)]
        self.look(*middle, self.at(34))                               # (in the cave, each at its own portal)
        pins = there()
        self.assertEqual(len(pins), 4)
        for p in pins:
            self.near((p.px, p.py), self.W.view.ToScreen(self.W.view, *doors[p.marks[1].id]), 1)
        self.ns.Set("caves", False)                                 # (no cave to stand in: at the way down)
        self.tick()
        self.assertEqual(len(there()), 1)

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
        x, y = next((e[1], e[2]) for e in self.ns.Entrances.values() if e[3] == 36)
        self.look(x, y, self.at(6))
        pin, = [p for p in self.pins("dungeons") if p.marks[1].id == 36]
        pin.Click(pin)
        self.tick()
        self.assertEqual(self.ns.DungeonMap.Shown(), (36, 1))
        self.assertFalse(self.W.canvas.shown)
        self.assertEqual(self.ns.DungeonMap.pieces[1].file, "Interface\\AddOns\\OpenMap\\Media\\Dungeons\\TheDeadmines1_1")
        self.assertEqual(self.ns.DungeonMap.view.w, self.W.view.w)  # (nothing beside it)
        change = self.ns.Info.change
        self.assertTrue(change.shown)
        self.script(change, "OnClick", "LeftButton")
        rows = [r for r in self.W.drop.rows.values() if r.shown]
        self.assertEqual(len(rows), 2)
        self.assertEqual([bool(r.more.text_) for r in rows], [True, False])        # (the one on show is ticked)
        self.script(rows[1], "OnClick", "LeftButton")
        self.assertEqual(self.ns.DungeonMap.Shown(), (36, 2))
        self.assertFalse(self.W.drop.shown)
        for shown in (True, False):                                 # (its button opens the list and takes it away)
            self.script(change, "OnClick", "LeftButton")
            self.assertEqual(self.W.drop.shown, shown)
        self.script(self.ns.DungeonMap.sheet, "OnMouseUp", "RightButton")
        self.assertIsNone(self.ns.DungeonMap.Shown()[0])
        self.assertTrue(self.W.canvas.shown)
        self.tick(1)
        self.assertFalse(change.shown)
        self.ns.DungeonMap.Open(389)                                # (Ragefire Chasm has one floor)
        self.tick(1)
        self.assertFalse(change.shown)
        self.ns.DungeonMap.Close()
        self.near((self.W.view.x, self.W.view.y), (x, y), 1)        # (the map as it was left)

    def test_a_list_of_floors_goes_with_its_map(self):
        self.start()
        self.open()
        for leave in (lambda: self.W.ShowWorld("azeroth"), lambda: self.ns.Cosmic.Open(), lambda: self.ns.DungeonMap.Open(33)):
            self.ns.DungeonMap.Open(36)
            self.tick(0.1)
            self.script(self.ns.Info.change, "OnClick", "LeftButton")
            self.assertTrue(self.W.drop.shown)
            leave()
            self.assertFalse(self.W.drop.shown)
        self.assertEqual(self.errors(), [])

    def test_a_list_is_over_the_map_however_high_the_window_is(self):
        self.start()
        self.open()
        self.W.frame.SetFrameLevel(self.W.frame, 60)                 # (the client raises it as it's clicked)
        for _ in range(2):
            self.ns.DungeonMap.Open(36)
            self.tick(0.1)
            self.script(self.ns.Info.change, "OnClick", "LeftButton")
            self.assertGreater(self.W.drop.level, self.ns.DungeonMap.sheet.level + 5)
            self.assertLess(self.W.drop.level, self.W.border.level)
            self.W.CloseDrop()
            self.W.frame.SetFrameLevel(self.W.frame, 90)

    def test_dire_maul_has_its_wings_at_the_gate_and_a_back_door(self):
        self.start()
        self.open()
        doors = [e for e in self.ns.Entrances.values() if e[3] == 429]
        self.assertEqual([e.wing for e in doors], [1, 1, 1, 2, 2, 3])
        self.assertEqual({self.ns.Geometry.ZoneAt(e[1], e[2]) for e in doors}, {"Feralas"})
        self.look(178, 470, self.at(18))
        gate, back = sorted((p for p in self.pins("dungeons") if p.marks[1].id == 429), key=lambda p: p.px)
        self.script(back, "OnEnter")
        said = list(self.T.tooltip.values())
        self.assertEqual(len([t for t in said if "-6" in t]), 1)
        self.assertIn("East", said[1])
        self.assertIn("Back way in", said)
        back.Click(back)
        self.assertEqual(self.ns.DungeonMap.Shown(), (429, 5))
        for i, (name, floor) in enumerate((("East", 5), ("West", 2), ("North", 1))):
            self.look(178, 470, self.at(18))
            gate = min((p for p in self.pins("dungeons") if p.marks[1].id == 429), key=lambda p: p.px)
            gate.Click(gate)
            rows = [r for r in self.ns.Points.chooser.rows.values() if r.shown]
            self.assertEqual(len(rows), 3)
            self.assertIn(name, rows[i].text.text_)
            self.script(rows[i], "OnClick", "LeftButton")
            self.assertEqual(self.ns.DungeonMap.Shown(), (429, floor))
        cave, = (c for c in self.ns.Caves.values() if "kl_diremaul" in c[1].split(", "))
        for door in (e for e in doors if e[4]):                      # (its buildings up, each is at its own)
            self.assertTrue(cave[3] < door[4] < cave[5] and cave[4] < door[5] < cave[6])
            self.look(door[4], door[5], 60)
            self.assertTrue(any(abs(p.px - self.W.view.w / 2) < 3 and abs(p.py - self.W.view.h / 2) < 3 and p.marks[1].wing == door.wing
                                for p in self.pins("dungeons")), door.wing)
        self.assertEqual(self.errors(), [])

    HOLDS = "T.landmarks = { { 'Elwynn', 'Torre', 'Alliance Controlled', 11, 0.5, 0.5 }, { 'Elwynn', 'Goldshire', '', 5, 0.42, 0.65 } }"

    def test_strongholds_are_marked_and_say_who_has_them_where_you_are(self):
        self.start(self.HOLDS)
        self.ns.Set("strongholds", True)
        marks = self.ns.Strongholds.marks
        zones = {self.ns.Geometry.ZoneAt(m.x, m.y) for m in marks.values()}
        self.assertEqual(zones, {"EasternPlaguelands", "Hellfire", "Zangarmarsh", "Nagrand", "TerokkarForest", "LakeWintergrasp"})
        self.assertFalse([m.name for m in marks.values() if "Graveyard" in m.name])
        tower = marks[1]
        tower.x, tower.y = self.zone("Elwynn")                      # (one where the player is)
        selects = self.T.selects
        self.open()
        self.look(tower.x, tower.y, self.at(8))
        pin, = self.pins("strongholds")
        grey, blue = ((i % 14 * 18 + 1) / 256 for i in (6, 11))
        self.assertAlmostEqual(pin.icon.coord[1], blue)
        self.script(pin, "OnEnter")
        self.assertEqual(list(self.T.tooltip.values()), ["Torre", "Alliance Controlled"])
        self.T.landmarks[1][4] = 10                                 # (it's taken)
        self.tick(6)
        self.assertAlmostEqual(pin.icon.coord[1], (10 * 18 + 1) / 256)
        self.assertEqual(marks[2].look.coord[1], grey)
        self.ns.Set("strongholds", False)
        self.tick()
        self.assertEqual(self.pins("strongholds"), [])
        self.assertLess(self.T.selects - selects, 60)

    def test_every_dungeon_opens_on_every_floor(self):
        self.start()
        self.open()
        for i, d in self.ns.Dungeons.items():
            self.ns.DungeonMap.Open(i)
            for f in range(1, len(d.floors) + 1):
                self.ns.DungeonMap.Show(f)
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

    def test_inside_you_move_in_every_frame(self):
        self.start(INSIDE)
        self.T.Press("M")
        self.tick(0.5)
        for i in range(1, 6):
            self.do("T.units.player.x = %f" % (0.4 + i / 1000))
            self.tick()
            self.near((self.ns.DungeonMap.arrow.x,), (0.4 + i / 1000,), 1e-6)
        self.do("T.sel.floor = 1")                                  # (another addon has looked at the other floor)
        self.assertIsNone(self.ns.Position.Step())

    def test_a_dungeon_of_one_floor_isnt_selected_again_and_again(self):
        self.start("""T.instance, T.inside = 'party', 'Ragefire Chasm'
            T.where = { file = 'Ragefire', floor = 1 }
            T.units.player = { name = 'Me', class = 'MAGE', file = 'Ragefire', floor = 1, x = 0.4, y = 0.3 }""")
        self.T.Press("M")
        self.tick(0.5)
        self.assertEqual(self.ns.DungeonMap.Shown()[0], 389)
        before = self.T.selects
        self.tick(4)
        self.assertEqual(self.T.selects, before)
        self.do("SetMapZoom(1)")                                    # (another addon's: taken back)
        self.tick(1.5)
        self.assertTrue(self.ns.DungeonMap.arrow.shown)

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

    def test_the_option_isnt_about_the_clients_own_maps(self):
        self.start()
        theirs = [i for i, d in self.ns.Dungeons.items() if not d.own]
        self.assertTrue(theirs)
        here = theirs[0]
        self.ns.DungeonMap.Here = lambda *a: here
        self.ns.Set("dungeonMap", False)
        self.open()
        self.assertEqual(self.ns.DungeonMap.Shown()[0], here)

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
        self.start(PLACES + "OpenMapDB = { folk_innkeeper = false, folk_mailbox = false, folk_portal = false }")
        self.open()
        self.assertEqual(self.ns.Townsfolk.State(), "none")
        self.assertTrue(self.ns.Townsfolk.IsHere())
        self.assertFalse(self.g.IsAddOnLoaded("OpenMap_Places"))
        self.ns.Set("folk_innkeeper", True)
        self.tick()
        self.assertEqual(self.ns.Townsfolk.State(), "read")
        self.assertEqual({k: self.folk(k) for k in ("innkeeper", "class", "rare", "mailbox", "cooking")},     # (the Horde's isn't yours)
                         {"innkeeper": ["Farley"], "class": ["Zaldimar"], "rare": ["Mother Fang"], "mailbox": ["Mailbox"], "cooking": []})
        self.look(730, 470, self.at(10))
        self.assertEqual(len(self.pins("folk_innkeeper")), 1)
        self.assertEqual(self.pins("folk_rare"), [])

    def test_neighbours_of_a_kind_are_one_icon(self):
        self.start(PLACES)
        self.ns.Set("folk_repair", True)
        self.open()
        self.look(730, 470, self.at(8))
        pin, = self.pins("folk_repair")
        self.script(pin, "OnEnter")
        self.assertEqual(set(self.T.tooltip.values()), {"Repair", "Armourer", "Smith"})

    def test_portals_say_where_to_and_a_click_goes_there(self):
        self.start(PLACES)
        self.ns.Set("folk_portal", True)
        self.open()
        self.assertEqual(self.folk("portal"), ["Stormwind", "Caverns of Time", "Ironforge", "Sunwell"])
        self.look(733, 470, self.at(10))
        pin = self.pins("folk_portal")[0]
        self.assertTrue(pin.icon.file.endswith("Marks\\PortalStormwind"))
        self.assertEqual(pin.size, self.ns.Questie.SIZE)
        self.script(pin, "OnEnter")
        self.assertEqual(list(self.T.tooltip.values())[0], "Portal to Stormwind")
        self.assertIn("go to the other end", self.T.tooltip[2])

        def gone():
            self.tick(3)
            return self.W.view.ToWorld(self.W.view, self.W.view.w / 2, self.W.view.h / 2)
        self.script(pin, "OnClick", "LeftButton")
        self.near(gone(), self.zone("Stormwind"), 0.5)
        self.look(739, 470, self.at(10))
        pin = next(p for p in self.pins("folk_portal") if p.marks[1].to == "CavernsOfTime")
        self.assertTrue(pin.icon.file.endswith("Marks\\PortalTheramore"))      # (it has none of its own)
        self.script(pin, "OnClick", "LeftButton")
        self.near(gone(), (298, 558), 0.5)
        self.look(733, 480, self.at(8))                              # (two together are a list)
        pin = next(p for p in self.pins("folk_portal") if len(p.marks) == 2)
        self.script(pin, "OnEnter")
        self.assertEqual(list(self.T.tooltip.values())[:3], ["Portals", "Ironforge", "Sunwell"])
        self.script(pin, "OnClick", "LeftButton")
        rows = [r for r in self.ns.Points.chooser.rows.values() if r.shown]
        self.assertEqual([r.text.text_ for r in rows], ["Ironforge", "Sunwell"])
        self.script(rows[1], "OnClick", "LeftButton")
        self.near(gone(), (800, 133), 0.5)

    def test_a_portal_in_a_cave_is_at_the_way_down_until_the_cave_shows(self):
        self.start("""T.addons = { { name = 'OpenMap_Places', asleep = true, Load = function() OpenMap_Places = {
            portal = { { 188.64, 397.10, 'A', 'BlastedLands', 802.93, 533.84, 190.56, 399.8 } } } end } }""")
        self.ns.Set("folk_portal", True)
        self.open()

        def at(scale):
            self.look(189, 398, scale)
            pin, = self.pins("folk_portal")
            return self.W.view.ToWorld(self.W.view, pin.px, pin.py)
        self.near(at(self.at(10)), (190.56, 399.8), 0.05)
        self.near(at(400), (188.64, 397.10), 0.05)

    def test_the_real_places(self):
        with open(os.path.join(wow.REPO, "wotlk", "OpenMap_Places", "Places.lua"), encoding="utf-8") as f:
            made = f.read()
        self.start()
        self.lua.execute(made)
        found = self.g.OpenMap_Places
        keys = {k.key for k in self.ns.Townsfolk.KINDS.values() if not k.own}
        self.assertEqual({k if not k.startswith("class ") else "class" for k in found}, keys)
        for places in found.values():
            for p in places.values():
                x0, y0, x1, y1 = self.ns.Geometry.WORLDS[self.ns.Geometry.WorldAt(p[1])].values()
                self.assertTrue(x0 < p[1] < x1 and y0 < p[2] < y1)
                self.assertFalse((p[4] or "").startswith("["))         # (the makers' tests: "[DND] TAR Pedestal - Gems")
        at = {p[4]: self.ns.Geometry.ZoneAt(p[1], p[2]) for p in found.innkeeper.values()}
        self.assertEqual((at["Innkeeper Farley"], at["Innkeeper Gryshka"]), ("Elwynn", "Ogrimmar"))
        self.assertEqual((at["Innkeeper Grilka"], at["Sid Limbardi"]), ("TerokkarForest", "Hellfire"))

        gates = {}
        for p in found.portal.values():
            gates.setdefault((self.ns.Geometry.ZoneAt(p[1], p[2]), p[3]), set()).add(p[4])
        cities = {"A": {"Stormwind", "Ironforge", "Darnassis", "TheExodar"}, "H": {"Ogrimmar", "Undercity", "ThunderBluff", "SilvermoonCity"}}
        for side, own in cities.items():
            self.assertEqual(gates["ShattrathCity", side], own)
            self.assertEqual(gates["Dalaran", side], own | {"ShattrathCity", "LakeWintergrasp"})
            for city in own:
                x0, y0, x1, y1 = self.ns.Geometry.Rect(city)          # (Ironforge's is under the mountain's edge)
                self.assertTrue(any(x0 < p[1] < x1 and y0 < p[2] < y1 and (p[3], p[4]) == (side, "BlastedLands") for p in found.portal.values()), city)
        for p in found.portal.values():                              # (out at a city, or at a spot where it goes)
            self.assertTrue(p[5] or self.ns.Zones[p[4]].city or p[4] == "LakeWintergrasp", p[4])
            if p[5] and p[4] in ("BlastedLands", "Hellfire", "Sunwell"):
                self.assertEqual(self.ns.Geometry.ZoneAt(p[5], p[6]), p[4])
        self.assertEqual((gates["ShattrathCity", "AH"], gates["BlastedLands", "AH"], gates["Hellfire", "AH"]), ({"Sunwell"}, {"Hellfire"}, {"BlastedLands"}))
        zones = set(self.ns.Zones)
        self.assertTrue({p[4] for p in found.portal.values()} <= zones | {"CavernsOfTime"})

    def test_spirit_healers_need_no_questie(self):
        self.start()
        self.ns.Set("folk_spirit", True)
        self.open(6)
        grave = next(g for g in self.ns.Graves.values() if self.ns.Geometry.ZoneAt(g[1], g[2]) == "Elwynn")
        self.look(grave[1], grave[2], self.at(8))
        self.assertTrue(self.pins("folk_spirit"))

    def test_without_that_folder_the_rest_are_none(self):
        self.start()
        self.ns.Set("folk_vendor", True)
        self.open(6)
        self.assertEqual((self.ns.Townsfolk.State(), self.ns.Townsfolk.IsHere()), ("missing", False))

    def test_the_menu_says_that_folder_is_missing_within_its_width(self):
        for before, shown in (("", True), (PLACES, False)):
            self.start(before)
            self.open()
            panel = self.ns.Panel
            panel.SetOpen(True)
            self.assertFalse(panel.note.IsShown(panel.note))
            self.script(next(b for b in panel.tabs.values() if b.key == "people"), "OnClick")
            self.assertEqual(bool(panel.note.IsShown(panel.note)), shown)
            self.assertLess(panel.note.w, panel.menu.w)



class Kept(wow.Game):
    def test_an_icon_keeps_its_pin_as_the_map_moves(self):
        self.start()
        self.open()
        self.look(*self.zone("Elwynn"), 8)
        def names():
            return {(p.marks[1].x, p.marks[1].y): i for i, p in self.ns.Points.pins.items() if p.shown}
        before = names()
        v = self.W.view
        v.Pan(v, -60, 0)
        self.ns.Window.Redraw()
        self.tick()
        after = names()
        self.assertTrue(set(before) & set(after))
        for place in set(before) & set(after):
            self.assertEqual(before[place], after[place])


if __name__ == "__main__":
    unittest.main()
