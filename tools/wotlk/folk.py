"""Where the townsfolk and rare mobs are: wotlk/OpenMap_Places/Places.lua, with the addon beside OpenMap that holds it.

    python tools/wotlk/folk.py <Questie-335 folder>

The game's files don't say where its people stand: that's the server's. The places here are AzerothCore's
(https://github.com/azerothcore/azerothcore-wotlk, GPL version 2 or later), as the tables that Questie-335 generates from them
have them (GPL version 3). What this writes is theirs and under the GPL version 3, so it's an addon of its own, with its own
licence, and not a part of OpenMap.
"""
import os
import re
import shutil
import sys

from lupa.lua51 import LuaRuntime

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ZONES = [os.path.join(REPO, "wotlk", "OpenMap", "Data", n + ".lua") for n in ("Zones", "Outland", "Northrend")]
OUT = os.path.join(REPO, "wotlk", "OpenMap_Places")
WANDER = 6                                  # past so many places in a zone, it's one who walks about: one place

FLAGS = {"vendor": 128, "repair": 4096, "innkeeper": 65536, "banker": 131072, "auctioneer": 2097152, "stable": 4194304}
TRAINER = 16
RANKS = (2, 4)                              # rare elite, rare
ARROWS = {2512, 2515, 3030, 11285, 28053, 28056, 41586, 2516, 2519, 3033, 11284, 28060, 28061, 41584}
CLASSES = ("Warrior", "Paladin", "Hunter", "Rogue", "Priest", "Shaman", "Mage", "Warlock", "Druid", "Death Knight")
TRADES = {"FIRST_AID": "firstaid"}          # Questie's name for a trade -> ours, where it isn't the same in small letters
OTHER = {"RIDING", "WEAPON_MASTER"}
# the trades of those its lists haven't got, from what's under their name
WORDS = (("alchem", "alchemy"), ("blacksmith", "blacksmithing"), ("armorsmith", "blacksmithing"), ("weaponsmith", "blacksmithing"),
         ("enchant", "enchanting"), ("engineer", "engineering"), ("herbal", "herbalism"), ("inscription", "inscription"),
         ("jewelcraft", "jewelcrafting"), ("leatherwork", "leatherworking"), ("mining", "mining"), ("miner", "mining"),
         ("skinn", "skinning"), ("tailor", "tailoring"), ("cook", "cooking"), ("chef", "cooking"), ("fish", "fishing"),
         ("first aid", "firstaid"), ("physician", "firstaid"))
FILES = ("Database/AzerothCore/acoreNpcDB.lua", "Database/AzerothCore/acoreItemDB.lua", "Database/AzerothCore/acoreObjectDB.lua",
         "Modules/QuestieMenu/Mailboxes.lua", "Modules/QuestieMenu/ProfessionTrainers.lua", "Database/Zones/zoneTables.lua")


def zones(text):
    """{the game's number of a zone's map: (left, top, right, bottom)} of OpenMap's"""
    found = re.findall(r"^\t\w+ = \{ (\d+), (-?[\d.]+), (-?[\d.]+), (-?[\d.]+), (-?[\d.]+)", text, re.M)
    return {int(f[0]): tuple(map(float, f[1:])) for f in found}


class Questie:
    """its tables, run in Lua"""

    def __init__(self, folder):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute("UnitFactionGroup, UnitClass = function() end, function() end M = {} QuestieLoader = { ImportModule = function(_, n) M[n] = M[n] or {} return M[n] end }"
                         " QuestieLoader.CreateModule = QuestieLoader.ImportModule")
        run = self.lua.eval("function(s, n) assert(loadstring(s, '@' .. n))() end")
        for name in FILES:
            with open(os.path.join(folder, *name.split("/")), encoding="utf-8") as f:
                run(f.read(), name)
        self.lua.execute("""function Whole(d)
            if not d.__questieSourceChunks then return d end
            local o = {}
            for i = 1, #d do for k, v in pairs(assert(loadstring(d[i]))()) do o[k] = v end end
            return o
        end""")
        modules, whole = self.lua.globals().M, self.lua.globals().Whole
        db = modules.QuestieDB
        self.npcs, self.npc = whole(db.npcData), dict(db.npcKeys)
        self.items, self.item = whole(db.itemData), dict(db.itemKeys)
        self.objects, self.object = whole(db.objectData), dict(db.objectKeys)
        self.areas = dict(modules.ZoneDB.private.areaIdToUiMapId)
        self.seasonal = set(db.seasonalVendorEvents or ())
        self.boxes = list(modules.Townsfolk.GetMailboxes().values())
        self.trainers = {i: TRADES.get(k, "other" if k in OTHER else k.lower())
                         for k, ids in modules.Townsfolk.GetProfessionTrainers().items() for i in ids.values()}


