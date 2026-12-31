"""Outland: its images and tables. A world of its own, so it's on the same plane as Azeroth but well to the right of it, and the
addon shows one or the other.

    python tools/wotlk/outland.py <client folder> <work folder>

writes Media/Outland and Data/Outland.lua, all from Blizzard's own archives:
    Lands   the game's map of Outland, as it is but for its name, which the addon letters in the player's language (names.py)
    Far     the zones' maps joined where the client's tables put them, on that map's starry void: 2.5 px a unit
    Tiles   the same at 10 px a unit, nearer their own size (8.7) than Azeroth's 16
    Shore   what goes over the terrain up close: the void, which the game's own pictures leave black, and the cliffs painted on it
    Fog     each explored piece's darkness, and Bare, the zone's own blank map there
    Cities  Shattrath's map, and Plain, that without its names

Each spot is the zone's whose explored pieces it's deepest in, or nearest to. The land is what the game's pictures show there.
"""
import collections
import concurrent.futures
import io
import math
import os
import sys

import numpy as np
from PIL import Image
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
PX, FAR_PX, LANDS_PX = 10, 2.5, 2.5
EDGE = 24, 44                           # art px from a zone's map's edge where it's gone, and whole (its torn paper)
GLOW = 40, 110                          # ... and its void, which the paper's edge colours
ISLET = 40                              # square units, at most, of one
SHORE, OFF = (0.4, 1.4), (1.2, 4.5)     # units off the land where its zone's map is whole, and gone; and the void round it
CLIFF = 17                              # units a cliff may hang under the land
FOOT = 95                               # art px from its map's foot where a cliff begins to go (and from its sides, 84)
WHOLE = {"Netherstorm": (700, 318, 872, 522)}   # what's painted much wider than the game has it: Tempest Keep, on its zone's map
BORDER = 0.9                            # units two zones run into each other over
DARK = 0.62                             # how dark what's unexplored is (upstream's)
SPARE, HANGS = 14, 26                   # art px round the land, and under it, the void is mended
FRAME = 75                              # art px its torn frame colours
NAME = 96, 572, 400, 634                # the map's own name on it (px: left, top, right, bottom)
CLEAR = 688, 203                        # ... and the void laid over it, from there (left, top)
# what a zone's map draws across its border, whole: Shattrath and its banner, and a name (art px: left, top, right, bottom)
ACROSS = {"TerokkarForest": (150, 60, 400, 270), "Zangarmarsh": (836, 320, 912, 352)}
# Shattrath on its own map (px): its plan, and its name
# names lettered half on the land, which the terrain would leave cut on the void (units: left, top, right, bottom)
HALVES = [(1410, 281.5, 1419, 288), (1420.5, 318, 1430, 322.5), (1422, 238, 1430, 241.4), (1445, 380, 1450, 385), (1459, 286, 1468.5, 291.5),
          (1461, 232.5, 1468.5, 237), (1485, 247.7, 1490.2, 251), (1512.5, 399, 1528, 409.8)]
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


def hanging(land, dark, px):
    """the cliffs painted under the land: dark, and with land over them"""
    reach = int(CLIFF * px)
    under = land.copy()
    step = 1
    while step < reach:                                  # (land moved down by up to that much)
        under[step:] |= under[:-step].copy()
        step *= 2
    return ndimage.binary_opening(under & dark, iterations=max(1, round(px * 0.2)))


def half(mask):
    return mask[::2, ::2]


def twice(a, shape):
    """back from half the size, smoothly"""
    return np.asarray(Image.fromarray(a.astype(np.float32)).resize((shape[1] + shape[1] % 2, shape[0] + shape[0] % 2), Image.BILINEAR))[:shape[0], :shape[1]]


