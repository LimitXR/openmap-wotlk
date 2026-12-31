"""Outland: its images and tables. A world of its own, so it's on the same plane as Azeroth but well to the right of it, and the
addon shows one or the other.

    python tools/wotlk/outland.py <client folder> <work folder>

writes Media/Outland and Data/Outland.lua, all from Blizzard's own archives:
    Lands   the game's map of Outland, as it is but for its name, which the addon letters in the player's language (names.py)
    Tiles   the zones' maps joined where the client's tables put them, on that map's starry void: 10 px a unit, nearer their own
            size (8.7) than Azeroth's 16, and few enough to have no coarser ones for further out
    Shore   what goes over the terrain up close: the void, which the game's own pictures leave black
    Fog     each explored piece's darkness, and Bare, the zone's own blank map there
    Cities  Shattrath's map, and Plain, that without its names

Each spot is the zone's whose explored pieces it's deepest in, or nearest to. The land is what the game's pictures show there, and ends at one
edge, theirs, on every map: past it there's only the void.
"""
import collections
import concurrent.futures
import io
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bake  # noqa: E402
import banners  # noqa: E402
import client as wow  # noqa: E402
import extract  # noqa: E402
import minimap  # noqa: E402
import places  # noqa: E402
import scenery  # noqa: E402

LEFT, TOP = 1224.0, 204.0               # units: whole tiles of every kind
SCALE = 0.02242                         # units a yard: as Azeroth
W, H = 1002, 668
PX, LANDS_PX = 10, 2.5
EDGE = 24, 44                           # art px from a zone's map's edge where it's gone, and whole (its torn paper)
ISLET = 25                              # square units: smaller bits of rock adrift are left out
THIN = 0.7                              # units: half the width of what's too thin to be land, unless it joins two (a bridge)
KEPT = [(1482.09, 327.56)]              # ... but for these, which something's on (units)
INK, RIM = 0.35, 3.5                    # units: the land's dark edge, and how far out the void is pale round it
PALE = 6                                # units in from the edge that a zone's map may still have void painted
WHOLE = {"Netherstorm": (700, 318, 872, 522)}   # what's painted much wider than the game has it: Tempest Keep, on its zone's map
BORDER = 0.9                            # units two zones run into each other over
DARK = 0.62                             # how dark what's unexplored is (upstream's)
SPARE, HANGS = 24, 48                   # art px round the land, and under it, the void is mended
FRAME = 75                              # art px its torn frame colours
NAME = 96, 572, 400, 634                # the map's own name on it (px: left, top, right, bottom)
CLEAR = 688, 203                        # ... and the void laid over it, from there (left, top)
# what a zone's map draws across its border, whole: Shattrath and its banner, and a name (art px: left, top, right, bottom)
ACROSS = {"TerokkarForest": (150, 60, 400, 270), "Zangarmarsh": (836, 320, 912, 352)}
# Shattrath on its own map (px): its plan, and its name
# names lettered across the edge, drawn whole on the void: each line of them (units: left, top, right, bottom)
HALVES = {
    "Netherstorm": [(1420.7, 238.7, 1430.5, 240.5), (1423.8, 240.4, 1427.4, 241.8), (1453.3, 233.6, 1468.1, 235.5), (1477.3, 248.6, 1489.2, 250.4),
                    (1462.4, 269.6, 1472, 271.3), (1464.9, 271.1, 1469.3, 272.7), (1460, 286.6, 1467.2, 288.3), (1460.6, 288, 1466.7, 289.6),
                    (1480.4, 273, 1494.9, 275)],
    "BladesEdgeMountains": [(1407.8, 283.3, 1417.6, 285.1), (1409.6, 284.7, 1415.8, 286.3)],
    "Hellfire": [(1422.3, 319.7, 1432.7, 321.5), (1450.2, 366.2, 1458.3, 367.8), (1452.8, 367.6, 1457.4, 369.2)],
    "TerokkarForest": [(1437.5, 381.6, 1448.9, 383.4), (1372.1, 411, 1386, 412.7)],
    "ShadowmoonValley": [(1517.7, 400.6, 1521.5, 402.3), (1513.2, 402, 1526.2, 403.8)]}
