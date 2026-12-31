"""Which ground the game really made, for the terrain the addon shows zoomed in.

    python tools/wotlk/made.py <client folder> <work folder>

Run it after bake.py's `fields` and `owner`, and world.py and minimap.py after it; writes <work>/made.npz, which
bake.py's `tiles`, world.py and minimap.py use.

Between its zones the game has ground nobody was meant to see: flat plates of one texture with nothing on them, land
of no zone, zones never opened, places its minimap has no picture of. The game's own terrain files
(World/Maps/<map>/<map>_<col>_<row>.adt) say which: each tile's 16 x 16 pieces have their zone, their textures, what
stands on them, and their height, which says where the coast is too. The addon's shore covers what isn't finished with
painted mountains, in the colours of the terrain round them, and lies thinly over the straight cuts between zones.
"""
import collections
import concurrent.futures
import io
import os
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bake  # noqa: E402
import client as wow  # noqa: E402
import extract  # noqa: E402
import ground  # noqa: E402
import minimap  # noqa: E402
import scenery  # noqa: E402

F = ground.F                            # px a unit
SEA = -1.5                              # yards: ground this far down is under the sea, not wet sand
NOTHING = -999.0                        # the height of what isn't there
REACH = 4                               # units between things that stand on the ground: closer than that it's all finished
PLATE = 0.55                            # units: the narrowest plate that's covered (half of it)
ROCK = 0.6, 4, 1.0                      # square units: the smallest rock in the sea that's drawn, where Blizzard's maps have it, and
                                        # where they don't; and the yards it stands out of the water
OWN = 0.55                              # how much of what a bare hill lies against is finished ground, for it to be too
SCRAP = 150                             # square units: less finished ground than that in the middle of nothing goes
SHUT = {616}                            # Hyjal: not open in 3.3.5a, and unfinished past the outline extract.py has
# by hand (units: left, top, right, bottom). Not to be seen: Dire Maul, whose buildings the minimap has with their
# roofs off, a builder's testing ground south of Silverpine, odd ends west and south of Silithus, the stepped rim of
# the Shimmering Flats, stepped plates between Feralas and Thousand Needles, plates by Stormwind and Stranglethorn, the
# dark steps and the flat ground over Orgrimmar, and narrow brown plates in Feralas's west
UNSEEN = ((156, 447, 184, 480), (181, 449, 191, 461), (686, 290, 712, 306), (136, 544, 148, 557), (160, 565, 180, 584), (293, 473, 300, 506),
          (191, 451, 197, 456), (194, 459, 203, 463), (219, 471, 223, 475), (714, 444, 724, 452), (756, 549, 782, 562),
          (284, 324, 295.4, 330.6), (282.6, 331, 285.2, 334.4), (295, 321.6, 303, 324),
          (127.2, 431, 130, 439.5), (150.6, 486.5, 153.4, 510), (147, 502.5, 151, 510.5), (174, 494.5, 178.6, 499.5), (170, 508, 179, 510), (762.4, 517.2, 766, 518.8),
          # flat plates: north of Moonglade, between Darkshore and Felwood, by Desolace's east, the Barrens' north, south of
          # Dustwallow, off Eversong's east, and between the Hinterlands and the Plaguelands and Arathi
          (241, 184, 263.3, 191.3), (262.5, 190, 266, 197), (203.8, 229.5, 206.6, 235.5), (201.2, 234, 204.4, 242), (199.8, 241, 202.6, 258.5),
          (212.3, 219, 227.5, 222.4), (211.8, 221, 214.6, 226.5), (180.6, 392.6, 184.2, 395.6), (252.8, 341.3, 256.4, 345.6),
          (273, 491.6, 283.5, 494.2), (861.6, 119.5, 868, 141), (796.5, 246, 809, 248.4), (778.5, 273.5, 790, 281), (743, 408.2, 746.2, 411))
