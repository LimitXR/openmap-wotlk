"""A picture of the addon as it lays itself out on the stand-in client: its frames, textures and text, in their order.

    python tools/wotlk/tests/shot.py <out.png> <zone> <px a unit> [option=value ...]

Options: any setting; explored=all; screen=1400x900 (in the interface's units); locale=esES; window=1 (the map in its
window, not over the whole screen); menu=show|people|look|more (that tab of the menu open);
dungeon=<id>[:floor] (that map open); list=zones|floors (that list open; zones:<n>, that continent's); quest=<n> (that line of the quest log clicked); lua=<file> (run before the addon loads).
Needs OPENMAP_WOTLK, a client's folder, for the game's own images and font. Not the client: what it draws of the
game's templates and backdrops is only what the addon uses.
"""
import functools
import io
import os
import re
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import wow

sys.path.insert(0, os.path.dirname(wow.HERE))
import client  # noqa: E402

STRATA = ["BACKGROUND", "LOW", "MEDIUM", "HIGH", "DIALOG", "FULLSCREEN", "FULLSCREEN_DIALOG", "TOOLTIP"]
LAYERS = ["BACKGROUND", "BORDER", "ARTWORK", "OVERLAY", "HIGHLIGHT"]
BUTTON = "Interface\\Buttons\\UI-Panel-Button-Up"
INPUT = "Interface\\Common\\Common-Input-Border"


