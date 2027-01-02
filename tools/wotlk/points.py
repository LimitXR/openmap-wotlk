"""What the addon marks on the map from the client's tables, and the maps of its dungeons and raids:
wotlk/OpenMap/Data/Points.lua and Dungeons.lua, Media/Dungeons and Media/Marks.

    python tools/wotlk/points.py <client folder> <dungeon maps' archive> <ship's picture> <cursors' archive> <icons' sheet> <DragonUI's marks>

3.3.5a has maps of the Northrend dungeons only. The archive (patch-enUS-M.MPQ, which players put in Data/enUS) has the ones
Blizzard drew later for the older dungeons, with the tables that say how they lie; its maps go in the addon, the client's
own are used from the client. The ship is the later client's Interface/Garrison/ShipsCargoShipMap.blp, which upstream marks
boats with. The cursors (NeticSoul's patch-y.mpq) are the later client's too: the vendors' mark. So is the sheet of
map icons (its Interface/Minimap/ObjectIconsAtlas, as Questie-335's Icons/instance_icons.blp has it): the spirit healers'
and rare mobs'. The dungeons' and raids' are on DragonUI's own sheet of them (its Textures/WorldMap/mappins.blp). The
portals' are the client's own icons for the mages', cut round. The older ones' floors have upstream's names (tools/upstream/data).
"""
import io
import math
import os
import re
import shutil
import struct
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bake  # noqa: E402
import client as wow  # noqa: E402
import extract  # noqa: E402
import inside  # noqa: E402
import minimap  # noqa: E402
import mpq  # noqa: E402
import outland  # noqa: E402
import world  # noqa: E402

UPSTREAM = os.path.join(HERE, "..", "upstream", "data")
OUTLAND, NORTHREND = 530, 571

