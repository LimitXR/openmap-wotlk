"""Caves as the game's own minimap shows them from inside: Media/Caves/<cave>_<across>_<down>.blp and Data/Caves.lua.

    python tools/wotlk/caves.py <client folder>

A cave is a building (World/wmo/...wmo) under the ground, as the cities of inside.py are: the terrain files say where it
stands and how it's turned, and textures/Minimap has each of its rooms from above. Each is put together as it lies on the map.
Which ones are caves, and which of their rooms show, is upstream's way of telling (its tools/map-caves/wmo.py and minimap.py).
"""
import functools
import io
import math
import os
import re
import struct
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bake  # noqa: E402
import client as wow  # noqa: E402
import inside  # noqa: E402
import minimap  # noqa: E402
import points  # noqa: E402

INTERIOR = 0x2000                       # a room's flag: it's inside
DEEP = 4                                # yards under the ground a room's floor is, at least, over two thirds of it
NEAR = 8                                # yards between buildings that are one cave
LONG, LONGER = 400, 1.5                 # ... unless it would be longer than so many yards, and so many times the longest of them
SIDES = (512, 64)                       # px: a picture's pieces' longest and shortest sides
ROUND = 14                              # px round the rooms, for their shade
NOT = ("gm_dungeon", "gundrakgrate", "sinkhole_small")      # the game masters' own prison; a ring of bars; holes with nothing in them
# places under the ground filed elsewhere: Netherstorm's and Shadowmoon's caves, prisons, cellars, a dragonshrine's and a few dens
ALSO = ("nethermicro_", "coilfang_micro", "shadowmoon_slagpit", "shadowmoonprison", "prisonoubliettelarge", "winecellar",
        "huruinedbuilding_collapsed", "bd_shrine", "md_hfwolfden", "nd_iceden")
# under the sky, but where the game has no picture of the ground round it: Dire Maul, in its walls
OPEN = ("kl_diremaul.wmo",)
DARKEST = 38 / 255                      # a room's light, on average: the client has a few all but black
AT_ONCE = max(1, min(9, (os.cpu_count() or 4) - 3))      # processes


def is_cave(path):
    """a building the game files as a cave or an underground place"""
    path = path.lower().replace("/", "\\")
    if path.startswith("world\\wmo\\dungeon\\"):
        return not any(n in path for n in NOT)
    name = path.rsplit("\\", 1)[-1]
    return "cave" in name or any(n in name for n in ALSO)


