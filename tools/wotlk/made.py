"""Which ground the game really made, for the terrain the addon shows zoomed in.

    python tools/wotlk/made.py <client folder> <work folder>

Run it after bake.py's `fields` and `owner`, and minimap.py after it; writes <work>/made.npz, which bake.py's `tiles` and minimap.py use.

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
from PIL import Image
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bake  # noqa: E402
import client as wow  # noqa: E402
import ground  # noqa: E402
import minimap  # noqa: E402
import scenery  # noqa: E402

F = ground.F                            # px a unit
SEA = -1.5                              # yards: ground this far down is under the sea, not wet sand
NOTHING = -999.0                        # the height of what isn't there
REACH = 4                               # units between things that stand on the ground: closer than that it's all finished
PLATE = 0.55                            # units: the narrowest plate that's covered (half of it)
OWN = 0.55                              # how much of what a bare hill lies against is finished ground, for it to be too
SCRAP = 150                             # square units: less finished ground than that in the middle of nothing goes
SHUT = {616}                            # Hyjal: not open in 3.3.5a
# by hand (units: left, top, right, bottom). Not to be seen: Dire Maul, whose buildings the minimap has with their
# roofs off, a builder's testing ground south of Silverpine, odd ends west and south of Silithus, the stepped rim of
# the Shimmering Flats, stepped plates between Feralas and Thousand Needles, and plates by Stormwind and Stranglethorn
UNSEEN = ((156, 447, 184, 480), (181, 449, 191, 461), (686, 290, 712, 306), (136, 544, 148, 557), (160, 565, 180, 584), (293, 473, 300, 506),
          (191, 451, 197, 456), (194, 459, 203, 463), (219, 471, 223, 475), (714, 444, 724, 452), (756, 549, 782, 562))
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
            area[y, x], buildings = struct.unpack_from("<2I", data, head + 0x34)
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
        void[y0 * F:y1 * F, x0 * F:x1 * F] = True
    for x0, y0, x1, y1 in SEEN:
        box = slice(y0 * F, y1 * F), slice(x0 * F, x1 * F)
        got["things"][box] |= got["layers"][box] > 1
    sea = ocean(got["height"])
    made = finished(got["things"], (got["layers"] <= 1) & ~got["things"], void, sea)
    land = ~sea & (made | (painted > -0.8))
    land = opened(ndimage.binary_fill_holes(land), 0.5)
    lab, size = pieces(land)
    land &= (size > 2)[lab]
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
    np.savez(os.path.join(work, "made.npz"), away=away, hide=np.round(np.clip(hide, 0, 1) * 255).astype(np.uint8),
             terrain=np.round(np.clip(terrain, 0, 1) * 255).astype(np.uint8), paint=np.round(np.clip(paint, 0, 1) * 255).astype(np.uint8),
             off=np.minimum(ndimage.distance_transform_edt(~sure) / F, 250).astype(np.uint8))
    print("finished ground: %d square units, covered: %d" % (sure.sum() / F / F, (land & ~made).sum() / F / F))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(sys.argv[1], os.path.abspath(sys.argv[2]))
