"""Checks the addon's baked images and tables; prints what's wrong (exit code 1 if anything is).

    python tools/wotlk/check_art.py [3.3.5a client folder]

With a client's folder, also that each of its open-world maps is in zones.json, placed or left out.
"""
import os
import re
import struct
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bake  # noqa: E402
import caves  # noqa: E402
import client as wow  # noqa: E402
import extract  # noqa: E402

LARGEST = 512


def image_fault(path):
    """what's wrong with a texture file, or None"""
    with open(path, "rb") as f:
        head, size = f.read(148), os.path.getsize(path)
    if len(head) < 148 or head[:4] != b"BLP2":
        return "not a BLP2"
    w, h = struct.unpack_from("<2I", head, 12)
    if max(w, h) > LARGEST or w & (w - 1) or h & (h - 1) or not w or not h:
        return "%d x %d: sides must be powers of two, %d at most" % (w, h, LARGEST)
    offsets, sizes = struct.unpack_from("<16I", head, 20), struct.unpack_from("<16I", head, 84)
    if not sizes[0] or any(o + s > size for o, s in zip(offsets, sizes)):
        return "cut short"
    return None


def apart(name, listed, kinds, addon=bake.ADDON):
    """<name>.lua's zones (Outland's, Northrend's), each with its near tiles' px a unit; the images it needs; and what's wrong with it"""
    with open(os.path.join(addon, "Data", name + ".lua"), encoding="utf-8") as f:
        text = f.read()
    def table(name):
        return next(p for p in text.split("for name, t in pairs({\n") if re.search(r"^\}\) do ns\.%s\[" % name, p, re.M))
    zones = {n: tuple(map(float, r.split(","))) for n, r in re.findall(r"^\t(\w+) = \{ \d+, ([\d., ]+?)(?:, city = true)?(?:, floors = \{.*?\} \})?(?:, north = true)? \}", table("Zones"), re.M)}
    wrong = ["%s: in only one of zones.json and %s.lua" % (n, name) for n in sorted(set(zones) ^ set(listed))]
    want, near = set(), 0
    for kind, folder in kinds:
        px, keys = re.search(r"^\t%s = \{ px = ([\d.]+), .*?list = \{([\d, ]*)\}" % kind, text, re.M).groups()
        near = float(px) if kind == "near" else near
        want |= {"%s/%d_%d.blp" % (folder, *divmod(int(k), 256)) for k in keys.split(",") if k.strip()}
    fog = table("Fog")
    names = re.findall(r'\{ "(\w+)"', fog)
    wrong += ["%s: no border shade in %s.lua" % (n, name) for n in zones if n not in re.findall(r"^\t(\w+) = \{ border = ", fog, re.M) and n + " = " in fog]
    want |= {"Fog/%s.blp" % n for n in names} | {"Bare/%s.blp" % n for n in names if not n.endswith("_border")}
    want |= {"%s/%s_%d.blp" % (d, c, n) for d in ("Cities", "Plain") for c in re.findall(r"^\t(\w+) = ", table("Cities"), re.M) for n in range(1, 13)}
    want |= {"Inside/%s_%d.blp" % (c, n) for c in re.findall(r"^\t(\w+) = \{[^}\n]*inside = true", table("Cities"), re.M) for n in range(1, 13)}
    return {n: (z, near, name) for n, z in zones.items()}, {name + "/" + n for n in want}, wrong


