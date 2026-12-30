"""The map from far away: Blizzard's world map, then its continents', on the stitched map's plane.

    python tools/wotlk/world.py <client folder> <work folder>

writes Media/World (the world map) and Media/Lands (the continents' maps on its sea), whole, at 2 px a unit, and
<work>/water.npy, the open sea's colour, which ground.py paints the closer views' sea with. As in OpenMap, the zones
only come in once you're close; until then it's these.

The world map's continents aren't quite where the plane has them: they're lifted off the sea and bent a little so that
their coasts are the game's own, as made.py has them (run it first), and the sea under them stays as it's drawn. What
the game hasn't got (Gilneas, behind its wall) isn't kept. The names lettered on the art go (names.py letters them, in the player's language).
"""
import concurrent.futures
import io
import os
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import interpolate, ndimage, spatial

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bake  # noqa: E402
import client as wow  # noqa: E402
import extract  # noqa: E402
import lettering  # noqa: E402
import scenery  # noqa: E402

PX = 2
W, H = bake.WIDTH, bake.HEIGHT
# spots of the world map's art (its px), and where they go on the plane (units)
BENT = (
    # Kalimdor: north, Azshara's tip, the south-east, the south, the south-west, the west
    ((270, 196), (265, 184)), ((342, 292), (371, 264)), ((295, 555), (312, 556)), ((205, 612), (196, 610)), ((116, 600), (125, 604)), ((115, 335), (130, 312)),
    ((149, 176), (158, 150)), ((48, 225), (62, 195)), ((62, 268), (55, 245)), ((93, 270), (108, 242)),     # Teldrassil, the draenei isles
    # the Eastern Kingdoms: Quel'Danas, Quel'Thalas's north, the east, Gilneas, Westfall, Booty Bay, the Blasted Lands, Tirisfal
    ((861, 107), (833, 44)), ((848, 145), (815, 82)), ((906, 245), (877, 196)), ((733, 370), (690, 331)), ((735, 535), (688, 508)), ((775, 620), (735, 600)),
    ((868, 540), (828, 525)), ((712, 268), (671, 226)), ((880, 400), (853, 378)),
    # Northrend, a little smaller and in the middle between the two (it's drawn nearer the east), as its own map lies on NORTHREND
    ((363, 152), (366, 133)), ((412, 208), (406, 186)), ((553, 21), (533, 25)), ((640, 84), (606, 77)), ((663, 205), (629, 178)), ((640, 242), (608, 214)), ((515, 173), (505, 163)), ((428, 72), (419, 69)),
    # ... and the maelstrom stays, and the picture's edges
    ((510, 340), (510, 340)),
    ((0, 0), (0, 0)), ((334, 0), (334, 0)), ((668, 0), (668, 0)), ((1001, 0), (1001, 0)), ((0, 667), (0, 667)), ((334, 667), (334, 667)), ((668, 667), (668, 667)),
    ((1001, 667), (1001, 667)), ((0, 334), (0, 334)), ((1001, 334), (1001, 334)), ((1001, 167), (1001, 167)), ((1001, 500), (1001, 500)), ((0, 167), (0, 167)), ((0, 500), (0, 500)),
)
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
# Gilneas, which the game hasn't got, taken out of Blizzard's maps: the piece that goes, sea put under it (corners, px), and the tip of
# it, with its own shore, that goes back on where the game's land ends (corners, and how far it moves)
GILNEAS = {
    "World": (((727, 326), (706, 340), (706, 360), (721, 377), (732, 388), (745, 379), (755, 364), (755, 347), (749, 341), (744, 338), (738, 330)),
              ((707, 359), (721, 375), (732, 386), (744, 377), (753, 365), (752, 356), (744, 352), (724, 352)), (5, -35)),
    "Azeroth": (((406, 290), (394, 292), (377, 308), (377, 338), (398, 360), (412, 360), (428, 347), (428, 317), (420, 310), (425, 303)),
                ((383, 334), (386, 342), (399, 358), (412, 358), (425, 347), (425, 326), (418, 320), (392, 327)), (8, -41)),
}
NEAR, ALONG = 16, 12                     # units: how far a coast is moved to the game's at most, and over which its moves are evened out
NORTH_TO, NORTH_FROM = 260, (340, 690)    # px: what of the world map is Northrend, whose zones aren't here yet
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


