"""The zones' name banners for their cities, on their own, so that they can go as the city's map comes in.

Upstream's way (tools/upstream/map-preview/banners.py), with its outlines where this client's art has the banner in the same
place. bake.py's `cities` step uses it, before `tiles`: the zones' pictures are baked without the banners.
"""
import ast
import os
import re

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

import bake

THEIRS = os.path.join(bake.run_upstream.UPSTREAM, "map-preview", "banners.py")
W, H = 1002, 668
SOFT = 50                               # art px over which a city's cut fades out from its outline
FRAME = 10, 28                          # art px from its edge where a cut is gone, and whole (its torn paper)
MEADOW = {"Mulgore"}                    # zones with a banner on open ground: no mountains where it was
EARLY = "Orgrimmar", "Thunder Bluff"    # cities whose maps come in sooner


def _mirrored(points, middle):
    return [(2 * middle - x, y) for x, y in points]


_TB = [(462, 170), (482, 173), (497, 176), (505, 184), (505, 196), (499, 200), (493, 192), (478, 191), (462, 190)]
# where 3.3.5a's art isn't the one upstream traced: city -> its zone, and the banner's outline there (art px)
BANNERS = {
    "Thunder Bluff": ("Mulgore", [("rect", (327, 163, 465, 189)), ("poly", _TB), ("poly", _mirrored(_TB, 396))]),
    "Silvermoon City": ("Eversong Woods", [
        ("poly", [(550, 125), (640, 132), (777, 125), (777, 182), (640, 176), (551, 182)]),
        ("poly", [(775, 150), (800, 143), (832, 143), (852, 163), (853, 190), (840, 194), (832, 181), (802, 182), (775, 176)]),
        ("poly", [(524, 144), (495, 150), (474, 163), (474, 178), (490, 187), (496, 177), (524, 168)])]),
    "The Exodar": ("Azuremyst Isle", [
        ("rect", (176, 131, 346, 175)),
        ("poly", [(178, 146), (145, 149), (118, 154), (108, 168), (117, 184), (129, 186), (131, 173), (178, 175)]),
        ("poly", [(344, 146), (370, 151), (396, 154), (405, 166), (404, 181), (391, 186), (387, 173), (344, 174)])]),
}
# ... and a city's own name on its map
TITLES = {
    "Stormwind City": [(310, 62), (325, 45), (386, 44), (386, 25), (616, 25), (616, 43), (658, 43), (682, 50), (695, 70), (692, 92), (675, 96),
                       (655, 86), (616, 86), (616, 74), (386, 74), (386, 88), (340, 84), (330, 94), (316, 90)],
    "Undercity": [(466, 582), (480, 561), (520, 553), (546, 553), (546, 533), (772, 533), (772, 551), (815, 551), (844, 561), (855, 585),
                  (850, 605), (835, 605), (815, 592), (772, 594), (772, 583), (546, 583), (546, 596), (495, 590), (486, 605), (472, 600)],
}


def _table(name):
    with open(THEIRS, encoding="utf-8") as f:
        return ast.literal_eval(re.search(r"^%s = (\{.*?^\})" % name, f.read(), re.S | re.M).group(1))


def outlines():
    """city -> (zone, shapes) of the banners, and city -> [outlines] of what's kept of its own map"""
    banners = {**_table("BANNERS"), **BANNERS}
    titles = {**_table("CITY_TITLES"), **TITLES}
    return banners, {c: [plan, titles[c]] for c, plan in _table("CITIES").items()}


def _filled(shapes):
    out = Image.new("L", (W, H))
    draw = ImageDraw.Draw(out)
    for kind, shape in shapes:
        (draw.rectangle if kind == "rect" else draw.polygon)(shape, fill=255)
    return out


def cut(shapes):
    """a banner's place on its zone's art (0..1)"""
    return np.asarray(_filled(shapes).filter(ImageFilter.GaussianBlur(1.2))).astype(np.float32) / 255


def city_cut(lines):
    """what's kept of a city's own map (0..1): its plan and its name, not the blank paper round them"""
    out = np.zeros((H, W), np.float32)
    for line in lines:
        grown = _filled([("poly", line)]).filter(ImageFilter.MaxFilter(2 * (SOFT // 3) + 1)).filter(ImageFilter.GaussianBlur(SOFT / 3))
        out = np.maximum(out, np.asarray(grown).astype(np.float32) / 255)
    y, x = np.mgrid[0:H, 0:W]
    edge = np.minimum(np.minimum(x, W - 1 - x), np.minimum(y, H - 1 - y))
    return out * np.clip((edge - FRAME[0]) / (FRAME[1] - FRAME[0]), 0, 1)


def write(g, work, folder, names):
    """Media/Banners' files and work/holes.npy, where they were on the map (4 px a unit), and
    that again of those with mountains round them.
    city's name -> its zone's and "left, top, right, bottom, across, down" (the last two: how much of the file is used)"""
    by, out, holes = {m["name"]: m for m in g["maps"]}, {}, np.zeros((2, bake.HEIGHT * 4, bake.WIDTH * 4), np.float32)
    for city, (zone, shapes) in outlines()[0].items():
        z = by[zone]
        base, top, mask = g["base"](z)[..., :3], g["over"](z), cut(shapes)
        art = base * (1 - top[..., 3:]) + top[..., :3] * top[..., 3:]
        ys, xs = np.nonzero(mask > 0.01)
        x0, y0, x1, y1 = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
        w, h = (2 ** int(np.ceil(np.log2(v))) for v in (x1 - x0, y1 - y0))
        sheet = np.zeros((h, w, 4), np.float32)
        sheet[:y1 - y0, :x1 - x0] = np.dstack([art, mask])[y0:y1, x0:x1] * 255
        bake.blp.write(os.path.join(folder, names[by[city]["id"]] + ".blp"), bake.filled(sheet))
        l, t, r, b = bake.units(z)
        kx, ky = (r - l) / W, (b - t) / H
        out[names[by[city]["id"]]] = names[z["id"]], (l + x0 * kx, t + y0 * ky, l + x1 * kx, t + y1 * ky, (x1 - x0) / w, (y1 - y0) / h)
        left, up = int(l * 4), int(t * 4)                # (its whole art, small, laid on the plane)
        yy, xx = np.meshgrid((np.arange(up, int(b * 4)) + 0.5) / 4, (np.arange(left, int(r * 4)) + 0.5) / 4, indexing="ij")
        grown = np.asarray(Image.fromarray((mask * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))).astype(np.float32) / 255
        small = ndimage.map_coordinates(ndimage.gaussian_filter(grown, 1.5), [(yy - t) / ky - 0.5, (xx - l) / kx - 0.5], order=1)
        Y, X = slice(max(0, up), up + small.shape[0]), slice(max(0, left), left + small.shape[1])
        for hole in holes[:1 if zone in MEADOW else 2]:
            part = hole[Y, X]
            hole[Y, X] = np.maximum(part, small[max(0, -up):, max(0, -left):][:part.shape[0], :part.shape[1]])
    np.save(os.path.join(work, "holes.npy"), holes.astype(np.float16))
    return out
