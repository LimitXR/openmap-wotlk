"""A 3.3.5a client's zone maps and tables, laid out as upstream's tools read them.

    python tools/wotlk/extract.py <client folder> <work folder>

writes, from Blizzard's own archives:
    <work>/db2/UiMap*.csv     where each map goes and which textures it's made of (tools/upstream/map-preview/render.py)
    <work>/cache/<id>.blp     those textures
    <work>/data/Reveal.lua    each zone's explored-area pieces
    wotlk/OpenMap/Data/Zones.lua   each zone's rectangle on the stitched map, for the addon

The plane is upstream's Azeroth map, 1002 x 668 at the same scale, moved DOWN units down: the blood
elves' land reaches past its top. zones.json lists every open-world map, placed or left out.
"""
import collections
import csv
import io
import json
import math
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import client as wow  # noqa: E402

DATA = os.path.join(HERE, "..", "..", "wotlk", "OpenMap", "Data")
ZONES = os.path.join(DATA, "Zones.lua")
# land with no map of its own in 3.3.5a, by AreaTable's number, and its outline (units): Hyjal, whose middle Blizzard finished though
# nobody can go in. Drawn by hand along the hills round it, on the client's minimap; past them its ground has no more than a first coat
LANDS = {"Hyjal": (616, ((216.8, 265.6), (217.8, 262.8), (220.9, 259), (221.8, 255.2), (225.9, 251.8), (229.6, 252.4), (231.2, 254.8), (234.6, 253.1), (239, 251.6), (243.4, 251.2), (245.9, 248.7),
                         (250.9, 246.8), (255.2, 246), (259, 244.8), (263.4, 243.8), (267.1, 244.8), (270.2, 243.8), (274, 244.3), (277.8, 245.4), (281.5, 247.1), (283.4, 249.6), (283.5, 253.4),
                         (282.4, 257.1), (279, 260.9), (277.1, 262.8), (280.2, 264), (284.3, 264.6), (284.6, 269), (281.5, 273.1), (278.7, 276.5), (276.5, 279), (272.8, 281.5), (267.1, 282.4),
                         (260.2, 284), (254, 283.7), (249, 283.4), (244, 281.8), (239, 279.6), (234, 277.8), (227.4, 276.5), (226.5, 271.5), (224.6, 268.4), (220.9, 267.6)))}
WIDTH, HEIGHT = 1002, 668
DOWN = 45
WORLD = 947
# UiMapAssignment of map 947 (WoW Forever 1.60.1.70245), by game map: left, top, width, height in
# yards, and the part of the plane they cover: u, v, du, dv
WORLD_PARTS = {
    0: (8000.0, 6933.2998046875, 15466.7001953125, 22933.2998046875, 0.55049997568, 0.09939999878, 0.34610003233, 0.76969997585),
    1: (6933.2998046875, 12266.700195312, 16533.2998046875, 25066.700195312, 0.03990000114, 0.08550000191, 0.36840001121, 0.83789998293),
}
OPEN_WORLD = (0, 1, 530, 571, 609)      # the game maps players walk (not instances and battlegrounds)
FIRST_FILE = 1                          # the textures' ids, ours: 3.3.5a's go by path

# name: the client's own (GetMapInfo), title: the area's; yards: left, right, top, bottom, on `part`'s ground
Zone = collections.namedtuple("Zone", "name id title part yards rect city")


def to_plane(part, wy, wx):
    left, top, width, height, u, v, du, dv = WORLD_PARTS[part]
    return WIDTH * (u + (left - wy) / width * du), HEIGHT * (v + (top - wx) / height * dv) + DOWN


def listed():
    with open(os.path.join(HERE, "zones.json"), encoding="utf-8") as f:
        return json.load(f)


def _areas(client):
    return {r.int(0): r.text(11) for r in client.dbc("AreaTable")}


def _zone(row, id_, title, moved, city):
    part, yards = row.int(1), [row.float(i) for i in range(4, 8)]
    if row.int(8) >= 0:                 # drawn on another game map than it's on (WorldMapTransforms)
        part = row.int(8)
        north, west = moved[str(part)]
        yards = [yards[0] + west, yards[1] + west, yards[2] + north, yards[3] + north]
    left, right, top, bottom = yards
    return Zone(row.text(3), id_, title, part, tuple(yards),
                to_plane(part, left, top) + to_plane(part, right, bottom), city)


