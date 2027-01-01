"""The map from far away: Blizzard's world map, then its continents', on the stitched map's plane.

    python tools/wotlk/world.py <client folder> <work folder>

writes Media/World (the world map) and Media/Lands (the continents' maps on its sea, but Northrend's), whole, at 2 px a unit, and
<work>/water.npy, the open sea's colour, which ground.py paints the closer views' sea with. As in OpenMap, the zones
only come in once you're close; until then it's these.

The world map's continents aren't quite where the plane has them: they're lifted off the sea and each is moved whole, a
little larger, to where its coasts lie on the game's own, and the sea under them stays as it's drawn. Nothing is bent:
Blizzard's lands keep their shapes. What the game hasn't got (Gilneas, behind its wall) isn't kept: the land ends where
the game's does (made.py has that; run it first). The names lettered on the art go (names.py letters them, in the player's language).
"""
import concurrent.futures
import io
import os
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bake  # noqa: E402
import client as wow  # noqa: E402
import extract  # noqa: E402
import lettering  # noqa: E402
import scenery  # noqa: E402

PX = 2
W, H = bake.WIDTH, bake.HEIGHT
# the world map's lands: how much larger each is on the plane, across and down, and where its art's corner goes (units).
# Measured against the game's own coasts: half of each is within 1.7 units of them
BLOCKS = {"Kalimdor": (1.047, 1.052, 8.4, -30.5), "Azeroth": (1.054, 1.067, -78.5, -65.5), "Northrend": (0.877, 0.855, 47.6, 7.0)}
NORTHREND = (339.6, 12.4, 331.7, 221.2)  # units: its map's left, top, width and height: as far from Kalimdor as from the Eastern Kingdoms
# the seas' names: the art they're lettered on, and each word's left, right, foot and capitals' height there (px)
PAPER, TORN = 20, 11                     # px of its worn edge, and of what's torn and dark in it
SHORE = 11                               # px of its shore that go with a land of the world map
# its beasts, its ship and an islet of Northrend's (their middles, px): they stay with the sea
DRAWN = ((103, 66), (265, 76), (595, 218), (592, 571))
# the draenei's isles and the water between them (px): too pink to be told from the sea by colour
ISLES = ((26, 204), (73, 197), (81, 204), (79, 234), (90, 256), (112, 258), (113, 284), (96, 294), (38, 301), (29, 288), (38, 266), (25, 236))
# Northrend and its shore (px): the paper's torn edge above is as warm, and joins it
NORTH = ((356, 140), (372, 130), (396, 130), (398, 108), (410, 95), (428, 84), (418, 74), (420, 58), (434, 62), (450, 48), (466, 38), (524, 38), (532, 20), (552, 14), (572, 20),
         (580, 38), (604, 44), (620, 66), (640, 72), (650, 82), (642, 102), (642, 122), (656, 130), (656, 142), (650, 148), (664, 176), (674, 206), (666, 228), (654, 242), (640, 252),
         (610, 246), (586, 228), (578, 196), (574, 184), (524, 184), (480, 182), (460, 172), (440, 178), (424, 188), (420, 214), (400, 214), (380, 202), (376, 178), (358, 162))
# isles that move whole, as they're drawn: their corners there (px; none: the draenei's, above), their middle, where that goes, and how much larger
WHOLE = ((ISLES, (67, 248), (78, 220), 1.135),
         (((149, 140), (170, 144), (190, 158), (194, 178), (188, 198), (170, 212), (148, 216), (126, 210), (110, 194), (106, 178), (110, 160), (126, 146)), (149, 178), (165.5, 153), 1.17))
