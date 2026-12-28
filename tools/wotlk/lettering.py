"""Blizzard's world and continent maps without the names lettered on them (the addon letters them itself, in the
player's language).

Upstream painted the names out by hand on the same pictures (art/edits/): where 3.3.5a's art is the same, that's
used. Where it's another picture, the letters' strokes are mended from what's drawn round them.
"""
import os

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

import scenery

EDITS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "art", "edits", "edited")
# art: upstream's picture of it, and the boxes (its px) where a name was painted out
SAME = {
    "Kalimdor": ("1414 Kalimdor", ((345, 315, 645, 368), (135, 212, 246, 292), (728, 352, 832, 432))),
    "Azeroth": ("1415 Eastern Kingdoms", ((203, 242, 302, 336), (668, 256, 836, 350))),
}
# art: its names: the word, where its letters start and end across (px), the first one's top, the others' top, their foot
LETTERED = {
    "World": (
        ("KALIMDOR", ((92, 109), (122, 141), (153, 165), (177, 182), (195, 219), (233, 249), (262, 282), (295, 311)), 394, 398, 417),
        ("NORTHREND", ((392, 413), (426, 447), (460, 476), (484, 499), (511, 528), (541, 557), (569, 581), (593, 611), (625, 641)), 114, 116, 136),
        ("EASTERN", ((682, 696), (709, 728), (740, 753), (765, 779), (791, 803), (816, 832), (842, 860)), 398, 402, 420),
        ("KINGDOMS", ((702, 721), (734, 739), (752, 769), (783, 801), (814, 831), (843, 864), (876, 900), (913, 925)), 435, 438, 456)),
    "Azeroth": (
        ("EASTERN", ((356, 372), (381, 402), (411, 426), (432, 448), (456, 470), (479, 497), (503, 524)), 419, 423, 444),
        ("KINGDOMS", ((413, 433), (443, 449), (456, 476), (483, 505), (513, 531), (539, 563), (569, 596), (605, 620)), 452, 456, 477)),
}
# the letters' strokes, in a box 0..1 across and down
_ROUND = [(0.5 + 0.5 * np.sin(k * np.pi / 8), 0.5 - 0.5 * np.cos(k * np.pi / 8)) for k in range(17)]
STROKES = {
    "A": (((0, 1), (0.48, 0), (1, 1)), ((0.2, 0.64), (0.8, 0.64))),
    "D": (((0.12, 0), (0.12, 1), (0.45, 1), (0.85, 0.8), (1, 0.5), (0.85, 0.2), (0.45, 0), (0, 0)),),
    "E": (((1, 0), (0.15, 0), (0.15, 1), (1, 1)), ((0.15, 0.48), (0.85, 0.48))),
    "G": (((0.95, 0.12), (0.6, 0), (0.25, 0.1), (0, 0.5), (0.2, 0.88), (0.55, 1), (0.92, 0.92), (0.92, 0.55), (0.65, 0.55)),),
    "H": (((0.1, 0), (0.1, 1)), ((0.9, 0), (0.9, 1)), ((0.1, 0.48), (0.9, 0.48))),
    "I": (((0.5, 0), (0.5, 1)),),
    "K": (((0.15, 0), (0.15, 1)), ((0.85, 0), (0.2, 0.5), (1, 1))),
    "L": (((0.15, 0), (0.15, 1), (1, 1)),),
    "M": (((0, 1), (0.17, 0), (0.5, 0.85), (0.83, 0), (1, 1)),),
    "N": (((0.1, 1), (0.1, 0), (0.92, 1), (0.92, 0)),),
    "O": (tuple(_ROUND),),
    "R": (((0.15, 1), (0.15, 0), (0.55, 0), (0.75, 0.22), (0.55, 0.5), (0.15, 0.5)), ((0.5, 0.5), (1, 1))),
    "S": (((0.92, 0.08), (0.5, 0), (0.12, 0.18), (0.25, 0.42), (0.75, 0.58), (0.92, 0.8), (0.5, 1), (0, 0.92)),),
    "T": (((0, 0), (1, 0)), ((0.5, 0), (0.5, 1))),
}
PEN = 8.0                               # px: how wide a stroke is mended (its ink, serifs and glow)
WASHED = {"Azeroth"}
SHADE = 0.12                            # how much lighter or darker a mending piece may be made
PATCH, LOOK = 4, 34                     # a mending piece's reach round its middle, and how far off it's looked for (px)


def strokes(shape, letter, box, wide):
    """where a letter's strokes are, on a sheet that size (bool)"""
    x0, y0, x1, y1 = box
    k = 4                                                # (drawn bigger, so a stroke can lie between px)
    img = Image.new("L", (shape[1] * k, shape[0] * k))
    pen = ImageDraw.Draw(img)
    r = wide * k / 2
    for line in STROKES[letter]:
        at = [((x0 + x * (x1 - x0) + 0.5) * k, (y0 + y * (y1 - y0) + 0.5) * k) for x, y in line]
        pen.line(at, fill=255, width=round(wide * k))
        for x, y in at:
            pen.ellipse((x - r, y - r, x + r, y + r), fill=255)
    return np.asarray(img.resize((shape[1], shape[0]), Image.BOX)) > 90