def without_gilneas(rgb, name):
    """a map's art with Gilneas as long as the game's land goes there, and sea past it"""
    away, tip, (dx, dy) = GILNEAS[name]
    out = without(rgb, drawn_in(away) > 0)
    put = drawn_in([(x + dx, y + dy) for x, y in tip], 1.5)[..., None]
    return out * (1 - put) + np.roll(rgb, (dy, dx), (0, 1)) * put


def outline(mask):
    """a land's edge: spots about 3 px apart, and which way is out from each"""
    away = ndimage.gaussian_filter((ndimage.distance_transform_edt(~mask) - ndimage.distance_transform_edt(mask)).astype(np.float32), 2)
    y, x = np.nonzero(mask & ~ndimage.binary_erosion(mask))
    pick = (x // 3 * 7919 + y // 3 * 104729) % 1000003
    _, first = np.unique(pick, return_index=True)
    y, x = y[first], x[first]
    out = np.column_stack([ndimage.sobel(away, 1)[y, x], ndimage.sobel(away, 0)[y, x]])
    return np.column_stack([x, y]).astype(float), out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-6)


def coast_moves(mask, goal, turns=6):
    """how a map's coast has to move to lie on the game's: [(spot, where it goes)] (px). Even along it, and never far"""
    start, out = outline(mask)
    there, theirs = outline(goal)
    tree, at = spatial.cKDTree(there), start.copy()
    say = np.exp(-spatial.distance.cdist(start, start) ** 2 / 2 / ALONG ** 2)
    for _ in range(turns):
        off, n = tree.query(at)
        good = (off < NEAR) & ((out * theirs[n]).sum(1) > 0.5)
        w = say * good[None]
        at += (w @ (there[n] - at)) / np.maximum(w.sum(1, keepdims=True), 1)
    return start, at


def onto(picture, mask, goal):
    """a picture on the plane (PX px a unit) with its land's coast (mask, 1 px a unit) moved to the game's (goal)"""
    here, there = coast_moves(mask, goal)
    ends = np.array([(x, y) for x in np.linspace(0, W - 1, 9) for y in np.linspace(0, H - 1, 7)])
    ends = ends[spatial.cKDTree(here).query(ends)[0] > 45]                    # (what's far from it stays)
    move = interpolate.RBFInterpolator(np.vstack([there, ends]), np.vstack([here - there, ends * 0]), kernel="linear", smoothing=3, neighbors=60)
    ys, xs = np.meshgrid(np.arange(0, H + 4, 4), np.arange(0, W + 4, 4), indexing="ij")
    grid = move(np.column_stack([xs.ravel(), ys.ravel()])).reshape(*xs.shape, 2)
    y, x = np.meshgrid((np.arange(H * PX) + 0.5) / PX, (np.arange(W * PX) + 0.5) / PX, indexing="ij")
    dx, dy = (ndimage.map_coordinates(ndimage.gaussian_filter(grid[..., c], 1.5), [y / 4, x / 4], order=1) for c in (0, 1))
    return np.dstack([ndimage.map_coordinates(picture[..., c], [(y + dy) * PX - 0.5, (x + dx) * PX - 0.5], order=3 if c < 3 else 1, mode="nearest")
                      for c in range(picture.shape[2])]).clip(0, 1)