def buildings(data):
    """{ number: (file, place, turn) } of a terrain file's buildings"""
    part = {name: (at, size) for name, at, size in inside.chunks(data) if name in (b"MWMO", b"MWID", b"MODF")}
    names = data[part[b"MWMO"][0]:sum(part[b"MWMO"])]
    starts = struct.unpack_from("<%dI" % (part[b"MWID"][1] // 4), data, part[b"MWID"][0])
    out = {}
    for i in range(0, part[b"MODF"][1], 64):
        which, number, *at = struct.unpack_from("<2I6f", data, part[b"MODF"][0] + i)
        out[number] = names[starts[which]:].split(b"\0")[0].decode("latin1"), at[:3], at[3:]
    return out


def heights(data):
    """a terrain file's ground: 129 x 129 heights, north to south and west to east"""
    grid = np.full((129, 129), np.nan, np.float32)
    for name, at, _ in inside.chunks(data):
        if name == b"MCNK":
            (across, down), base = struct.unpack_from("<2I", data, at + 4), struct.unpack_from("<f", data, at + 0x70)[0]
            sub = at - 8 + struct.unpack_from("<I", data, at + 0x14)[0]
            assert data[sub:sub + 4] == b"TVCM"
            rows = np.frombuffer(data, "<f4", 145, sub + 8)          # (rows of 9, with 8 in between them)
            grid[down * 8:down * 8 + 9, across * 8:across * 8 + 9] = base + rows[np.arange(9)[:, None] * 17 + np.arange(9)]
    return grid


def under(ground, place, box, spot):
    """whether a room's floor is under the ground. ground: fn(north, west), its height or None; spot: fn(x, y) in the building -> north, west"""
    over = [h - place[1] - box[2] for fx in (0.15, 0.5, 0.85) for fy in (0.15, 0.5, 0.85)
            if (h := ground(*spot(box[0] + (box[3] - box[0]) * fx, box[1] + (box[4] - box[1]) * fy))) is not None]
    return len(over) >= 5 and sum(h >= DEEP for h in over) >= 2 / 3 * len(over)


def spots(place, turn):
    """fn(x, y) in a building -> yards north and west on its game map"""
    north, west, angle = inside.turned(place, turn)
    c, s = math.cos(angle), math.sin(angle)
    return lambda x, y: (north + x * c - y * s, west + x * s + y * c)


def extent(boxes, rooms, place, turn):
    """the yards (south, east, north, west) those rooms take up on the game's map"""
    spot = spots(place, turn)
    at = [spot(x, y) for b in (boxes[r] for r in rooms) for x in (b[0], b[3]) for y in (b[1], b[4])]
    return tuple(f(p[i] for p in at) for f in (min, max) for i in (0, 1))


def longest(box):
    return max(box[2] - box[0], box[3] - box[1])


def joined(caves):
    """[(game map, [building, ...], extent)]: buildings by one another (a tunnel's pieces, a mine and its shaft) are one cave.
    caves: [(game map, building, extent)]"""
    out = []
    for where, building, b in caves:
        group, box, one, rest = [building], b, longest(b), []
        for other in out:
            o = other[2]
            both = (*map(min, box[:2], o[:2]), *map(max, box[2:], o[2:]))
            if (other[0] == where and all(box[i] <= o[i + 2] + NEAR and box[i + 2] >= o[i] - NEAR for i in (0, 1))
                    and longest(both) <= max(LONG, LONGER * max(one, other[3]))):
                group, box, one = other[1] + group, both, max(one, other[3])
            else:
                rest.append(other)
        out = [*rest, (where, group, box, one)]
    return [c[:3] for c in out]


def cuts(px):
    """[(where it begins, px, its file's side)] of a picture's pieces one way: powers of two, little of them empty. Each has a px of its
    neighbours' at both ends. Map/Under.lua works out the same ones"""
    out, at = [], 0
    while at < px:
        left, side = px - at, SIDES[0]
        while side > SIDES[1] and side // 2 - 2 + (side // 4 - 2 if left > side // 2 - 2 else 0) >= left:
            side //= 2
        out.append((at, min(side - 2, left), side))
        at += side - 2
    return out


def pieces(sheet):
    """{ (across, down): picture } of a sheet"""
    padded = np.pad(sheet, ((1, 1), (1, 1), (0, 0)))
    out = {}
    for j, (y, h, tall) in enumerate(cuts(sheet.shape[0])):
        for i, (x, w, wide) in enumerate(cuts(sheet.shape[1])):
            out[i, j] = np.zeros((tall, wide, 4), np.float32)
            out[i, j][:h + 2, :w + 2] = padded[y:y + h + 2, x:x + w + 2]
    return out


def lift(art):
    """a building's rooms' pictures, those too dark to see anything in lit as its others are. What's drawn there is the client's own; so
    near to black its colours are only rounding, so the more a spot is lit the more it takes the other rooms' tone. art: compose's pictures"""
    def light(rgb):
        return rgb @ np.array((0.3, 0.59, 0.11), np.float32)
    seen = {r: np.concatenate([p[p[..., 3] > 0.5][:, :3] for p in files.values()]) for r, files in art.items()}
    means = {r: float(light(v).mean()) if len(v) else 1 for r, v in seen.items()}
    lit = [v for r, v in seen.items() if len(v) and means[r] >= DARKEST]
    tone = np.concatenate(lit).mean(0) if lit else np.ones(3, np.float32)
    tone = tone / light(tone)
    out = {}
    for r, files in art.items():
        if means[r] >= DARKEST or not seen[r].max(initial=0):
            out[r] = files
            continue
        low, high, was = 0.2, 1, light(seen[r])
        for _ in range(20):                                # (the power that brings its average there: most for the darkest spots)
            by = (low + high) / 2
            low, high = (low, by) if (was ** by).mean() < DARKEST else (by, high)
        out[r] = {}
        for at, p in files.items():
            was = light(p[..., :3])[..., None]
            now = was ** by
            own = p[..., :3] * now / np.maximum(was, 1e-4)
            share = np.clip((now / np.maximum(was, 1e-4) - 2) / 6, 0, 1)
            out[r][at] = np.dstack([np.clip(own * (1 - share) + now * tone * share, 0, 1), p[..., 3]]).astype(np.float32)
    return out


class Reader:
    """a process's own client, and what it has read of it"""

    def __init__(self, folder):
        self.client = wow.Client(folder).__enter__()
        self.listed = {}
        for m in re.finditer(r"(?im)^WMO\\(.+)_(\d+)_(\d+)_(\d+)\.blp\t(\S+)", self.client.read(minimap.LIST).decode("utf-8", "replace")):
            self.listed.setdefault(m[1].lower(), {}).setdefault(int(m[2]), {})[int(m[3]), int(m[4])] = m[5]
        self.ground = functools.lru_cache(40)(self.ground)

    def terrain(self, where, col, row):
        try:
            return self.client.read("World\\Maps\\%s\\%s_%d_%d.adt" % (points.GROUND[where], points.GROUND[where], col, row))
        except wow.Missing:
            return None

    def ground(self, where, col, row):
        data = self.terrain(where, col, row)
        return None if data is None else heights(data)

    def height(self, where, north, west):
        col, row = (32 - v / minimap.TILE for v in (west, north))
        grid = self.ground(where, int(col), int(row))
        if grid is None:
            return None
        h = grid[round(row % 1 * 128), round(col % 1 * 128)]
        return None if np.isnan(h) else float(h)

    def rooms(self, path):
        """a building's rooms' boxes, and the files of the inside ones' pictures"""
        data = self.client.read(path)
        _, boxes = inside.rooms(data)
        at = next(at for name, at, _ in inside.chunks(data) if name == b"MOGI")
        pictures = self.listed.get(path.lower()[len("world\\wmo\\"):-len(".wmo")], {})
        return boxes, {r: files for r, files in pictures.items()
                       if r < len(boxes) and struct.unpack_from("<I", data, at + r * 32)[0] & INTERIOR}


reader = None


def begin(folder):
    global reader
    reader = Reader(folder)


def look(job):
    """the caves of some columns of a game map's squares: { number: (file, place, turn, rooms under the ground, extent) }"""
    where, cols = job
    out = {}
    for col in cols:
        for row in range(64):
            data = reader.terrain(where, col, row)
            for number, (path, place, turn) in (buildings(data) if data else {}).items():
                if number in out or not is_cave(path):
                    continue
                boxes, rooms = reader.rooms(path)
                spot = spots(place, turn)
                deep = [r for r in rooms if path.lower().endswith(OPEN) or under(functools.partial(reader.height, where), place, boxes[r], spot)]
                if deep:
                    out[number] = path, place, turn, deep, extent(boxes, deep, place, turn)
    return where, out


def draw(job):
    """a cave's pictures, written; its px across and down, and the yards it covers (top, left, bottom, right)"""
    folder, file, group, (south, east, north, west) = job
    top, left = north + ROUND / inside.PX, west + ROUND / inside.PX
    shape = [math.ceil(v * inside.PX) + 2 * ROUND for v in (north - south, west - east)]
    x, y = np.meshgrid(left - (np.arange(shape[1]) + 0.5) / inside.PX, top - (np.arange(shape[0]) + 0.5) / inside.PX)
    rgb, there = np.zeros((*shape, 3), np.float32), np.zeros(shape, np.float32)
    for path, place, turn, deep, _ in sorted(group, key=lambda b: b[1][1]):       # (the higher over the lower)
        boxes, files = reader.rooms(path)
        art = {}
        for r in deep:
            for at, name in files[r].items():
                with Image.open(io.BytesIO(reader.client.read("textures\\Minimap\\" + name))) as img:
                    art.setdefault(r, {})[at] = np.asarray(img.convert("RGBA")).astype(np.float32) / 255
        n, w, angle = inside.turned(place, turn)
        a, b = y - n, x - w
        over, covers = inside.compose(tuple(shape), (a * math.cos(angle) + b * math.sin(angle), b * math.cos(angle) - a * math.sin(angle)), boxes, lift(art))
        rgb = rgb * (1 - covers[..., None]) + over
        there = there + (1 - there) * covers
    there_any = there.max() > 0.5
    missing = []
    for at, part in pieces(inside.finish(rgb, there)).items() if there_any else ():
        if part[..., 3].max() < 0.02:
            missing.append(at)                             # (nothing of it there: Map/Under.lua is told)
            continue
        bake.blp.write(os.path.join(folder, "%s_%d_%d.blp" % (file, *at)), np.round(np.clip(part, 0, 1) * 255).astype(np.uint8))
    return there_any and (shape[1], shape[0]), (top, left, top - shape[0] / inside.PX, left - shape[1] / inside.PX), missing


def lua(rows):
    out = ["-- Generated by tools/wotlk/caves.py from a 3.3.5a client's terrain files; regenerate rather than edit.",
           "-- Caves from inside: the client's buildings each one is, its picture (Media/Caves), where that lies on the map, its px across",
           "-- and down, and the pieces of it (across * 100 + down) with nothing on them, which aren't there.",
           "", "local _, ns = ...", "", "ns.Caves = {"]
    out += ['\t{ "%s", "%s", %.3f, %.3f, %.3f, %.3f, %d, %d%s },' % (*r[:-1], r[-1] and ", { %s }" % ", ".join(
        "[%d] = true" % (i * 100 + j) for i, j in r[-1]) or "") for r in rows]
    return "\n".join(out) + "\n}\n"


def run(folder, addon=bake.ADDON):
    with wow.Client(folder) as client:
        ground = points.Ground(client)
    found = {}
    with ProcessPoolExecutor(AT_ONCE, initializer=begin, initargs=(folder,)) as pool, bake.new_set(os.path.join(addon, "Media", "Caves")) as out:
        for where, caves in pool.map(look, [(w, range(i, i + 4)) for w in points.GROUND for i in range(0, 64, 4)]):
            found.update(((where, number), cave) for number, cave in caves.items())
        jobs, rows = [], []
        every = [(w, (n, c), c[-1]) for (w, n), c in sorted(found.items())]
        apart = [b for b in every if b[1][1][0].lower().endswith(OPEN)]          # (a cave at its walls is still one of its own)
        for where, group, box in joined([b for b in every if b not in apart]) + [(w, [b], box) for w, b, box in apart]:
            corners = ground.at(where, box[2], box[3]), ground.at(where, box[0], box[1])
            if None in corners:                            # (off the map: the makers' own places)
                continue
            name = ", ".join(sorted({os.path.basename(c[0].replace("\\", "/"))[:-4].lower() for _, c in group}))
            jobs.append((where, name, (out, "%s%d" % (points.GROUND[where], min(n for n, _ in group)), [c for _, c in group], box)))
        for (where, name, job), (shape, (top, left, bottom, right), missing) in zip(jobs, pool.map(draw, [j[2] for j in jobs]), strict=True):
            if shape:
                rows.append((name, job[1], *ground.at(where, top, left), *ground.at(where, bottom, right), *shape, missing))
    with open(os.path.join(addon, "Data", "Caves.lua"), "w", encoding="utf-8", newline="\n") as f:
        f.write(lua(sorted(rows, key=lambda r: r[1])))
    print("%d caves of %d buildings" % (len(rows), len(found)))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    run(sys.argv[1])