def lettering(rgb, words):
    """where names are lettered on the art (bool), each letter set on its ink"""
    light = rgb.mean(2)
    dark = ndimage.gaussian_filter(light, 7) - light
    out = np.zeros(light.shape, bool)
    for word, across, first, top, foot in words:
        for n, (letter, (x0, x1)) in enumerate(zip(word, across)):
            y0 = first if n == 0 else top
            left, up = x0 - 8, y0 - 8
            part = dark[up:foot + 9, left:x1 + 9]
            boxes = [(x0 - left + dx, y0 - up + dy, x1 - left + dx + w, foot - up + dy)
                     for dx in range(-2, 3) for dy in range(-2, 3) for w in (-1, 0, 1)]
            best = max(boxes, key=lambda b: part[strokes(part.shape, letter, b, 1.6)].mean())
            out[up:foot + 9, left:x1 + 9] |= strokes(part.shape, letter, best, PEN)
    return ndimage.binary_closing(out, iterations=3)     # (a scrap left between two strokes is of no use)


def wash(rgb, hole):
    """the picture with the hole filled in with the colour round it and the paper's own grain"""
    colour = scenery.spread(rgb, ~hole, 2)
    grain = rgb - ndimage.gaussian_filter(rgb, (2, 2, 0))
    grain[ndimage.binary_dilation(hole, iterations=3) | (np.abs(grain).max(2) > 0.07)] = 0     # (no ink)
    for step in (17, 29, 41, 53):                        # (from a little further up the sheet, where that's plain)
        bare = (grain == 0).all(2)
        grain[bare] = np.roll(grain, step, 0)[bare]
    w = np.clip(ndimage.gaussian_filter(hole.astype(np.float32), 0.8) * 1.6, 0, 1)[..., None]
    return rgb * (1 - w) + np.clip(colour + grain, 0, 1) * w


def mend(rgb, hole):
    """the picture with the hole filled in with pieces of what's near it, lines first so they carry on across it
    (Criminisi, Perez and Toyama's way)"""
    out, left = rgb.copy(), hole.copy()
    sure = (~hole).astype(np.float32)
    r, side = PATCH, 2 * PATCH + 1
    inky = ndimage.binary_dilation(hole, iterations=3)   # (nothing's taken from right by a letter: its glow, or a bit of its ink)
    while left.any():
        light = out.mean(2)
        best = None
        for y, x in zip(*np.nonzero(left & ndimage.binary_dilation(~left))):
            here = slice(y - r, y + r + 1), slice(x - r, x + r + 1)
            rank = sure[here].mean() * (0.02 + light[here][~left[here]].std())
            if best is None or rank > best[0]:
                best = rank, y, x, here
        _, y, x, here = best
        want, gap = out[here], left[here]
        near = slice(max(0, y - LOOK), y + LOOK + 1), slice(max(0, x - LOOK), x + LOOK + 1)
        area = out[near]
        many = np.lib.stride_tricks.sliding_window_view(area, (side, side), axis=(0, 1))      # (rows, columns, 3, side, side)
        whole = ~np.lib.stride_tricks.sliding_window_view(inky[near], (side, side)).any((2, 3))
        seen = (~gap).astype(np.float32)
        seen /= seen.sum()
        off = want.transpose(2, 0, 1) - many
        shade = np.einsum("abcde,de->abc", off, seen)    # (a piece is taken a shade lighter or darker, to sit in where it goes)
        shade = np.clip(shade, -SHADE, SHADE)
        diff = np.einsum("abcde,de->ab", (off - shade[..., None, None]) ** 2, seen) + (shade ** 2).sum(2) * 0.3
        a, b = np.unravel_index(np.where(whole, diff, np.inf).argmin(), diff.shape)
        want[gap] = np.clip(area[a:a + side, b:b + side][gap] + shade[a, b], 0, 1)
        sure[here][gap] = sure[here].mean()
        gap[...] = False
    return out


def unlettered(name, rgb):
    """an art (0..1) without the names lettered on it"""
    out = rgb.copy()
    if name in SAME:
        theirs, boxes = SAME[name]
        clean = np.asarray(Image.open(os.path.join(EDITS, theirs + ".png")).convert("RGB")).astype(np.float32) / 255
        for x0, y0, x1, y1 in boxes:
            a, b = rgb[y0:y1, x0:x1], clean[y0:y1, x0:x1]
            d = b - a
            fine = ndimage.gaussian_filter(d - ndimage.median_filter(d, (25, 25, 1)), (0.7, 0.7, 0))
            differs = ndimage.binary_dilation(np.abs(fine).mean(2) > 0.03)
            b = b - scenery.spread(d, ~differs, 5)       # (the two pictures' colours are a shade apart)
            w = np.clip(ndimage.gaussian_filter(differs.astype(np.float32), 1.2) * 2.5, 0, 1)[..., None]
            out[y0:y1, x0:x1] = a * (1 - w) + b * w
    if name in LETTERED:
        hole = lettering(rgb, LETTERED[name])
        out, plain = mend(out, hole), wash(out, hole)
        # (on land the pieces' own colour gives way to what's round the letters: one from a shore or a range shows)
        round_it, soft = scenery.spread(rgb, ~hole, 3), ndimage.gaussian_filter(out, (3, 3, 0))
        warm = ndimage.gaussian_filter(((round_it[..., 0] - round_it[..., 2]) / np.maximum(round_it[..., 0], 1e-3) > 0.55).astype(np.float32), 1.5)
        inner = np.clip(ndimage.gaussian_filter(hole.astype(np.float32), 1) * 1.6, 0, 1) * np.clip(warm * 2 - 1, 0, 1)
        out = np.clip(out + (round_it - soft) * inner[..., None], 0, 1)
        if name in WASHED:                               # (its land's many zones: pieces of one don't go in another)
            tone = scenery.spread(rgb, ~hole, 3)
            land = ndimage.gaussian_filter(((tone[..., 0] - tone[..., 2]) / np.maximum(tone[..., 0], 1e-3) > 0.45).astype(np.float32), 1)[..., None]
            out = out * (1 - land) + plain * land
    return out
