"""Northrend: its images and tables, on Azeroth's sea, where its own map is on the world's (world.py's NORTHREND).

    python tools/wotlk/northrend.py <client folder> <work folder>

Run it after world.py, whose sea it lies on, and before bake.py's `far`, which has it too (<work>/north.npz). Writes Media/Northrend and
Data/Northrend.lua, all from Blizzard's own archives:
    Tiles   the zones' maps joined where the client's tables put them, 15 px a unit: Azeroth's have 16, but its yards are smaller here
    Shore   what goes over the terrain up close: the sea
    Fog     each explored piece's darkness, and Bare, the zone's own blank map there
    Cities  Dalaran's map, Plain, that without its names, and Inside, the game's own pictures of it from above

Whose each spot is, and where the coast goes, are the game's own terrain files' (made.py reads them): one coast, on every map.
"""
import concurrent.futures
import math
import os
import re
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bake  # noqa: E402
import banners  # noqa: E402
import client as wow  # noqa: E402
import extract  # noqa: E402
import ground  # noqa: E402
import inside  # noqa: E402
import made  # noqa: E402
import minimap  # noqa: E402
import outland  # noqa: E402
import places  # noqa: E402
import scenery  # noqa: E402
import world as whole_world  # noqa: E402

MAP, FILES = 571, "Northrend"
W, H = outland.W, outland.H
F = made.F                              # px a unit of what the terrain files give
PX = 15
SHEET = 340, 0, 680, 238                # units: whole tiles
FAR = bake.PX // bake.SHRINK            # px a unit of the far tiles
EDGE = 0.6                              # how much of a zone's map has to be there (its torn frame isn't) for a spot to be its
BORDER = 0.9                            # units two zones run into each other over
ISLE = 1.2                              # square units: the smallest island that's drawn
CITY, FLOOR, UNDER = "Dalaran", 1, 2    # and its floors: the city, and the Underbelly
# Dalaran on its own map (px): its rock, and its name
PLAN = [(92, 290), (98, 250), (130, 212), (205, 168), (222, 122), (262, 100), (330, 92), (420, 84), (480, 58), (548, 44), (612, 60), (655, 84), (704, 104),
        (762, 150), (792, 200), (804, 270), (798, 340), (792, 400), (806, 440), (808, 490), (792, 550), (742, 594), (690, 604), (600, 594), (520, 602), (420, 606),
        (330, 592), (258, 562), (212, 522), (186, 472), (190, 432), (148, 394), (106, 342)]
TITLE = [(32, 98), (40, 68), (108, 52), (230, 46), (370, 52), (412, 76), (414, 112), (370, 108), (110, 108), (44, 126)]
# the next zones' names on each zone's map (px of it: left, top, right, bottom): those are lettered apart
LABELS = {
    "BoreanTundra": [(600, 8, 896, 50)], "Dragonblight": [(194, 28, 408, 70), (4, 148, 284, 194)], "GrizzlyHills": [(280, 62, 476, 106), (506, 590, 832, 634)],
    "IcecrownGlacier": [(24, 590, 368, 634)], "SholazarBasin": [(712, 26, 926, 70), (688, 528, 966, 574)],
    "TheStormPeaks": [(794, 76, 946, 180), (8, 451, 220, 496), (652, 556, 852, 600)], "ZulDrak": [(132, 42, 488, 86), (602, 576, 894, 620)],
    "CrystalsongForest": [(670, 36, 946, 110), (158, 600, 470, 644)], "HrothgarsLanding": [(86, 256, 316, 320)]}