# bits of land at a zone's map's torn edge, all in its paper's colour (units)
PAPER = [(1457, 217, 1467, 224.5), (1444, 284.5, 1448.8, 290), (1444, 286.5, 1450.2, 290)]
ADRIFT = [(1405, 424, 1417, 436)]       # a larger rock left out too, hanging by a thread (units)
# Tempest Keep as it's painted, and its wings (units)
KEEP = [
    [(1486.0, 259.1), (1486.2, 254.1), (1487.9, 253.0), (1488.7, 252.2), (1489.9, 253.1), (1491.2, 254.1), (1491.4, 259.8), (1490.9, 261.6), (1490.6, 264.1), (1492.1, 264.4), (1493.5, 263.6), (1494.6, 265.7), (1494.5, 267.1), (1493.0, 268.8), (1490.9, 271.0), (1488.6, 272.2), (1486.5, 271.0), (1484.8, 268.5), (1483.1, 268.1), (1478.6, 268.1), (1478.2, 266.9), (1483.1, 266.6), (1483.1, 265.0), (1484.5, 264.1), (1486.2, 264.9)],
    [(1479.8, 262.8), (1482.1, 260.4), (1482.9, 256.9), (1484.0, 254.2), (1484.9, 257.2), (1485.1, 261.0), (1485.4, 262.8), (1484.0, 264.0), (1482.1, 264.2)],
    [(1492.5, 263.2), (1494.6, 260.4), (1495.6, 256.6), (1497.0, 254.1), (1498.1, 256.6), (1498.4, 261.9), (1497.2, 264.1), (1495.9, 265.1), (1494.4, 264.1)],
    [(1493.0, 272.2), (1495.6, 268.5), (1496.2, 266.0), (1497.6, 262.9), (1498.4, 261.5), (1499.4, 263.5), (1499.8, 267.9), (1500.2, 271.0), (1499.8, 273.5), (1497.2, 274.2), (1495.2, 272.6)]]
CITY = "ShattrathCity"
PLAN = [(174, 120), (196, 84), (230, 78), (300, 84), (330, 96), (385, 96), (440, 72), (500, 60), (560, 44), (622, 40), (690, 72), (736, 118), (800, 196),
        (822, 262), (822, 356), (796, 416), (740, 474), (668, 520), (600, 520), (562, 524), (568, 568), (552, 610), (468, 634), (428, 662), (388, 652), (366, 574),
        (330, 494), (336, 452), (312, 402), (252, 358), (196, 344), (106, 384), (100, 348), (166, 312), (160, 240)]
TITLE = [(70, 92), (76, 60), (150, 40), (300, 34), (440, 40), (474, 56), (480, 96), (440, 104), (300, 82), (150, 96)]

World = collections.namedtuple("World", "rect zones city")


def rect_of(yards, whole):
    left, right, top, bottom = yards
    return (LEFT + (whole[0] - left) * SCALE, TOP + (whole[2] - top) * SCALE, LEFT + (whole[0] - right) * SCALE, TOP + (whole[2] - bottom) * SCALE)


def placed(client):
    """Outland's rectangle on the plane, and its zones and city as extract.py's Zone has them"""
    ids, areas = extract.listed()["outland"], extract._areas(client)
    rows = {r.text(3): r for r in client.dbc("WorldMapArea")}
    whole = [rows["Expansion01"].float(i) for i in range(4, 8)]
    zones = []
    for name, id_ in ids.items():
        yards = tuple(rows[name].float(i) for i in range(4, 8))
        zones.append(extract.Zone(name, id_, areas[rows[name].int(2)], 530, yards, rect_of(yards, whole), name == CITY))
    return World(rect_of(whole, whole), [z for z in zones if not z.city], next(z for z in zones if z.city))


def at(world, game_yards):
    """x north, y west -> the plane"""
    x, y = game_yards
    left, top = 12996.13, 5821.36
    return LEFT + (left - y) * SCALE, TOP + (top - x) * SCALE


# ---------------------------------------------------------------- pixels

def lay(art, rect, world, px, shape):
    """an art's picture (h, w, channels; 0..1) where it goes on Outland's sheet: (its box there, the picture)"""
    x0, y0, x1, y1 = ((rect[0] - world.rect[0]) * px, (rect[1] - world.rect[1]) * px, (rect[2] - world.rect[0]) * px, (rect[3] - world.rect[1]) * px)
    left, top, right, bottom = max(0, math.floor(x0)), max(0, math.floor(y0)), min(shape[1], math.ceil(x1)), min(shape[0], math.ceil(y1))
    kx, ky = art.shape[1] / (x1 - x0), art.shape[0] / (y1 - y0)
    turn = (kx, 0, (left - x0) * kx, 0, ky, (top - y0) * ky)
    bands = [np.asarray(Image.fromarray(art[..., i].astype(np.float32)).transform((right - left, bottom - top), Image.AFFINE, turn, Image.BICUBIC))
             for i in range(art.shape[2])]
    return (slice(top, bottom), slice(left, right)), np.clip(np.dstack(bands), 0, 1)


def frame():
    """a zone's map without its torn edge (0..1)"""
    y, x = np.mgrid[0:H, 0:W]
    near = np.minimum(np.minimum(x, W - 1 - x), np.minimum(y, H - 1 - y))
    corner = np.hypot(W - x, H - y)                      # (the compass)
    return np.clip((near - EDGE[0]) / (EDGE[1] - EDGE[0]), 0, 1) * np.clip((corner - 130) / 25, 0, 1)