def check(addon=bake.ADDON, listed=None):
    listed, wrong = listed or extract.listed(), []
    media, tables = os.path.join(addon, "Media"), {}
    for name in ("Zones", "Tiles", "Fog", "Cities", "Labels", "Dungeons", "Caves"):
        with open(os.path.join(addon, "Data", name + ".lua"), encoding="utf-8") as f:
            tables[name] = f.read()

    zones = {n: tuple(map(float, r.split(","))) for n, r in re.findall(r"^\t(\w+) = \{ \d+, ([\d., ]+?)(?:, city = true)? \}", tables["Zones"], re.M)}
    wrong += ["%s: in zones.json but not in Zones.lua" % n for n in listed["placed"] if n not in zones]
    wrong += ["%s: in Zones.lua but not in zones.json" % n for n in zones if n not in listed["placed"]]

    want = {"Stain.blp"} | {"Marks/%s.blp" % n for n in ("Boat", "Vendor", "Dungeon", "Raid", "Spirit", "Rare", "PortalStormwind", "PortalIronForge", "PortalDarnassus", "PortalExodar", "PortalOrgrimmar", "PortalUndercity",
                                                     "PortalThunderBluff", "PortalSilvermoon", "PortalShattrath", "PortalTheramore", "Quest", "QuestLit", "QuestDone", "QuestDoneLit", "QuestRim")}
    for kind, folder in (("near", "Tiles"), ("far", "Far"), ("shore", "Shore"), ("lands", "Lands"), ("world", "World")):
        keys = re.search(r"%s = \{.*?list = \{([\d, ]*)\}" % kind, tables["Tiles"]).group(1)
        want |= {"%s/%d_%d.blp" % (folder, *divmod(int(k), 256)) for k in keys.split(",") if k.strip()}
    want |= {"Fog/%s.blp" % n for n in re.findall(r'\{ "(\w+)"', tables["Fog"])}
    want |= {"Bare/%s.blp" % n for n in re.findall(r'\{ "(\w+)"', tables["Fog"]) if not n.endswith("_border")}
    shaded = set(re.findall(r"^\t(\w+) = \{ border = ", tables["Fog"], re.M))
    wrong += ["%s: no border shade in Fog.lua" % n for n in re.findall(r"^\t(\w+) = ", tables["Fog"], re.M) if n not in shaded]
    want |= {"%s/%s_%d.blp" % (d, c, n) for d in ("Cities", "Plain") for c in re.findall(r"^\t(\w+) = ", tables["Cities"], re.M) for n in range(1, 13)}
    want |= {"Inside/%s_%d.blp" % (c, n) for c in re.findall(r"^\t(\w+) = \{[^}\n]*inside = true", tables["Cities"], re.M) for n in range(1, 13)}
    want |= {"Banners/%s.blp" % c for c in re.findall(r"^\t(\w+) = \{[^}]*?\n\t\tbanner = ", tables["Cities"], re.M)}
    for n, cols, rows in re.findall(r'\{ "(\w+)", "\w+", [\d.-]+, [\d.-]+, (\d+), (\d+) \}', tables["Labels"]):
        want |= {"Names/%s_%d_%d.blp" % (n, i, j) for i in range(int(cols)) for j in range(int(rows))}
    for n, floors in re.findall(r'file = "(\w+)", floors = \{ ([\d, ]+) \}.*own = true', tables["Dungeons"]):
        want |= {"Dungeons/%s%s_%d.blp" % (n, f, i) for f in floors.split(", ") for i in range(1, 13)}
    for n, w, h, none in re.findall(r'^\t\{ "[^"]+", "(\w+)", [\d.]+, [\d.]+, [\d.]+, [\d.]+, (\d+), (\d+)(.*) \},', tables["Caves"], re.M):
        want |= {"Caves/%s_%d_%d.blp" % (n, i, j) for i in range(len(caves.cuts(int(w)))) for j in range(len(caves.cuts(int(h))))
                 if "[%d]" % (i * 100 + j) not in none}
    other = {}
    for name, kinds in (("Outland", (("near", "Tiles"), ("shore", "Shore"), ("lands", "Lands"))), ("Northrend", (("near", "Tiles"), ("shore", "Shore")))):
        if listed.get(name.lower()):
            zones_, more, faults = apart(name, listed[name.lower()], kinds, addon)
            other.update(zones_)
            want |= more
            wrong += faults
    have = set()
    for folder, _, files in os.walk(media):
        have |= {os.path.relpath(os.path.join(folder, f), media).replace(os.sep, "/") for f in files if f.endswith(".blp")}
    wrong += ["%s: missing" % n for n in sorted(want - have)] + ["%s: not listed" % n for n in sorted(have - want)]
    faults = {n: image_fault(os.path.join(media, *n.split("/"))) for n in sorted(want & have)}
    wrong += ["%s: %s" % f for f in faults.items() if f[1]]

    spots = [(n, z, "Tiles", bake.SIZE, bake.PX) for n, z in zones.items()] + [(n, z, part + "/Tiles", bake.STEP / px, px) for n, (z, px, part) in other.items()]
    for name, (x0, y0, x1, y1), folder, size, scale in spots:        # no zone or city whose middle is a hole in the map
        x, y = (x0 + x1) / 2, (y0 + y1) / 2
        i, j = int(x // size), int(y // size)
        tile = "%s/%d_%d.blp" % (folder, i, j)
        if tile in have and not faults.get(tile):
            px, py = int((x - i * size) * scale) + 1, int((y - j * size) * scale) + 1
            alpha = np.asarray(Image.open(os.path.join(media, *tile.split("/"))).convert("RGBA"))[py, px, 3]
            if alpha > 200:
                continue
        wrong.append("%s: its middle is in a gap (%s)" % (name, tile))
    return wrong


def main(args):
    wrong = check()
    if args:
        with wow.Client(args[0]) as client:
            wrong += ["%s: not in zones.json" % n for n in extract.unlisted(client)]
    files = [os.path.join(d, f) for d, _, names in os.walk(bake.MEDIA) for f in names if f.endswith(".blp")]
    print("%d images, %.1f MB; %d problems" % (len(files), sum(map(os.path.getsize, files)) / 2 ** 20, len(wrong)))
    for line in wrong:
        print("  " + line)
    raise SystemExit(1 if wrong else 0)


if __name__ == "__main__":
    main(sys.argv[1:])