# names lettered over a border or the coast, which their letters are carried across (units: left, top, right, bottom)
ACROSS = {
    "IcecrownGlacier": [(415.3, 62.5, 425.2, 65.8), (506.3, 88.9, 514.5, 91.9)],
    "SholazarBasin": [(438.8, 93.4, 449.5, 95.2), (444.8, 104.8, 451.8, 107.1)],
    "TheStormPeaks": [(501.8, 72.5, 511, 74.3)],
    "ZulDrak": [(532.3, 111, 540.6, 112.6)],
    "Dragonblight": [(464.5, 131.5, 476.5, 133.3), (532.8, 134.3, 544, 136.5), (488, 159, 499, 161.2), (514.2, 159.9, 523.6, 162.8), (524.2, 154.4, 536.8, 157.3)],
    "BoreanTundra": [(380, 152.8, 388.3, 155.7), (411.8, 167.7, 424, 169.5), (401, 183.5, 412, 185.4), (419.6, 153.2, 426.4, 155.4), (396.3, 173, 407.6, 174.8)],
    "GrizzlyHills": [(543.1, 164.35, 550.6, 166), (611.6, 121.2, 620.5, 124.2)],
    "HowlingFjord": [(622.4, 170.2, 634, 173), (617, 197.3, 631, 200.3), (565, 181.4, 577.8, 183.3), (560, 193.4, 570.2, 195.4), (570, 210.2, 582.9, 212),
                     (581, 197, 590.5, 200), (562.8, 166.5, 571.8, 169.3)]}
WET = 7, 0.075                          # units in from the coast a zone's map may still have its sea painted, and how like the sea off it that is
SHORES = "BoreanTundra", "Dragonblight", "GrizzlyHills", "HowlingFjord"      # ... on the maps with beaches: the north's all cliffs


def yards(client):
    """the continent's own map's: left, right, top, bottom"""
    return next([r.float(i) for i in range(4, 8)] for r in client.dbc("WorldMapArea") if r.text(3) == FILES)


def at(bounds, game_yards):
    """x north, y west -> the plane"""
    x, y = game_yards
    left, right, top, bottom = bounds
    l, t, w, h = whole_world.NORTHREND
    return l + (left - y) / (left - right) * w, t + (top - x) / (top - bottom) * h


def floors(client):
    """Dalaran's floors, whose bounds aren't with the zones': {floor: (left, right, top, bottom)}"""
    return {r.int(2): (r.float(4), r.float(3), r.float(6), r.float(5)) for r in client.dbc("DungeonMap") if r.int(1) == MAP}


def placed(client):
    """the sheet, its zones and its city as extract.py's Zone has them"""
    ids, areas, bounds = extract.listed()["northrend"], extract._areas(client), yards(client)
    rows = {r.text(3): r for r in client.dbc("WorldMapArea") if r.int(1) == MAP}
    zones = []
    for name, id_ in ids.items():
        own = floors(client)[FLOOR] if name == CITY else tuple(rows[name].float(i) for i in range(4, 8))
        rect = at(bounds, (own[2], own[0])) + at(bounds, (own[3], own[1]))
        zones.append(extract.Zone(name, id_, areas[rows[name].int(2)], MAP, own, rect, name == CITY))
    return outland.World(SHEET, [z for z in zones if not z.city], next(z for z in zones if z.city))


def grid(bounds):
    """where column 0 and row 0 of the game's tiles begin, and a tile's size"""
    left, top = at(bounds, (32 * minimap.TILE,) * 2)
    return left, top, minimap.TILE * whole_world.NORTHREND[2] / (bounds[0] - bounds[1])


# ---------------------------------------------------------------- the terrain