def terrain(client, world, px, shape):
    """the game's own pictures of it, and its tiles: {(col, row): name}"""
    tiles = minimap.names(client.read(minimap.LIST).decode("utf-8", "replace"))["expansion01"]
    left, top, size = grid(world)
    out, kept = np.zeros((*shape, 3), np.uint8), {}
    for (c, r), name in tiles.items():
        x0, y0 = (left + c * size - world.rect[0]) * px, (top + r * size - world.rect[1]) * px
        x1, y1 = x0 + size * px, y0 + size * px
        if x1 <= 0 or y1 <= 0 or x0 >= shape[1] or y0 >= shape[0]:
            continue
        with Image.open(io.BytesIO(client.read("textures\\Minimap\\%s.blp" % name))) as img:
            rgb = img.convert("RGB")
        if np.asarray(rgb).max() < 12:
            continue
        kept[c, r] = name
        a, b, e, f = round(x0), round(y0), round(x1), round(y1)
        part = np.asarray(rgb.resize((e - a, f - b), Image.BOX))
        l, t, right, bottom = max(0, a), max(0, b), min(shape[1], e), min(shape[0], f)
        out[t:bottom, l:right] = part[t - b:bottom - b, l - a:right - a]
    return out, kept


def grid(world):
    """where column 0 and row 0 of the game's tiles begin, and a tile's size"""
    left, top = at(world, (32 * minimap.TILE, 32 * minimap.TILE))
    return left, top, minimap.TILE * SCALE


def solid(seen, px, whole):
    """the land of the game's pictures (bool): without the bits of rock round it, its edge smooth. whole: where all is kept"""
    def opened(mask):
        core = ndimage.distance_transform_edt(half(mask)) * 2 > THIN * px
        return twice((ndimage.distance_transform_edt(~core) * 2 <= THIN * px).astype(np.float32), mask.shape) > 0.5
    land = opened(seen) & seen
    parts, n = ndimage.label(land)
    big = np.bincount(parts.ravel()) > ISLET * px * px
    big[0] = False
    for x, y in KEPT:
        big[parts[round((y - TOP) * px), round((x - LEFT) * px)]] = True
    big[0] = False
    big[np.unique(parts[whole])] = True
    big[0] = False
    land = big[parts]
    # (what's thin is a bridge if it goes from one to another)
    main, _ = ndimage.label(land)
    rest, n = ndimage.label(seen & ~land)
    near = ndimage.grey_dilation(main, size=(5, 5))
    touch = np.unique(np.stack([rest[(rest > 0) & (near > 0)], near[(rest > 0) & (near > 0)]], 1), axis=0)
    ends = np.bincount(touch[:, 0], minlength=n + 1)
    area = np.bincount(rest.ravel(), minlength=n + 1)
    land |= ((ends > 1) & (area < ISLET * px * px))[rest] & (rest > 0)
    holes, n = ndimage.label(~land)
    land |= (np.bincount(holes.ravel()) < 6 * px * px)[holes]
    return ndimage.gaussian_filter(land.astype(np.float32), 0.25 * px) > 0.55


def half(mask):
    return mask[::2, ::2]


def twice(a, shape):
    """back from half the size, smoothly"""
    return np.asarray(Image.fromarray(a.astype(np.float32)).resize((shape[1] + shape[1] % 2, shape[0] + shape[0] % 2), Image.BILINEAR))[:shape[0], :shape[1]]


def void(art, hole):
    """the game's map with only its starry void: what's under the hole is made of the void round it"""
    y, x = np.mgrid[0:H, 0:W]
    near = np.minimum(np.minimum(x, W - 1 - x), np.minimum(y, H - 1 - y))
    inner, hole = near > FRAME, hole & (near > 25)
    low = scenery.spread(art, ~hole & inner, 22)
    detail = art - ndimage.gaussian_filter(art, (6, 6, 0))
    grain = detail[380:460, 745:845]                     # (a clear stretch of it)
    # its grain, over all of it: as strong at each size, but in no pattern
    tone, chance = grain.mean(-1), np.random.default_rng(1)
    power = np.abs(np.fft.fft2((tone - tone.mean()) * np.outer(np.hanning(80), np.hanning(100)))) ** 2
    power = ndimage.zoom(np.fft.fftshift(power), (H / 80, W / 100), order=1)[:H, :W]
    noise = np.fft.ifft2(np.fft.fft2(chance.standard_normal((H, W))) * np.sqrt(np.fft.ifftshift(power))).real
    tiled = (noise / noise.std() * tone.std() * 0.6)[..., None]
    soft = np.clip(ndimage.gaussian_filter(hole.astype(np.float32), 3) * 2, 0, 1)[..., None]
    return np.clip(art * (1 - soft) + (low + tiled) * soft, 0, 1)


def grounds(art, land):
    """the game's map without its name, and that without its land either"""
    x0, y0, x1, y1 = NAME
    clean = art.copy()
    here = clean[y0:y1, x0:x1]
    piece = art[CLEAR[1]:CLEAR[1] + y1 - y0, CLEAR[0]:CLEAR[0] + x1 - x0]
    # its colours brought to what they meet at the edges, evenly across
    off = here - piece
    off[1:-1, 1:-1] = off[[0, -1]].mean((0, 1))
    for _ in range(3000):
        off[1:-1, 1:-1] = (off[:-2, 1:-1] + off[2:, 1:-1] + off[1:-1, :-2] + off[1:-1, 2:]) / 4
    clean[y0:y1, x0:x1] = np.clip(piece + off, 0, 1)
    low = np.asarray(Image.fromarray(land).resize((W, H), Image.BOX)) > 0
    hole = ndimage.binary_dilation(low, iterations=SPARE)
    for _ in range(HANGS):                               # (and the cliffs painted under it)
        hole[1:] |= hole[:-1].copy()
    return clean, void(clean, ndimage.binary_fill_holes(hole))


