"""Where the townsfolk, rare mobs and portals are: wotlk/OpenMap_Places/Places.lua, with the addon beside OpenMap that holds it.

    python tools/wotlk/folk.py <Questie-335 folder> <client folder> <folder with AzerothCore's gameobject.sql>

The game's files don't say where its people stand: that's the server's. The places here are AzerothCore's
(https://github.com/azerothcore/azerothcore-wotlk, GPL version 2 or later), as the tables that Questie-335 generates from them
have them (GPL version 3); the portals, which Questie hasn't got, are from AzerothCore's own table
(data/sql/base/db_world/gameobject.sql). The client is for how its maps lie. What this writes is theirs and under the GPL version 3, so it's an addon of its own, with its own
licence, and not a part of OpenMap.
"""
import os
import re
import shutil
import sys

from lupa.lua51 import LuaRuntime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import client as wow  # noqa: E402
import points  # noqa: E402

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
# the portals that are always there, by the game's number for them (gameobject_template's): { the map they go to, whose they are }.
# Not here: the Wrathgate battles', the death knights' own, and those within a city
PORTALS = {
    183325: ("Stormwind", "A"), 183322: ("Ironforge", "A"), 183317: ("Darnassis", "A"), 183321: ("TheExodar", "A"),      # Shattrath's
    183323: ("Ogrimmar", "H"), 183327: ("Undercity", "H"), 183326: ("ThunderBluff", "H"), 183324: ("SilvermoonCity", "H"),
    187056: ("Sunwell", "AH"),
    190960: ("Stormwind", "A"), 191008: ("Ironforge", "A"), 191006: ("Darnassis", "A"), 191007: ("TheExodar", "A"),      # Dalaran's
    191009: ("Ogrimmar", "H"), 191012: ("Undercity", "H"), 191011: ("ThunderBluff", "H"), 191010: ("SilvermoonCity", "H"),
    191013: ("ShattrathCity", "A"), 191014: ("ShattrathCity", "H"), 193604: ("CavernsOfTime", "AH"), 193772: ("LakeWintergrasp", "AH"),
    195141: ("BlastedLands", "A"), 195142: ("BlastedLands", "H"),                                                        # the capitals'
    195139: ("Stormwind", "A"), 195140: ("Ogrimmar", "H"),                                                               # by the Dark Portal
    184503: ("SilvermoonCity", "H"), 184502: ("Undercity", "H")}                                                         # the orbs
# the Dark Portal's two sides, as the client's AreaTrigger has them (4354, 4352)
DARK = ((0, -11908.9, -3209.1, "Hellfire"), (530, -247.68, 895.67, "BlastedLands"))
# one to Wintergrasp in each side's quarter of Dalaran, and the same number for both: by how far north it is
WINTERGRASP, QUARTERS = 193772, 5800
ORBS = {184503: 184502, 184502: 184503}     # each comes out at the other
ARRIVAL = 187335                            # "Portal from Shattrath City", on Quel'Danas
# in a cave, and where the way down to it is on our map, as Media/Caves has its floor: the Pools of Vision, under Thunder Bluff
CAVE, MOUTH = (187.313, 396.47, 190.918, 399.886), (190.56, 399.8)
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


def portals(rows, at, ends=()):
    """[(x, y, whose, where to, the x and y it comes out at, unless it's a city, and, in a cave, those of the
    way down to it)] from a gameobject table's lines; at(the game's
    map, north, west) is where that is on ours; ends: those known already, by where to"""
    out, ends = [], dict(ends)
    for (m, x, y, to), (*_, here) in zip(DARK, DARK[::-1]):
        ends[here] = at(m, x, y)
        out.append((*ends[here], "AH", to, to))
    for line in rows:
        found = re.match(r"\((\d+),\s*(\d+),\s*(\d+),", line)
        id_ = found and int(found[2])
        if id_ not in PORTALS and id_ != ARRIVAL:
            continue
        # (guid, id, map, zone, area, which difficulties, which phases, north, west)
        row = [v.strip(" '") for v in line.strip()[1:].split(",")[:9]]
        north, west = float(row[7]), float(row[8])
        spot = at(int(row[2]), north, west)
        if id_ == ARRIVAL:
            ends["Sunwell"] = spot
        elif spot:
            to, whose = PORTALS[id_]
            if id_ == WINTERGRASP:
                whose = "A" if north < QUARTERS else "H"
            if id_ in ORBS:
                ends[id_] = spot
            out.append((*spot, whose, to, ORBS.get(id_, to)))
    return [(*p[:4], *ends.get(p[4], ()), *(MOUTH if CAVE[0] < p[0] < CAVE[2] and CAVE[1] < p[1] < CAVE[3] else ())) for p in out]


def text(found):
    def said(s):
        return '"%s"' % s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")
    out = ["-- Generated by tools/wotlk/folk.py from Questie-335's tables of AzerothCore's data; regenerate rather than edit.",
           "-- GNU General Public License version 3: see LICENSE and README.md.",
           "-- By kind (OpenMap's Map/Townsfolk.lua): { x, y on its map, whose (A, H, AH), name, what's under it, from level, to, rank }",
           "-- (a portal's name is the map it goes to, and then x and y it comes out at, unless it's a city;",
           "-- in a cave, those of the way down to it too)", "",
           "OpenMap_Places = {"]
    for kind, places in sorted(found.items()):
        out.append("\t[%s] = {" % said(kind))
        for x, y, whose, name, *more in sorted(set(places)):
            end = [said(whose), said(name)] if name else []
            if kind == "portal":
                end += ["%.2f" % v for v in more]
            elif name:
                end += [said(more[0])] + ["%d" % v for v in more[1:]]
            out.append("\t\t{ %s }," % ", ".join(["%.2f" % x, "%.2f" % y] + end))
        out.append("\t},")
    return "\n".join(out + ["}", ""])


def run(folder, client, tables, out=OUT):
    rects = {}
    for path in ZONES:
        with open(path, encoding="utf-8") as f:
            rects.update(zones(f.read()))
    with open(os.path.join(REPO, "wotlk", "OpenMap", "Data", "Places.lua"), encoding="utf-8") as f:
        caverns = tuple(map(float, re.search(r'"Caverns of Time", ([\d.]+), ([\d.]+)', f.read()).groups()))
    found = folk(Questie(folder), rects)
    with wow.Client(client) as c, open(os.path.join(tables, "gameobject.sql"), encoding="utf-8") as f:
        found["portal"] = portals(f, points.Ground(c).at, {"CavernsOfTime": caverns})
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "Places.lua"), "w", encoding="utf-8", newline="\n") as f:
        f.write(text(found))
    shutil.copyfile(os.path.join(folder, "LICENSES", "GPL-3.0.txt"), os.path.join(out, "LICENSE"))
    print(", ".join("%d %s" % (len(set(v)), k) for k, v in sorted(found.items())))


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    run(*sys.argv[1:])