def terrain(folder, client):
    """what the terrain files have, F px a unit: each spot's area, its height and its colour; and the pictures' names by (col, row)"""
    files = minimap.names(client.read(minimap.LIST).decode("utf-8", "replace"))[FILES.lower()]
    left, top, size = grid(yards(client))
    shape = (SHEET[3] - SHEET[1]) * F, (SHEET[2] - SHEET[0]) * F
    xs, ys = (np.arange(shape[1]) + 0.5) / F + SHEET[0], (np.arange(shape[0]) + 0.5) / F + SHEET[1]
    cells = [(c, r) for c in range(64) for r in range(64) if left + (c + 1) * size > SHEET[0] and left + c * size < SHEET[2]
             and top + (r + 1) * size > SHEET[1] and top + r * size < SHEET[3]]
    area, height, look = np.zeros(shape, np.int32), np.full(shape, made.NOTHING, np.float32), np.zeros((*shape, 3), np.uint8)
    with concurrent.futures.ProcessPoolExecutor(made.WORKERS) as pool:
        for part in pool.map(made._tiles, *zip(*[(folder, FILES, files, cells[i::made.WORKERS]) for i in range(made.WORKERS)])):
            for (c, r), (tile, picture) in part.items():
                x0, x1 = np.searchsorted(xs, [left + c * size, left + (c + 1) * size])
                y0, y1 = np.searchsorted(ys, [top + r * size, top + (r + 1) * size])
                u, v = (xs[x0:x1] - left) / size - c, (ys[y0:y1] - top) / size - r
                box = slice(y0, y1), slice(x0, x1)

                def spots(k):
                    return np.ix_(np.clip((v * k).astype(int), 0, k - 1), np.clip((u * k).astype(int), 0, k - 1))
                if tile:
                    area[box], height[box] = tile.area[spots(16)], tile.height[spots(128)]
                if picture is not None:
                    look[box] = picture[spots(64)]
    return area, height, look, files


def coast(height):
    """units in from the coast (+) or off it (-), F px a unit"""
    land = made.opened(ndimage.binary_fill_holes(~made.ocean(height)), 0.3)
    lab, size = made.pieces(land)
    size[0] = 0
    land = (size > ISLE)[lab]
    return ndimage.gaussian_filter((ndimage.distance_transform_edt(land) - ndimage.distance_transform_edt(~land)).astype(np.float32) / F, 0.8)


def whose(client, world, area, land):
    """each spot's zone, as its place in world.zones: the terrain files', or, where its map's frame is torn, the next one's that has it"""
    above = {r.int(0): r.int(2) for r in client.dbc("AreaTable")}
    own = {r.text(3): r.int(2) for r in client.dbc("WorldMapArea") if r.int(1) == MAP}

    def top(i):
        while above.get(i):
            i = above[i]
        return i
    ids = np.unique(area)
    zone = np.array([top(i) for i in ids])[np.searchsorted(ids, area)]
    away = []
    for z in world.zones:
        mine = ndimage.gaussian_filter(((zone == own[z.name]) & land).astype(np.float32), 1.2 * F) > 0.5
        box, edge = outland.lay(frame(z.name)[..., None], z.rect, world, F, land.shape)
        there = np.zeros(land.shape, np.float32)
        there[box] = edge[..., 0]
        off = (ndimage.distance_transform_edt(~mine) if mine.any() else np.full(land.shape, 1e4)) - ndimage.distance_transform_edt(mine)
        away.append(off + 1e5 * (there < EDGE))
    return np.stack(away).argmin(0)


# ---------------------------------------------------------------- the pictures

def frame(name):
    """a zone's map without its torn edge and the next zones' names (0..1)"""
    out = outland.frame()
    for l, t, r, b in LABELS.get(name, ()):
        out[t:b, l:r] = 0
    return np.minimum(out, ndimage.gaussian_filter(out, 3))


def bigger(a, shape):
    """from F px a unit to the sheet's, smoothly"""
    return np.asarray(Image.fromarray(a.astype(np.float32)).resize((shape[1], shape[0]), Image.BILINEAR))


def joined(world, arts, owner, land, px, shape):
    """the zones' maps as one, explored and blank (0..1), and how much of it is each one's: (its box, that)"""
    sums, weight, shares = np.zeros((*shape, 6), np.float32), np.zeros(shape, np.float32), []
    for k, z in enumerate(world.zones):
        box, part = outland.lay(np.dstack([arts[z.name][0], arts[z.name][1], frame(z.name)]), z.rect, world, px, shape)
        share = bigger(ndimage.gaussian_filter((owner == k).astype(np.float32), BORDER * F / 2), shape)
        share = share[box]
        sums[box] += part[..., :6] * (share * part[..., 6])[..., None]
        weight[box] += share * part[..., 6]
        shares.append((box, share))
    art = sums / np.maximum(weight, 1e-4)[..., None]
    return art, weight, [(box, share * bigger(land, shape)[box]) for box, share in shares]