def grained(ground, arts, px):
    """the void at that size, with the paper's own fine grain, which the game's map is too small to have: a zone's map's,
    as strong at each size, but in no pattern"""
    size, best = 96, None
    for full, _, own in arts:
        fine = full - ndimage.gaussian_filter(full, (5, 5, 0))
        bare = np.maximum.reduce(list(own.values())) < 0.02
        for t in range(120, H - 120 - size, 24):
            for l in range(120, W - 120 - size, 24):
                spot = slice(t, t + size), slice(l, l + size)
                if bare[spot].all():
                    much = fine[spot].std()
                    if best is None or much < best[0]:
                        best = much, fine[spot].mean(-1)
    tone, side = best[1], 1024
    power = np.abs(np.fft.fft2((tone - tone.mean()) * np.outer(np.hanning(size), np.hanning(size)))) ** 2
    power = np.clip(ndimage.zoom(np.fft.fftshift(power), side / size, order=1), 0, None)
    noise = np.fft.ifft2(np.fft.fft2(np.random.default_rng(2).standard_normal((side, side))) * np.sqrt(np.fft.ifftshift(power))).real
    noise = np.tile(noise / noise.std() * tone.std() * 0.55, (ground.shape[0] // side + 1, ground.shape[1] // side + 1))
    return np.clip(ground + noise[:ground.shape[0], :ground.shape[1], None].astype(np.float32), 0, 1)


def shored(ground, away, colour):
    """the void with the pale rim the zones' maps have round their land. away: units off it"""
    pale = (np.clip(1 - away / RIM, 0, 1) ** 1.5 * 0.6)[..., None]
    low = ndimage.gaussian_filter(ground, (20, 20, 0))
    return np.clip(ground * (1 - pale) + (colour + (ground - low)) * pale, 0, 1)


def split(image, px, origin, folder, write, wanted=None):
    """a sheet (0..1, rgba) as 512 px tiles that share their outermost px; their keys"""
    size, keys = bake.STEP / px, []
    i0, j0 = round(origin[0] / size), round(origin[1] / size)
    for i in range(math.ceil(image.shape[1] / bake.STEP)):
        for j in range(math.ceil(image.shape[0] / bake.STEP)):
            ys = np.clip(np.arange(bake.TILE) - 1 + j * bake.STEP, 0, image.shape[0] - 1)
            xs = np.clip(np.arange(bake.TILE) - 1 + i * bake.STEP, 0, image.shape[1] - 1)
            tile = image[np.ix_(ys, xs)].copy()
            tile[image.shape[0] + 1 - j * bake.STEP:, :, 3] = 0      # (past the map's own edge there's nothing)
            tile[:, image.shape[1] + 1 - i * bake.STEP:, 3] = 0
            alpha = tile[..., 3]
            if alpha.max() < 0.03 or wanted is not None and not wanted[np.ix_(ys, xs)].any():
                continue
            rgba = np.round(tile * 255).astype(np.uint8)
            write(os.path.join(folder, "%d_%d.blp" % (i0 + i, j0 + j)), bake.filled(rgba))
            keys.append((i0 + i) * 256 + j0 + j)
    return keys


def opaque(rgb):
    return np.dstack([rgb, np.ones(rgb.shape[:2], np.float32)])


def small(a, by):
    """each pixel the mean of its by x by"""
    h, w = a.shape[0] // by * by, a.shape[1] // by * by
    return a[:h, :w].reshape(h // by, by, w // by, by, -1).mean((1, 3))


# ---------------------------------------------------------------- the zones

def zone_art(client, name, pieces):
    """its map explored, blank, and each piece's own share of it: {key: alpha}"""
    blank = extract._canvas(client, name)
    full, own = blank.copy(), {}
    for key, files in sorted(pieces.items()):
        w, h, x, y = map(int, key.split(":"))
        across = math.ceil(w / 256)
        sheet = Image.new("RGBA", (across * 256, math.ceil(h / 256) * 256))
        for i, path in enumerate(files):
            sheet.paste(extract._image(client, path), (i % across * 256, i // across * 256))
        sheet = sheet.crop((0, 0, min(w, W - x), min(h, H - y)))
        full.alpha_composite(sheet, (x, y))
        own[key] = np.zeros((H, W), np.float32)
        own[key][y:y + sheet.height, x:x + sheet.width] = np.asarray(sheet)[..., 3] / 255
    return [np.asarray(a.convert("RGB")).astype(np.float32) / 255 for a in (full, blank)] + [own]


def joined(world, arts, land, ground, px, shape):
    """the zones on the void, explored and blank; the void alone; what's theirs of it (0..1), whose each spot is
    (its place in world.zones), and how much of it is each one's: (its box, that)"""
    away = np.full((len(world.zones), *half(np.empty(shape, bool)).shape), 1e6, np.float32)
    edges, laid = frame(), []
    for k, z in enumerate(world.zones):
        full, blank, own = arts[z.name]
        cover = np.maximum.reduce(list(own.values())) if own else np.zeros((H, W), np.float32)
        box, part = lay(np.dstack([full, blank, cover, edges]), z.rect, world, px, shape)
        mine = np.zeros(shape, bool)
        mine[box] = part[..., 6] > 0.5
        near = half(mine)
        away[k] = ndimage.distance_transform_edt(~near) - ndimage.distance_transform_edt(near)
        for l, t, r, b in HALVES.get(z.name, ()):
            away[k][half(names_in({z.name: [(l, t, r, b)]}, px, shape))] = -1e5
        if z.name in ACROSS:
            away[k][half(box_of(world, z, ACROSS[z.name], px, shape))] = -1e5
        laid.append((box, part))
    whose = np.kron(away.argmin(0), np.ones((2, 2), int))[:shape[0], :shape[1]]
    del away
    sums, weight, shares_ = np.zeros((*shape, 6), np.float32), np.zeros(shape, np.float32), []
    for k, (box, part) in enumerate(laid):
        share = ndimage.gaussian_filter((whose == k).astype(np.float32), BORDER * px / 2)[box]
        sums[box] += part[..., :6] * (share * part[..., 7])[..., None]
        weight[box] += share * part[..., 7]
        shares_.append((box, share))
    art = sums / np.maximum(weight, 1e-4)[..., None]
    del sums

    out = twice(ndimage.distance_transform_edt(~half(land)) * 2 / px, shape)
    inside = twice(ndimage.distance_transform_edt(half(land)) * 2 / px, shape)
    # void painted inside the edge: pale, a little blue, and joined to that outside
    soft = ndimage.gaussian_filter(art[..., :3], (3, 3, 0))
    pale = (soft.mean(-1) > 0.4) & (np.ptp(soft, axis=-1) < 0.14) & (soft[..., 0] < soft[..., 1] + 0.01)
    colour = np.median(soft[pale & (out > 0.3) & (out < 3) & (weight > 0.9)], axis=0)
    names = names_in(HALVES, px, shape)
    past = names.copy()                                  # what's drawn across the edge on purpose
    for z in world.zones:
        if z.name in WHOLE:
            past |= box_of(world, z, WHOLE[z.name], px, shape)
    bad = (pale & ~past & (inside < PALE)) | (weight < 0.5)
    joined_, n = ndimage.label(bad | ~land)
    torn = names_in({"": PAPER}, px, shape)
    outer = np.zeros(n + 1, bool)
    outer[np.unique(joined_[~land])] = True
    bad = ndimage.binary_dilation((bad & outer[joined_]) | torn, iterations=4) & land & (~past | (weight < 0.5))
    good = land & ~bad
    fine = ground - ndimage.gaussian_filter(ground, (4, 4, 0))
    near = ndimage.gaussian_filter(bad.astype(np.float32), 2)[..., None] * land[..., None]
    few = small(good[..., None].astype(np.float32), 4)[..., 0]
    for c in (0, 3):                                     # (the tone of the land next to it, with the paper's grain)
        tone = small(art[..., c:c + 3] * good[..., None], 4)
        low, left = np.zeros_like(tone), np.ones(few.shape, bool)
        for wide in (1.5, 3.5, 8, 20, 60):
            much = ndimage.gaussian_filter(few, wide)
            take = left & (much > 0.04)
            low[take] = (ndimage.gaussian_filter(tone, (wide, wide, 0)) / np.maximum(much, 1e-3)[..., None])[take]
            left &= ~take
        low = ndimage.gaussian_filter(low, (1.5, 1.5, 0))
        low = np.dstack([twice(low[..., i], shape) for i in range(3)])
        art[..., c:c + 3] = art[..., c:c + 3] * (1 - near) + (low + fine) * near
    del soft, near

    void_ = shored(ground, out, colour)
    # names lettered across the edge, and Tempest Keep, which is painted in place of what the game has there
    sheet = Image.new("1", (shape[1], shape[0]))
    for outline in KEEP:
        ImageDraw.Draw(sheet).polygon([((x - LEFT) * px, (y - TOP) * px) for x, y in outline], fill=1)
    drawn = names | np.asarray(sheet)
    parts, _ = ndimage.label(land)
    little = np.bincount(parts.ravel()) < 150 * px * px
    little &= np.isin(np.arange(little.size), parts[past & ~names])
    land = land & ~little[parts]
    cover = np.maximum(ndimage.gaussian_filter(land.astype(np.float32), px * 0.12), ndimage.gaussian_filter(drawn.astype(np.float32), 2))
    ink = (np.clip(1 - inside / INK, 0, 1) * (cover > 0) * ~drawn * 0.55)[..., None]
    mine = [(box, share * cover[box]) for box, share in shares_]
    c = cover[..., None]
    return void_ * (1 - c) + art[..., :3] * (1 - ink) * c, void_ * (1 - c) + art[..., 3:] * (1 - ink) * c, void_, cover, whose, mine


def names_in(names, px, shape):
    """where those lines of names are, on the sheet (bool)"""
    out = np.zeros(shape, bool)
    for lines in names.values():
        for l, t, r, b in lines:
            out[round((t - TOP) * px):round((b - TOP) * px), round((l - LEFT) * px):round((r - LEFT) * px)] = True
    return out


def box_of(world, z, spot, px, shape):
    """a box of a zone's map's art, on the sheet (bool)"""
    kx, ky = (z.rect[2] - z.rect[0]) / W, (z.rect[3] - z.rect[1]) / H
    l, r = ((z.rect[0] - world.rect[0] + v * kx) * px for v in (spot[0], spot[2]))
    t, b = ((z.rect[1] - world.rect[1] + v * ky) * px for v in (spot[1], spot[3]))
    out = np.zeros(shape, bool)
    out[int(t):int(b), int(l):int(r)] = True
    return out


def back(box, part, rect, world, px):
    """a piece of the sheet as it lies on a zone's own map"""
    kx, ky = (rect[2] - rect[0]) * px / W, (rect[3] - rect[1]) * px / H
    x, y = (rect[0] - world.rect[0]) * px - box[1].start, (rect[1] - world.rect[1]) * px - box[0].start
    return np.clip(np.asarray(Image.fromarray(part.astype(np.float32)).transform((W, H), Image.AFFINE, (kx, 0, x, 0, ky, y), Image.BILINEAR)), 0, 1)


def shares(own, mine):
    """how much each piece darkens its part, for all of them, and the next zones', together to come to one darkness: {key: alpha}"""
    if not own:
        return {}
    past = np.ones((H, W), np.float32)
    for a in own.values():
        past *= 1 - a
    total = np.maximum(sum(own.values()), 1e-6)
    return {key: 1 - (1 - DARK * (1 - past) * mine) ** (a / total) for key, a in own.items()}


def fogs(world, arts, mine, blank, px, folders, write):
    """each explored piece's darkness, and the zone's own blank map there: the rows of the table"""
    shape = blank.shape[:2]
    fog = []
    for z in world.zones:
        entries, own = [], arts[z.name][2]
        if not own:                                      # (none to explore: its map is never dark)
            continue
        theirs = back(*mine[world.zones.index(z)], z.rect, world, px)
        dims = shares(own, theirs)
        kx, ky = (z.rect[2] - z.rect[0]) / W, (z.rect[3] - z.rect[1]) / H
        for n, (key, alpha) in enumerate(dims.items(), 1):
            w, h, x, y = map(int, key.split(":"))
            file = "%s_%d" % (z.name, n)
            size = [min(256, 2 ** math.ceil(math.log2(max(16, v)))) for v in (w, h)]
            def cut(a):  # noqa: E306
                whole_ = np.zeros((h, w), np.float32)
                part = a[y:y + h, x:x + w]
                whole_[:part.shape[0], :part.shape[1]] = part
                return np.asarray(Image.fromarray(whole_).resize(size, Image.BILINEAR))
            shade = np.full((size[1], size[0], 4), 255, np.uint8)
            shade[..., 3] = np.round(np.clip(cut(alpha), 0, 1) * 255)
            shade = np.asarray(Image.fromarray(shade).resize([max(16, v // 2) for v in size], Image.BOX))      # (it's soft)
            write(os.path.join(folders["Fog"], file + ".blp"), shade)
            l, t = (z.rect[0] - world.rect[0] + x * kx) * px, (z.rect[1] - world.rect[1] + y * ky) * px
            box = [int(round(v)) for v in (l, t, l + w * kx * px, t + h * ky * px)]
            b = np.zeros((box[3] - box[1], box[2] - box[0], 3), np.float32)
            part = blank[max(0, box[1]):box[3], max(0, box[0]):box[2]]
            b[max(0, -box[1]):, max(0, -box[0]):][:part.shape[0], :part.shape[1]] = part
            rgba = np.zeros((size[1], size[0], 4), np.float32)
            rgba[..., :3] = np.asarray(Image.fromarray(np.round(b * 255).astype(np.uint8)).resize(size, Image.LANCZOS)) / 255
            rgba[..., 3] = np.clip(cut(own[key]) * 1.6, 0, 1) * cut(theirs)
            write(os.path.join(folders["Bare"], file + ".blp"), bake.filled(rgba * 255))
            entries.append('["%s"] = { "%s", 1, 1 }' % (key, file))
        # the rest of it, round its pieces
        spot, share = mine[world.zones.index(z)]
        there_ = np.zeros(shape, np.float32)
        there_[spot] = share
        ys, xs = np.nonzero(there_ > 0.02)
        t, b, l, r = max(0, ys.min() - 20), min(shape[0], ys.max() + 21), max(0, xs.min() - 20), min(shape[1], xs.max() + 21)
        box, dark = lay(1 - np.prod([1 - a for a in dims.values()], axis=0)[..., None], z.rect, world, px, shape)
        there = np.zeros(shape, np.float32)
        there[box] = dark[..., 0]
        want = there_[t:b, l:r] * DARK
        rest = np.clip(1 - (1 - want) / np.maximum(1 - there[t:b, l:r], 1e-3), 0, 1)
        shade = np.full((512, 512, 4), 255, np.uint8)
        shade[..., 3] = np.round(np.asarray(Image.fromarray(rest.astype(np.float32)).resize((512, 512), Image.BOX)) * 255)
        write(os.path.join(folders["Fog"], z.name + "_border.blp"), shade)
        edges = world.rect[0] + l / px, world.rect[1] + t / px, world.rect[0] + r / px, world.rect[1] + b / px
        entries.insert(0, 'border = { "%s_border", %s }' % (z.name, numbers(edges)))
        fog.append((z.name, entries))
    return fog


def cities(client, folders, write):
    """the city's map, and that without its names; what's kept of it (0..1)"""
    city = np.asarray(extract._canvas(client, CITY).convert("RGB")).astype(np.float32) / 255
    kept_of = banners.city_cut([PLAN, TITLE])
    for f, rgb in (("Cities", city), ("Plain", places.unlettered(city, places.CITIES[CITY]))):
        sheet = np.zeros((768, 1024, 4), np.uint8)
        sheet[:H, :W] = np.round(np.dstack([rgb, kept_of]) * 255).astype(np.uint8)
        for n in range(12):
            y, x = n // 4 * 256, n % 4 * 256
            write(os.path.join(folders[f], "%s_%d.blp" % (CITY, n + 1)), sheet[y:y + 256, x:x + 256])
    return kept_of


# ---------------------------------------------------------------- the tables

def merged(name, rows):
    return "for name, t in pairs({\n%s\n}) do ns.%s[name] = t end\n" % ("\n".join("\t%s," % r for r in rows), name)


def numbers(values):
    return ", ".join("%.2f" % v for v in values)


def write_tables(client, world, tiles, fog, owner, looks, path):
    zones = [*world.zones, world.city]
    out = ["-- Generated by tools/wotlk/outland.py from a 3.3.5a client's files; regenerate rather than edit.",
           "-- Outland: on the same plane as Azeroth, off to its right. Its tables add to those of the same names, which say what they hold.",
           "", "local _, ns = ...", "",
           "-- left, top, right and bottom; `tiles` as Data/Tiles.lua, in Media/Outland",
           "ns.Outland = { rect = { %s }, tiles = {" % numbers(world.rect)]
    out += ["\t%s = { px = %g, size = %g, list = { %s } }," % (k, px, bake.STEP / px, ", ".join(map(str, sorted(keys)))) for k, px, keys in tiles]
    out += ["},", "\t-- whose land each step x step units is, as Data/Owner.lua, from its left and top", "\towner = { step = %d, rows = {" % bake.OWNER_STEP]
    out += ['\t\t"%s",' % r for r in bake.pack_rows(owner)] + ["\t} } }", ""]
    out.append(merged("Zones", ["%s = { %d, %s%s }" % (z.name, z.id, numbers(z.rect), ", city = true" if z.city else "") for z in zones]))
    out.append("ns.Continents.Expansion01 = { %s }\n" % numbers(world.rect))
    out.append(merged("Fog", ["%s = { %s }" % (n, ", ".join(e)) for n, e in fog]))
    out.append(merged("Cities", ["%s = { %s, cols = 4, rows = 3, early = true }" % (CITY, numbers(world.city.rect))]))
    left, top, size = grid(world)
    cells = sorted(looks)
    g = minimap.Grid(left, top, size, (cells[0][0], cells[-1][0]), (min(r for _, r in cells), max(r for _, r in cells)), {c: looks[c][0] for c in cells}, set())
    text = minimap.lua([(g, False, {c: looks[c][1] for c in cells})])
    out.append("ns.Minimap[#ns.Minimap + 1] =" + text[text.index("\n\t{", text.index("ns.Minimap")):].rstrip().rstrip("}").rstrip().rstrip(",") + "\n")
    named = places.of_zones(client, zones)
    named[CITY] = [(n.replace("\n", " "), x, y, None) for n, x, y in places.CITIES[CITY]]
    text = places.lua(zones, named)
    out.append(merged("PlaceNames", [r.strip().rstrip(",") for r in text[text.index("ns.PlaceNames"):].splitlines()[1:-1]]))
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out))


# ---------------------------------------------------------------- all of it

def run(folder, work, media=os.path.join(bake.MEDIA, "Outland"), data=bake.DATA):
    with wow.Client(folder) as client, bake.new_set(media) as out, concurrent.futures.ProcessPoolExecutor(6) as pool:
        jobs = []

        def write(path, rgba):
            jobs.append(pool.submit(bake.blp.write, path, rgba))

        world = placed(client)
        folders = {n: os.path.join(out, n) for n in ("Lands", "Tiles", "Shore", "Fog", "Bare", "Cities", "Plain")}
        for f in folders.values():
            os.makedirs(f)
        # (whole pixels of the game's map's tiles too)
        shape = tuple(math.ceil((world.rect[i + 2] - world.rect[i]) * LANDS_PX) * int(PX / LANDS_PX) for i in (1, 0))
        pictures, kept = terrain(client, world, PX, shape)
        seen = ndimage.binary_erosion(ndimage.binary_closing(pictures.max(2) > 14, iterations=3), iterations=5)
        ours = np.zeros(shape, bool)                     # (there's a stray bit past every zone's map)
        for z in world.zones:
            l, t, r, b = (round((v - world.rect[i % 2]) * PX) for i, v in enumerate(z.rect))
            ours[max(0, t):max(0, b), max(0, l):max(0, r)] = True
        whole_ = np.logical_or.reduce([box_of(world, z, WHOLE[z.name], PX, shape) for z in world.zones if z.name in WHOLE])
        land = solid(seen & ours & ~names_in({"": ADRIFT}, PX, shape), PX, whole_)

        clean, ground = grounds(np.asarray(extract._canvas(client, "Expansion01").convert("RGB")).astype(np.float32) / 255, land)

        def whole(a, px, size):
            """the game's map of it over all of the sheet (to whole pixels: its last ones carried on)"""
            sheet = lay(a, world.rect, world, px, size)[1]
            return np.pad(sheet, ((0, size[0] - sheet.shape[0]), (0, size[1] - sheet.shape[1]), (0, 0)), mode="edge")

        flat = shape[0] // 4, shape[1] // 4
        tiles = [("lands", LANDS_PX, split(opaque(whole(clean, LANDS_PX, flat)), LANDS_PX, (LEFT, TOP), folders["Lands"], write))]

        pieces = extract._pieces(client)
        arts = {z.name: zone_art(client, z.name, pieces.get(z.name, {})) for z in world.zones}
        ground = grained(whole(ground, PX, shape), arts.values(), PX)
        full, blank, empty, cover, whose, mine = joined(world, arts, land, ground, PX, shape)
        Image.fromarray(np.round(full * 255).astype(np.uint8)).save(os.path.join(work, "outland.png"))
        tiles.append(("near", PX, split(opaque(full), PX, (LEFT, TOP), folders["Tiles"], write)))
        # over the terrain: all but the land, a little of its rim too
        inner = ndimage.gaussian_filter(land.astype(np.float32), PX * 0.18)
        over = np.clip((0.95 - inner) / 0.4, 0, 1)
        ink = np.clip(1 - np.abs(inner - 0.6) / 0.3, 0, 1)[..., None] * 0.55
        tiles.append(("shore", PX, split(np.dstack([empty * (1 - ink), over]), PX, (LEFT, TOP), folders["Shore"], write)))

        fog = fogs(world, arts, mine, blank, PX, folders, write)
        kept_of = cities(client, folders, write)

        step = bake.OWNER_STEP * PX
        ids = np.array([z.id for z in world.zones])
        owner = np.where(cover > 0.5, ids[whose], 0)[step // 2::step, step // 2::step]
        c = world.city.rect
        for j in range(owner.shape[0]):
            for i in range(owner.shape[1]):
                x, y = LEFT + (i + 0.5) * bake.OWNER_STEP, TOP + (j + 0.5) * bake.OWNER_STEP
                u, v = (x - c[0]) / (c[2] - c[0]) * W, (y - c[1]) / (c[3] - c[1]) * H
                if 0 <= u < W and 0 <= v < H and kept_of[int(v), int(u)] > 0.5:
                    owner[j, i] = world.city.id

        # the terrain's colour: its zone's, running into the next one's
        tone = small(full, 8)
        on = small(land[..., None].astype(np.float32), 8)[..., 0] > 0.5
        tone = scenery.spread(tone * 255, on, minimap.RUN * PX / 8)
        left, top, size = grid(world)
        looks = {}
        for (c_, r_), file in kept.items():
            x, y = int((left + c_ * size - world.rect[0]) * PX / 8), int((top + r_ * size - world.rect[1]) * PX / 8)
            n = int(size * PX / 8)
            part = tone[max(0, y):max(0, y + n), max(0, x):max(0, x + n)]
            if part.size:
                looks[c_, r_] = file, part.reshape(-1, 3).mean(0)
        for job in jobs:
            job.result()
        write_tables(client, world, tiles, fog, owner, looks, os.path.join(data, "Outland.lua"))
    count = sum(len(f) for _, _, f in os.walk(media))
    print("%d images, %.1f MB" % (count, sum(os.path.getsize(os.path.join(d, f)) for d, _, n in os.walk(media) for f in n) / 2 ** 20))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(sys.argv[1], os.path.abspath(sys.argv[2]))