# The ships and zeppelins of 3.3.5a, by their TaxiPath: the tables name no ports, and keep paths nothing sails any more
# (295, Menethil Harbor - Auberdine: The Bravery has gone from Stormwind instead since 3.0.2) and quests' and tests'.
# Routes: https://warcraft.wiki.gg/wiki/Boats, https://warcraft.wiki.gg/wiki/The_Bravery,
# https://warcraft.wiki.gg/wiki/Travel_guide_to_Zeppelins_and_Boats
# path: (kind, whose, (port, its zone) at each stop, in the path's order)
SAILINGS = {
    241: ("boat", None, ("Ratchet", "The Barrens"), ("Booty Bay", "Stranglethorn Vale")),
    285: ("zeppelin", "Horde", ("Grom'gol Base Camp", "Stranglethorn Vale"), ("Orgrimmar", "Durotar")),
    292: ("boat", "Alliance", ("Menethil Harbor", "Wetlands"), ("Theramore Isle", "Dustwallow Marsh")),
    293: ("boat", "Alliance", ("Rut'theran Village", "Teldrassil"), ("Auberdine", "Darkshore")),
    301: ("zeppelin", "Horde", ("Grom'gol Base Camp", "Stranglethorn Vale"), ("Undercity", "Tirisfal Glades")),
    302: ("zeppelin", "Horde", ("Orgrimmar", "Durotar"), ("Undercity", "Tirisfal Glades")),
    303: ("boat", "Alliance", ("Feathermoon Stronghold", "Feralas"), ("The Forgotten Coast", "Feralas")),
    503: ("boat", "Alliance", ("Valaar's Berth", "Azuremyst Isle"), ("Auberdine", "Darkshore")),
    712: ("zeppelin", "Horde", ("Warsong Hold", "Borean Tundra"), ("Orgrimmar", "Durotar")),
    737: ("zeppelin", "Horde", ("Vengeance Landing", "Howling Fjord"), ("Undercity", "Tirisfal Glades")),
    799: ("boat", None, ("Unu'pe", "Borean Tundra"), ("Moa'ki Harbor", "Dragonblight")),
    964: ("boat", "Alliance", ("Menethil Harbor", "Wetlands"), ("Valgarde", "Howling Fjord")),
    965: ("boat", "Alliance", ("Stormwind Harbor", "Stormwind City"), ("Valiance Keep", "Borean Tundra")),
    967: ("boat", "Alliance", ("Stormwind Harbor", "Stormwind City"), ("Auberdine", "Darkshore")),
    1079: ("boat", None, ("Moa'ki Harbor", "Dragonblight"), ("Kamagua", "Howling Fjord")),
    1221: ("zeppelin", "Horde", ("Thunder Bluff", "Mulgore"), ("Orgrimmar", "Durotar")),
}
# those whose ghosts' way back (Map) isn't given: the triggers of their own ways in (AreaTrigger)
DOORS = {533: (5191, 5192, 5193, 5194), 724: (5869,), 550: (4470,), 552: (4468,), 553: (4467,), 554: (4469,)}
# those whose portal is deep under the ground, far from where people go down to it: marked at the building they go in by,
# where the terrain's files have it (World/wmo/Dungeon/...), until the map's so close that the cave shows. Blackrock Mountain's
# are left: each is inside the mountain
GATES = {
    36: r"AZ_Deadmines\AZ_Deadmines_A", 43: r"KL_Wailing\WailingCaverns_Teeth", 48: r"KL_Blackfathom\Blackfathom",
    70: r"KZ_Uldaman\KZ_Uldaman_A", 90: r"KZ_Gnomeragon\KZ_Gnomeragon", 109: r"SunkenTemple\AZ_SunkenTemple",
    **dict.fromkeys((269, 534, 560, 595), r"CavernsOfTime\CavernsOfTime"),
    **dict.fromkeys((545, 546, 547, 548), r"OL_Coilfang\Coilfang_ZangarEntrance"),
    **dict.fromkeys((615, 724), r"..\Northrend\Buildings\Wyrmrest"),
}
# those with a way in for each part: its number in the dungeon finder, the floor of its map you come in on (Dungeons.lua's order;
# upstream's DungeonMaps.lua has each one's wing) and where. (AreaTrigger). Dire Maul's own doors are deep within its walls, where
# the zone's map has mountains: they're at the gate that map has drawn (on ours) until its buildings show (caves.py), but for the
# east's back door, which is out in Feralas
GATE, BACK = (165.05, 474.6), 3185
WINGS = {429: ((34, 5, (3183, 3184, BACK)), (36, 2, (3186, 3187)), (38, 1, (3189,)))}
GROUND = {0: "Azeroth", 1: "Kalimdor", OUTLAND: "Expansion01", NORTHREND: "Northrend"}      # the maps' folders
UNUSED = {169, 44, 598}                                     # instances nobody can go into
EVENTS = {285, 286, 287, 288}                               # the dungeon finder's holiday bosses
NAMES = {534: "Hyjal Summit", 269: "The Black Morass", 560: "Old Hillsbrad Foothills", 580: "Sunwell Plateau",
         543: "Hellfire Ramparts", 585: "Magisters' Terrace"}
LATER = {"Lord Godfrey's Chamber"}                          # a floor's name from after 3.3.5a
# flight masters friendly to both sides, though the table has one side's mount only:
# https://warcraft.wiki.gg/wiki/Morlia_Doomwing, https://warcraft.wiki.gg/wiki/Grimwing
BOTH = {"The Shadow Vault, Icecrown", "Acherus: The Ebon Hold"}
# ... and the other way round: https://warcraft.wiki.gg/wiki/Du%27ga, https://warcraft.wiki.gg/wiki/Halu
ONE = {"Zabra'jin, Zangarmarsh": "Horde", "Orebor Harborage, Zangarmarsh": "Alliance"}
# nodes no flight master stands at: the Skyguard's own flights, and quests'
NOBODY = r"Quest|Generic|Transport|Filming|\(to |Beach|^Skettis$|^Ogri'La$"
TOGETHER = 60                                               # yards: a path's stops nearer than this are one quay

Dungeon = dict