def kinds(id_, name, sub, bits, rank, arrows, trainers):
    """what someone is, as the addon's options have them"""
    if name.startswith("[") or name.endswith((" Vendor", " Trainer")) and not sub:      # (the makers' own, for trying things out)
        return []
    out = [k for k, flag in FLAGS.items() if bits & flag]
    if id_ in arrows:
        out.append("ammo")
    if rank in RANKS:
        out.append("rare")
    if bits & TRAINER:
        under = sub.lower()
        trade = trainers.get(id_)
        if trade is None and "pet trainer" in under:
            trade = "pet"
        trade = trade or next((t for word, t in WORDS if word in under), None)
        trade = trade or next(("class " + c for c in CLASSES if c.lower() in under), "other")
        out.append(trade)
    return out


def middle(places):
    """of someone's places, the nearest to the middle of them all"""
    x, y = (sum(p[i] for p in places) / len(places) for i in (0, 1))
    return min(places, key=lambda p: (p[0] - x) ** 2 + (p[1] - y) ** 2)


def spots(spawns, areas, rects):
    """[(x, y)] on the stitched map; what's on no zone of it is left out"""
    out = []
    for area, places in sorted((spawns or {}).items()):
        rect = rects.get(areas.get(area))
        on = [(p[1], p[2]) for p in places.values() if p[1] and p[2] and p[1] >= 0] if rect else []
        for mx, my in [middle(on)] if len(on) > WANDER else on:
            left, top, right, bottom = rect
            out.append((left + (right - left) * mx / 100, top + (bottom - top) * my / 100))
    return out


def folk(questie, rects):
    """{kind: [(x, y, whose, name, what's under it, from level, to, rank)]}"""
    q, out = questie, {}
    arrows = {i for item in ARROWS if q.items[item] for i in (q.items[item][q.item["vendors"]] or {}).values()}
    for id_, n in sorted(q.npcs.items()):
        name, sub = n[q.npc["name"]] or "", n[q.npc["subName"]] or ""
        rank, whose = n[q.npc["rank"]] or 0, n[q.npc["friendlyToFaction"]] or ""
        what = [] if id_ in q.seasonal else kinds(id_, name, sub, n[q.npc["npcFlags"]] or 0, rank, arrows, q.trainers)
        for kind in what:
            if whose or kind == "rare":
                for x, y in spots(n[q.npc["spawns"]], q.areas, rects):
                    out.setdefault(kind, []).append((x, y, whose, name, sub, n[q.npc["minLevel"]] or 0, n[q.npc["maxLevel"]] or 0, rank))
    for id_ in q.boxes:
        for x, y in spots(q.objects[id_] and q.objects[id_][q.object["spawns"]], q.areas, rects):
            out.setdefault("mailbox", []).append((x, y, "", "", "", 0, 0, 0))
    return out


def text(found):
    def said(s):
        return '"%s"' % s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")
    out = ["-- Generated by tools/wotlk/folk.py from Questie-335's tables of AzerothCore's data; regenerate rather than edit.",
           "-- GNU General Public License version 3: see LICENSE and README.md.",
           "-- By kind (OpenMap's Map/Townsfolk.lua): { x, y on its map, whose (A, H, AH), name, what's under it, from level, to, rank }", "",
           "OpenMap_Places = {"]
    for kind, places in sorted(found.items()):
        out.append("\t[%s] = {" % said(kind))
        for x, y, whose, name, sub, low, high, rank in sorted(set(places)):
            end = [said(whose), said(name), said(sub), "%d" % low, "%d" % high, "%d" % rank] if name else []
            out.append("\t\t{ %s }," % ", ".join(["%.2f" % x, "%.2f" % y] + end))
        out.append("\t},")
    return "\n".join(out + ["}", ""])


def run(folder, out=OUT):
    rects = {}
    for path in ZONES:
        with open(path, encoding="utf-8") as f:
            rects.update(zones(f.read()))
    found = folk(Questie(folder), rects)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "Places.lua"), "w", encoding="utf-8", newline="\n") as f:
        f.write(text(found))
    shutil.copyfile(os.path.join(folder, "LICENSES", "GPL-3.0.txt"), os.path.join(out, "LICENSE"))
    print(", ".join("%d %s" % (len(set(v)), k) for k, v in sorted(found.items())))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    run(sys.argv[1])
