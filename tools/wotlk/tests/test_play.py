"""The whole addon played with: a tour of every zone, dungeon, floor and option, and a player who does anything in any order.

OPENMAP_PLAYS, how many things each of those players does (300), and OPENMAP_SEEDS, how many there are of each kind (1), for a longer go.
"""
import os
import re
import unittest

import test_addon
import test_gather
import wow

PLAYS, SEEDS = int(os.environ.get("OPENMAP_PLAYS", 300)), int(os.environ.get("OPENMAP_SEEDS", 1))
# GatherMate, Questie with some icons, and the places' own addon
OTHERS = test_gather.TWO + test_addon.QuestieIcons.SETUP + r"""
T.addons[#T.addons + 1] = { name = "OpenMap_Places", asleep = true, Load = function() assert(loadfile([[PLACES]]))() end }
for i = 1, 30 do T.Icon(i % 2 == 0 and 1429 or 1411, (i * 37 % 100) / 100, (i * 53 % 100) / 100, { Type = "available", Id = 100 + i }) end
""".replace("PLACES", os.path.join(wow.REPO, "wotlk", "OpenMap_Places", "Places.lua"))
# what's saved, with nothing in it as it should be
SPOILT = """
OpenMapDB = { style = 7, scale = 0 / 0, iconSize = "big", closest = -5, terrain = "yes", names = { enUS = { Elwynn = {} }, deDE = 3 }, minimap = { angle = "left" }, gather = 5, unexplored = {} }
OpenMapCharDB = { explored = { Elwynn = 4, Nowhere = { a = 1 } }, last = { x = 0 / 0, y = "a" }, window = { x = {}, y = 1e9, w = -3 }, full = "no" }
"""
CONTINENTS = "Kalimdor", "Azeroth", "Expansion01", "Northrend"


def play_lua():
    with open(os.path.join(wow.HERE, "play.lua"), encoding="utf-8") as f:
        return f.read()


def world():
    """every zone there is, as the client lists them (client.lua has a few)"""
    lua = wow.LuaRuntime(unpack_returned_tuples=True)
    ns = lua.table()
    for name in wow.modules():
        if name.startswith("Data/"):
            lua.eval("function(src, ns) assert(loadstring(src))('OpenMap', ns) end")(wow.read(*name.split("/")), ns)
    l, t, r, b = ns.Northrend.rect.values()
    out = [[], [], [], []]
    for name, (_, x0, y0, x1, y1) in sorted((k, list(z.values())[:5]) for k, z in ns.Zones.items()):
        x, y = (x0 + x1) / 2, (y0 + y1) / 2
        out[2 if x > 1052 else 3 if l < x < r and t < y < b else 0 if x < 500 else 1].append(name)
    return "T.world = { %s }\n" % ", ".join('{ file = "%s", %s }' % (c, ", ".join('{ "%s", "%s" }' % (z, z) for z in zones)) for c, zones in zip(CONTINENTS, out))



class Play(wow.Game):
    def begin(self, before=""):
        """the others' addons are there too, but for what `before` takes away"""
        self.start(play_lua() + world() + before, login=False)
        self.P = self.T.play
        self.P.settings = self.lua.table(*re.findall(r"(?m)^\t(\w+) = (?:true|false),", wow.read("Core", "Settings.lua").split("}")[0]))
        self.P.Do("load", self.T.Fire, "ADDON_LOADED", "OpenMap")
        self.P.Do("enter", self.T.Fire, "PLAYER_ENTERING_WORLD")
        self.P.Ready(self.ns)
        for kind in self.ns.Townsfolk.KINDS.values():
            self.lua.globals().table.insert(self.P.settings, kind.set.key)
        for key in ("gather_mines", "gather_herbs"):
            self.lua.globals().table.insert(self.P.settings, key)

    def fine(self):
        found = list(self.P.list.values())
        self.assertEqual(found, [], "\n\n" + "\n\n".join(found[:20]))
        # its own pictures are there, whatever was shown
        mine = {f for f in self.P.files if f.startswith("Interface\\AddOns\\OpenMap\\")}
        gone = sorted(f for f in mine if not any(os.path.isfile(os.path.join(wow.ADDON, *f.split("\\")[3:]) + end) for end in ("", ".blp", ".tga")))
        self.assertEqual(gone, [])

    def test_a_tour_of_everything(self):
        self.begin()
        self.P.Tour()
        self.fine()

    def test_a_tour_in_spanish_with_all_of_it_on(self):
        """with the addons it reads; and there's nothing of its own it says in English"""
        self.begin("T.locale, T.faction = 'esES', 'Horde'\n" + OTHERS)
        said = self.lua.eval("function(L) local out, meta = {}, getmetatable(L); local old = meta.__index; "
                             "meta.__index = function(t, k) out[k] = true; return old(t, k) end; return out end")(self.ns.L)
        for key in self.P.settings.values():
            self.ns.Set(key, True)
        self.P.Tour()
        self.fine()
        # (but for the places' names, which are the game's)
        names = "".join(wow.read("Data", name) for name in ("Points.lua", "Dungeons.lua", "Places.lua"))
        self.assertEqual(sorted(k for k in said if '"' + k not in names), [])

    def test_anything_in_any_order(self):
        """as each side, in both languages, with and without the addons it reads, and with what it saved spoilt"""
        for n, (locale, faction, before) in enumerate((("enUS", "Alliance", ""), ("esES", "Horde", OTHERS), ("enUS", "Horde", OTHERS + SPOILT), ("deDE", "Alliance", SPOILT))):
            for seed in range(SEEDS):
                with self.subTest(locale=locale, faction=faction, seed=seed * 10 + n):
                    self.begin("T.locale, T.faction = '%s', '%s'\n%s" % (locale, faction, before))
                    self.P.Play(PLAYS, seed * 10 + n)
                    self.fine()


if __name__ == "__main__":
    unittest.main()