def wet(art, away, low_land):
    """where the zones' maps have their sea painted on what's land (bool): of the tone of that off the coast, and joined to it"""
    low = [np.asarray(Image.fromarray(art[..., c]).resize(away.shape[::-1], Image.BOX)) for c in range(3)]
    low = np.dstack([ndimage.median_filter(c, 5) for c in low])
    tone = scenery.spread(low, (away < -0.6) & (away > -5), 1.5 * F)
    like = (np.abs(low - tone).max(2) < WET[1]) & (away < WET[0])
    like = ndimage.binary_opening(like & (away > -1), iterations=2)
    lab, n = ndimage.label(like)
    joined_ = np.zeros(n + 1, bool)
    joined_[np.unique(lab[away < 0])] = True
    joined_[0] = False
    return ndimage.binary_dilation(joined_[lab], iterations=3) & (away > 0) & low_land


def lettered(picture, world, arts, px):
    """the names of ACROSS lettered over the finished picture: their letters and the dark round them, no more of their maps"""
    for z in world.zones:
        kx, ky = (z.rect[2] - z.rect[0]) / W, (z.rect[3] - z.rect[1]) / H
        rgb = arts[z.name][0]
        for l, t, r, b in ACROSS.get(z.name, ()):
            x0, y0, x1, y1 = (int(v) for v in ((l - z.rect[0]) / kx, (t - z.rect[1]) / ky, (r - z.rect[0]) / kx, (b - z.rect[1]) / ky))
            around = rgb[max(0, y0 - 20):y1 + 20, max(0, x0 - 20):x1 + 20]
            off = around - np.dstack([ndimage.median_filter(around[..., c], 27) for c in range(3)])
            much = np.maximum(np.abs(off @ np.array((0.3, 0.59, 0.11), np.float32)), np.abs(off[..., 0] - off[..., 2]) * 0.8)
            sure = ndimage.binary_dilation(ndimage.binary_opening(much > 0.16, np.ones((2, 1))), iterations=2)      # (letters, not the sea's strokes)
            alpha = ground.smooth(much, 0.04, 0.12) * ndimage.gaussian_filter(sure.astype(np.float32), 0.8)
            alpha[:min(20, y0)], alpha[min(20, y0) + y1 - y0:] = 0, 0
            alpha[:, :min(20, x0)], alpha[:, min(20, x0) + x1 - x0:] = 0, 0
            left, top = z.rect[0] + max(0, x0 - 20) * kx, z.rect[1] + max(0, y0 - 20) * ky
            box, part = outland.lay(np.dstack([around, alpha]), (left, top, left + around.shape[1] * kx, top + around.shape[0] * ky), world, px, picture.shape[:2])
            a = part[..., 3:]
            picture[box][..., :3] = picture[box][..., :3] * (1 - a) + part[..., :3] * a
    return picture


def mended(art, bad, land, px):
    """the land's art with its bad spots (bool) in the tone of what's round them, and the paper's grain"""
    out, few = art.copy(), outland.small((land & ~bad)[..., None].astype(np.float32), 3)[..., 0]
    near = ndimage.gaussian_filter(bad.astype(np.float32), 0.12 * px)[..., None]
    rng = np.random.default_rng(5)
    grain = ndimage.gaussian_filter(rng.standard_normal(art.shape[:2]).astype(np.float32), 1.2)
    grain = (grain / grain.std() * 0.018)[..., None]
    for c in (0, 3):
        tone = outland.small(art[..., c:c + 3] * (land & ~bad)[..., None], 3)
        low, left = np.zeros_like(tone), np.ones(few.shape, bool)
        for wide in (1.5, 4, 10, 25, 70):
            much = ndimage.gaussian_filter(few, wide)
            take = left & (much > 0.05)
            low[take] = (ndimage.gaussian_filter(tone, (wide, wide, 0)) / np.maximum(much, 1e-3)[..., None])[take]
            left &= ~take
        low = ndimage.gaussian_filter(low, (1.5, 1.5, 0))
        low = np.dstack([np.asarray(Image.fromarray(low[..., i]).resize(art.shape[1::-1], Image.BILINEAR)) for i in range(3)])
        out[..., c:c + 3] = art[..., c:c + 3] * (1 - near) + (low + grain) * near
    return out


