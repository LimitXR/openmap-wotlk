"""A picture of the map as the addon itself places it on the stand-in client: its textures, sizes and order.

    python tools/wotlk/tests/shot.py <out.png> <zone> <px a unit> [setting=value ...] [explored=all] [window=1400x900] [locale=esES]

Without the interface's text and the frames' borders. Needs OPENMAP_WOTLK, a client's folder, for the game's own images.
"""
import functools
import io
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import wow

sys.path.insert(0, os.path.dirname(wow.HERE))
import client  # noqa: E402


def main(out, zone, scale, *options):
    options = dict(o.split("=") for o in options)
    game = wow.Game()
    game.start("T.locale = '%s'" % options.pop("locale", "enUS"))
    if options.pop("explored", None):
        for name, pieces in game.ns.Fog.items():
            lists = ", ".join("{ %s }" % k.replace(":", ",") for k in pieces if k != "border")
            game.do("T.explored.%s = { %s }" % (name, lists))
    w, h = map(int, options.pop("window", "1400x900").split("x"))
    game.do("T.screen = { %d, %d }; UIParent.w, UIParent.h = %d, %d" % (w, h, w, h))
    for key, value in options.items():
        game.ns.Set(key, {"true": True, "false": False}.get(value, value))
    game.open()
    game.W.SetFull(True)
    game.look(*game.zone(zone), float(scale), 3)
    view = game.W.view
    size = int(view.w), int(view.h)

    with client.Client(os.environ["OPENMAP_WOTLK"]) as files:
        @functools.lru_cache(None)
        def image(file):
            if file.startswith("Interface\\AddOns\\OpenMap\\"):
                path = os.path.join(wow.ADDON, *file.split("\\")[3:]) + ("" if file.endswith(".blp") else ".blp")
                return np.asarray(Image.open(path).convert("RGBA")) / 255.0
            return np.asarray(Image.open(io.BytesIO(files.read(file if file.endswith(".blp") else file + ".blp"))).convert("RGBA")) / 255.0

        canvas = np.zeros((size[1], size[0], 3))

        def put(pic, x, y, w, h, u0, u1, v0, v1, colour, alpha, repeat=False, add=False):
            X0, X1, Y0, Y1 = max(0, round(x)), min(size[0], round(x + w)), max(0, round(y)), min(size[1], round(y + h))
            if X0 >= X1 or Y0 >= Y1:
                return
            hh, ww = pic.shape[:2]
            us = (u0 + (np.arange(X0, X1) + 0.5 - x) / w * (u1 - u0)) * ww - 0.5
            vs = (v0 + (np.arange(Y0, Y1) + 0.5 - y) / h * (v1 - v0)) * hh - 0.5
            wrap = (lambda a, n: a % n) if repeat else (lambda a, n: np.clip(a, 0, n - 1))
            iu, iv = np.floor(us).astype(int), np.floor(vs).astype(int)
            fu, fv = (us - iu)[None, :, None], (vs - iv)[:, None, None]
            a, b = wrap(iu, ww), wrap(iu + 1, ww)
            c, d = np.clip(iv, 0, hh - 1), np.clip(iv + 1, 0, hh - 1)
            rgba = (pic[c][:, a] * (1 - fu) + pic[c][:, b] * fu) * (1 - fv) + (pic[d][:, a] * (1 - fu) + pic[d][:, b] * fu) * fv
            over = rgba[..., 3:] * alpha
            part = canvas[Y0:Y1, X0:X1]
            canvas[Y0:Y1, X0:X1] = part * (1 if add else 1 - over) + rgba[..., :3] * colour * over

        def visible(f):
            while f:
                if not f.shown:
                    return False
                f = f.parent
            return True

        things = [f for f in game.T.frames.values() if visible(f) and (f.over or f).point and (f.kind == "Texture" and isinstance(f.file, str) or f.backdrop and "Media" in f.backdrop.bgFile)]
        for f in sorted(things, key=lambda f: f.level if f.backdrop else f.parent.level):
            colour = np.array(list(f.colour.values())) if f.colour else np.ones(3)
            place = f.over if f.kind == "Texture" and f.over else f
            at, w, h = list(place.point.values()), place.w, place.h
            if not f.backdrop and f.parent.level > game.ns.Layers.top + 1:
                continue
            x, y = at[3], -at[4]
            if at[0] == "CENTER":
                x, y = x - w / 2, y - h / 2
            if f.backdrop:
                n = f.backdrop.tileSize
                put(image(f.backdrop.bgFile), x, y, f.w, f.h, 0, f.w / n, 0, f.h / n, 1, 1, repeat=True)      # (repeats across only)
                continue
            coord = list(f.coord.values()) if f.coord else [0, 1, 0, 1]
            if len(coord) == 8:                      # (the arrow: as it is facing north)
                coord = [0, 1, 0, 1]
            pic = image(f.file)
            if f.grey:
                pic = np.dstack([np.repeat((pic[..., :3] @ (0.3, 0.59, 0.11))[..., None], 3, 2), pic[..., 3]])
            put(pic, x, y, w, h, *coord, colour, f.alpha)
        # the names lettered on the map (Names.lua), nearly as the client draws them
        face, picture = files.read("Fonts\\FRIZQT__.TTF"), Image.fromarray((np.clip(canvas, 0, 1) * 255).astype(np.uint8)).convert("RGBA")
        for f in sorted(game.T.frames.values(), key=lambda f: f.layer == "OVERLAY"):
            if f.kind != "FontString" or not f.font or not f.ink or not visible(f):
                continue
            home, k = f.parent, f.parent.scale
            at, spot = list(f.point.values()), list(home.point.values())
            x, y, size = (spot[3] + at[3]) * k, (-spot[4] - at[4]) * k, f.font[2] * k
            layer = Image.new("RGBA", picture.size)
            font = ImageFont.truetype(io.BytesIO(face), size)
            for ink, dx, dy in ([(f.shade, f.shadeAt[1] * k, -f.shadeAt[2] * k)] if f.shade else []) + [(f.ink, 0, 0)]:
                rgb = tuple(int(ink[n] * 255) for n in (1, 2, 3))
                one = Image.new("RGBA", picture.size, rgb + (0,))
                ImageDraw.Draw(one).text((x + dx, y + dy), f.text_, font=font, anchor="lm", fill=rgb + (int(ink[4] * home.alpha * 255),))
                layer = Image.alpha_composite(layer, one)
            picture = Image.alpha_composite(picture, layer)
    picture.convert("RGB").save(out)
    print("%s: %d textures, %d failed" % (out, len(things), game.ns.Layers.failed))


if __name__ == "__main__":
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