def whole(rgb, corners, middle, there, size):
    """isles of the world map on the plane, moved whole (rgba, PX px a unit)"""
    y, x = np.meshgrid((np.arange(H * PX) + 0.5) / PX, (np.arange(W * PX) + 0.5) / PX, indexing="ij")
    at = [(y - there[1]) / size + middle[1] - 0.5, (x - there[0]) / size + middle[0] - 0.5]
    top = np.dstack([rgb, drawn_in(corners, 2)])
    return np.dstack([ndimage.map_coordinates(top[..., c], at, order=3 if c < 3 else 1, mode="constant") for c in range(4)]).clip(0, 1)


def bend(rgb, pairs=BENT):
    """the world map's art on the plane, PX px a unit"""
    there, here = (np.array([p[i] for p in pairs], float) for i in (1, 0))
    move = interpolate.RBFInterpolator(there, here - there, kernel="linear", smoothing=0.5)
    ys, xs = np.meshgrid(np.arange(0, H + 8, 8), np.arange(0, W + 8, 8), indexing="ij")
    grid = move(np.column_stack([xs.ravel(), ys.ravel()])).reshape(*xs.shape, 2)
    y, x = np.meshgrid((np.arange(H * PX) + 0.5) / PX, (np.arange(W * PX) + 0.5) / PX, indexing="ij")
    dx, dy = (ndimage.map_coordinates(ndimage.gaussian_filter(grid[..., c], 1.5), [y / 8, x / 8], order=1) for c in (0, 1))
    return np.dstack([ndimage.map_coordinates(rgb[..., c], [y + dy - 0.5, x + dx - 0.5], order=3, mode="constant") for c in range(rgb.shape[2])]).clip(0, 1)


def large(land, least=250):
    """a land's great pieces, without its spits and its lakes"""
    lab, n = ndimage.label(ndimage.binary_opening(ndimage.binary_fill_holes(land), iterations=2))
    size = np.bincount(lab.ravel())
    size[0] = 0
    return (size > least)[lab]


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


def moved(rgb, pairs=BENT, isles=(), goal=None):
    """the world map on the plane, PX px a unit: its lands and their shores where the plane has them, on its sea as it is.
    isles: WHOLE's; goal: the game's own land (bool, 1 px a unit)"""
    land = lands_of(rgb)
    alpha = np.clip(ndimage.distance_transform_edt(land) / 5, 0, 1)
    for corners, *_ in isles:
        alpha = alpha * (1 - drawn_in(corners, 2))
    if goal is None:
        top = bend(np.dstack([rgb, alpha]), pairs)
    else:
        ground_ = ndimage.binary_opening(lands_of(rgb, 1) & (alpha > 0.9), iterations=2)
        ground_[:NORTH_TO, NORTH_FROM[0]:NORTH_FROM[1]] = False
        top = bend(np.dstack([rgb, alpha, ground_]), pairs)
        top = onto(top[..., :4], large(top[::PX, ::PX, 4] > 0.5), large(goal))
    for isle in isles:
        put = whole(rgb, *isle)
        a = put[..., 3:]
        top = np.dstack([(top[..., :3] * top[..., 3:] * (1 - a) + put[..., :3] * a) / np.maximum(top[..., 3:] * (1 - a) + a, 1e-3), top[..., 3:] * (1 - a) + a])
    y, x = np.meshgrid((np.arange(H * PX) + 0.5) / PX - 0.5, (np.arange(W * PX) + 0.5) / PX - 0.5, indexing="ij")
    sea = without(rgb, land)
    sea = np.dstack([ndimage.map_coordinates(sea[..., c], [y, x], order=3, mode="nearest") for c in range(3)]).clip(0, 1)
    return sea * (1 - top[..., 3:]) + top[..., :3] * top[..., 3:]


def placed(points, pairs=BENT):
    """where spots of the world map's art are on the plane (units)"""
    there, here = (np.array([p[i] for p in pairs], float) for i in (1, 0))
    return np.asarray(points, float) + interpolate.RBFInterpolator(here, there - here, kernel="linear", smoothing=0.5)(np.asarray(points, float))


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