class Sea(ground.Ground):
    """Azeroth's sea and its coasts' waves, off this land"""

    def __init__(self, work, away):
        self.water = np.load(os.path.join(work, "water.npy"))
        self.mottle = np.asarray(Image.open(os.path.join(work, "sea.png")).convert("RGB")).astype(np.float32) / 255
        self.mottle /= self.mottle.mean((0, 1))
        self.waves = np.asarray(Image.open(ground.WAVE_FILE).convert("RGBA"))[..., 3].astype(np.float32) / 255
        self.away = np.full((bake.HEIGHT * F, bake.WIDTH * F), -60, np.float32)
        self.away[SHEET[1] * F:SHEET[3] * F, SHEET[0] * F:SHEET[2] * F] = away

    def drawn(self, art, px):
        """the land on it: the picture (rgba 0..1, clear past the waves), and that of the sea alone, to go over the terrain. As
        Ground.draw and Ground.shore have them"""
        out, over = np.zeros((2, *art.shape[:2], 4), np.float32)
        xs = SHEET[0] + (np.arange(art.shape[1]) + 0.5) / px

        def rows(y):
            ys = SHEET[1] + (np.arange(y, min(y + 256, len(art))) + 0.5) / px
            near, off = self.coast(xs, ys, self.open_sea(xs, ys))
            there = ground.smooth(-off, -0.08, 0.08)[..., None]
            land = art[y:y + 256]
            for to, reach, deep, thin, dark in ((out, 0.7, 0.45, 0.16, 0.85), (over, 0.5, 0.35, 0.13, 0.7)):
                edge = np.exp(np.minimum(off, 0) / reach)[..., None] * deep
                line = np.exp(-(off / thin) ** 2)[..., None] * dark
                rgb = near * (1 - there) + (land * (1 - edge) + ground.INK * edge) * there
                to[y:y + 256, :, :3] = np.clip(rgb * (1 - line) + ground.INK * line, 0, 1)
            out[y:y + 256, :, 3] = 1 - ground.smooth(off, ground.HATCH_TO[1] - 3, ground.HATCH_TO[1])
            over[y:y + 256, :, 3] = ground.smooth(off, -0.3, 0.5)
        with concurrent.futures.ThreadPoolExecutor(6) as pool:
            list(pool.map(rows, range(0, len(art), 256)))
        return out, over