def placed(client, names=None):
    """the zones and cities on the stitched map"""
    names, areas = names or listed(), _areas(client)
    with_pieces = {r.int(1) for r in client.dbc("WorldMapOverlay")}
    return [_zone(r, names["placed"][r.text(3)], areas[r.int(2)], names["moved"], r.int(0) not in with_pieces)
            for r in client.dbc("WorldMapArea") if r.text(3) in names["placed"] and r.int(1) in OPEN_WORLD]


def continents(client, names=None):
    names = names or listed()
    return [_zone(r, names["continents"][r.text(3)], r.text(3), names["moved"], False)
            for r in client.dbc("WorldMapArea") if r.text(3) in names["continents"]]


def unlisted(client, names=None):
    """open-world maps zones.json says nothing about"""
    names = names or listed()
    known = set(names["placed"]) | set(names["excluded"]) | set(names["continents"]) | set(names.get("outland", ())) | set(names.get("northrend", ())) | {"Expansion01", "Northrend"}
    return [r.text(3) for r in client.dbc("WorldMapArea") if r.int(1) in OPEN_WORLD and r.text(3) not in known]


def _base_files(name):
    return ["Interface\\WorldMap\\%s\\%s%d.blp" % (name, name, i) for i in range(1, 13)]


def _pieces(client):
    """{ map: { "w:h:x:y": its textures, row by row } }"""
    names = {r.int(0): r.text(3) for r in client.dbc("WorldMapArea")}
    out = {}
    for r in client.dbc("WorldMapOverlay"):
        zone, texture = names.get(r.int(1)), r.text(8)
        if not zone or not texture:
            continue
        w, h, x, y = (r.int(i) for i in range(9, 13))
        count = math.ceil(w / 256) * math.ceil(h / 256)
        files = ["Interface\\WorldMap\\%s\\%s%d.blp" % (zone, texture, i + 1) for i in range(count)]
        key = "%d:%d:%d:%d" % (w, h, x, y)
        if out.setdefault(zone, {}).setdefault(key, files) != files:
            raise ValueError("%s: two pieces at %s" % (zone, key))
    return out


def _image(client, path):
    return Image.open(io.BytesIO(client.read(path))).convert("RGBA")