# straight edges the game's squares leave in finished ground, which mountains go along (units: from, to, half their width):
# round Zul'Gurub, but for its road, and Duskwood's east; between the Badlands and the Searing Gorge; Feralas's north and west
RIMS = ((756, 520.6, 779, 520.4, 1.9), (756.2, 521, 756.6, 531.5, 1.3), (757, 537, 757.4, 542, 0.9), (757.8, 542, 761, 548.6, 1.5), (778.4, 521, 778, 549, 1.4), (765.8, 510, 765.8, 518.5, 1),
        (761, 548.6, 778, 548.6, 1.3), (776.8, 412, 776.8, 432, 2), (127.5, 431, 160, 430.8, 1.5), (128, 439, 128, 460, 0.9), (128, 459.6, 142, 459.8, 1),
        (173.7, 484, 174, 508, 0.9), (150, 510.6, 174, 510.8, 1.1),
        # the Stonetalon Mountains and Ashenvale, Desolace and Mulgore, Dustwallow and Thousand Needles, the Shimmering Flats' east
        (157, 310.6, 170.5, 310.6, 1.1), (170.7, 310.6, 170.8, 319, 1.3), (174, 330.8, 181, 331.4, 1.2), (185, 337, 185, 345, 0.7), (186, 337.2, 213.5, 337.2, 1.1),
        (213.8, 337, 213.9, 349, 1.1), (180.2, 392, 180.4, 405, 0.8), (262, 489.8, 273, 492.3, 1), (296.2, 507, 296.2, 518.6, 1.2))
# seas with places in them, which aren't covered up as the open sea is, between their headlands (corners, units): Azshara's
# Bay of Storms, as far as it can be swum, and Stormwind's harbour
BAYS = (((318, 272), (366, 278), (371, 283), (368, 288), (364.5, 291), (362, 297), (362, 312), (359, 322), (353, 324), (340, 322), (318, 316)),
        ((697, 449), (708, 446), (708, 466), (697, 464), (694, 456)))
BAY_EDGE = 4                            # units: how gently they end
FLOOR = -100                            # yards: the sea floor falls away past that, where swimmers tire
COAST_IN = 6                            # units: how far in the painted coast is by the time the terrain has its own again
WANDER = 2.2                            # units the colours either side of one bend into each other
# where the terrain stops dead at the edge of the Ghostlands' own map and leaves a step in the coast: there it goes as it's
# painted, and by degrees back to its own (units: left, right, the row it stops at, the row it's its own again)
COASTS = ((794, 808, 178, 169), (866, 882, 188.5, 203))
# finished, though the plates lie right by them: the rocks of Karazhan, and Tanaris's southern hills and beach
SEEN = ((775, 526, 797, 549), (244, 572, 298, 612))
# straight by design, and no cut between zones: Quel'Danas and Eversong, the Dead Scar, Orgrimmar
PLAIN = ((800, 20, 872, 134), (822, 144, 844, 182), (278, 318, 310, 346))
BLEND = 2.0                             # units the terrain's colours are blurred over for what covers it
GREY, MOST = 0.35, 0.85                 # Terrain.lua's
CUT = 0.055, 0.11                       # how different the hues of a straight cut's two sides are, to be covered at all, and most
WATER = 0.345                           # how much blue there's in water, of all its light
MEET = 5                                # units from where two zones meet that their cut may be
OVER_CUT = 0.8                          # the most of a cut that's covered
WORKERS = 8

Tile = collections.namedtuple("Tile", "area layers things height")


def parse(data):
    """a terrain file's pieces: each one's zone, number of textures and of things on it (16 x 16), and heights (128 x 128)"""
    area, layers, things = (np.zeros((16, 16), np.int32) for _ in range(3))
    height, at = np.full((128, 128), NOTHING, np.float32), 0
    while at + 8 <= len(data):
        name, size = data[at:at + 4], struct.unpack_from("<I", data, at + 4)[0]
        if name == b"KNCM":
            head = at + 8
            _, x, y, n, doodads = struct.unpack_from("<5I", data, head)
            zone, buildings = struct.unpack_from("<2I", data, head + 0x34)
            area[y, x] = zone if zone < 1 << 16 else 0     # (some of Northrend's hold rubbish)
            layers[y, x], things[y, x] = n, doodads + buildings
            start = at + struct.unpack_from("<I", data, head + 0x14)[0]
            if data[start:start + 4] != b"TVCM":
                raise ValueError("no heights in piece %d, %d" % (x, y))
            # (nine rows of nine corners, and between them eight of the eight squares' middles)
            z = np.frombuffer(data, "<f4", 145, start + 8) + struct.unpack_from("<f", data, head + 0x70)[0]
            height[y * 8:y * 8 + 8, x * 8:x * 8 + 8] = np.append(z, np.zeros(8)).reshape(9, 17)[:8, 9:]
        at += 8 + size
    return Tile(area, layers, things, height)


