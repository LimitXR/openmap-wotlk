"""Mends the zones' joined maps where upstream's renderer leaves two zones' paper meeting in a straight line, or half a name.

    python tools/wotlk/mend.py <work folder>

bake.py's `raw` step runs it at its end, over <work>/raw and <work>/bare, in place. Doing it again does no more.
Only tones move, paper is copied from right by, and a name its neighbour's map covers half of is put back whole from
its own zone's map: nothing is drawn.
"""
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bake  # noqa: E402

REACH = 11                              # units either side of a line over which one paper's tone becomes the other's
# units. JOINS: left, right, y of a line two zones' papers meet in: the Alterac Mountains over the Hillsbrad Foothills
JOINS = ((715.5, 751, 272.1),)
# CLEAN: left, top, right, bottom of what's left of a name a neighbour's map cuts (Hillsbrad's, Arathi's), and how far
# below there's paper like it. On the maps as they are before anyone's been there; NAMES: on the explored ones too
CLEAN = ((765, 285.8, 767.6, 289.8, 5.5), (767.6, 285.4, 771.5, 288.4, 5),
         (709.4, 488.6, 711.7, 491.2, -4), (242.4, 262.8, 245.7, 266.7, 5), (793, 511.7, 795, 513.4, 2.5),    # (scraps of names)
         (798.8, 510.7, 801.6, 512.2, 2.5), (806.4, 511.9, 808.2, 513.3, 2.5), (736.4, 520.8, 741.9, 522.5, -3))
NAMES = ((722.2, 270.8, 736, 272.8, -4),)

# names whole, as upstream's letters.py keeps them: the zone whose map has it, and its box (units). The first are on the
# explored maps only; TITLES, a zone's own ground where another's map letters its name across it, on both
LETTERS = (("The Barrens", (229, 430.5, 245.5, 438)), ("The Barrens", (256.5, 425, 285, 430.5)), ("The Barrens", (239, 475, 255, 481)),
           ("The Barrens", (257, 346, 269, 349.6)), ("Feralas", (200, 475.5, 217, 480.5)), ("Tanaris", (248.5, 520.5, 269, 525)),
           ("Thousand Needles", (230, 477, 242, 480.5)), ("Stranglethorn Vale", (766.5, 534, 788, 538.5)),
           ("Western Plaguelands", (761.5, 245, 773, 250)), ("Hillsbrad Foothills", (746, 263.5, 760, 268)), ("Badlands", (799, 402.5, 809, 405.5)),
           ("Searing Gorge", (772, 406, 782, 409.5)))
TITLES = (("Eversong Woods", (811, 134.8, 839, 139)),)
# left, top, right, bottom of a title on a neighbour's hills, and how far below there are more of them
HILLS = ((831, 179, 863, 182.5, -5),)


