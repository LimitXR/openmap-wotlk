"""What GatherMate has saved, on the map, and the menu's tab to pick from it."""
import unittest

import wow

# the two GatherMates as far as they're read: Elwynn has three coppers side by side, a tin and a herb
SHARED = """
local function Mate(db)
	return { gmdbs = db, nodeIDs = { Mining = {}, ['Herb Gathering'] = {}, Fishing = {} },
		reverseNodeIDs = { Mining = { [201] = 'Copper Vein', [202] = 'Tin Vein' }, ['Herb Gathering'] = { [401] = 'Peacebloom' }, Fishing = {} },
		nodeTextures = { Mining = { [201] = 'copper.tga', [202] = 'tin.tga' }, ['Herb Gathering'] = { [401] = 'bloom.tga' }, Fishing = {} } }
end
T.heard = {}
LibStub = setmetatable({}, { __call = function() return { RegisterMessage = function(_, what, fn) T.heard[what] = fn end } end })
"""
ONE = SHARED + """
GatherMate = Mate({ Mining = { [30] = { [50005000] = 201, [51005000] = 201, [50005010] = 201, [70005000] = 202 } },
	['Herb Gathering'] = { [30] = { [50003000] = 401 } }, Fishing = {} })
GatherMate.zoneData = setmetatable({ ['Elwynn Forest'] = { 1, 1, 30 } }, { __index = function() return { 0, 0, 0 } end })
function GatherMate:getXY(id) return math.floor(id / 10000) / 10000, (id % 10000) / 10000 end
"""
TWO = SHARED + """
GatherMate2 = Mate({ Mining = { [31] = { [5000500000] = 201, [5100500000] = 201, [5000501000] = 201, [7000500000] = 202 } },
	['Herb Gathering'] = { [31] = { [5000300000] = 401 } }, Fishing = {} })
GatherMate2.mapData = { MapAreaId = function(_, file) return file == 'Elwynn' and 31 or nil end,
	DecodeLoc = function(_, id) return math.floor(id / 1000000) / 10000, math.floor(id % 1000000 / 100) / 10000, id % 100 end }
"""