def disk(units):
    r = max(1, int(round(units * F)))
    y, x = np.mgrid[-r:r + 1, -r:r + 1]
    return x * x + y * y <= r * r


def grown(mask, units):
    return ndimage.distance_transform_edt(~mask) <= units * F if mask.any() else mask.copy()


def shrunk(mask, units):
    return ~grown(~mask, units)


def opened(mask, units):
    return grown(shrunk(mask, units), units)


def closed(mask, units):
    pad = int(units * F) + 2
    return shrunk(grown(np.pad(mask, pad), units), units)[pad:-pad, pad:-pad]


def pieces(mask):
    lab, n = ndimage.label(mask)
    return lab, np.bincount(lab.ravel(), minlength=n + 1) / F / F


def ocean(height):
    """the sea: deep ground joined to the map's edge (not a crater below the sea's height)"""
    low = height < SEA
    lab, _ = pieces(opened(low, 0.75))
    ends = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    return grown(np.isin(lab, ends[ends > 0]), 0.75) & low


def finished(things, bare, void, sea):
    """the ground the game made to be seen (bool). things: where something stands on it; bare: pieces of one texture
    with nothing on them; void: what's of no zone, or has no picture; sea: not ground"""
    plates = opened(bare & ~sea, PLATE)
    lab, size = pieces(plates)
    plates = (size > 4)[lab] & plates | void
    made = opened(closed(things & ~void & ~sea, REACH) & ~plates & ~sea, 1)
    # hills with nothing on them: a zone's own ones lie against its ground, not past the plates
    for _ in range(2):
        lab, size = pieces(opened(~made & ~plates & ~sea, 0.75))
        by = [ndimage.sum(grown(m, 0.75), lab, np.arange(len(size))) for m in (made, plates)]
        own = by[0] > OWN * (by[0] + by[1])
        own[0] = False
        made |= grown(own[lab], 0.75) & ~plates & ~sea
    made = closed(made, 1) & ~plates & ~sea
    lab, size = pieces(made)                              # (no scraps of it left alone, but for islands)
    around = grown(made, 1) & ~made
    near = ndimage.maximum_filter(lab, footprint=disk(1))
    ring, wet = (np.bincount(near[m], minlength=len(size)) for m in (around, around & sea))
    keep = (size > SCRAP) | (wet > 0.8 * ring) & (size > 1)
    keep[0] = False
    return keep[lab]


def rocks(height, sea, drawn):
    """the small rocks and islets that stand out of the sea (bool): the Westfall lighthouse's, those off Booty Bay.
    drawn: how much of each spot is land's colour on the zones' own maps"""
    lab, size = pieces(~sea & (height > SEA))
    top = ndimage.maximum(height, lab, np.arange(len(size)))
    share = ndimage.mean(drawn, lab, np.arange(len(size)))
    keep = (size >= ROCK[0]) & (size < 40) & (top > ROCK[2]) & ((share > 0.3) | (size >= ROCK[1]))
    keep[0] = False
    return keep[lab]


def moved(a, by, axis):
    """an array moved along, its edges carried on"""
    return np.take(a, np.clip(np.arange(a.shape[axis]) - by, 0, a.shape[axis] - 1), axis)