def _smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def join(rgb, line, left, top, k):
    """a map (0..1, k px a unit, from left, top) with the tones of the two sides of a line run into each other"""
    x0, x1, at = line
    row = int(round((at - top) * k))
    side = max(2, int(k * 1.2))
    gap = max(1, k // 8)                                 # (the line itself is a blend of both)
    above, below = (np.median(rgb[a:b], axis=0) for a, b in ((row - gap - side, row - gap), (row + gap, row + gap + side)))
    step = ndimage.gaussian_filter1d(below - above, 2.5 * k, axis=0, mode="nearest")
    x = (np.arange(rgb.shape[1]) + 0.5) / k + left
    step *= (_smooth((x - x0) / 3 + 0.5) * _smooth((x1 - x) / 3 + 0.5))[:, None]
    y = (np.arange(rgb.shape[0]) + 0.5) / k + top - at
    share = np.where(y < 0, 0.5, -0.5) * (1 - _smooth(np.abs(y) / REACH))
    rgb = rgb + step[None] * share[:, None, None]
    near = np.arange(max(0, row - 3 * gap), min(len(rgb), row + 3 * gap))                    # (and the dark thread along it)
    tone = ndimage.gaussian_filter1d(rgb, k, axis=1)
    want = (tone[row - 7 * gap:row - 3 * gap].mean(0) + tone[row + 3 * gap:row + 7 * gap].mean(0)) / 2
    inside = (_smooth(x - x0) * _smooth(x1 - x))[None, :, None]
    rgb[near] += (want[None] - tone[near]) * inside
    return np.clip(rgb, 0, 1).astype(np.float32)


def clean(rgb, spot, left, top, k):
    """... with paper from `down` units below over a spot, in the tone of what's round it"""
    x0, y0, x1, y1, down = spot
    x, y = (np.arange(rgb.shape[1]) + 0.5) / k + left, (np.arange(rgb.shape[0]) + 0.5) / k + top
    over = np.outer(_smooth(np.minimum(y - y0, y1 - y) / 0.5 + 0.5), _smooth(np.minimum(x - x0, x1 - x) / 0.5 + 0.5)).astype(np.float32)
    move = int(round(down * k))
    source = rgb[np.clip(np.arange(rgb.shape[0]) + move, 0, rgb.shape[0] - 1)]
    outside = (over < 0.02).astype(np.float32)[..., None]
    wide = (1.5 * k, 1.5 * k, 0)
    tone = ndimage.gaussian_filter(rgb * outside, wide) / np.maximum(ndimage.gaussian_filter(outside, wide), 1e-3)
    fine = np.clip(source - ndimage.gaussian_filter(source, wide), -0.05, 0.05)              # (its grain, not what's drawn on it)
    return np.where(over[..., None] > 0, rgb * (1 - over[..., None]) + np.clip(tone + fine, 0, 1) * over[..., None], rgb).astype(np.float32)


def graft(rgb, art, spot, left, top, k):
    """... with what's drawn on another picture of the same place (art) in a box, in the tones there are here"""
    x0, y0, x1, y1 = spot[:4]
    x, y = (np.arange(rgb.shape[1]) + 0.5) / k + left, (np.arange(rgb.shape[0]) + 0.5) / k + top
    over = np.outer(_smooth(np.minimum(y - y0, y1 - y) / 0.8), _smooth(np.minimum(x - x0, x1 - x) / 0.8)).astype(np.float32)[..., None]
    wide = (1.6 * k, 1.6 * k, 0)
    drawn = ndimage.gaussian_filter(rgb, wide) + art - ndimage.gaussian_filter(art, wide)
    return np.where(over > 0, rgb * (1 - over) + np.clip(drawn, 0, 1) * over, rgb).astype(np.float32)


def zone_art(g, name, bare):
    """a zone's own map, explored or not: a function of a grid's left, top, px a unit and shape"""
    m = next(m for m in g["zones"] if m["name"] == name)
    rgb = g["base"](m)[..., :3].astype(np.float32)
    if not bare:
        top = g["over"](m).astype(np.float32)
        rgb = rgb * (1 - top[..., 3:]) + top[..., :3] * top[..., 3:]
    l, t, r, b = bake.units(m)

    def at(left, top, k, shape):
        y, x = (np.arange(shape[0]) + 0.5) / k + top, (np.arange(shape[1]) + 0.5) / k + left
        spots = np.meshgrid((y - t) / (b - t) * rgb.shape[0] - 0.5, (x - l) / (r - l) * rgb.shape[1] - 0.5, indexing="ij")
        return np.dstack([ndimage.map_coordinates(rgb[..., c], spots, order=3, mode="nearest", output=np.float32) for c in range(3)])
    return at


def _region(folder, px, box, change):
    """hands change() a stretch of a folder's tiles as one picture, and puts back what comes of it"""
    size, one = bake.STEP / px, 1.0 / px
    i0, i1, j0, j1 = int(box[0] // size), int(box[2] // size), int(box[1] // size), int(box[3] // size)
    sheet = np.zeros(((j1 - j0 + 1) * bake.STEP + 2, (i1 - i0 + 1) * bake.STEP + 2, 4), np.uint8)
    paths = {(i, j): os.path.join(folder, "%d_%d.png" % (i, j)) for i in range(i0, i1 + 1) for j in range(j0, j1 + 1)}
    paths = {at: p for at, p in paths.items() if os.path.exists(p)}
    for (i, j), path in paths.items():
        y, x = (j - j0) * bake.STEP, (i - i0) * bake.STEP
        sheet[y:y + bake.TILE, x:x + bake.TILE] = np.asarray(Image.open(path))
    rgb = change(sheet[..., :3].astype(np.float32) / 255, i0 * size - one, j0 * size - one)
    sheet[..., :3] = np.round(np.clip(rgb, 0, 1) * 255)
    for (i, j), path in paths.items():
        y, x = (j - j0) * bake.STEP, (i - i0) * bake.STEP
        Image.fromarray(sheet[y:y + bake.TILE, x:x + bake.TILE]).save(path, compress_level=1)


def run(work):
    g = bake.renderer(work)
    for name, px, joins, spots, names in (("raw", bake.PX, (), NAMES, LETTERS + TITLES), ("bare", bake.BARE_PX, JOINS, NAMES + CLEAN, TITLES)):
        for spot in spots:                               # (first: a name's ink isn't its paper's tone)
            _region(os.path.join(work, name), px, (spot[0] - 6, spot[1] - 8, spot[2] + 6, spot[3] + 8),
                    lambda rgb, left, top, spot=spot: clean(rgb, spot, left, top, px))
        for art, spot in [(None, s) for s in HILLS] + [(zone_art(g, zone, name == "bare"), s) for zone, s in names]:
            def put(rgb, left, top, art=art, spot=spot):
                if art:
                    return graft(rgb, art(left, top, px, rgb.shape), spot, left, top, px)
                rows = np.clip(np.arange(rgb.shape[0]) + int(round(spot[4] * px)), 0, rgb.shape[0] - 1)
                return graft(rgb, rgb[rows], spot, left, top, px)
            _region(os.path.join(work, name), px, (spot[0] - 6, spot[1] - 8, spot[2] + 6, spot[3] + 8), put)
        for line in joins:
            _region(os.path.join(work, name), px, (line[0] - 4, line[2] - REACH - 1, line[1] + 4, line[2] + REACH + 1),
                    lambda rgb, left, top, line=line: join(rgb, line, left, top, px))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    run(os.path.abspath(sys.argv[1]))