class Shot:
    def __init__(self, game, files):
        self.game, self.files = game, files
        self.canvas = None
        self.rects = {}

    @functools.lru_cache(None)
    def image(self, file):
        name = file if file.lower().endswith((".blp", ".tga")) else file + ".blp"
        if file.startswith("Interface\\AddOns\\OpenMap\\"):
            source = os.path.join(wow.ADDON, *name.split("\\")[3:])
        else:
            source = io.BytesIO(self.files.read(name))
        return np.asarray(Image.open(source).convert("RGBA")) / 255.0

    @functools.lru_cache(None)
    def font(self, size, file="Fonts\\FRIZQT__.TTF"):
        return ImageFont.truetype(io.BytesIO(self.files.read(file)), max(1, round(size)))

    #---------------------------------------------------------------- layout
    def lines(self, fs, width):
        """[[(word, colour)]] as it wraps in that width (0: it doesn't)"""
        ink, out, line, used = None, [], [], 0
        font = self.font(fs.font[2], fs.font[1])
        for bit in re.split(r"(\|c[0-9a-fA-F]{8}|\|r|\s+)", re.sub(r"\|T.*?\|t", "\u221a", fs.text_ or "")):
            if re.fullmatch(r"\|c[0-9a-fA-F]{8}", bit):
                ink = tuple(int(bit[i:i + 2], 16) / 255 for i in (4, 6, 8))
            elif bit == "|r":
                ink = None
            elif bit:
                w = font.getlength(bit)
                if width and line and used + w > width + 0.5 and not bit.isspace():
                    out.append(line)
                    line, used = [], 0
                line.append((bit, ink))
                used += w
        return out + [line] if line else out

    def size(self, f):
        if f.kind != "FontString":
            return f.w, f.h
        lines = self.lines(f, f.w)
        long = max((sum(self.font(f.font[2], f.font[1]).getlength(b) for b, _ in line) for line in lines), default=0)
        return f.w or long, f.h or len(lines) * f.font[2] * 1.15

    def rect(self, f):
        """left, top, right, bottom on the screen"""
        if f and f.serial in self.rects:
            return self.rects[f.serial]
        if f is None or f.serial == self.game.g.UIParent.serial:
            return 0, 0, *self.screen
        self.rects[f.serial] = None                             # (one hanging from itself is an error)
        s = f.GetEffectiveScale(f) if f.kind not in ("Texture", "FontString") else f.parent.GetEffectiveScale(f.parent)
        points = [list(p.values()) for p in f.points.values()]
        if f.scrolled:
            l, t, _, _ = self.rect(f.scrolled)
            t -= f.scrolled.GetVerticalScroll(f.scrolled) * s
            box = l, t, l + f.w * s, t + f.h * s
        elif points and points[0][0] == "ALL":
            box = self.rect(f.over or f.parent)
        else:
            assert points, "%s in %s has no place" % (f.kind, f.parent and f.parent.name)
            w, h = (v * s for v in self.size(f))
            xs, ys = {}, {}
            for point, *rest in points:
                other, to, x, y = rest if len(rest) == 4 else (f.parent, point, *(rest or (0, 0)))
                l, t, r, b = self.rect(other)
                xs["l" if "LEFT" in point else "r" if "RIGHT" in point else "c"] = (l if "LEFT" in to else r if "RIGHT" in to else (l + r) / 2) + x * s
                ys["t" if "TOP" in point else "b" if "BOTTOM" in point else "c"] = (t if "TOP" in to else b if "BOTTOM" in to else (t + b) / 2) - y * s

            def span(at, lo, hi, n):
                if lo in at and hi in at:
                    return at[lo], at[hi]
                a = at[lo] if lo in at else at[hi] - n if hi in at else at["c"] - n / 2
                return a, a + n
            (l, r), (t, b) = span(xs, "l", "r", w), span(ys, "t", "b", h)
            box = l, t, r, b
        self.rects[f.serial] = box
        return box

    #---------------------------------------------------------------- drawing
    def put(self, pic, box, clip, coord=(0, 0, 0, 1, 1, 0, 1, 1), colour=(1, 1, 1), alpha=1, repeat=False, add=False, fade=None):
        """coord: u, v of its top left, bottom left, top right and bottom right corners"""
        l, t, r, b = box
        X0, X1 = max(clip[0], round(l)), min(clip[2], round(r))
        Y0, Y1 = max(clip[1], round(t)), min(clip[3], round(b))
        if X0 >= X1 or Y0 >= Y1:
            return
        hh, ww = pic.shape[:2]
        s = ((np.arange(X0, X1) + 0.5 - l) / (r - l))[None, :]
        q = ((np.arange(Y0, Y1) + 0.5 - t) / (b - t))[:, None]
        us = (coord[0] + (coord[4] - coord[0]) * s + (coord[2] - coord[0]) * q) * ww - 0.5
        vs = (coord[1] + (coord[5] - coord[1]) * s + (coord[3] - coord[1]) * q) * hh - 0.5
        iu, iv = np.floor(us).astype(int), np.floor(vs).astype(int)
        fu, fv = (us - iu)[..., None], (vs - iv)[..., None]
        at = (lambda a, n: a % n) if repeat else (lambda a, n: np.clip(a, 0, n - 1))
        A, B, C, D = at(iu, ww), at(iu + 1, ww), at(iv, hh), at(iv + 1, hh)
        rgba = (pic[C, A] * (1 - fu) + pic[C, B] * fu) * (1 - fv) + (pic[D, A] * (1 - fu) + pic[D, B] * fu) * fv
        over = rgba[..., 3:] * alpha
        if fade:
            way, a0, a1 = fade
            over = over * (a0 + (a1 - a0) * (s if way == "HORIZONTAL" else 1 - q))[..., None]
        part = self.canvas[Y0:Y1, X0:X1]
        self.canvas[Y0:Y1, X0:X1] = np.minimum(1, part * (1 if add else 1 - over) + rgba[..., :3] * np.asarray(colour) * over)

    def cut(self, file, box, clip, l=0, r=1, t=0, b=1, **how):
        self.put(self.image(file), box, clip, (l, t, l, b, r, t, r, b), **how)

    def write(self, fs, clip, alpha):
        l, t, r, b = self.rect(fs)
        s = fs.parent.GetEffectiveScale(fs.parent)
        size = fs.font[2]
        font = self.font(size * s, fs.font[1])
        lines = self.lines(fs, fs.w)
        ink = list(fs.ink.values()) if fs.ink else [1, 1, 1, 1]
        layer = Image.new("RGBA", (self.canvas.shape[1], self.canvas.shape[0]))
        draw = ImageDraw.Draw(layer)
        y = (t + b) / 2 - len(lines) * size * 1.15 * s / 2
        for line in lines:
            wide = sum(font.getlength(bit) for bit, _ in line)
            x = l if fs.justify == "LEFT" else r - wide if fs.justify == "RIGHT" else (l + r - wide) / 2
            for bit, colour in line:
                fill = tuple(int(255 * c) for c in (colour or ink[:3])) + (255,)
                outline = size > 20 or fs.font[3] == "OUTLINE"
                if fs.shade[4] > 0:
                    draw.text((x + s, y + s), bit, (0, 0, 0, 255), font)
                draw.text((x, y), bit, fill, font, stroke_width=1 if outline else 0, stroke_fill=(0, 0, 0, 255))
                x += font.getlength(bit)
            y += size * 1.15 * s
        X0, Y0, X1, Y1 = clip
        rgba = np.asarray(layer)[Y0:Y1, X0:X1] / 255.0
        over = rgba[..., 3:] * alpha * ink[3]
        self.canvas[Y0:Y1, X0:X1] = self.canvas[Y0:Y1, X0:X1] * (1 - over) + rgba[..., :3] * over

    def backdrop(self, f, box, clip, alpha):
        b, s = f.backdrop, f.GetEffectiveScale(f)
        l, t, r, d = box
        if b.bgFile:
            fill = list(f.fill.values()) if f.fill else [1, 1, 1, 1]
            pic = self.image(b.bgFile)
            n = (b.tileSize or 0) * s
            u, v = ((r - l) / n, (d - t) / n) if n else (1, 1)
            self.put(pic, box, clip, (0, 0, 0, v, u, 0, u, v), fill[:3], alpha * (fill[3] if len(fill) > 3 else 1), repeat=bool(n))
        if b.edgeFile:
            edge = list(f.edge.values()) if f.edge else [1, 1, 1, 1]
            how = dict(colour=edge[:3], alpha=alpha * (edge[3] if len(edge) > 3 else 1))
            pic, e = self.image(b.edgeFile), max(1, b.edgeSize * s)
            along, down = max(1, (r - l) / e - 2), max(1, (d - t) / e - 2)

            def piece(i, where, turned=0):
                a, z = i / 8, (i + 1) / 8
                self.put(pic, where, clip, (a, turned, z, turned, a, 0, z, 0) if turned else (a, 0, a, 1, z, 0, z, 1), repeat=bool(turned), **how)
            piece(0, (l, t + e, l + e, d - e)), piece(1, (r - e, t + e, r, d - e))
            piece(2, (l + e, t, r - e, t + e), along), piece(3, (l + e, d - e, r - e, d), along)
            piece(4, (l, t, l + e, t + e)), piece(5, (r - e, t, r, t + e))
            piece(6, (l, d - e, l + e, d)), piece(7, (r - e, d - e, r, d))
            del down

    def frame(self, f, clip, alpha):
        """what a frame draws of itself, under its own textures"""
        box = l, t, r, b = self.rect(f)
        s = f.GetEffectiveScale(f)
        if f.backdrop:
            self.backdrop(f, box, clip, alpha)
        faces = f.faces and f.faces.GetNormalTexture
        plain = faces and faces.alpha == 0                      # (its own pictures are off: the dark style)
        if plain:
            pass
        elif f.template == "UIPanelCloseButton":
            self.cut("Interface\\Buttons\\UI-Panel-MinimizeButton-Up", (r - 32 * s, t, r, t + 32 * s), clip, alpha=alpha)
        elif f.template == "UIPanelButtonTemplate":
            for a, z, x0, x1 in ((0, 0.09375, l, l + 12 * s), (0.09375, 0.53125, l + 12 * s, r - 12 * s), (0.53125, 0.625, r - 12 * s, r)):
                self.cut(BUTTON, (x0, t, x1, b), clip, a, z, 0, 0.6875, alpha=alpha)
        elif f.template == "InputBoxTemplate" and f.kids[1].shown:
            m = (t + b) / 2
            for a, z, x0, x1 in ((0, 0.0625, l - 5 * s, l + 3 * s), (0.0625, 0.9375, l + 3 * s, r - 8 * s), (0.9375, 1, r - 8 * s, r)):
                self.cut(INPUT, (x0, m - 10 * s, x1, m + 10 * s), clip, a, z, 0, 0.625, alpha=alpha)
        if isinstance(f.normal, str) and not plain:
            self.cut(f.normal, box, clip, alpha=alpha)
        thumb = f.thumb and (f.knob.file or f.thumb)
        if f.kind == "Slider" and thumb and f.hi and f.hi > f.lo:
            k, n = (f.value - f.lo) / (f.hi - f.lo), 32 * s
            if b - t < r - l:
                x, y = l + (r - l - n) * k + n / 2, (t + b) / 2
            else:
                x, y = (l + r) / 2, t + (b - t - n) * k + n / 2
            if b - t < r - l:
                half, tall = f.knob.w * s / 2 or n / 2, f.knob.h * s / 2 or n / 2
                self.put(self.image(thumb), (x - half, y - tall, x + half, y + tall), clip, [0, 0, 0, 1, 1, 0, 1, 1],
                         list(f.knob.colour.values()) if f.knob.colour else (1, 1, 1), alpha)
            elif f.knob.colour:                            # (one with a size and colour of its own)
                n, wide = f.knob.h * s, f.knob.w * s
                y = t + (b - t - n) * k + n / 2
                self.put(self.image(thumb), (x - wide / 2, y - n / 2, x + wide / 2, y + n / 2), clip, [0, 0, 0, 1, 1, 0, 1, 1], list(f.knob.colour.values()), alpha)
            else:
                self.cut(thumb, (x - n / 2, y - n / 2, x + n / 2, y + n / 2), clip, alpha=alpha)

    def paint(self, screen):
        self.screen = screen
        self.canvas = np.full((screen[1], screen[0], 3), 0.22)
        game = self.game

        def state(f):
            """whether it's shown, its alpha, what clips it, its strata"""
            alpha, clip = 1, [0, 0, *screen]
            strata = None
            while f:
                if not f.shown:
                    return None
                if f.kind not in ("Texture", "FontString"):
                    alpha *= f.alpha
                strata = strata or f.strata
                over = f.scrolled or (f.parent if f.parent and f.parent.kind == "ScrollFrame" else None)
                if f.scrolled:
                    l, t, r, b = self.rect(over)
                    clip = [max(clip[0], round(l)), max(clip[1], round(t)), min(clip[2], round(r)), min(clip[3], round(b))]
                f = f.parent
            return alpha, clip, STRATA.index(strata or "MEDIUM")

        things = []
        for i, f in enumerate(game.T.frames.values()):
            how = f.kind != "GameTooltip" and state(f)
            if not how or f.serial == game.g.UIParent.serial:
                continue
            region = f.kind in ("Texture", "FontString")
            if region and not (f.points[1] and (isinstance(f.file, str) or f.text_)):
                continue
            if not region and not (f.backdrop or f.template or f.normal or f.tick or f.thumb or f.text_):
                continue
            owner = f.parent if region else f
            things.append((how[2], owner.level, 1 + LAYERS.index(f.layer or "ARTWORK") if region else 0, f.kind == "FontString", i, f, how))
            if f.checked and f.tick:                       # (over the box's own pieces)
                things.append((how[2], owner.level, 1 + LAYERS.index("ARTWORK"), False, i, ("tick", f), how))
        failed = []
        for *_, f, (alpha, clip, _) in sorted(things, key=lambda t: t[:5]):
            try:
                if isinstance(f, tuple):
                    self.cut(f[1].tick, self.rect(f[1]), clip, alpha=alpha)
                elif f.kind == "FontString":
                    self.write(f, clip, alpha)
                elif f.kind != "Texture":
                    self.frame(f, clip, alpha)
                    if f.text_ and f.kind in ("Button", "EditBox"):
                        self.words(f, clip, alpha)
                else:
                    coord = list(f.coord.values()) if f.coord else [0, 1, 0, 1]
                    if len(coord) == 4:
                        a, z, t, b = coord
                        coord = [a, t, a, b, z, t, z, b]
                    pic = self.image(f.file)
                    if f.grey:
                        pic = np.dstack([np.repeat((pic[..., :3] @ (0.3, 0.59, 0.11))[..., None], 3, 2), pic[..., 3]])
                    g = list(f.gradient.values()) if f.gradient else None
                    self.put(pic, self.rect(f), clip, coord, g[1:4] if g else list(f.colour.values()) if f.colour else (1, 1, 1),
                             alpha * f.alpha, add=f.blend == "ADD", fade=g and (g[0], g[4], g[8]))
            except (KeyError, FileNotFoundError) as err:
                failed.append("%s: %s" % (f.file or f.kind, err))
        return Image.fromarray((np.clip(self.canvas, 0, 1) * 255).astype(np.uint8)), len(things), failed

    def words(self, f, clip, alpha):
        """a button's or edit box's own text"""
        l, t, r, b = self.rect(f)
        s = f.GetEffectiveScale(f)
        font = self.font(12 * s)
        colour = (255, 209, 0) if f.kind == "Button" else (255, 255, 255)
        layer = Image.new("RGBA", (self.canvas.shape[1], self.canvas.shape[0]))
        x = (l + r) / 2 if f.kind == "Button" else l
        ImageDraw.Draw(layer).text((x, (t + b) / 2), f.text_, colour + (255,), font, anchor="mm" if f.kind == "Button" else "lm")
        rgba = np.asarray(layer) / 255.0
        self.canvas = self.canvas * (1 - rgba[..., 3:] * alpha) + rgba[..., :3] * rgba[..., 3:] * alpha