class Ground:
    """where the game's yards are on the stitched map"""

    def __init__(self, client):
        self.zones = {z.name: z for z in extract.placed(client)}
        self.moved = extract.listed()["moved"]
        rows = client.dbc("WorldMapArea")
        self.outer = [(r.int(8), [r.float(i) for i in range(4, 8)]) for r in rows
                      if r.int(1) == OUTLAND and r.int(8) >= 0 and r.text(3) in self.zones]
        self.outland = outland.placed(client)
        self.north = next([r.float(i) for i in range(4, 8)] for r in rows if r.text(3) == "Northrend")

    def at(self, game_map, x, y):
        """x north, y west, as the tables give them; None off the map (instances)"""
        if game_map in extract.WORLD_PARTS:
            return extract.to_plane(game_map, y, x)
        if game_map == NORTHREND:
            left, right, top, bottom = self.north
            l, t, w, h = world.NORTHREND
            return l + (left - y) / (left - right) * w, t + (top - x) / (top - bottom) * h
        if game_map == OUTLAND:                             # (the blood elves' and draenei's lands)
            for part, (left, right, top, bottom) in self.outer:
                if right <= y <= left and bottom <= x <= top:
                    north, west = self.moved[str(part)]
                    return extract.to_plane(part, y + west, x + north)
            x, y = outland.at(self.outland, (x, y))
            left, top, right, bottom = self.outland.rect
            return (x, y) if left < x < right and top < y < bottom else None
        return None


def docks(client, ground):
    """[(kind, whose, x, y, port, zone, the other end's place in the list)]"""
    stops, out = {}, []
    for r in client.dbc("TaxiPathNode"):
        if r.int(8) and r.int(1) in SAILINGS:
            stops.setdefault(r.int(1), []).append((r.int(2), r.int(3), r.float(4), r.float(5)))
    for path, (kind, whose, *ports) in sorted(SAILINGS.items()):
        ends = []
        for _, where, x, y in sorted(stops[path]):
            if not any(e[0] == where and math.dist(e[1:], (x, y)) < TOGETHER for e in ends):
                ends.append((where, x, y))
        assert len(ends) == 2, path
        for i, ((port, zone), end) in enumerate(zip(ports, ends)):
            out.append((kind, whose, *ground.at(*end), port, zone, len(out) + (2 if i == 0 else 0)))
    return out


def flights(client, ground):
    """[(name, whose, x, y)]: the flight masters', which people fly from and to; the quests' and battles' flights,
    and places nothing flies to, are nodes too"""
    ways = {(r.int(1), r.int(2)) for r in client.dbc("TaxiPath")}
    served = {a for a, b in ways if (b, a) in ways}
    out = []
    for r in client.dbc("TaxiNodes"):
        name, horde, alliance = r.text(5), r.int(22), r.int(23)
        if not name or not (horde or alliance) or r.int(0) not in served or re.search(NOBODY, name):
            continue
        at = ground.at(r.int(1), r.float(2), r.float(3))
        if at and (0 < at[0] < extract.WIDTH and 0 < at[1] < extract.HEIGHT or r.int(1) == OUTLAND):
            whose = ONE.get(name) or (None if horde and alliance or name in BOTH else "Horde" if horde else "Alliance")
            if ", The Dark Portal, " in name:                # (the one that begins with its zone)
                name = "The Dark Portal, " + name.split(", ")[0]
            out.append((name, whose, *at))
    return out


def _lua_table(name, key):
    with open(os.path.join(UPSTREAM, name), encoding="utf-8") as f:
        text = f.read()
    return {int(m[1]): m[2] for m in re.finditer(r"^\t\[(\d+)\] = \{%s\n(.*?)^\t\}," % key, text, re.M | re.S)}


def upstream_floors():
    """{ map: [each floor's name, or None] }"""
    return {k: [(m := re.search(r'name = "(.+?)"', line)) and m[1] for line in body.strip().split("\n")]
            for k, body in _lua_table("DungeonMaps.lua", "[^\n]*").items()}


