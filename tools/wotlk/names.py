"""The continents' and seas' names as pictures, set as Blizzard's maps letter them.

    python tools/wotlk/names.py <client folder>

writes Media/Names/<language>_<n>_<column>_<row>.blp and Data/Labels.lua, English and Spanish, in the client's own
typeface: dark ink, small capitals under a capital, set wide, in a soft light halo (upstream's Map/Stitch.lua,
Letter). As pictures they grow evenly with the map; the client moves live letters by whole px as it zooms.
"""
import io
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bake  # noqa: E402
import client as wow  # noqa: E402
import extract  # noqa: E402
import outland  # noqa: E402
import world  # noqa: E402

PX = 4                                      # px a unit
PAD = 6                                     # units round the letters, for their halo
CAP = 0.69                                  # Friz Quadrata's capitals, in font sizes
SMALL = 0.78                                # small capitals, to the capitals
TRACK, WIDEST = 0.1, 0.9                    # the least and the most between letters, in capital heights
OUTLAND = 107, 391, 622, 33                 # where its own map has Outland's (px): left, right, foot, capitals' height
SPACE = 0.4                                 # a word space, more than that
STYLE = {                                   # ink, halo, how strong that is
    "land": ((78, 44, 12), (243, 189, 81), 0.85),
    "sea": ((78, 44, 12), (243, 189, 81), 0.65),        # (Blizzard letters the seas in the same brown; fainter, as they're smaller)
}
# the English is the maps' own; the Spanish client's names for them
SPANISH = {"Kalimdor": "Kalimdor", "Eastern Kingdoms": "Reinos del Este", "Northrend": "Rasganorte", "Outland": "Terrallende",
           "The Veiled Sea": "Mar de la Bruma", "The Great Sea": "Mare Magnum", "The Forbidding Sea": "Mar Adusto"}


def lines(text, count):
    """the words on `count` lines, the longest as short as can be; with fewer words, a line each"""
    words = text.split()
    count = min(count, len(words))

    def split(left, n):
        if n == 1:
            return [[" ".join(left)]]
        return [[" ".join(left[:k])] + rest for k in range(1, len(left) - n + 2) for rest in split(left[k:], n - 1)]
    return min(split(words, count), key=lambda s: max(map(len, s)))


def letter(face, text, places, fade):
    """a name's picture (0..1, rgba) and its left and top (units). places: each line's left, right, foot and capitals'
    height (units); fewer lines leave the first ones out"""
    big = 2                                 # (drawn larger, then brought down: smooth edges)
    k = PX * big
    said, rows = lines(text, len(places)), []
    for (x0, x1, foot, cap), words in zip(places[-len(said):], said):
        glyphs, first = [], True
        for char in words:
            if char == " ":
                glyphs.append((None, None, SPACE * cap))
                first = True
                continue
            size = cap / CAP * (1 if first and char.isupper() else SMALL)
            font = ImageFont.truetype(io.BytesIO(face), size * k)
            glyphs.append((char.upper(), font, font.getlength(char.upper()) / k))
            first = False
        width, gaps = sum(g[2] for g in glyphs), len(glyphs) - 1
        rows.append((x0, x1, width, gaps, foot, cap, min(WIDEST, max(TRACK, (x1 - x0 - width) / gaps / cap)) if gaps else WIDEST, glyphs))
    even = min(r[6] for r in rows)          # (one spacing for all its lines: a short word isn't pulled out to a long one's width)
    rows = [((x0 + x1) / 2 - (width + even * cap * gaps) / 2, width + even * cap * gaps, foot, cap, even * cap, glyphs)
            for x0, x1, width, gaps, foot, cap, _, glyphs in rows]
    left, right = min(r[0] for r in rows) - PAD, max(r[0] + r[1] for r in rows) + PAD
    top, bottom = min(r[2] - r[3] for r in rows) - PAD, max(r[2] for r in rows) + PAD
    ink = Image.new("L", (round((right - left) * PX) * big, round((bottom - top) * PX) * big))
    draw = ImageDraw.Draw(ink)
    for x, _, foot, _, track, glyphs in rows:
        for char, font, w in glyphs:
            if char:
                draw.text(((x - left) * k, (foot - top) * k), char, font=font, anchor="ls", fill=255)
            x += w + track
    ink = np.asarray(ink.resize((ink.width // big, ink.height // big), Image.BOX)).astype(np.float32) / 255
    dark, light, strength = STYLE[fade]
    cap = max(r[3] for r in rows) * PX
    halo = sum(ndimage.gaussian_filter(ink, cap * s) * w for s, w in ((0.06, 1.0), (0.14, 1.2)))
    halo = np.clip(halo * 1.3, 0, 1) * strength
    ink = ink * 0.92
    alpha = ink + halo * (1 - ink)
    rgb = (np.array(dark) * ink[..., None] + np.array(light) * (halo * (1 - ink))[..., None]) / np.maximum(alpha, 1e-3)[..., None]
    return np.dstack([np.where(alpha[..., None] > 0.002, rgb, light) / 255, alpha]).clip(0, 1), left, top


def write(out, name, picture):
    """as 512 px pieces that share their outermost px with their neighbours; how many across and down"""
    cols, rows = (-(-n // bake.STEP) for n in (picture.shape[1], picture.shape[0]))
    sheet = np.zeros((rows * bake.STEP + 2, cols * bake.STEP + 2, 4), np.float32)
    sheet[..., :3] = picture[0, 0, :3]
    sheet[1:1 + picture.shape[0], 1:1 + picture.shape[1]] = picture
    for i in range(cols):
        for j in range(rows):
            x, y = i * bake.STEP, j * bake.STEP
            piece = np.round(sheet[y:y + bake.TILE, x:x + bake.TILE] * 255).astype(np.uint8)
            bake.blp.write(os.path.join(out, "%s_%d_%d.blp" % (name, i, j)), piece)
    return cols, rows


def run(folder):
    with wow.Client(folder) as client:
        face = client.read("Fonts\\FRIZQT__.TTF")
        rects = {z.name: z.rect for z in extract.continents(client)}
        l, t, r, b = outland.placed(client).rect
    kx, ky = (r - l) / 1002, (b - t) / 668
    x0, x1, foot, cap = OUTLAND
    named = world.names(rects) + [("Outland", "land", [(l + x0 * kx, l + x1 * kx, t + foot * ky, cap * ky)])]
    tables = {"en": [], "es": []}
    with bake.new_set(os.path.join(bake.MEDIA, "Names")) as out:
        for n, (text, fade, places) in enumerate(named, 1):
            for lang, said in (("en", text), ("es", SPANISH[text])):
                picture, left, top = letter(face, said, places, fade)
                name = "%s_%d" % (lang, n)
                cols, rows = write(out, name, picture)
                tables[lang].append('\t\t{ "%s", "%s", %.2f, %.2f, %d, %d },   -- %s' % (name, fade, left, top, cols, rows, said))
    with open(os.path.join(bake.DATA, "Labels.lua"), "w", encoding="utf-8", newline="\n") as f:
        f.write("-- Generated by tools/wotlk/names.py; regenerate rather than edit.\n"
                "-- The names of the continents and seas, where Blizzard's maps letter them: Media/Names' picture, when it fades,\n"
                "-- its left and top (units), and how many pieces it has across and down, size units each.\n\nlocal _, ns = ...\n\n"
                "ns.Labels = {\n\tsize = %s,\n" % (bake.STEP / PX) + "".join("\t%s = {\n%s\n\t},\n" % (k, "\n".join(v)) for k, v in tables.items()) + "}\n")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    run(sys.argv[1])