def _canvas(client, name):
    img = Image.new("RGBA", (1024, 768))
    for i, path in enumerate(_base_files(name)):
        img.paste(_image(client, path), (i % 4 * 256, i // 4 * 256))
    return img.crop((0, 0, WIDTH, HEIGHT))


def land_fit(client, zones):
    """how some zones' own land lies on the land their continent's map paints: (the share of theirs
    that's on it, the share of it, within their pieces' bounds, that's under theirs)"""
    back = next(c for c in continents(client) if c.part == zones[0].part)
    cl, cr, ct, cb = back.yards
    art = np.asarray(_canvas(client, back.name)).astype(np.float32)
    # its sea is grey-blue, but for thin brown strokes (opened away) and muddy shores, which only the
    # looser of these takes for land
    land, sure = (ndimage.binary_opening(ndimage.median_filter(art[..., 0] > art[..., 2] * k, size=5), iterations=2)
                  for k in (1.5, 2.1))
    pieces, theirs, on, total = _pieces(client), np.zeros_like(land), 0, 0
    for zone in zones:
        own = Image.new("L", (WIDTH + 256, HEIGHT + 256))
        for key, files in pieces[zone.name].items():
            w, h, x, y = map(int, key.split(":"))
            across = math.ceil(w / 256)
            for i, path in enumerate(files):
                own.paste(255, (x + i % across * 256, y + i // across * 256), _image(client, path).getchannel("A"))
        ys, xs = np.nonzero(np.asarray(own)[:HEIGHT, :WIDTH] > 127)
        left, right, top, bottom = zone.yards
        wy, wx = left + (xs + 0.5) / WIDTH * (right - left), top + (ys + 0.5) / HEIGHT * (bottom - top)
        col, row = ((wy - cl) / (cr - cl) * WIDTH).astype(int), ((wx - ct) / (cb - ct) * HEIGHT).astype(int)
        theirs[row, col] = True
        on, total = on + land[row, col].sum(), total + len(row)
    ys, xs = np.nonzero(theirs)
    box = slice(ys.min(), ys.max() + 1), slice(xs.min(), xs.max() + 1)
    return float(on / total), float(theirs[box][sure[box]].mean())


def _csv(folder, name, fields, rows):
    with open(os.path.join(folder, name + ".csv"), "w", encoding="utf-8", newline="") as f:
        out = csv.writer(f)
        out.writerow(fields)
        out.writerows(rows)


def _zones_lua(zones, lands=()):
    lines = ["-- Generated by tools/wotlk/extract.py from a 3.3.5a client's tables; regenerate rather than edit.",
             "-- Each zone on the stitched map (1002 x 668), by its GetMapInfo name: its id, then its map's left,",
             "-- top, right and bottom.", "", "local _, ns = ...", "", "ns.Zones = {"]
    for z in sorted(zones, key=lambda z: z.id):
        lines.append("\t%s = { %d, %s%s }," % (z.name, z.id, ", ".join("%.2f" % v for v in z.rect),
                                               ", city = true" if z.city else ""))
    lines += ["}", "", "-- ... land that has no map: its bounds, and its number in AreaTable"]
    for name, (id_, outline) in LANDS.items():
        across, down = zip(*outline)
        lines.append("ns.Lands = { %s = { %.2f, %.2f, %.2f, %.2f, id = %d } }" % (name, min(across), min(down), max(across), max(down), id_))
    lines += ["", "-- ... and the continents' own maps", "ns.Continents = {"]
    lines += ["\t%s = { %s }," % (z.name, ", ".join("%.2f" % v for v in z.rect)) for z in lands]
    return "\n".join(lines + ["}", ""])


def run(folder, work, data=DATA):
    db2, cache, tables = (os.path.join(work, n) for n in ("db2", "cache", "data"))
    for d in (db2, cache, tables, data):
        os.makedirs(d, exist_ok=True)
    with wow.Client(folder) as client:
        missing = unlisted(client)
        if missing:
            raise SystemExit("not in zones.json: " + ", ".join(missing))
        zones, lands, ids = placed(client), continents(client), {}

        def file_id(path):
            if path not in ids:
                ids[path] = FIRST_FILE + len(ids)
                with open(os.path.join(cache, "%d.blp" % ids[path]), "wb") as f:
                    f.write(client.read(path))
            return ids[path]

        maps = [(z, 2) for z in lands] + [(z, 3) for z in sorted(zones, key=lambda z: z.id)]
        _csv(db2, "UiMap", ["ID", "Name_lang", "ParentUiMapID", "Type"],
             [[WORLD, "Azeroth", 946, 1]] + [[z.id, z.title, WORLD, kind] for z, kind in maps])
        _csv(db2, "UiMapXMapArt", ["UiMapID", "UiMapArtID", "PhaseID"],
             [[WORLD, WORLD, 0]] + [[z.id, z.id, 0] for z, _ in maps])     # (the world's has no tiles)
        _csv(db2, "UiMapArtTile", ["UiMapArtID", "LayerIndex", "RowIndex", "ColIndex", "FileDataID"],
             [[z.id, 0, i // 4, i % 4, file_id(p)] for z, _ in maps for i, p in enumerate(_base_files(z.name))])
        rows = []
        for part, (left, top, width, height, u, v, du, dv) in WORLD_PARTS.items():
            rows.append([WORLD, part, top - height, left - width, 0, top, left, 0,
                         u, v + DOWN / HEIGHT, u + du, v + DOWN / HEIGHT + dv])
        for z, _ in maps:
            left, right, top, bottom = z.yards
            rows.append([z.id, z.part, bottom, right, 0, top, left, 0, 0, 0, 1, 1])
        _csv(db2, "UiMapAssignment", ["UiMapID", "MapID"] + ["Region_%d" % i for i in range(6)]
             + ["UiMin_0", "UiMin_1", "UiMax_0", "UiMax_1"], rows)

        pieces = _pieces(client)
        with open(os.path.join(tables, "Reveal.lua"), "w", encoding="utf-8", newline="\n") as f:
            f.write("ns.MapReveal = {\n")
            for z in sorted(zones, key=lambda z: z.id):
                if not z.city:
                    f.write("\t--[[%d: %s]]\n\t[%d] = {%s},\n" % (z.id, z.title, z.id, ", ".join(
                        '["%s"] = "%s"' % (k, ",".join(str(file_id(p)) for p in files))
                        for k, files in sorted(pieces[z.name].items()))))
            f.write("}\n")
    with open(os.path.join(data, "Zones.lua"), "w", encoding="utf-8", newline="\n") as f:
        f.write(_zones_lua(zones, lands))
    print(len(zones), "zones and cities,", len(ids), "textures")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(sys.argv[1], sys.argv[2])