class Gathering(wow.Game):
    def pins(self, kind=None):
        return [p for p in self.ns.Points.pins.values()
                if p.shown and p.set.key == "gather" and kind in (None, p.marks[1].kind)]

    def elwynn(self, times):
        self.look(*self.zone("Elwynn"), times * self.W.view.Whole(self.W.view))

    def begin(self, before):
        self.start(before)
        for key in ("gather_mines", "gather_herbs"):                # (off until they're asked for)
            self.ns.Set(key, True)
        self.open()
        self.tick(2)                                                # (the zones' names are learnt)
        self.elwynn(10)

    def tab(self):
        self.ns.Panel.SetOpen(True)
        self.script(next(b for b in self.ns.Panel.tabs.values() if b.key == "gather"), "OnClick")
        return {b.row.id: b for b in self.ns.Panel.boxes.values() if b.shown}

    def test_every_kind_is_there_whatever_it_has_saved(self):
        for before in (ONE, TWO):
            self.start(before)
            self.assertLessEqual({"gather_mines", "gather_herbs", "gather_fish", "gather_gas", "gather_treasure"}, set(self.tab()))
            self.assertFalse(self.ns.Panel.without.shown)

    def test_the_welcome_asks_for_all_of_them(self):
        self.start(ONE, fresh=True)
        w = self.ns.Welcome
        while w.title.GetText(w.title) != "Gathering":
            self.script(w.after, "OnClick")
        self.assertEqual({b.row.id: bool(b.checked) for b in w.boxes.values() if b.shown},
                         dict.fromkeys(("gather_mines", "gather_herbs", "gather_fish", "gather_gas", "gather_treasure"), False))

    def picks(self):
        return {b.id: b for b in self.ns.Panel.picks.values() if b.shown}

    def test_both_gathermates_places_are_where_they_should_be(self):
        for before in (ONE, TWO):
            self.begin(before)
            tin = next(p for p in self.pins("Mining") if p.look.texture == "tin.tga")
            self.near((tin.marks[1].x, tin.marks[1].y), self.zone("Elwynn", 0.7, 0.5))
            herb, = self.pins("Herb Gathering")
            self.near((herb.marks[1].x, herb.marks[1].y), self.zone("Elwynn", 0.5, 0.3))

    def test_without_it_the_tab_says_what_to_install_and_theres_no_mark(self):
        self.start()
        self.open()
        P = self.ns.Panel
        self.assertEqual(self.tab(), {})
        self.assertTrue(next(b for b in P.tabs.values() if b.key == "gather").shown)
        self.assertEqual((bool(P.without.shown), bool(P.empty.shown)), (True, False))
        self.assertIn("GatherMate2", P.without.GetText(P.without))
        self.assertEqual([s.key for s in P.sliderRows.values() if s.shown], [])
        self.elwynn(10)
        self.assertEqual(self.pins(), [])

    def test_veins_side_by_side_are_one_and_come_apart_close_up(self):
        self.begin(ONE)
        copper = [p for p in self.pins("Mining") if p.look.texture == "copper.tga"]
        self.assertEqual([p.marks[1].n for p in copper], [3])
        self.script(copper[0], "OnEnter")
        self.assertEqual([t.split(" |")[0] for t in self.T.tooltip.values()], ["Copper Vein"])
        self.assertIn("x3", self.T.tooltip[1])
        self.ns.Set("closest", 40)
        self.elwynn(40)
        self.ns.Set("iconSize", 0.5)
        self.tick()
        self.assertEqual(sum(p.marks[1].n for p in self.pins("Mining") if p.look.texture == "copper.tga"), 3)
        self.assertEqual(len([p for p in self.pins("Mining") if p.look.texture == "copper.tga"]), 2)

    def test_they_have_a_size_of_their_own(self):
        self.begin(ONE)
        def sizes():
            self.tick()
            return self.pins("Mining")[0].size, next(p.size for p in self.ns.Points.pins.values() if p.shown and p.set.key != "gather")
        self.ns.Set("flightMasters", True)
        mine, other = sizes()
        self.ns.Set("gatherSize", 0.5)
        self.assertEqual(sizes(), (mine / 2, other))
        self.ns.Set("iconSize", 2)
        self.assertEqual(sizes(), (mine / 2, other * 2))
        self.tab()
        self.assertEqual({s.key for s in self.ns.Panel.sliderRows.values() if s.shown}, {"gatherSize"})
        # (they were the size of the rest, and 100% was what 125% is now: one they'd picked stays as it was)
        for saved, want in (("iconSize = 0.8", 1), ("iconSize = 1.2", 1.5), ("gatherSize = 1.9", 2), ("iconSize = 1", 1), ("gatherSize = 0.6, gatherFrom80 = true", 0.6)):
            self.start("OpenMapDB = { %s, iconsFrom100 = true }" % saved)
            self.assertEqual(self.ns.Get("gatherSize"), want, saved)

    def test_none_is_out_in_outlands_void(self):
        self.start(SHARED + """
GatherMate2 = Mate({ Mining = { [47] = { [5000500000] = 201, [3000950000] = 201, [5000950000] = 202 }, [31] = {} }, ['Herb Gathering'] = {}, Fishing = {} })
GatherMate2.mapData = { MapAreaId = function(_, file) return file == 'ShadowmoonValley' and 47 or nil end,
	DecodeLoc = function(_, id) return math.floor(id / 1000000) / 10000, math.floor(id % 1000000 / 100) / 10000, id % 100 end }
""")
        self.ns.Set("gather_mines", True)
        self.open()
        self.look(*self.zone("ShadowmoonValley"), 8 * self.W.view.Whole(self.W.view))
        pin, = self.pins()
        self.near((pin.marks[1].x, pin.marks[1].y), self.zone("ShadowmoonValley"))

    def test_they_show_from_a_zones_zoom(self):
        self.begin(ONE)
        self.elwynn(3)
        self.assertEqual(self.pins(), [])
        self.elwynn(5)
        self.assertTrue(self.pins())

    def test_a_kind_is_turned_off_and_on(self):
        self.begin(ONE)
        box = self.tab()["gather_mines"]
        box.Click(box)
        self.tick()
        self.assertEqual((self.pins("Mining"), len(self.pins("Herb Gathering"))), ([], 1))
        self.assertEqual({k for k in self.tab()}, {"gather_mines", "gather_herbs", "gather_fish", "gather_gas", "gather_treasure"})

    def test_one_by_one_and_only_one(self):
        self.begin(ONE)
        self.script(self.tab()["gather_mines"].more, "OnClick")
        self.assertEqual(set(self.picks()), {201, 202})
        box = self.picks()[201]
        box.Click(box)
        self.tick()
        self.assertEqual([p.look.texture for p in self.pins("Mining")], ["tin.tga"])
        self.script(self.picks()[201].hit, "OnClick", "RightButton")
        self.tick()
        self.assertEqual([p.look.texture for p in self.pins("Mining")], ["copper.tga"])
        self.assertEqual([self.picks()[i].checked for i in (201, 202)], [True, False])
        self.script(self.picks()[201].hit, "OnClick", "RightButton")
        self.tick()
        self.assertEqual({p.look.texture for p in self.pins("Mining")}, {"copper.tga", "tin.tga"})
        self.assertEqual(len(self.pins("Herb Gathering")), 1)        # (the other kinds are as they were)
        self.assertEqual(dict(self.g.OpenMapDB.gatherHidden), {})

    def test_nothing_is_ticked_until_its_asked_for(self):
        self.start(ONE)
        self.open()
        self.tick(2)
        self.elwynn(10)
        self.assertEqual(self.pins(), [])
        rows = self.tab()
        self.assertEqual([b.checked for b in rows.values()], [False] * 5)
        self.assertEqual(self.picks(), {})                           # (nor a list open)
        self.script(rows["gather_mines"].more, "OnClick")
        self.assertEqual([b.checked for b in self.picks().values()], [False] * 2)
        self.picks()[202].Click(self.picks()[202])                  # (the first one ticked is the only one)
        self.tick()
        self.assertEqual([p.look.texture for p in self.pins()], ["tin.tga"])
        self.assertTrue(self.tab()["gather_mines"].checked)
        self.picks()[202].Click(self.picks()[202])                  # (and without it its kind is off, not on with nothing)
        self.tick()
        self.assertEqual((self.pins(), self.tab()["gather_mines"].checked), ([], False))
        self.tab()["gather_mines"].Click(self.tab()["gather_mines"])
        self.tick()
        self.assertEqual({p.look.texture for p in self.pins()}, {"copper.tga", "tin.tga"})

    def test_picking_changes_nothing_of_gathermates(self):
        self.begin(ONE)
        self.script(self.tab()["gather_mines"].more, "OnClick")
        before = {k: dict(v) for k, v in self.g.GatherMate.gmdbs.Mining.items()}
        self.script(self.picks()[201].hit, "OnClick", "RightButton")
        self.assertEqual({k: dict(v) for k, v in self.g.GatherMate.gmdbs.Mining.items()}, before)
        self.assertIsNone(self.g.GatherMate.db)

    def test_an_arrow_opens_and_closes_a_list(self):
        self.begin(ONE)
        rows = self.tab()
        self.assertFalse(rows["gather_fish"].more.shown)             # (none saved)
        self.script(rows["gather_herbs"].more, "OnClick")
        self.assertEqual(set(self.picks()), {401})
        self.script(rows["gather_herbs"].more, "OnClick")
        self.assertEqual(self.picks(), {})

    def test_importing_shows_them_with_the_map_open(self):
        self.begin(ONE.replace("[30] =", "[99] ="))
        self.do("for _, db in pairs(GatherMate.gmdbs) do for k in pairs(db) do db[k] = nil end end")
        self.T.heard["GatherMateCleanup"]()
        self.tab()
        self.assertTrue(self.ns.Panel.empty.shown)
        self.do("GatherMate.gmdbs.Mining = { [30] = { [50005000] = 201 } }")
        self.T.heard["GatherMateDataImport"]()
        self.tick()
        self.assertEqual(len(self.pins("Mining")), 1)
        self.assertFalse(self.ns.Panel.empty.shown)


if __name__ == "__main__":
    unittest.main()