class Later:
    """the archive with the maps drawn later, read as the client's own are"""

    def __init__(self, path):
        self.archive = mpq.Archive(path)
        names = self.archive.read("(listfile)").decode("latin-1").split("\r\n")
        self.files = {n.casefold() for n in names}

    def dbc(self, name):
        data = self.archive.read("DBFilesClient\\%s.dbc" % name)
        _, rows, fields, size, strings = struct.unpack_from("<4s4I", data)
        assert size == fields * 4 and len(data) == 20 + rows * size + strings
        return [wow.Row(data, 20 + i * size, data[20 + rows * size:]) for i in range(rows)]


def pictures(name, floor):
    return ["Interface\\WorldMap\\%s\\%s%s%d.blp" % (name, name, "%d_" % floor if floor else "", i) for i in range(1, 13)]


def dungeons(client, later):
    """{ map: { name, raid, parts, file, floors, own } }"""
    def has(path):
        return path.casefold() in later.files

    def picture(file, floor):
        """a floor's first piece, the archive's or the client's own; None without one"""
        path = pictures(file, floor)[0]
        try:
            return later.archive.read(path) if has(path) else client.read(path)
        except wow.Missing:
            return None
    areas = {r.int(1): r.text(3) for r in later.dbc("WorldMapArea")}
    levels, finder = {}, {}
    for r in later.dbc("DungeonMap"):
        levels.setdefault(r.int(1), set()).add(r.int(2))
    for r in client.dbc("LFGDungeons"):
        if r.int(26) in (1, 2) and r.int(24) == 0 and r.int(0) not in EVENTS:
            finder.setdefault(r.int(23), []).append((r.int(18), r.int(0), r.text(1), min(r.int(19), 80)))
    floors_, out = upstream_floors(), {}
    for r in client.dbc("Map"):
        id_ = r.int(0)
        if r.int(2) not in (1, 2) or id_ in UNUSED or id_ not in finder:
            continue
        file = areas.get(id_)
        drawn = {f: p for f in [0] + sorted(levels.get(id_, ())) if file and (p := picture(file, f))}
        floors = [f for f in drawn if f or drawn[0] != drawn.get(1)]     # (a few have their first floor twice)
        names = floors_.get(id_, [])
        names = names if len(names) == len(floors) else []
        name = NAMES.get(id_) or r.text(5).split(": ", 1)[-1 if ":" in r.text(5) and id_ != 619 else 0]
        out[id_] = Dungeon(name=name, raid=r.int(2) == 2, parts=sorted(finder[id_]), file=file, floors=floors,
                           names=[n if n and n != name and n not in LATER else None for n in names] or [None] * len(floors),
                           own=bool(floors) and has(pictures(file, floors[0])[0]),
                           door=(r.int(59), r.float(60), r.float(61)))
    return out


def gate(client, game_map, x, y, building):
    """where a building near there stands, north and west"""
    path = os.path.normpath("World\\wmo\\Dungeon\\%s.wmo" % building).replace("/", "\\")
    name, (col, row) = GROUND[game_map], (int(32 - v / minimap.TILE) for v in (y, x))
    for c in range(col - 1, col + 2):
        for r in range(row - 1, row + 2):
            try:
                at = inside.stands(client.read("World\\Maps\\%s\\%s_%d_%d.adt" % (name, name, c, r)), path)
            except wow.Missing:
                continue
            if at:
                return inside.turned(*at[:2])[:2]
    raise RuntimeError("the terrain has no " + building)