def falloff(mask, px, near, far):
    """1 within `near` units of a mask, 0 past `far`"""
    away = twice(ndimage.distance_transform_edt(~half(mask)) * 2 / px, mask.shape)
    return np.clip((far - away) / (far - near), 0, 1)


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
    """the zones on the void, explored and blank; what's theirs of it (0..1), whose each spot is
    (its place in world.zones), and how much of it is each one's: (its box, that)"""
    away = np.full((len(world.zones), *half(np.empty(shape, bool)).shape), 1e6, np.float32)
    edges, laid = frame(), []
    y, x = np.mgrid[0:H, 0:W]
    glow = np.clip((np.minimum(np.minimum(x, W - 1 - x), np.minimum(y, H - 1 - y)) - GLOW[0]) / (GLOW[1] - GLOW[0]), 0, 1)
    foot = np.clip((H - 1 - y - EDGE[0]) / (FOOT - EDGE[0]), 0, 1) * np.clip((np.minimum(x, W - 1 - x) - EDGE[1]) / 40, 0, 1)

    def box_of(z, spot):
        """a box of its map's art, on the sheet"""
        kx, ky = (z.rect[2] - z.rect[0]) / W, (z.rect[3] - z.rect[1]) / H
        l, r = ((z.rect[0] - world.rect[0] + v * kx) * px for v in (spot[0], spot[2]))
        t, b = ((z.rect[1] - world.rect[1] + v * ky) * px for v in (spot[1], spot[3]))
        out = np.zeros(shape, bool)
        out[int(t):int(b), int(l):int(r)] = True
        return out
    for k, z in enumerate(world.zones):
        full, blank, own = arts[z.name]
        cover = np.maximum.reduce(list(own.values())) if own else np.zeros((H, W), np.float32)
        box, part = lay(np.dstack([full, blank, cover, edges, foot, glow]), z.rect, world, px, shape)
        mine = np.zeros(shape, bool)
        mine[box] = part[..., 6] > 0.5
        near = half(mine)
        away[k] = ndimage.distance_transform_edt(~near) - ndimage.distance_transform_edt(near)
        if z.name in ACROSS:
            away[k][half(box_of(z, ACROSS[z.name]))] = -1e5
        laid.append((box, part))
    whose = np.kron(away.argmin(0), np.ones((2, 2), int))[:shape[0], :shape[1]]
    del away
    # (the void's own islets are drawn as far as the paper's edge lets them)
    parts, n = ndimage.label(land)
    solid = land & (np.bincount(parts.ravel()) > ISLET * px * px)[parts]
    mine = []
    sums, weight, shown = np.zeros((*shape, 6), np.float32), np.zeros(shape, np.float32), np.zeros(shape, np.float32)
    for k, (box, part) in enumerate(laid):
        share = ndimage.gaussian_filter((whose == k).astype(np.float32), BORDER * px / 2)[box] * part[..., 7]
        dark = ndimage.gaussian_filter(part[..., :3].mean(-1), px * 0.12) < 0.365
        near = np.zeros(shape, bool)
        near[box] = dark & (part[..., 7] > 0.9)
        cliffs = hanging(land, near, px)
        ours = land | box_of(world.zones[k], WHOLE[world.zones[k].name]) if world.zones[k].name in WHOLE else land
        there = np.maximum.reduce([falloff(ours & (solid | ~land), px, *SHORE)[box], falloff(ours, px, *OFF)[box] * part[..., 9], falloff(cliffs, px, *SHORE)[box] * part[..., 8]])
        sums[box] += part[..., :6] * share[..., None]
        weight[box] += share
        shown[box] += share * there
        mine.append((box, share * there))
    art = sums / np.maximum(weight, 1e-4)[..., None]
    cover = np.clip(shown, 0, 1)[..., None]
    return ground * (1 - cover) + art[..., :3] * cover, ground * (1 - cover) + art[..., 3:] * cover, cover[..., 0], whose, mine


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
        folders = {n: os.path.join(out, n) for n in ("Lands", "Far", "Tiles", "Shore", "Fog", "Bare", "Cities", "Plain")}
        for f in folders.values():
            os.makedirs(f)
        # (whole pixels of the far tiles too)
        shape = tuple(math.ceil((world.rect[i + 2] - world.rect[i]) * FAR_PX) * int(PX / FAR_PX) for i in (1, 0))
        pictures, kept = terrain(client, world, PX, shape)
        land = pictures.max(2) > 14
        land = ndimage.binary_closing(ndimage.binary_opening(land, iterations=2), iterations=4)
        holes, n = ndimage.label(~land)                  # (dark spots on it; what's larger is the void)
        land |= (np.bincount(holes.ravel()) < 0.5 * PX * PX)[holes]
        ours = np.zeros(shape, bool)                     # (there's a stray bit past every zone's map)
        for z in world.zones:
            l, t, r, b = (round((v - world.rect[i % 2]) * PX) for i, v in enumerate(z.rect))
            ours[max(0, t):max(0, b), max(0, l):max(0, r)] = True
        land &= ours

        clean, ground = grounds(np.asarray(extract._canvas(client, "Expansion01").convert("RGB")).astype(np.float32) / 255, land)

        def whole(a, px, size):
            """the game's map of it over all of the sheet (to whole pixels: its last ones carried on)"""
            sheet = lay(a, world.rect, world, px, size)[1]
            return np.pad(sheet, ((0, size[0] - sheet.shape[0]), (0, size[1] - sheet.shape[1]), (0, 0)), mode="edge")

        flat = shape[0] // 4, shape[1] // 4
        tiles = [("lands", LANDS_PX, split(opaque(whole(clean, LANDS_PX, flat)), LANDS_PX, (LEFT, TOP), folders["Lands"], write))]

        pieces = extract._pieces(client)
        arts = {z.name: zone_art(client, z.name, pieces.get(z.name, {})) for z in world.zones}
        void_ = whole(ground, PX, shape)
        full, blank, cover, whose, mine = joined(world, arts, land, void_, PX, shape)
        Image.fromarray(np.round(full * 255).astype(np.uint8)).save(os.path.join(work, "outland.png"))
        tiles.append(("far", FAR_PX, split(opaque(small(full, 4)), FAR_PX, (LEFT, TOP), folders["Far"], write)))
        tiles.append(("near", PX, split(opaque(full), PX, (LEFT, TOP), folders["Tiles"], write, cover > 0.02)))
        # over the terrain: all but the land, a little of its rim too
        inner = ndimage.gaussian_filter(land.astype(np.float32), PX * 0.18)
        over = np.clip((0.95 - inner) / 0.4, 0, 1)
        halves = np.zeros(shape, np.float32)
        for l, t, r, b in HALVES:
            halves[round((t - TOP) * PX):round((b - TOP) * PX), round((l - LEFT) * PX):round((r - LEFT) * PX)] = 1
        halves = ndimage.gaussian_filter(halves, PX * 0.3)[..., None]
        tiles.append(("shore", PX, split(np.dstack([full * (1 - halves) + void_ * halves, over]), PX, (LEFT, TOP), folders["Shore"], write)))

        fog = []
        for z in world.zones:
            entries, own = [], arts[z.name][2]
            theirs = back(*mine[world.zones.index(z)], z.rect, world, PX)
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
                l, t = (z.rect[0] - world.rect[0] + x * kx) * PX, (z.rect[1] - world.rect[1] + y * ky) * PX
                box = [int(round(v)) for v in (l, t, l + w * kx * PX, t + h * ky * PX)]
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
            box, dark = lay(1 - np.prod([1 - a for a in dims.values()], axis=0)[..., None], z.rect, world, PX, shape)
            there = np.zeros(shape, np.float32)
            there[box] = dark[..., 0]
            want = there_[t:b, l:r] * DARK
            rest = np.clip(1 - (1 - want) / np.maximum(1 - there[t:b, l:r], 1e-3), 0, 1)
            shade = np.full((128, 128, 4), 255, np.uint8)
            shade[..., 3] = np.round(np.asarray(Image.fromarray(rest.astype(np.float32)).resize((128, 128), Image.BOX)) * 255)
            write(os.path.join(folders["Fog"], z.name + "_border.blp"), shade)
            edges = LEFT + l / PX, TOP + t / PX, LEFT + r / PX, TOP + b / PX
            entries.insert(0, 'border = { "%s_border", %s }' % (z.name, numbers(edges)))
            fog.append((z.name, entries))

        city = np.asarray(extract._canvas(client, CITY).convert("RGB")).astype(np.float32) / 255
        kept_of = banners.city_cut([PLAN, TITLE])
        for f, rgb in (("Cities", city), ("Plain", places.unlettered(city, places.CITIES[CITY]))):
            sheet = np.zeros((768, 1024, 4), np.uint8)
            sheet[:H, :W] = np.round(np.dstack([rgb, kept_of]) * 255).astype(np.uint8)
            for n in range(12):
                y, x = n // 4 * 256, n % 4 * 256
                write(os.path.join(folders[f], "%s_%d.blp" % (CITY, n + 1)), sheet[y:y + 256, x:x + 256])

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