def seams(rgb):
    """how much each spot is on a cut (0..1): where the ground changes hue along a straight line, up and down or
    across, as it does between the squares two zones' textures were laid on"""
    hue = ndimage.uniform_filter(rgb, (3, 3, 1))
    hue = hue / np.maximum(hue.sum(2, keepdims=True), 0.05)                      # (not how light: snow and rock, sun and shade)
    out = np.zeros(rgb.shape[:2], np.float32)
    for axis in (0, 1):
        side = ndimage.uniform_filter1d(ndimage.uniform_filter1d(hue, F, axis=axis), 5 * F, axis=1 - axis)
        step = np.abs(moved(side, F // 2 + 1, axis) - moved(side, -(F // 2), axis)).max(2)
        step[ndimage.maximum_filter(side[..., 2], 2 * F) > WATER] = 0            # (a lake's or a river's shore is no cut)
        out = np.maximum(out, ground.smooth(step, *CUT) * (step >= ndimage.maximum_filter1d(step, F + 1, axis=axis)))
    return np.clip(ndimage.gaussian_filter(ndimage.maximum_filter(out, footprint=disk(1)), 0.5 * F), 0, 1)


def meeting(zones):
    """where two zones meet, or near it: a straight change inside one is its own (the foot of Un'Goro's volcano)"""
    size = 2 * MEET * F + 1
    return ndimage.maximum_filter(zones, size) != ndimage.minimum_filter(zones, size)


def as_painted(land, painted, lines=COASTS):
    """the land, with the painted coast's (painted: units in from it) where the terrain's has a step"""
    out = land.copy()
    for left, right, start, end in lines:
        rows = np.arange(int(min(start, end) * F), int(max(start, end) * F))
        part = np.abs((rows + 0.5) / F - start) / abs(end - start)
        box = slice(rows[0], rows[-1] + 1), slice(int(left * F), int(right * F))
        out[box] |= painted[box] > (part * COAST_IN)[:, None]
    return out


def bays(height, shapes=BAYS):
    """how much of each spot is such a sea, or its coast (0..1)"""
    out = Image.new("L", height.shape[::-1])
    for shape in shapes:
        ImageDraw.Draw(out).polygon([(x * F, y * F) for x, y in shape], fill=1)
    inside = ndimage.distance_transform_edt(np.asarray(out)) / F
    shallow = ndimage.gaussian_filter((height > FLOOR).astype(np.float32), 0.7 * F)
    return (ground.smooth(ndimage.gaussian_filter(inside, F), 0, BAY_EDGE) * ground.smooth(shallow, 0.35, 0.75)).astype(np.float32)


def rims(shape, lines=RIMS):
    """how much each spot is on one of those edges (0..1), as wide as said, crookedly"""
    out = np.zeros(shape, np.float32)
    bend = ground.noise(shape, 2.4 * F, 34) * 0.45 + ground.noise(shape, 0.8 * F, 35) * 0.25
    for x0, y0, x1, y1, half in lines:
        far = half + 2
        top, left = max(0, int((min(y0, y1) - far) * F)), max(0, int((min(x0, x1) - far) * F))
        box = slice(top, int((max(y0, y1) + far) * F)), slice(left, int((max(x0, x1) + far) * F))
        y, x = np.mgrid[box[0].start:min(box[0].stop, shape[0]), box[1].start:min(box[1].stop, shape[1])]
        x, y = (x + 0.5) / F - x0, (y + 0.5) / F - y0
        along = np.clip((x * (x1 - x0) + y * (y1 - y0)) / ((x1 - x0) ** 2 + (y1 - y0) ** 2), 0, 1)
        off = np.hypot(x - along * (x1 - x0), y - along * (y1 - y0))
        out[box] = np.maximum(out[box], 1 - ground.smooth(off - half - np.clip(bend[box], -0.3 * half, 1) * min(1, half), -0.3, 0.5))
    return out


def wandering(rgb, rim):
    """colours whose straight edges under a rim are bent as a range of hills would be"""
    shape = rim.shape
    much = ndimage.gaussian_filter(ndimage.maximum_filter(rim, footprint=disk(1)), 0.5 * F) * (ndimage.maximum_filter(rim, 4 * F) > 0) * WANDER * F
    y, x = np.nonzero(much > 0.01)
    if not len(y):
        return rgb
    dx, dy = (np.clip(ground.noise(shape, 3.0 * F, n) * 0.7 + ground.noise(shape, 1.1 * F, n + 1) * 0.35, -1, 1)[y, x] * much[y, x] for n in (36, 38))
    out = rgb.copy()
    for c in range(3):
        out[y, x, c] = ndimage.map_coordinates(rgb[..., c], [y + dy, x + dx], order=1, mode="nearest")
    return out


def shown(rgb, tint):
    """the terrain as Terrain.lua shows it"""
    rgb = rgb * tint
    light = rgb @ np.array((0.3, 0.59, 0.11), np.float32)
    return rgb * (1 - GREY) + light[..., None] * GREY


def _tiles(folder, name, files, cells):
    """one worker's tiles: { cell: its terrain file read, or None, and its picture at about F px a unit, or None }"""
    out = {}
    with wow.Client(folder) as client:
        for cell in cells:
            try:
                tile = parse(client.read("World\\Maps\\%s\\%s_%d_%d.adt" % (name, name, *cell)))
            except wow.Missing:
                tile = None
            look = None
            if cell in files:
                with Image.open(io.BytesIO(client.read("textures\\Minimap\\%s.blp" % files[cell]))) as img:
                    look = np.asarray(img.convert("RGB").resize((64, 64), Image.BOX))
            out[cell] = tile, look
    return out


def on_plane(folder, grids):
    """what the terrain files and the minimap's pictures have, F px a unit: a dict of arrays"""
    shape = bake.HEIGHT * F, bake.WIDTH * F
    got = {"area": np.zeros(shape, np.int32), "layers": np.zeros(shape, np.uint8), "things": np.zeros(shape, bool),
           "height": np.full(shape, NOTHING, np.float32), "look": np.zeros((*shape, 3), np.uint8), "seen": np.zeros(shape, bool)}
    xs, ys = (np.arange(shape[1]) + 0.5) / F, (np.arange(shape[0]) + 0.5) / F
    with concurrent.futures.ProcessPoolExecutor(WORKERS) as pool:
        jobs = []
        for n, (name, g, above) in enumerate(grids):
            cells = [(c, r) for c in range(g.cols[0], g.cols[1] + 1) for r in range(g.rows[0], g.rows[1] + 1) if not above or (c, r) in g.tiles]
            jobs += [(n, pool.submit(_tiles, folder, name, g.tiles, cells[i::WORKERS])) for i in range(WORKERS)]
        for n, job in jobs:                               # (in the grids' order: those above come last)
            _, g, above = grids[n]
            for (c, r), (tile, look) in job.result().items():
                x0, x1 = np.searchsorted(xs, [g.left + c * g.size, g.left + (c + 1) * g.size])
                y0, y1 = np.searchsorted(ys, [g.top + r * g.size, g.top + (r + 1) * g.size])
                if not above:                             # (each main grid has its own half of the map)
                    half = int(minimap.MIDDLE * F)
                    x0, x1 = (x0, min(x1, half)) if grids[n][0] == "Kalimdor" else (max(x0, half), x1)
                if x1 <= x0 or y1 <= y0:
                    continue
                u, v = (xs[x0:x1] - g.left) / g.size - c, (ys[y0:y1] - g.top) / g.size - r
                box = slice(y0, y1), slice(x0, x1)

                def at(k):
                    return np.ix_(np.clip((v * k).astype(int), 0, k - 1), np.clip((u * k).astype(int), 0, k - 1))
                if tile:
                    got["area"][box], got["layers"][box], got["things"][box] = tile.area[at(16)], tile.layers[at(16)], tile.things[at(16)] > 0
                    got["height"][box] = tile.height[at(128)]
                got["seen"][box] = look is not None
                if look is not None:
                    got["look"][box] = look[at(64)]
    return got


def run(folder, work):
    folder = os.path.abspath(folder)
    with np.load(os.path.join(work, "fields.npz")) as d:
        painted, colours = d["away"], d["land"].astype(np.float32)
        there = d["raw"][..., 3:].astype(np.float32) / 255 * (1 - d["empty"][..., None].astype(np.float32) / 255)
        low = d["raw"][..., :3].astype(np.float32) * there + colours * (1 - there)
    with wow.Client(folder) as client:
        above = {r.int(0): r.int(2) for r in client.dbc("AreaTable")}
    keep = os.path.join(work, "plane.npz")               # (the client's files don't change: read once)
    if not os.path.exists(keep):
        np.savez(keep, **on_plane(folder, minimap.grids(folder, work)))
    with np.load(keep) as d:
        got = {k: d[k] for k in d.files}

    def zone(area):
        while above.get(area):
            area = above[area]
        return area
    ids = np.unique(got["area"])
    shut = np.isin(got["area"], [i for i in ids if i not in above or zone(i) in SHUT])
    dark = got["look"].max(2) < 14
    lab, size = pieces(dark)
    void = shut | ~got["seen"] | (dark & (size > 12)[lab])
    for x0, y0, x1, y1 in UNSEEN:
        void[int(y0 * F):int(y1 * F), int(x0 * F):int(x1 * F)] = True
    for x0, y0, x1, y1 in SEEN:
        box = slice(y0 * F, y1 * F), slice(x0 * F, x1 * F)
        got["things"][box] |= got["layers"][box] > 1
    sea = ocean(got["height"])
    inside = np.zeros_like(void)
    for _, outline in extract.LANDS.values():
        inside |= ground.outlined(outline, inside.shape)
    void &= ~inside
    made = finished(got["things"], (got["layers"] <= 1) & ~got["things"], void, sea) | inside
    land = ~sea & (made | (painted > -0.8))
    land = opened(ndimage.binary_fill_holes(land), 0.5)
    lab, size = pieces(land)
    land = as_painted(land & (size > 2)[lab], painted) 
    islets = rocks(got["height"], sea, ground.warm(low / 255) * (there[..., 0] > 0.6)) & ~void
    land, made = land | islets, made | islets
    away = ndimage.gaussian_filter((ndimage.distance_transform_edt(land) - ndimage.distance_transform_edt(~land)).astype(np.float32) / F, 1.2)

    # its edge is made crooked, as the coasts are
    off = (ndimage.distance_transform_edt(made | ~land) - ndimage.distance_transform_edt(~(made | ~land))) / F
    ragged = np.clip(off, -6, 6) - 0.9 + ground.noise(made.shape, 3.2 * F, 31) * 0.7 + ground.noise(made.shape, 0.9 * F, 32) * 0.35
    hide = 1 - ground.smooth(ragged, -0.7, 0.7)

    zones = minimap.zone_colours(colours, land)
    tint = np.ones_like(low)
    tint[:] = minimap.tint(zones.reshape(-1, 3)).reshape(zones.shape)
    look = shown(got["look"].astype(np.float32) / 255, tint)
    sure = made & got["seen"]
    # the terrain's colours, carried on past it, and the painted map's own there
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        a, b, paint = pool.map(lambda v: scenery.spread(*v, BLEND * F), ((look, sure), (low / 255, land), (low / 255, land & (painted > 0))))
    terrain = a * MOST + b * (1 - MOST)
    cut = seams(np.where(sure[..., None], look, terrain)) * grown(sure, 0.5) * OVER_CUT
    cut = cut * meeting(np.array([zone(i) for i in ids])[np.searchsorted(ids, got["area"])])
    for x0, y0, x1, y1 in PLAIN:
        cut[y0 * F:y1 * F, x0 * F:x1 * F] = 0
    hide = np.maximum(hide, cut * np.clip(1 + 0.35 * ground.noise(made.shape, 1.1 * F, 33), 0.3, 1.2))
    rim = rims(made.shape) * land
    hide, terrain = np.maximum(hide, rim), wandering(terrain, rim)
    np.savez(os.path.join(work, "made.npz"), away=away, bay=np.round(bays(got["height"]) * 255).astype(np.uint8), hide=np.round(np.clip(hide, 0, 1) * 255).astype(np.uint8),
             terrain=np.round(np.clip(terrain, 0, 1) * 255).astype(np.uint8), paint=np.round(np.clip(paint, 0, 1) * 255).astype(np.uint8),
             off=np.minimum(ndimage.distance_transform_edt(~sure) / F, 250).astype(np.uint8))
    print("finished ground: %d square units, covered: %d" % (sure.sum() / F / F, (land & ~made).sum() / F / F))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(sys.argv[1], os.path.abspath(sys.argv[2]))