def entrances(client, ground, found):
    """[(x, y, map, its portal's x and y if it isn't marked there, or after that { wing, floor } for a door to one part of it)]"""
    triggers = {r.int(0): (r.int(1), r.float(2), r.float(3)) for r in client.dbc("AreaTrigger")}
    out = []
    for id_, d in sorted(found.items()):
        where, x, y = d["door"]
        if id_ in WINGS:
            parts = [p[1] for p in d["parts"]]
            for part, floor, spots in WINGS[id_]:
                more = {"wing": parts.index(part) + 1, "floor": floor}
                out += [(*ground.at(*triggers[t]), id_, {**more, "back": True}) if t == BACK
                        else (*GATE, id_, *ground.at(*triggers[t]), more) for t in spots]
            continue
        if id_ in DOORS:
            spots = [triggers[t] for t in DOORS[id_]]
            where, x, y = spots[0][0], *(sum(s[i] for s in spots) / len(spots) for i in (1, 2))
        at = (x or y) and ground.at(where, x, y)
        if at:
            out.append((*ground.at(where, *gate(client, where, x, y, GATES[id_])), id_, *at) if id_ in GATES else (*at, id_))
    return out


# WorldSafeLocs that no spirit healer stands at: where battlegrounds, a boat or an arena put you, the makers' own places, and
# those of the cities, whose dead go to the graveyard outside (as the server's own spawns have it)
NO_HEALER = {1, 33, 102, 107, 589, 809, 810, 829, 830, 891, 892, 917, 938, 1246, 1373, 1374, 1375, 1377, 1378, 1476, 1493, 1681, 1691,
             1036, 1291, 1298}


def graves(client, ground):
    """[(x, y)]: the graveyards"""
    out = []
    for r in client.dbc("WorldSafeLocs"):
        # (Outland's edges have hundreds that say where the body goes of who falls off)
        at = r.int(0) not in NO_HEALER and not re.search("Corpse (Location|Catcher)", r.text(5)) and ground.at(r.int(1), r.float(2), r.float(3))
        if at and not any(math.dist(at, o) < 0.5 for o in out):
            out.append(at)
    return out


# what the sides fight over (AreaPOI): the marks those have while nobody holds them (a tower, Halaa, a wyvern camp, and
# Wintergrasp's workshops and fortress); its walls are left out, and the graveyards that go with them
UNHELD = {6, 31, 47, 65, 74}


def holds(client, ground):
    """[(x, y, mark, name)]: a place has a row for each state it can be in, which the server picks from (WorldState)"""
    out = []
    for r in client.dbc("AreaPOI"):
        at = r.int(52) and r.int(2) in UNHELD and ground.at(r.int(15), r.float(12), r.float(13))
        if at and not any(math.dist(at, o[:2]) < 0.5 for o in out):
            out.append((*at, r.int(2), r.text(18)))
    return out


def _q(text):
    return "nil" if text is None else '"%s"' % text.replace('"', '\\"')


def points_lua(docked, flown, doors, buried, held):
    out = ["-- Generated by tools/wotlk/points.py from a 3.3.5a client's tables; regenerate rather than edit.", "",
           "local _, ns = ...", "",
           "-- each quay and zeppelin tower: { kind, whose (nil: anyone's), x, y, port, zone, the other end's place in this list }", "ns.Docks = {"]
    out += ["\t{ %s, %s, %.2f, %.2f, %s, %s, %d }," % (_q(k), _q(w), x, y, _q(p), _q(z), to) for k, w, x, y, p, z, to in docked]
    out += ["}", "", "-- the flight masters: { name, whose (nil: both's), x, y }", "ns.Flights = {"]
    out += ["\t{ %s, %s, %.2f, %.2f }," % (_q(n), _q(w), x, y) for n, w, x, y in flown]
    out += ["}", "", "-- the ways into dungeons and raids: { x, y, Dungeons.lua's number, and where its portal is if that's deep in a cave;",
            "-- wing = which of its parts it's the door of, floor = the one of its map you come in on, back = it's a back door }", "ns.Entrances = {"]
    out += ["\t{ %.2f, %.2f, %d%s }," % (x, y, id_, "".join(", wing = %d, floor = %d%s" % (v["wing"], v["floor"], ", back = true" if "back" in v else "") if isinstance(v, dict) else ", %.2f" % v for v in door)) for x, y, id_, *door in doors]
    out += ["}", "", "-- the graveyards, each with its spirit healer: { x, y }", "ns.Graves = {"]
    out += ["\t{ %.2f, %.2f }," % at for at in buried]
    out += ["}", "", "-- what the two sides fight over out in the world: { x, y, its mark's number while it's nobody's, name }", "ns.Holds = {"]
    out += ["\t{ %.2f, %.2f, %d, %s }," % (x, y, mark, _q(name)) for x, y, mark, name in held]
    return "\n".join(out + ["}", ""])