def city(client, world, folders, write):
    """Dalaran's map, that without its names, and the game's pictures of it; what's kept of the map (0..1)"""
    sheet = Image.new("RGB", (1024, 768))
    for i in range(12):
        sheet.paste(extract._image(client, "Interface\\WorldMap\\%s\\%s%d_%d.blp" % (CITY, CITY, FLOOR, i + 1)).convert("RGB"), (i % 4 * 256, i // 4 * 256))
    art = np.asarray(sheet)[:H, :W].astype(np.float32) / 255
    kept = banners.city_cut([PLAN, TITLE])
    bounds = yards(client)
    origin, one = at(bounds, (0, 0)), at(bounds, (1, 1))
    plane = origin[0], origin[1], one[0] - origin[0], one[1] - origin[1]
    listed = client.read(minimap.LIST).decode("utf-8", "replace")
    seen = inside.look(client, listed, (FILES, "Northrend\\Dalaran\\ND_Dalaran"), world.city.rect, plane)
    for f, rgba in (("Cities", np.dstack([art, kept])), ("Plain", np.dstack([places.unlettered(art, places.CITIES[CITY]), kept])), ("Inside", seen)):
        whole = np.zeros((768, 1024, 4), np.uint8)
        whole[:H, :W] = np.round(rgba * 255).astype(np.uint8)
        for n in range(12):
            y, x = n // 4 * 256, n % 4 * 256
            write(os.path.join(folders[f], "%s_%d.blp" % (CITY, n + 1)), whole[y:y + 256, x:x + 256])
    return kept


# ---------------------------------------------------------------- the tables

def owners(world, owner, land, kept):
    """whose land each step x step units is, by its number"""
    step = bake.OWNER_STEP * F
    ids = np.array([z.id for z in world.zones])
    out = np.where(land, ids[owner], 0)[step // 2::step, step // 2::step].copy()
    c = world.city.rect
    for j in range(out.shape[0]):
        for i in range(out.shape[1]):
            u = (SHEET[0] + (i + 0.5) * bake.OWNER_STEP - c[0]) / (c[2] - c[0]) * W
            v = (SHEET[1] + (j + 0.5) * bake.OWNER_STEP - c[1]) / (c[3] - c[1]) * H
            if 0 <= u < W and 0 <= v < H and kept[int(v), int(u)] > 0.5:
                out[j, i] = world.city.id
    return out


def write_tables(client, world, tiles, fog, owner, looks, path):
    zones, numbers, merged = [*world.zones, world.city], outland.numbers, outland.merged
    bounds = yards(client)
    low = floors(client)[UNDER]
    under = at(bounds, (low[2], low[0])) + at(bounds, (low[3], low[1]))
    out = ["-- Generated by tools/wotlk/northrend.py from a 3.3.5a client's files; regenerate rather than edit.",
           "-- Northrend, in Azeroth's sea. Its tables add to those of the same names, which say what they hold.",
           "", "local _, ns = ...", "",
           "-- left, top, right and bottom; `tiles` as Data/Tiles.lua, in Media/Northrend",
           "ns.Northrend = { rect = { %s }, tiles = {" % numbers(SHEET)]
    out += ["\t%s = { px = %g, size = %g, list = { %s } }," % (k, px, bake.STEP / px, ", ".join(map(str, sorted(keys)))) for k, px, keys in tiles]
    out += ["},", "\t-- whose land each step x step units is, as Data/Owner.lua, from its left and top", "\towner = { step = %d, rows = {" % bake.OWNER_STEP]
    out += ['\t\t"%s",' % r for r in bake.pack_rows(owner)] + ["\t} } }", ""]
    # (north: its pictures are in Media/Northrend; floors: the bounds of a city's other floors)
    out.append(merged("Zones", ["%s = { %d, %s%s, north = true }" % (z.name, z.id, numbers(z.rect),
                                                                    ", city = true, floors = { [%d] = { %s } }" % (UNDER, numbers(under)) if z.city else "") for z in zones]))
    l, t, w, h = whole_world.NORTHREND
    out.append("ns.Continents.Northrend = { %s }\n" % numbers((l, t, l + w, t + h)))
    out.append(merged("Fog", ["%s = { %s }" % (n, ", ".join(e)) for n, e in fog]))
    out.append(merged("Cities", ["%s = { %s, cols = 4, rows = 3, inside = true, north = true }" % (CITY, numbers(world.city.rect))]))
    left, top, size = grid(bounds)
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

def compose(folder, client, work, px=PX):
    """the pictures, and what the tables are made of"""
    world = placed(client)
    area, height, look, files = terrain(folder, client)
    away = coast(height)
    land = away > 0
    owner = whose(client, world, area, land)
    shape = tuple((SHEET[i + 2] - SHEET[i]) * px for i in (1, 0))
    pieces = extract._pieces(client)
    arts = {z.name: outland.zone_art(client, z.name, pieces.get(z.name, {})) for z in world.zones}
    art, weight, mine = joined(world, arts, owner, land, px, shape)
    there = bigger(land, shape) > 0.2
    shores = np.isin(owner, [k for k, z in enumerate(world.zones) if z.name in SHORES])
    art = mended(art, there & ((weight < 0.5) | (bigger(wet(art, away, shores), shape) > 0.4)), there, px)
    sea = Sea(work, away)
    return world, arts, art, mine, sea, owner, land, look, files


def run(folder, work, media=os.path.join(bake.MEDIA, "Northrend"), data=bake.DATA):
    folder = os.path.abspath(folder)
    with wow.Client(folder) as client, bake.new_set(media) as out, concurrent.futures.ProcessPoolExecutor(6) as pool:
        jobs = []

        def write(path, rgba):
            jobs.append(pool.submit(bake.blp.write, path, rgba))
        folders = {n: os.path.join(out, n) for n in ("Tiles", "Shore", "Fog", "Bare", "Cities", "Plain", "Inside")}
        for f in folders.values():
            os.makedirs(f)
        world, arts, art, mine, sea, owner, land, look, files = compose(folder, client, work)
        full, over = sea.drawn(art[..., :3], PX)
        full = lettered(full, world, arts, PX)
        blank = sea.drawn(art[..., 3:], PX)[0][..., :3]
        Image.fromarray(np.round(full * 255).astype(np.uint8)).save(os.path.join(work, "northrend.png"), compress_level=1)
        # the far tiles' (bake.py), smaller
        small = np.dstack([full[..., :3] * full[..., 3:], full[..., 3:]])
        small = np.dstack([np.asarray(Image.fromarray(small[..., i]).resize(((SHEET[2] - SHEET[0]) * FAR, (SHEET[3] - SHEET[1]) * FAR), Image.BOX)) for i in range(4)])
        small[..., :3] /= np.maximum(small[..., 3:], 1e-4)
        np.savez(os.path.join(work, "north.npz"), art=small.astype(np.float32), at=np.array((SHEET[0], SHEET[1], SHEET[2] - SHEET[0], SHEET[3] - SHEET[1])))

        # the terrain's pictures with land on them, in its zone's colour, running into the next one's
        left, top, size = grid(yards(client))
        tone = outland.small(full[..., :3], PX // F)[:land.shape[0], :land.shape[1]]
        fit = np.dstack([np.asarray(Image.fromarray(tone[..., i]).resize(land.shape[::-1], Image.BILINEAR)) for i in range(3)])
        fit = scenery.spread(fit * 255, land, minimap.RUN * F)
        near, looks = ndimage.maximum_filter(land, 2 * F + 1), {}
        shown = np.zeros(land.shape, bool)
        for (c, r), name in files.items():
            x, y = left + c * size - SHEET[0], top + r * size - SHEET[1]
            box = slice(max(0, int(y * F)), max(0, math.ceil((y + size) * F))), slice(max(0, int(x * F)), max(0, math.ceil((x + size) * F)))
            if near[box].any():
                looks[c, r], shown[box] = (name, fit[box].reshape(-1, 3).mean(0)), True
        wanted = np.asarray(Image.fromarray(ndimage.maximum_filter(shown, 5)).resize(full.shape[1::-1], Image.NEAREST))
        # (as far as the terrain's tiles go it's all sea; past them there's none to cover)
        tiles = [("near", PX, outland.split(full, PX, SHEET, folders["Tiles"], write)),
                 ("shore", PX, outland.split(over, PX, SHEET, folders["Shore"], write, wanted))]
        fog = outland.fogs(world, arts, mine, blank, PX, folders, write)
        kept = city(client, world, folders, write)
        for job in jobs:
            job.result()
        write_tables(client, world, tiles, fog, owners(world, owner, land, kept), looks, os.path.join(data, "Northrend.lua"))
    count = sum(len(f) for _, _, f in os.walk(media))
    print("%d images, %.1f MB" % (count, sum(os.path.getsize(os.path.join(d, f)) for d, _, n in os.walk(media) for f in n) / 2 ** 20))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(sys.argv[1], os.path.abspath(sys.argv[2]))