def laid(name, art_, rect, lands, coast, water):
    """a continent's map on the plane (rgba), its coast the game's"""
    l, t, r, b = rect
    ys, xs = np.meshgrid(t + (np.arange(668) + 0.5) / 668 * (b - t), l + (np.arange(1002) + 0.5) / 1002 * (r - l), indexing="ij")
    land = ndimage.map_coordinates(lands.astype(np.float32), [ys, xs], order=1) > 0.4
    half = (xs < 500) if name == "Kalimdor" else (xs > 500)
    y = np.arange(668)[:, None]
    land |= warm(art_) & ndimage.binary_dilation(land, iterations=10) & (y > 14) & (y < 636)        # (the art's own coast is a little off the masks')
    top = continent(at_sea(art_, land & half, sea_at(water, l, t, r, b)), land & half)
    top[..., 3] *= np.clip((y - 10) / 5, 0, 1) * np.clip((645 - y) / 8, 0, 1)                       # (none of its paper's torn edges)
    put = on_plane(top, l, t, r, b)
    side = (np.arange(W) < 500) == (name == "Kalimdor")
    there = warm(put[::PX, ::PX, :3]) & (put[::PX, ::PX, 3] > 0.9) & ndimage.binary_dilation(lands, iterations=6) & side        # (as this map draws it)
    return onto(put, large(there), large(coast & side))


def run(folder, work):
    with wow.Client(folder) as client:
        arts = {n: art(client, n) for n in ("World", "Kalimdor", "Azeroth", "Northrend")}
        rects = {z.name: z.rect for z in extract.continents(client)}
        north = land_on(client, "Northrend")
    with concurrent.futures.ProcessPoolExecutor(3) as pool:
        arts = dict(zip(arts, pool.map(lettering.unlettered, arts, arts.values())))
    for name in GILNEAS:
        arts[name] = without_gilneas(arts[name], name)
    with np.load(os.path.join(work, "made.npz")) as d:       # (made.py's: the game's own coast)
        coast = d["away"].reshape(H, 4, W, 4).mean((1, 3)) > 0
    world = moved(arts["World"], isles=WHOLE, goal=coast & (np.arange(W) > 100))

    lands = np.asarray(Image.fromarray(np.load(os.path.join(work, "lands.npy"))[1]).resize((W, H), Image.BOX)) > 0
    lands = lands & ~bake.gone(1)
    one = world.reshape(H, PX, W, PX, 3).mean((1, 3))
    water = scenery.spread(one, open_water(one, lands), 11)
    np.save(os.path.join(work, "water.npy"), water.astype(np.float32))

    out = world.copy()
    with concurrent.futures.ProcessPoolExecutor(2) as pool:
        jobs = [pool.submit(laid, n, arts[n], rects[n], lands, coast, water) for n in ("Kalimdor", "Azeroth")]
        for put in (job.result() for job in jobs):
            out = out * (1 - put[..., 3:]) + put[..., :3] * put[..., 3:]
    l, t, w, h = NORTHREND
    snow = continent(at_sea(arts["Northrend"], north, sea_at(water, l, t, l + w, t + h)), north, 34)
    np.savez(os.path.join(work, "north.npz"), art=snow.astype(np.float32), at=np.array(NORTHREND))
    put = on_plane(snow, l, t, l + w, t + h)
    out = out * (1 - put[..., 3:]) + put[..., :3] * put[..., 3:]
    Image.fromarray(np.round(world * 255).astype(np.uint8)).save(os.path.join(work, "world.png"))
    Image.fromarray(np.round(out * 255).astype(np.uint8)).save(os.path.join(work, "continents.png"))
    Image.fromarray(np.round(np.clip(water, 0, 1) * 255).astype(np.uint8)).save(os.path.join(work, "water.png"))
    write("World", world)
    write("Lands", out)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(sys.argv[1], os.path.abspath(sys.argv[2]))