def dungeons_lua(found):
    out = ["-- Generated by tools/wotlk/points.py from a 3.3.5a client's tables; regenerate rather than edit. The",
           "-- older dungeons' floors have upstream's names (Data/Forever/DungeonMaps.lua).",
           "-- By the game's number for the instance: its name; raid; its parts as the dungeon finder has them { number, name, from level, to };",
           "-- file: its map's name (GetMapInfo's); floors: the numbers in its pictures' names (0: none), and `names` theirs;",
           "-- own: its pictures are in Media/Dungeons, not the client's.",
           "", "local _, ns = ...", "", "ns.Dungeons = {"]
    for id_, d in sorted(found.items()):
        out.append("\t[%d] = { name = %s,%s" % (id_, _q(d["name"]), " raid = true," if d["raid"] else ""))
        out.append("\t\tparts = { %s }," % ", ".join("{ %d, %s, %d, %d }" % (n, _q(t), lo, hi) for lo, n, t, hi in d["parts"]))
        if d["floors"]:
            names = "" if not any(d["names"]) else ", names = { %s }" % ", ".join(_q(n) if n else "false" for n in d["names"])
            out.append("\t\tfile = %s, floors = { %s }%s%s," % (_q(d["file"]), ", ".join(map(str, d["floors"])), names, ", own = true" if d["own"] else ""))
        out[-1] = out[-1][:-1] + " },"
    return "\n".join(out + ["}", ""])



CURSORS = {"Vendor": "Buy"}
# in the sheet of map icons: left, top, right, bottom, and the side of the square picture each is put in the middle of
ICONS = {"Spirit": (78, 511, 111, 547, 64), "Rare": (132, 136, 192, 200, 64)}
# the mages' portals the client has an icon for, by its name for them; and the ring they're all in: its middle and how far it goes
PORTALS = ("Stormwind", "IronForge", "Darnassus", "Exodar", "Orgrimmar", "Undercity", "ThunderBluff", "Silvermoon", "Shattrath", "Theramore")
RING = 31.5, 31.5, 28.5
WAYS_IN = {"Dungeon": (0, 0, 50, 50, 64), "Raid": (64, 0, 114, 50, 64)}                 # (and in DragonUI's)


def cursor(data):
    """a cursor's picture: a BLP2 with a palette and a byte of alpha for each pixel"""
    if data[:4] != b"BLP2" or data[8:10] != bytes((1, 8)):
        raise ValueError("not a paletted BLP2")
    (w, h), (at,) = struct.unpack("<II", data[12:20]), struct.unpack("<I", data[20:24])
    palette = np.frombuffer(data, np.uint8, 1024, 148).reshape(256, 4)[:, [2, 1, 0]]
    index, alpha = (np.frombuffer(data, np.uint8, w * h, at + i * w * h).reshape(h, w) for i in (0, 1))
    return np.dstack([palette[index], alpha])


