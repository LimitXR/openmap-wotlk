"""A look at the baked map, out of the game: part of it as the addon would draw it.

    python tools/wotlk/preview.py <work folder> <out.png> <x> <y> <px a unit> [width height] [fog] [cities]

x, y: the middle, in units (or a zone's name and "-"). Drawn from the plain copies bake.py keeps in the work folder.
tests/shot.py has the terrain too, and everything as the addon itself places it.
"""
import os
import re
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bake  # noqa: E402

SHADE = (13, 15, 20)


def _table(name):
    with open(os.path.join(bake.DATA, name + ".lua"), encoding="utf-8") as f:
        return f.read()


def shade(alpha):
    return np.dstack([np.full(alpha.shape, c, np.uint8) for c in SHADE] + [alpha])


def draw(work, x, y, scale, width=1400, height=900, fog=False, cities=False):
    left, top = x - width / 2 / scale, y - height / 2 / scale
    view = Image.new("RGBA", (width, height))

    def put(img, x0, y0, x1, y1):
        box = [round((x0 - left) * scale), round((y0 - top) * scale), round((x1 - left) * scale), round((y1 - top) * scale)]
        w, h = box[2] - box[0], box[3] - box[1]
        if box[0] >= width or box[1] >= height or box[2] <= 0 or box[3] <= 0 or w < 1 or h < 1:
            return
        pre = np.asarray(img).astype(np.float32)
        pre = np.dstack([pre[..., :3] * pre[..., 3:4] / 255, pre[..., 3:4]])
        layer = np.dstack([np.asarray(Image.fromarray(pre[..., c]).resize((w, h), Image.BILINEAR)) for c in range(4)])
        X0, Y0, X1, Y1 = max(0, box[0]), max(0, box[1]), min(width, box[2]), min(height, box[3])
        part = layer[Y0 - box[1]:Y1 - box[1], X0 - box[0]:X1 - box[0]]
        under = np.asarray(view.crop((X0, Y0, X1, Y1))).astype(np.float32)[..., :3]
        rgb = part[..., :3] + under * (1 - part[..., 3:4] / 255)
        view.paste(Image.fromarray(np.dstack([np.clip(rgb, 0, 255), np.full(rgb.shape[:2], 255)]).astype(np.uint8)), (X0, Y0))

    size = bake.SIZE * bake.SHRINK                       # (the far ones are the sea under the near ones)
    if scale > 5:
        read = bake.reader(os.path.join(work, "far"))
        for i in range(int(left // size), int((left + width / scale) // size) + 1):
            for j in range(int(top // size), int((top + height / scale) // size) + 1):
                if (tile := read(i, j)) is not None:
                    put(tile[1:-1, 1:-1], i * size, j * size, (i + 1) * size, (j + 1) * size)
    folder, size = ("near", bake.SIZE) if scale > 5 else ("far", bake.SIZE * bake.SHRINK)
    read = bake.reader(os.path.join(work, folder))
    for i in range(int(left // size), int((left + width / scale) // size) + 1):
        for j in range(int(top // size), int((top + height / scale) // size) + 1):
            tile = read(i, j)
            if tile is not None:
                put(tile[1:-1, 1:-1], i * size, j * size, (i + 1) * size, (j + 1) * size)
    if fog:
        rects = {n: tuple(map(float, r.split(","))) for n, r in re.findall(r"^\t(\w+) = \{ \d+, ([\d., ]+?)(?:, city = true)? \}", _table("Zones"), re.M)}
        for zone, body in re.findall(r"^\t(\w+) = \{ (.*) \},", _table("Fog"), re.M):
            name, *place = re.search(r'border = \{ "(\w+)", ([\d.]+), ([\d.]+), ([\d.]+), ([\d.]+)', body).groups()
            put(shade(np.asarray(Image.open(os.path.join(bake.MEDIA, "Fog", name + ".blp")).convert("RGBA"))[..., 3]), *map(float, place))
            x0, y0, x1, y1 = rects[zone]
            for key, name, u, v in re.findall(r'\["([\d:]+)"\] = \{ "(\w+)", ([\d.]+), ([\d.]+) \}', body):
                w, h, px, py = map(int, key.split(":"))
                a = np.asarray(Image.open(os.path.join(bake.MEDIA, "Fog", name + ".blp")).convert("RGBA"))[..., 3]
                a = a[:round(a.shape[0] * float(v)), :round(a.shape[1] * float(u))]
                kx, ky = (x1 - x0) / 1002, (y1 - y0) / 668
                put(shade(a), x0 + px * kx, y0 + py * ky, x0 + (px + w) * kx, y0 + (py + h) * ky)
    if cities:
        for name, *rect in re.findall(r"^\t(\w+) = \{ ([\d.]+), ([\d.]+), ([\d.]+), ([\d.]+)", _table("Cities"), re.M):
            x0, y0, x1, y1 = map(float, rect)
            sheet = Image.new("RGBA", (1024, 768))
            for n in range(12):
                sheet.paste(Image.open(os.path.join(bake.MEDIA, "Cities", "%s_%d.blp" % (name, n + 1))).convert("RGBA"), (n % 4 * 256, n // 4 * 256))
            put(sheet.crop((0, 0, 1002, 668)), x0, y0, x1, y1)
    return view.convert("RGB")


def main(args):
    flags = {f for f in ("fog", "cities") if f in args}
    args = [a for a in args if a not in flags]
    work, out, x, y, scale, *size = args
    if y == "-":
        x0, y0, x1, y1 = map(float, re.search(r"^\t%s = \{ \d+, ([\d.]+), ([\d.]+), ([\d.]+), ([\d.]+)" % x, _table("Zones"), re.M).groups())
        x, y = (x0 + x1) / 2, (y0 + y1) / 2
    draw(work, float(x), float(y), float(scale), *map(int, size), fog="fog" in flags, cities="cities" in flags).save(out)


if __name__ == "__main__":
    if len(sys.argv) < 6:
        raise SystemExit(__doc__)
    main(sys.argv[1:])