# Gilneas, which the game hasn't got: where Blizzard's maps have it, from its wall down (corners, px)
GILNEAS = {
    "World": ((722, 317), (706, 332), (698, 344), (698, 366), (716, 384), (732, 398), (750, 388), (760, 372), (755, 354), (748, 345), (747, 334), (739, 322)),
    "Azeroth": ((400, 286), (384, 292), (366, 306), (366, 342), (390, 370), (416, 372), (440, 352), (438, 318), (425, 312), (424, 292), (418, 288)),
}
PALE = {"World": 5.5, "Azeroth": 4}     # how wide the pale water by those maps' shores is (px)
SEA_IN = 8                               # units from the map's edge, at least
SEAS = (
    ("Kalimdor", "The Veiled Sea", ((166, 211, 239, 13), (143, 235, 264, 17), (166, 213, 287, 17))),
    ("Azeroth", "The Great Sea", ((227, 273, 272, 17), (208, 290, 304, 18), (229, 277, 330, 17))),
    ("Azeroth", "The Forbidding Sea", ((729, 774, 286, 17), (679, 825, 315, 18), (729, 775, 343, 17))),
)


def art(client, name):
    sheet = Image.new("RGB", (1024, 768))
    for i in range(12):
        tile = Image.open(io.BytesIO(client.read("Interface\\WorldMap\\%s\\%s%d.blp" % (name, name, i + 1)))).convert("RGB")
        sheet.paste(tile, (i % 4 * 256, i // 4 * 256))
    return np.asarray(sheet.crop((0, 0, 1002, 668))).astype(np.float32) / 255


def drawn_in(corners, soft=0):
    """a shape on a map's art (0..1), its edge `soft` px wide"""
    out = Image.new("L", (1002, 668))
    ImageDraw.Draw(out).polygon(corners, fill=255)
    return ndimage.gaussian_filter(np.asarray(out).astype(np.float32) / 255, soft)


def on_art(coast, scale_x, scale_y, left, top):
    """how far each px of a map's art is from the game's coast (px, more on land). coast: that, 1 px a unit (units)"""
    y, x = np.mgrid[0:668, 0:1002].astype(np.float32)
    return ndimage.map_coordinates(coast, [y * scale_y + top - 0.5, x * scale_x + left - 0.5], order=1, mode="nearest") / scale_x


def without_gilneas(rgb, name, coast):
    """a map's art with land there only as far as the game has it. That's painted as the map's own is: the ground of the
    land next to it, the grain of what was drawn there, and the same dark edge and pale shore as the coast up from it.
    coast: on_art's"""
    here = drawn_in(GILNEAS[name])
    lab, n = ndimage.label(warm(rgb))                                         # (its paper's torn edges are as warm)
    edge = np.unique(np.concatenate([lab[:3].ravel(), lab[-3:].ravel(), lab[:, :3].ravel(), lab[:, -3:].ravel()]))
    land = (lab > 0) & ~np.isin(lab, edge)
    land |= (coast > 4) & (drawn_in(GILNEAS[name], 3) < 0.05)                 # (Silverpine's green isn't warm)
    off = ndimage.distance_transform_edt(here < 0.5)
    was = ndimage.distance_transform_edt(land) - ndimage.distance_transform_edt(~land)
    was = np.where(was > 0, was - 0.5, was + 0.5)
    corners = np.array(GILNEAS[name])
    left, top, middle = corners[:, 0].min(), corners[:, 1].min(), corners[:, 0].mean()
    y, x = np.mgrid[0:rgb.shape[0], 0:rgb.shape[1]]
    out = (here < 0.5) & (off < 90)
    clear = ~land & out & (was < -SHORE)
    # the ground: the colour of the land it goes on from, and the grain it has a little way in
    inland = land & (was > 7) & (y > top - 26) & (y < top + 3) & (np.abs(x - middle) < 24)
    light = rgb.mean(2)
    grain = np.roll(light / np.maximum(ndimage.gaussian_filter(light, 3), 0.03), (24, -8), (0, 1)).clip(0.88, 1.12)[..., None]
    ground_ = scenery.spread(rgb, inland, 7)
    # the sea: its colours there, and the waves drawn beside it, row by row, to and fro
    waves, wide = rgb / np.maximum(ndimage.gaussian_filter(rgb, (8, 8, 0)), 0.03), 20
    fold = np.abs((x - left) % (2 * wide) - wide).astype(int)
    sea = scenery.spread(rgb, clear, 8) * waves[y, left - 2 - wide + fold]
    # its shore, as it is just up from there: the ground darker toward it, and a band of pale water with a line round it
    like = out & (y < top - 2) & (x < middle + 14)
    dark = np.median(rgb[like & (was > 0) & (was < 3) & warm(rgb)], axis=0)
    pale = np.median(rgb[like & (was < -2) & (was > -PALE[name] + 0.5)], axis=0)
    rough = np.random.default_rng(5).standard_normal(rgb.shape[:2])
    c = ndimage.gaussian_filter(coast, 1.2) + ndimage.gaussian_filter(rough, 1.3) * 1.6                 # (uneven, as a pen's)
    brown = np.exp(-(np.maximum(c, 0) / 4) ** 2)[..., None] * 0.92
    land_ = (ground_ * (1 - brown) + dark * brown) * grain
    band = np.clip(c + PALE[name] + 0.5, 0, 1)[..., None]
    line = np.exp(-((c + PALE[name] + 0.6) / 0.7) ** 2)[..., None] * 0.6
    water = (sea * (1 - band) + pale * band) * (1 - line) + np.array((0.4, 0.25, 0.12)) * line
    put = np.where((c > 0)[..., None], land_, water)
    a = ndimage.gaussian_filter(here, 1.5)[..., None]
    return (rgb * (1 - a) + put * a).clip(0, 1)


def whole(rgb, corners, middle, there, size):
    """isles of the world map on the plane, moved whole (rgba, PX px a unit)"""
    y, x = np.meshgrid((np.arange(H * PX) + 0.5) / PX, (np.arange(W * PX) + 0.5) / PX, indexing="ij")
    at = [(y - there[1]) / size + middle[1] - 0.5, (x - there[0]) / size + middle[0] - 0.5]
    top = np.dstack([rgb, drawn_in(corners, 2)])
    return np.dstack([ndimage.map_coordinates(top[..., c], at, order=3 if c < 3 else 1, mode="constant") for c in range(4)]).clip(0, 1)


def shifted(top, scale_x, scale_y, left, top_):
    """a map's art (h, w, c) made that much larger and moved whole, on the plane, PX px a unit"""
    y, x = np.meshgrid((np.arange(H * PX) + 0.5) / PX, (np.arange(W * PX) + 0.5) / PX, indexing="ij")
    at = [(y - top_) / scale_y - 0.5, (x - left) / scale_x - 0.5]
    return np.dstack([ndimage.map_coordinates(top[..., c], at, order=3 if c < 3 else 1, mode="constant") for c in range(top.shape[2])]).clip(0, 1)


def warm(rgb):
    """where a map has land's colours, or its paper's edges' (bool)"""
    blur = ndimage.gaussian_filter(rgb, (1.5, 1.5, 0))
    return ndimage.binary_opening((blur[..., 0] - blur[..., 2]) / np.maximum(blur[..., 0], 1e-3) > 0.62, iterations=2)


def lands_of(rgb, shore=SHORE):
    """the world map's lands and islands with the shore drawn round them (bool, 1 px a unit), without its paper's edges"""
    lab, n = ndimage.label(warm(rgb))
    edge = np.unique(np.concatenate([lab[:3].ravel(), lab[-3:].ravel(), lab[:, :3].ravel(), lab[:, -3:].ravel()]))
    size = np.bincount(lab.ravel())
    good = (size > 60) & ~np.isin(np.arange(n + 1), edge)
    land = ndimage.binary_dilation(ndimage.binary_fill_holes(good[lab]), iterations=shore)
    lab, n = ndimage.label(land)
    for x, y in DRAWN:
        if 0 < lab[y, x] and (lab == lab[y, x]).sum() < 4000:
            land[lab == lab[y, x]] = False
    if land[270, 71]:                                    # (the art itself, not a test's)
        isles = Image.new("1", (land.shape[1], land.shape[0]))
        for ring in (ISLES, NORTH):
            ImageDraw.Draw(isles).polygon(ring, fill=1)
        land |= np.asarray(isles)
    return land


def without(rgb, land):
    """the sea under the lands: each row carried on, mirrored, from its two ends (the waves run along the rows)"""
    out, n, bad = rgb.copy(), land.shape[1], np.zeros(land.shape, bool)
    for y in np.flatnonzero(land.any(1)):
        ends = np.flatnonzero(np.diff(np.concatenate([[0], land[y].astype(int), [0]])))
        for a, b in zip(ends[::2], ends[1::2]):
            x = np.arange(a, b)
            low, high = min(PAPER, max(a - 16, TORN)), max(n - PAPER, min(b + 16, n - TORN))
            before, after = np.flatnonzero(land[y, low:a]), np.flatnonzero(land[y, b:high])
            gaps = a - low - (before[-1] + 1 if len(before) else 0), after[0] if len(after) else high - b       # px of sea at each end
            off = x - a, b - 1 - x
            fold = [np.where(o % (2 * g) < g, o % (2 * g), 2 * g - 1 - o % (2 * g)) if g > 0 else o * 0 for o, g in zip(off, gaps)]
            got = rgb[y, a - 1 - fold[0]], rgb[y, np.minimum(b + fold[1], n - 1)]
            near = [np.clip((g - o) / max(min(g, 16), 1), 0, 1) for o, g in zip(off, gaps)]
            left = (1 + off[1]) ** 2 / ((1 + off[0]) ** 2 + (1 + off[1]) ** 2)
            # (each end gives way before the next land or the paper's edge; where neither reaches, the longer one goes to and fro)
            longer = (gaps[0] > gaps[1]) * 1.0
            floor, top = np.where(longer, 1 - near[1], 0), np.where(longer, 1, near[0])
            left = np.clip(left, np.minimum(floor, top), top)
            out[y, a:b] = got[0] * left[:, None] + got[1] * (1 - left)[:, None]
            bad[y, a:b] = max(gaps) < 24
    if bad.any():                                        # (between two lands, or land and the edge: carried on from the rows by it)
        out = without(out.swapaxes(0, 1), bad.T).swapaxes(0, 1)
    return out


def split(land):
    """which of BLOCKS each of the world map's lands goes with: name -> (bool). The isles out at sea are in none: they stay"""
    north = drawn_in(NORTH) > 0.5
    lab, n = ndimage.label(land & ~north)
    x = np.nonzero(land)[1] if n == 0 else np.arange(land.shape[1])
    out = {"Northrend": land & north}
    for name, side in (("Kalimdor", x < 330), ("Azeroth", x > 700)):
        here = np.unique(lab[:, side])
        out[name] = np.isin(lab, here[here > 0])
    return out


def over(under, top):
    """rgba over rgba"""
    a, b = top[..., 3:], under[..., 3:] * (1 - top[..., 3:])
    return np.dstack([(top[..., :3] * a + under[..., :3] * b) / np.maximum(a + b, 1e-3), a + b])


def moved(rgb, blocks=BLOCKS, isles=()):
    """the world map on the plane, PX px a unit: its lands and their shores where the plane has them, on its sea as it is.
    isles: WHOLE's"""
    land = lands_of(rgb)
    parts = split(land)
    alpha = np.clip(ndimage.distance_transform_edt(land) / 5, 0, 1)
    for corners, *_ in isles:
        alpha = alpha * (1 - drawn_in(corners, 2))
    stay = np.clip(ndimage.gaussian_filter(sum(p.astype(np.float32) for p in parts.values()), 1), 0, 1)
    top = shifted(np.dstack([rgb, alpha * (1 - stay)]), 1, 1, 0, 0)
    for name, part in parts.items():
        top = over(top, shifted(np.dstack([rgb, alpha * part]), *blocks[name]))
    for isle in isles:
        top = over(top, whole(rgb, *isle))
    sea = shifted(without(rgb, land), 1, 1, 0, 0)
    return sea * (1 - top[..., 3:]) + top[..., :3] * top[..., 3:]


def placed(points):
    """where spots of the world map's lands are on the plane (units)"""
    points = np.asarray(points, float)
    x, y = points.T
    name = np.where((y < 260) & (x > 340) & (x < 690), "Northrend", np.where(x < 500, "Kalimdor", "Azeroth"))
    by = np.array([BLOCKS[n] for n in name])
    return points * by[:, :2] + by[:, 2:]


def names(rects):
    """the names lettered on the maps: the text, "land" or "sea", and each line's left, right, foot and capitals' height (units)"""
    out = []
    lands = {w[0]: w for w in lettering.LETTERED["World"]}
    for text, words in (("Kalimdor", ("KALIMDOR",)), ("Eastern Kingdoms", ("EASTERN", "KINGDOMS")), ("Northrend", ("NORTHREND",))):
        lines = []
        for word in words:
            _, across, first, _, foot = lands[word]
            (x0, y), (x1, _) = placed([(across[0][0], foot), (across[-1][1], foot)])
            lines.append((x0, x1, y, foot - first))
        out.append((text, "land", lines))
    for art_, text, lines in SEAS:
        l, t, r, b = rects[art_]
        kx, ky = (r - l) / 1002, (b - t) / 668
        ends = [l + x * kx for line in lines for x in line[:2]]              # (some are past the edge of this map: moved in)
        l += max(0, SEA_IN - min(ends)) - max(0, max(ends) - (bake.WIDTH - SEA_IN))
        out.append((text, "sea", [(l + x0 * kx, l + x1 * kx, t + foot * ky, cap * ky) for x0, x1, foot, cap in lines]))
    return out


def on_plane(rgba, left, top, right, bottom):
    """a map's art over its rectangle of the plane (units), PX px a unit, clear outside it"""
    y, x = np.meshgrid((np.arange(H * PX) + 0.5) / PX, (np.arange(W * PX) + 0.5) / PX, indexing="ij")
    at = [(y - top) / (bottom - top) * rgba.shape[0] - 0.5, (x - left) / (right - left) * rgba.shape[1] - 0.5]
    return np.dstack([ndimage.map_coordinates(rgba[..., c], at, order=3 if c < 3 else 1, mode="constant") for c in range(4)]).clip(0, 1)


def continent(rgb, land, shallows=26):
    """a continent's art with everything but its land and the waves round it faded out. land: where that is, roughly"""
    off = ndimage.distance_transform_edt(~land)
    y, x = np.mgrid[0:land.shape[0], 0:land.shape[1]]
    edge = np.minimum(np.minimum(y, land.shape[0] - 1 - y), np.minimum(x, land.shape[1] - 1 - x))
    alpha = (1 - np.clip((off - shallows * 0.35) / (shallows * 0.65), 0, 1)) * np.clip(edge / 9, 0, 1)      # (no cut at its map's edge)
    return np.dstack([rgb, np.where(land, 1, alpha)])


def at_sea(rgb, land, sea):
    """a continent's art with the paper round it in the sea's colours (as large as it), its waves and the pale
    water at its shore kept"""
    off = ndimage.distance_transform_edt(~land)
    paper = (off > 3).astype(np.float32)
    weight = np.maximum(ndimage.gaussian_filter(paper, 12), 1e-3)
    tone = np.dstack([ndimage.gaussian_filter(rgb[..., c] * paper, 12) for c in range(3)]) / weight[..., None]
    blur = ndimage.gaussian_filter(rgb, (4, 4, 0))
    warm = np.clip(((blur[..., 0] - blur[..., 2]) / np.maximum(blur[..., 0], 1e-3) - 0.2) / 0.2, 0, 1) * np.clip((off - 2) / 6, 0, 1)
    ink = np.clip(rgb.mean(2) / np.maximum(tone.mean(2), 0.05), 0, 1.6)[..., None]
    return rgb * (1 - warm[..., None]) + sea * ink * warm[..., None]


def sea_at(water, left, top, right, bottom, shape=(668, 1002)):
    """the sea's colours (1 px a unit) over a map's rectangle of the plane, as large as its art"""
    at = np.meshgrid(top + (np.arange(shape[0]) + 0.5) / shape[0] * (bottom - top) - 0.5, left + (np.arange(shape[1]) + 0.5) / shape[1] * (right - left) - 0.5, indexing="ij")
    return np.dstack([ndimage.map_coordinates(water[..., c], at, order=1, mode="nearest") for c in range(3)])


def land_on(client, name):
    """where the zones of a continent's map have land, on its art: their explored-area pieces, joined"""
    rows = {r.text(3): r for r in client.dbc("WorldMapArea")}
    cl, cr, ct, cb = (rows[name].float(i) for i in range(4, 8))
    out = Image.new("L", (1002, 668))
    for zone, pieces in extract._pieces(client).items():
        row = rows[zone]
        if zone == name or row.int(1) != rows[name].int(1):
            continue
        own = Image.new("L", (1024 + 256, 768 + 256))
        for key, files in pieces.items():
            w, h, x, y = map(int, key.split(":"))
            across = -(-w // 256)
            for n, file in enumerate(files):
                a = extract._image(client, file).getchannel("A")
                own.paste(255, (x + n % across * 256, y + n // across * 256), a)
        l, r, t, b = (row.float(i) for i in range(4, 8))
        x0, x1, y0, y1 = ((l - cl) / (cr - cl) * 1002, (r - cl) / (cr - cl) * 1002, (t - ct) / (cb - ct) * 668, (b - ct) / (cb - ct) * 668)
        small = own.crop((0, 0, 1002, 668)).resize((round(x1 - x0), round(y1 - y0)), Image.BOX).point(lambda v: 255 if v > 100 else 0)
        out.paste(255, (round(x0), round(y0)), small)
    return ndimage.binary_fill_holes(ndimage.binary_closing(np.asarray(out) > 0, iterations=5))


def open_water(one, lands):
    """where the world map (1 px a unit) is plain sea: off its lands and islands, its paper's edges and its ink"""
    y, x = np.mgrid[0:H, 0:W]
    inside = (x > 60) & (x < W - 60) & (y > 45) & (y < H - 60)
    blur = ndimage.gaussian_filter(one, (3, 3, 0))
    warm = (blur[..., 0] - blur[..., 2]) / np.maximum(blur[..., 0], 1e-3) > 0.60       # (land's orange, and the edges')
    warm = ndimage.binary_dilation(warm, np.ones((3, 3)), iterations=5) | ndimage.binary_dilation(lands, iterations=8)
    light = one.mean(2)
    return inside & ~warm & (light > ndimage.median_filter(light, 15) - 0.03)


def write(name, rgb):
    """a whole sheet as 512 px tiles that share their outermost px with their neighbours, as bake.py's do"""
    with bake.new_set(os.path.join(bake.MEDIA, name)) as out:
        sheet = np.pad(np.dstack([rgb, np.ones(rgb.shape[:2])]), ((1, bake.STEP + 1), (1, bake.STEP + 1), (0, 0)), mode="edge")
        sheet[rgb.shape[0] + 1:, :, 3], sheet[:, rgb.shape[1] + 1:, 3] = 0, 0          # (nothing past the map)
        for i in range(-(-W * PX // bake.STEP)):
            for j in range(-(-H * PX // bake.STEP)):
                x, y = i * bake.STEP, j * bake.STEP
                bake.blp.write(os.path.join(out, "%d_%d.blp" % (i, j)), np.round(sheet[y:y + bake.TILE, x:x + bake.TILE] * 255).astype(np.uint8))


def laid(name, art_, rect, lands, water):
    """a continent's map on the plane (rgba)"""
    l, t, r, b = rect
    ys, xs = np.meshgrid(t + (np.arange(668) + 0.5) / 668 * (b - t), l + (np.arange(1002) + 0.5) / 1002 * (r - l), indexing="ij")
    land = ndimage.map_coordinates(lands.astype(np.float32), [ys, xs], order=1) > 0.4
    half = (xs < 500) if name == "Kalimdor" else (xs > 500)
    y = np.arange(668)[:, None]
    land |= warm(art_) & ndimage.binary_dilation(land, iterations=10) & (y > 14) & (y < 636)        # (the art's own coast is a little off the masks')
    top = continent(at_sea(art_, land & half, sea_at(water, l, t, r, b)), land & half)
    top[..., 3] *= np.clip((y - 10) / 5, 0, 1) * np.clip((645 - y) / 8, 0, 1)                       # (none of its paper's torn edges)
    return on_plane(top, l, t, r, b)


def run(folder, work):
    with wow.Client(folder) as client:
        arts = {n: art(client, n) for n in ("World", "Kalimdor", "Azeroth", "Northrend")}
        rects = {z.name: z.rect for z in extract.continents(client)}
        north = land_on(client, "Northrend")
    with concurrent.futures.ProcessPoolExecutor(3) as pool:
        arts = dict(zip(arts, pool.map(lettering.unlettered, arts, arts.values())))
    with np.load(os.path.join(work, "made.npz")) as d:       # (made.py's: how far each spot is from the game's own coast)
        coast = d["away"].reshape(H, 4, W, 4).mean((1, 3))
    l, t, r, b = rects["Azeroth"]
    for name, where in (("World", BLOCKS["Azeroth"]), ("Azeroth", ((r - l) / 1002, (b - t) / 668, l, t))):
        arts[name] = without_gilneas(arts[name], name, on_art(coast, *where))
    world = moved(arts["World"], isles=WHOLE)

    lands = np.asarray(Image.fromarray(np.load(os.path.join(work, "lands.npy"))[1]).resize((W, H), Image.BOX)) > 0
    lands = lands & ~bake.gone(1)
    one = world.reshape(H, PX, W, PX, 3).mean((1, 3))
    water = scenery.spread(one, open_water(one, lands), 11)
    np.save(os.path.join(work, "water.npy"), water.astype(np.float32))

    out = world.copy()
    with concurrent.futures.ProcessPoolExecutor(2) as pool:
        jobs = [pool.submit(laid, n, arts[n], rects[n], lands, water) for n in ("Kalimdor", "Azeroth")]
        for put in (job.result() for job in jobs):
            out = out * (1 - put[..., 3:]) + put[..., :3] * put[..., 3:]
    l, t, w, h = NORTHREND
    snow = continent(at_sea(arts["Northrend"], north, sea_at(water, l, t, l + w, t + h)), north, 34)
    np.savez(os.path.join(work, "north.npz"), art=snow.astype(np.float32), at=np.array(NORTHREND))
    # (but not on the continents' maps: Blizzard's of Northrend has every mountain and name on it, where the others' have only their
    # zones' colours. It stays as the world map has it until the zones come in, for all three at once)
    Image.fromarray(np.round(world * 255).astype(np.uint8)).save(os.path.join(work, "world.png"))
    Image.fromarray(np.round(out * 255).astype(np.uint8)).save(os.path.join(work, "continents.png"))
    Image.fromarray(np.round(np.clip(water, 0, 1) * 255).astype(np.uint8)).save(os.path.join(work, "water.png"))
    write("World", world)
    write("Lands", out)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(sys.argv[1], os.path.abspath(sys.argv[2]))