def unpointed(picture, pointer):
    """a cursor without the pointer in its corner (the bare one's pixels), what's left in the middle"""
    left = np.where((pointer[..., 3] > 0)[..., None], 0, picture)
    ys, xs = np.nonzero(left[..., 3])
    art = left[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    out = np.zeros_like(picture)
    y, x = ((a - b) // 2 for a, b in zip(out.shape, art.shape[:2]))
    out[y:y + art.shape[0], x:x + art.shape[1]] = art
    return out


def cut(sheet, left, top, right, bottom, side):
    """a piece of a picture in the middle of an empty square"""
    out = np.zeros((side, side, 4), np.uint8)
    y, x = (side - (bottom - top)) // 2, (side - (right - left)) // 2
    out[y:y + bottom - top, x:x + right - left] = sheet[top:bottom, left:right]
    return out


def round_(icon):
    """a mages' portal from its square icon: what's in its ring, without the black corners and the button's rim"""
    y, x = np.mgrid[:icon.shape[0], :icon.shape[1]]
    inside_ = np.clip(RING[2] - np.hypot(x - RING[0], y - RING[1]), 0, 1) * 255
    return np.dstack([icon[..., :3], np.round(inside_).astype(np.uint8)])


def plain(data):
    """a BLP2 of bare BGRA bytes, as RGBA"""
    if data[:4] != b"BLP2" or data[8] != 3:
        raise ValueError("not a bare BLP2")
    (w, h), (at,) = struct.unpack("<II", data[12:20]), struct.unpack("<I", data[20:24])
    return np.frombuffer(data, np.uint8, w * h * 4, at).reshape(h, w, 4)[..., [2, 1, 0, 3]]


def run(folder, archive, ship, cursors, icons, marks, addon=bake.ADDON):
    pack = mpq.Archive(cursors)
    pointer = cursor(pack.read("Interface\\Cursor\\Item.blp"))
    with Image.open(ship) as picture:
        boat = np.asarray(picture.convert("RGBA"))
    later = Later(archive)
    with wow.Client(folder) as client:
        ground, found = Ground(client), dungeons(client, later)
        doors = entrances(client, ground, found)
        docked, flown, buried = docks(client, ground), flights(client, ground), graves(client, ground)
        held = holds(client, ground)
        gates = {}
        for name in PORTALS:
            with Image.open(io.BytesIO(client.read("Interface\\Icons\\Spell_Arcane_Portal%s.blp" % name))) as picture:
                gates[name] = round_(np.asarray(picture.convert("RGBA")))
    for name, text in (("Points", points_lua(docked, flown, doors, buried, held)), ("Dungeons", dungeons_lua(found))):
        with open(os.path.join(addon, "Data", name + ".lua"), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    os.makedirs(os.path.join(addon, "Media", "Marks"), exist_ok=True)
    bake.blp.write(os.path.join(addon, "Media", "Marks", "Boat.blp"), boat)       # (with the smaller sizes it lacks)
    for name, picture in gates.items():
        bake.blp.write(os.path.join(addon, "Media", "Marks", "Portal%s.blp" % name), picture)
    for name, of in CURSORS.items():
        art = unpointed(cursor(pack.read("Interface\\Cursor\\%s.blp" % of)), pointer)
        bake.blp.write(os.path.join(addon, "Media", "Marks", name + ".blp"), art)
    for file, pieces in ((icons, ICONS), (marks, WAYS_IN)):
        with open(file, "rb") as f:
            sheet = plain(f.read())
        for name, at in pieces.items():
            bake.blp.write(os.path.join(addon, "Media", "Marks", name + ".blp"), cut(sheet, *at))
    out = os.path.join(addon, "Media", "Dungeons")
    shutil.rmtree(out + ".new", ignore_errors=True)
    os.makedirs(out + ".new")
    size = 0
    for d in found.values():
        for floor in d["floors"] if d["own"] else ():
            for i, path in enumerate(pictures(d["file"], floor), 1):
                data = later.archive.read(path)
                size += len(data)
                with open(os.path.join(out + ".new", "%s%d_%d.blp" % (d["file"], floor, i)), "wb") as f:
                    f.write(data)
    shutil.rmtree(out, ignore_errors=True)
    os.rename(out + ".new", out)
    print("%d quays, %d flight masters, %d graveyards, %d ways in, %d dungeons, %.1f MB of maps" % (
        len(docked), len(flown), len(buried), len(doors), len(found), size / 1e6))


if __name__ == "__main__":
    if len(sys.argv) != 7:
        raise SystemExit(__doc__)
    run(*sys.argv[1:])