def main(out, zone, scale, *options):
    options = dict(o.split("=", 1) for o in options)
    game = wow.Game()
    w, h = map(int, options.pop("screen", "1400x900").split("x"))
    before = "T.locale = '%s'; T.screen = { %d, %d }; UIParent.w, UIParent.h = %d, %d\n" % (options.pop("locale", "enUS"), w, h, w, h)
    if "lua" in options:
        with open(options.pop("lua"), encoding="utf-8") as f:
            before += f.read()
    menu, window, quest = options.pop("menu", None), options.pop("window", None), options.pop("quest", None)
    drop = options.pop("list", None)
    dungeon, cosmic = options.pop("dungeon", None), options.pop("cosmic", None)
    with client.Client(os.environ["OPENMAP_WOTLK"]) as files:
        shot = Shot(game, files)
        game.start(before, measure=lambda text, size: shot.font(size).getlength(re.sub(r"\|c[0-9a-fA-F]{8}|\|r", "", text)))
        game.T.lines = lambda fs: len(shot.lines(fs, fs.w))
        if options.pop("explored", None):
            for name, pieces in game.ns.Fog.items():
                lists = ", ".join("{ %s }" % k.replace(":", ",") for k in pieces if k != "border")
                game.do("T.explored.%s = { %s }" % (name, lists))
        for key, value in options.items():
            game.ns.Set(key, {"true": True, "false": False}.get(value, float(value) if re.fullmatch(r"[\d.]+", value) else value))
        game.open()
        game.T.focus = game.W.area
        game.W.SetFull(not window)
        if quest:
            game.script(game.ns.Quests.rows[int(quest)], "OnClick", "LeftButton")
        game.look(*game.zone(zone), float(scale), 3)
        if dungeon:
            id_, _, floor = dungeon.partition(":")
            game.ns.DungeonMap.Open(int(id_))
            game.ns.DungeonMap.Show(int(floor or 1))
        if cosmic:                                             # (the world lit, or anything else)
            game.ns.Cosmic.Open()
            if cosmic in game.ns.Cosmic.buttons:
                game.script(game.ns.Cosmic.buttons[cosmic], "OnEnter")
        if drop:
            which, _, nth = drop.partition(":")
            game.script(game.ns.Go.button if which == "zones" else game.ns.Info.change, "OnClick")
            if nth:
                game.script(game.W.drop.rows[int(nth)], "OnClick")
        if menu:
            game.ns.Panel.SetOpen(True)
            game.script(next(b for b in game.ns.Panel.tabs.values() if b.key == menu), "OnClick")
        game.tick(0.5)
        picture, n, failed = shot.paint((w, h))
    picture.save(out)
    print("%s: %d things, %d of the map's failed%s" % (out, n, game.ns.Layers.failed, "".join("\n  " + f for f in failed)))


if __name__ == "__main__":
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
