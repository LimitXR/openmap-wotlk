"""What lies round and between the zones' maps: one sea, the coasts, and mountains where no zone's map goes.

    python tools/wotlk/ground.py <work folder> fields|mountains

bake.py uses it, after its `raw` step (the zones alone, as upstream's renderer joins them). `fields` works out,
for the whole map at 4 px a unit, where the land is and what colours it and the sea have; `mountains` weaves
the ranges that go under the zones (scenery.py). Ground.draw then paints any part of the map from them.

The sea is one colour field all over: the world map's. The sea on each zone's own map keeps its waves and
its paper but takes that colour, so no zone's shows as a square of its own (Winterspring's is violet).
"""
import concurrent.futures
import os
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bake  # noqa: E402
import extract  # noqa: E402
import scenery  # noqa: E402

F = 4                                   # px a unit of the fields
PARCHMENT = np.array((0.60, 0.43, 0.15), np.float32)    # land far from any zone
INK = np.array((0.27, 0.16, 0.06), np.float32)          # a coast's line
WAVES = np.array((0.36, 0.23, 0.14), np.float32)        # the hatching off it
SHALLOWS = np.array((0.62, 0.66, 0.60), np.float32)     # the pale water along it
NEARBY = 7                              # units from a zone over which its colour gives way to the parchment
WOBBLE = ((3.2, 1.5), (0.9, 0.55), (0.35, 0.22))        # a coast's crookedness: how wide each bend is, and how deep (units)
HATCH = 7.4, 4.6                        # units the wave strokes' picture covers
HATCH_TO = 2.2, 7.5                     # units off the coast where they're strongest, and where they've gone
FADE = 70                               # units from the terrain over which what's painted goes back to its own colours
WORDS = ((272, 213, 283, 218), (185, 467, 193, 472.5), (220, 468, 224, 472),      # names on the zones' maps the terrain would cut in two (units)
         (754, 518.6, 769, 522.6, 1), (768.4, 518.6, 776.8, 522.6, -57), (775.8, 534.8, 778.8, 538, 12),        # ... and blank paper by Zul'Gurub
         (273, 198, 275.6, 200.6, -7), (254, 348, 257, 351.2, -47), (757.8, 197.6, 763, 200.2, 161), (806.2, 95.8, 813.4, 99.4, 87),
         (85.5, 189.5, 91.5, 192.5, 27), (813.3, 355.6, 818.6, 358.4, -41), (300, 525.2, 304, 529.2, -11), (124.3, 477.5, 126.6, 481.2, -45),
         (156.6, 309.2, 170, 312, 120), (861, 126.4, 863.6, 131.6, -38), (820.6, 417.4, 824.6, 420, -12), (795, 173, 811, 181.4, 7.5))
RANGE = 40                              # units south of those there are mountains to put over them, but where it's said
QUILT = 110                             # a mountain sheet's px for "as light as what's round it"
WAVE_FILE = os.path.join(bake.run_upstream.UPSTREAM, "art", "MapHatch.tga")


def raw_map(work, folder="raw", px=bake.PX):
    """the zones alone, the whole map at F px a unit (uint8 RGBA)"""
    half = np.zeros((bake.HEIGHT * F * 2, bake.WIDTH * F * 2, 4), np.uint8)      # (a tile is a whole number of px at this size)
    k = px // (F * 2)
    side = bake.STEP // k
    for name in os.listdir(os.path.join(work, folder)):
        i, j = map(int, name[:-4].split("_"))
        a = np.asarray(Image.open(os.path.join(work, folder, name)))[1:-1, 1:-1]
        part = half[j * side:(j + 1) * side, i * side:(i + 1) * side]
        part[...] = _smaller(a, k)[:part.shape[0], :part.shape[1]]
    return _smaller(half, 2)


def _smaller(rgba, k):
    """each px the mean of its k x k, by how much of each shows"""
    a = rgba.astype(np.float32)
    a[..., :3] *= a[..., 3:] / 255
    a = a.reshape(a.shape[0] // k, k, a.shape[1] // k, k, 4).mean((1, 3))
    a[..., :3] /= np.maximum(a[..., 3:] / 255, 1e-6)
    return np.round(np.clip(a, 0, 255)).astype(np.uint8)


def empty_paper(rgb, there, small=60):
    """where a zone's map is nothing but its blank parchment (bool, F px a unit): no ink, and a good stretch of it.
    there: where the zones have land"""
    light = rgb @ np.array((0.3, 0.59, 0.11), np.float32)
    round_it = np.maximum(ndimage.gaussian_filter(light, 2.5), 0.02)
    ink = 1 - light / round_it > 0.12                    # (parchment's stains are wider than a stroke, and fainter)
    busy = ndimage.gaussian_filter(ink.astype(np.float32), 1.5 * F) > 0.14     # (blank: up to 0.10 of it; mountains: 0.21 and up)
    bare = ndimage.binary_opening(there & ~busy, iterations=F)
    lab, n = ndimage.label(bare)
    size = np.bincount(lab.ravel())
    size[0] = 0
    bare = (size >= small * F * F)[lab]
    lab, n = ndimage.label(ndimage.binary_opening(ndimage.binary_fill_holes(ndimage.binary_closing(bare, iterations=2 * F)) & ~bare, iterations=1))
    # (a stain or a pond left alone in it, or nearly, goes too)
    size = np.bincount(lab.ravel())
    size[0] = small * F * F
    return bare | (size < small * F * F)[lab]


def warm(rgb):
    """where a map's ground is, or its brown ink, not its sea (0..1)"""
    return smooth((rgb[..., 0] - rgb[..., 2]) / np.maximum(rgb[..., 0], 0.02), 0.4, 0.6)


# (units: left, top, right, bottom) Stormwind's harbour, which Elwynn's map, older than it, has hills on: it's kept as sea is, not as a
# bay with its islets; and where the edge of a zone's sheet shows as a line in the sea, off Hillsbrad
HARBOUR = 694, 446, 708, 468
SEAMS = ((713.8, 291, 715.8, 300),)
# (corners, units) shores a zone's map paints where the game has dry land: the Ghostlands', west of Deatholme;
# half a gate their sheet's edge cuts through, below the Thalassian Pass; and Elwynn's blank paper, north of Stormwind
INLAND = (((794, 167.5), (806, 167.5), (806.8, 169), (805, 172), (804.9, 176.5), (811, 178.4), (811, 183), (794, 183)),
          ((826, 180.6), (836, 180.6), (836, 183.5), (826, 183.5)),
          ((701.5, 446.5), (729, 446.5), (727, 449), (722.5, 451), (718.5, 454), (709, 454.5), (704, 451)))
# (units) names that reach out over the sea, kept whole: Windrunner Spire, the Zoram Strand, Theramore, Menethil Harbor, Westfall Lighthouse;
# and Theramore's docks
NAMES = ((801.6, 164.2, 812, 167), (168, 290.1, 182, 292.8), (288.5, 457.4, 301.7, 459.4), (743.4, 350.7, 755.1, 352.4), (680.8, 523.4, 687.8, 525.5),
         (293.5, 459.4, 302.6, 466.2))


def inland(shape):
    """INLAND, 0 or 1 at F px a unit"""
    dry = Image.new("L", shape[::-1])
    for corners in INLAND:
        ImageDraw.Draw(dry).polygon([(x * F, y * F) for x, y in corners], fill=1)
    return np.asarray(dry)


def past_the_coast(raw, sea, off):
    """how much of the zones' own art goes (0..1): land they paint a good way past the game's coast. raw: the zones alone
    (uint8 RGBA); sea: what of them is their sea (0..1); off: units from the coast"""
    ground_ = warm(raw[..., :3].astype(np.float32) / 255) * (raw[..., 3] > 150) * (1 - sea)
    ground_ = ndimage.binary_opening(ndimage.gaussian_filter(ground_, 0.5 * F) > 0.5, iterations=F)      # (not a rock, nor a name)
    return ndimage.gaussian_filter(ndimage.binary_dilation(ground_, iterations=2).astype(np.float32), 0.4 * F) * smooth(off, 0.2, 0.8)


def no_land(rgb, land, known):
    """what of the land (bool) is only the sea's brown paper: apart from any land the zones' masks know, and no ground on it"""
    warm = (rgb[..., 0] - rgb[..., 2]) / np.maximum(rgb[..., 0], 0.02) > 0.66
    lab, n = ndimage.label(land)
    ids = np.arange(n + 1)
    ground = ndimage.sum(warm & land, lab, ids) > 0.03 * np.maximum(np.bincount(lab.ravel(), minlength=n + 1), 1)
    ground[np.unique(lab[known & land])] = True
    ground[0] = True
    return ~ground[lab]


def noise(shape, width, seed):
    """smooth noise, about -1 to 1, with bends `width` px wide"""
    n = np.random.default_rng(seed).normal(size=(int(shape[0] / width) + 4, int(shape[1] / width) + 4)).astype(np.float32)
    n = ndimage.gaussian_filter(n, 0.7)
    out = np.asarray(Image.fromarray(n).resize((shape[1], shape[0]), Image.BICUBIC))
    return out / (2 * out.std())


def crooked(land, seed=5):
    """units inside (+) or outside (-) a land whose smooth edge is made as crooked as Blizzard's coasts"""
    away = (ndimage.distance_transform_edt(land) - ndimage.distance_transform_edt(~land)) / F
    for n, (width, depth) in enumerate(WOBBLE):
        away += noise(land.shape, width * F, seed + n) * depth
    land = away > 0
    land = ndimage.binary_opening(ndimage.binary_closing(land, iterations=2), iterations=3)
    return ((ndimage.distance_transform_edt(land) - ndimage.distance_transform_edt(~land)) / F).astype(np.float32)


def up(mask, k):
    return np.asarray(Image.fromarray(mask.astype(np.float32)).resize((mask.shape[1] * k, mask.shape[0] * k), Image.BILINEAR))


def fields(work):
    g, raw = bake.renderer(work), raw_map(work)
    rgb, a = raw[..., :3].astype(np.float32) / 255, raw[..., 3].astype(np.float32) / 255
    k = F // bake.PLANE_PX
    both = bake.lands(work, g)
    main, all_land = (up(x, k) > 0.5 for x in both)
    sea = np.zeros((bake.HEIGHT * bake.PLANE_PX, bake.WIDTH * bake.PLANE_PX), np.float32)      # the zones' own painted sea
    own = np.zeros(sea.shape, bool)
    for m in g["zones"]:
        if g["reveal"].get(m["art"]):
            mine = bake.lay(g["own_land"](m), *bake.units(m)) > 0.5
            if m["id"] in bake.SEA_IN_PIECES:            # (all of its map that isn't its land)
                whole = bake.lay(np.ones((668, 1002), np.float32), *bake.units(m)) > 0.5
                mine = whole & both[1]
                sea = np.maximum(sea, whole & ~ndimage.binary_dilation(mine, iterations=2))
            else:
                sea = np.maximum(sea, bake.lay(g["zone_sea_found"](m), *bake.units(m)))
            own |= mine
    sea = up(ndimage.gaussian_filter(np.where(own, 0, sea), 0.8), k)
    painted = (a > 0.6) & (sea < 0.3)                    # what the zones paint past their own land: mountains, beaches
    land = ndimage.binary_opening(main | all_land | painted, iterations=2) & (sea < 0.5)
    paper = no_land(rgb, land, main | all_land)
    land &= ~paper
    sea = np.maximum(sea, ndimage.gaussian_filter(ndimage.binary_dilation(paper, iterations=3).astype(np.float32), 0.8))
    print("paper taken for land: %d places" % ndimage.label(paper)[1], flush=True)
    away = crooked(ndimage.binary_fill_holes(land))
    bare = raw_map(work, "bare", bake.PX // 2)[..., :3].astype(np.float32) / 255
    same = ndimage.gaussian_filter(np.abs(rgb - bare).mean(2), 2) < 0.03       # (as it is before anyone's been there)
    tone = ndimage.gaussian_filter(rgb, (6, 6, 0))
    dry = (tone[..., 0] - tone[..., 2]) / np.maximum(tone[..., 0], 0.02) > 0.42                  # (no lake or bay)
    empty = empty_paper(rgb, same & dry & (a > 0.5) & (sea < 0.02) & (away > 1))
    print("blank parchment: %.0f square units" % (empty.sum() / F / F), flush=True)
    seen = (a > 0.95) & (sea < 0.02) & ~ndimage.binary_dilation(empty, iterations=F)
    seen &= np.load(os.path.join(work, "holes.npy"))[0] < 0.02              # (banners.py's: not a banner's colour)
    seen &= ~scenery.ponds(rgb, F)                       # (nor a pond's)
    colours = scenery.spread(rgb, seen & land, 2.5 * F)
    from_zone = ndimage.distance_transform_edt(~seen) / F
    w = np.exp(-from_zone / NEARBY)[..., None].astype(np.float32)
    colours = colours * w + PARCHMENT * (1 - w)
    own_sea = scenery.spread(rgb, (a > 0.3) & (sea > 0.6), 4 * F)
    np.savez(os.path.join(work, "fields.npz"), raw=raw, away=away, empty=np.round(np.clip(ndimage.gaussian_filter(empty.astype(np.float32), 0.8 * F), 0, 1) * 255).astype(np.uint8), sea=(sea * 255).astype(np.uint8),
             land=np.round(np.clip(colours, 0, 1) * 255).astype(np.uint8), own_sea=np.round(np.clip(own_sea, 0, 1) * 255).astype(np.uint8))


def meadow(land, raw, hole):
    """land's colours (uint8) with what's painted over and under it carried on into where a banner on open ground was
    (hole, 0..1), each to its middle: grass and mountains as they are there, not one flat colour"""
    lab, n = ndimage.label(hole > 0.01)
    out = land.copy()
    for i, (down, across) in enumerate(ndimage.find_objects(lab)):              # (one at a time: a column can cross two cities)
        for x in range(across.start, across.stop):
            ys = down.start + np.flatnonzero(lab[down, x] == i + 1)
            top, end = ys[0] - 1, ys[-1] + 1
            y = np.arange(top + 1, end, dtype=np.float32)
            w = smooth(y, *(top + (end - top) * np.array((0.3, 0.7))))[:, None]
            over, under = (raw[np.clip(at, 0, len(land) - 1).astype(int), x] for at in (2 * top - y, 2 * end - y))
            there = np.minimum(over[:, 3:], under[:, 3:]) > 250                                         # (nothing painted: no colour)
            out[top + 1:end, x] = np.where(there, np.round(over[:, :3] * (1 - w) + under[:, :3] * w), out[top + 1:end, x])
    return out


def pieces(need):
    """the parts of a map (bool, F px a unit) mountains are needed in, apart enough to be woven on their own: (slices, mask)"""
    lab, n = ndimage.label(ndimage.binary_dilation(need, iterations=4 * F))
    return [(s, lab[s] == i + 1) for i, s in enumerate(ndimage.find_objects(lab))]


def weave(work, box, seed):
    """one part's mountains, saved in the work folder"""
    g = bake.renderer(work)
    zones = {m["id"]: m for m in g["zones"]}
    px = {i: 1002 / (bake.units(zones[i])[2] - bake.units(zones[i])[0]) for i in scenery.RANGES}
    sources = scenery.ranges(lambda i: g["drawn_art"](zones[i]), bake.PX, px)
    want = np.load(os.path.join(work, "want.npy"), mmap_mode="r")[box]
    k = bake.PX // F
    got = scenery.quilt(np.kron(want, np.ones((k, k), bool)), sources, seed)
    y, x = box[0].start * k, box[1].start * k
    sheet = np.lib.format.open_memmap(os.path.join(work, "mountains.npy"), mode="r+")
    part = sheet[y:y + got.shape[0], x:x + got.shape[1]]
    mine = np.kron(want, np.ones((k, k), bool))
    part[mine] = np.clip(np.round(got * QUILT), 0, 255).astype(np.uint8)[mine]
    sheet.flush()
    return int(mine.sum())


def mountains(work, workers=8):
    d = np.load(os.path.join(work, "fields.npz"))
    with np.load(os.path.join(work, "made.npz")) as m:
        away = np.maximum(d["away"], m["away"])          # (to the coast as it's drawn)
    need = (away > -1) & ((d["raw"][..., 3] < 252) | (d["empty"] > 2) | (np.load(os.path.join(work, "holes.npy"))[1] > 0.05)
                                 | (ndimage.maximum_filter(inland(d["away"].shape), 2 * F) > 0))
    need = ndimage.binary_opening(need, iterations=2)
    grown = ndimage.binary_dilation(need, iterations=F)
    np.save(os.path.join(work, "want.npy"), grown)
    k = bake.PX // F
    sheet = np.lib.format.open_memmap(os.path.join(work, "mountains.npy"), mode="w+", dtype=np.uint8, shape=(grown.shape[0] * k, grown.shape[1] * k))
    sheet[:] = QUILT
    sheet.flush()
    boxes = [s for s, _ in pieces(grown)]
    boxes.sort(key=lambda s: -(s[0].stop - s[0].start) * (s[1].stop - s[1].start))
    with concurrent.futures.ProcessPoolExecutor(workers) as pool:
        for n, job in enumerate(concurrent.futures.as_completed([pool.submit(weave, work, b, i + 1) for i, b in enumerate(boxes)]), 1):
            job.result()
    print("mountains: %d parts" % len(boxes), flush=True)


def outlined(outline, shape):
    """the plane's squares inside an outline in units"""
    picture = Image.new("L", (shape[1], shape[0]))
    ImageDraw.Draw(picture).polygon([(x * F, y * F) for x, y in outline], fill=1)
    return np.asarray(picture) > 0


def smooth(x, lo, hi):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def covered(away, hide, bay=0):
    """how much of each spot isn't for the terrain, from made.py's: the sea, but for its bays, and ground the game never finished"""
    return np.maximum(smooth(-away, -0.3, 0.5) * (1 - np.float32(bay) / 255), hide / 255).astype(np.float32)


def matched(rgb, paint, terrain, off):
    """painted ground in the colours of the terrain round it. paint: its own colours there, blurred; terrain: those of
    the terrain, carried on; off: units from any terrain, over which it goes back to its own"""
    much = np.exp(-off / FADE)[..., None]
    light = np.array((0.3, 0.59, 0.11), np.float32)
    strokes = np.clip((rgb @ light) / np.maximum(paint @ light, 0.04), 0.35, 1.45)[..., None]
    return rgb * (1 - much) + terrain * strokes * much


class Ground:
    """the map's ground and sea, painted for any grid of spots"""

    def __init__(self, work):
        d = np.load(os.path.join(work, "fields.npz"))
        self.painted, self.land, self.empty = d["away"], d["land"], d["empty"]
        self.sea_there = d["own_sea"]
        self.own_sea = d["own_sea"] @ np.array((0.3, 0.59, 0.11), np.float32)
        shape = bake.HEIGHT, bake.WIDTH
        self.high, self.lit = noise(shape, 16, 21).astype(np.float32), noise(shape, 26, 22).astype(np.float32)
        self.water = np.load(os.path.join(work, "water.npy"))        # (world.py's: the open sea's colour, 1 px a unit)
        self.mottle = np.asarray(Image.open(os.path.join(work, "sea.png")).convert("RGB")).astype(np.float32) / 255
        self.mottle /= self.mottle.mean((0, 1))
        with np.load(os.path.join(work, "made.npz")) as m:            # (made.py's: the land as the game's terrain has it)
            self.away, self.hide, self.terrain, self.paint, self.off, self.bay = (m[n] for n in ("away", "hide", "terrain", "paint", "off", "bay"))
        # one coast at every zoom, the terrain's: what the zones paint past it is sea
        bay = self.bay.astype(np.float32) / 255
        self.sea = np.round(np.maximum(d["sea"] / np.float32(255), smooth(-self.away, -0.1, 0.5)) * (1 - bay) * 255).astype(np.uint8)
        kept = bay.copy()
        l, t, r, b = (v * F for v in HARBOUR)
        kept[t:b, l:r] = 0
        gone = past_the_coast(d["raw"], d["sea"] / np.float32(255), -self.away) * (1 - kept)
        for l, t, r, b in ((round(v * F) for v in box) for box in SEAMS):
            gone[t:b, l:r] = 1
        gone = np.maximum(gone, ndimage.gaussian_filter(inland(gone.shape) * (self.away > 0.3).astype(np.float32), 0.35 * F))
        self.names = np.zeros(gone.shape, np.float32)
        for l, t, r, b in ((round(v * F) for v in box) for box in NAMES):
            self.names[t:b, l:r] = 1
        self.names = ndimage.gaussian_filter(self.names, 0.8)
        gone *= 1 - self.names
        self.empty = np.maximum(self.empty, np.round(np.clip(gone, 0, 1) * 255).astype(np.uint8))
        self.show = ndimage.maximum_filter(np.maximum(self.painted, self.away) > 0, size=24 * F)     # (where close up differs)
        self.sheet = np.load(os.path.join(work, "mountains.npy"), mmap_mode="r")
        with np.load(os.path.join(work, "hyjal.npz")) as m:            # (hyjal.py's: a map of it, there)
            self.own, self.own_at = m["art"], m["at"]
        self.holes, wooded = np.load(os.path.join(work, "holes.npy")).astype(np.float32)          # (banners.py's)
        self.land = meadow(self.land, d["raw"], self.holes * (wooded < 0.02))
        with np.load(os.path.join(work, "north.npz")) as d:
            self.north, self.north_at = d["art"], d["at"]
        self.waves = np.asarray(Image.open(WAVE_FILE).convert("RGBA"))[..., 3].astype(np.float32) / 255

    @staticmethod
    def _at(field, xs, ys, k, scale=1.0):
        at = np.meshgrid(ys * k - 0.5, xs * k - 0.5, indexing="ij")
        if field.ndim == 2:
            return ndimage.map_coordinates(field, at, order=1, mode="nearest", output=np.float32) * scale
        return np.dstack([ndimage.map_coordinates(field[..., c], at, order=1, mode="nearest", output=np.float32) for c in range(field.shape[2])]) * scale

    @staticmethod
    def _tiled(picture, xs, ys, w, h, shift=0.0):
        """a repeating picture, w x h units a time"""
        at = np.meshgrid((ys / h + shift * 1.6) * picture.shape[0] - 0.5, (xs / w + shift) * picture.shape[1] - 0.5, indexing="ij")
        planes = picture[..., None] if picture.ndim == 2 else picture
        got = np.dstack([ndimage.map_coordinates(planes[..., c], at, order=1, mode="grid-wrap", output=np.float32) for c in range(planes.shape[2])])
        return got[..., 0] if picture.ndim == 2 else got

    def open_sea(self, xs, ys):
        paper = self._tiled(self.mottle, xs, ys, 21, 21) * self._tiled(self.mottle, xs, ys, 55, 55, 0.37)
        return self._at(self.water, xs, ys, 1) * paper

    def coast(self, xs, ys, water):
        """the sea off a coast: pale at the edge, a thin line round that, then waves dying out"""
        off = -self._at(self.away, xs, ys, F)
        w = (1 - smooth(off, 0.45, 1.15))[..., None] * 0.42
        water = water * (1 - w) + SHALLOWS * w
        waves = self._tiled(self.waves, xs, ys, *HATCH) * smooth(off, 1.0, HATCH_TO[0]) * (1 - smooth(off, 3, HATCH_TO[1])) * 0.55
        line = np.exp(-((off - 1.2) / 0.11) ** 2) * 0.4
        for a in (waves, line):
            water = water * (1 - a[..., None]) + WAVES * a[..., None]
        return water, off

    def mountains(self, xs, ys):
        """the painted ranges, as how much lighter or darker they make the ground"""
        ix = np.clip((xs * bake.PX).astype(int), 0, self.sheet.shape[1] - 1)
        iy = np.clip((ys * bake.PX).astype(int), 0, self.sheet.shape[0] - 1)
        strokes = self.sheet[iy[:, None], ix].astype(np.float32) / QUILT
        rise = 1.3 + 0.35 * np.clip(self._at(self.high, xs, ys, 1), -1.4, 1)            # (not one even carpet: high ranges and low ones)
        strokes = np.maximum(strokes, 0.05) ** rise * (1 + 0.07 * np.clip(self._at(self.lit, xs, ys, 1), -1.5, 1.5))
        return np.maximum(strokes, 0.05)[..., None] ** np.array((0.95, 1.05, 1.25), np.float32)

    def hyjal(self, xs, ys):
        """Hyjal's map (rgba, 0..1), clear off it"""
        left, top = self.own_at
        at = np.meshgrid((ys - top) * bake.PX - 0.5, (xs - left) * bake.PX - 0.5, indexing="ij")
        if at[0][-1, 0] < 0 or at[1][0, -1] < 0 or at[0][0, 0] > self.own.shape[0] or at[1][0, 0] > self.own.shape[1]:
            return np.zeros((len(ys), len(xs), 4), np.float32)
        return np.dstack([ndimage.map_coordinates(self.own[..., c], at, order=1, mode="constant", output=np.float32) for c in range(4)]) / 255

    def draw(self, xs, ys, over=None, holes=True):
        """the picture at the spots xs, ys (units), (h, w, 4) 0..1: opaque on land, and off it as far as the waves
        go. over: the zones' own art there (uint8 RGBA); holes: without its cities' banners"""
        water = self.open_sea(xs, ys)
        near, off = self.coast(xs, ys, water)
        land = self._at(self.land, xs, ys, F, 1 / 255) * self.mountains(xs, ys)
        edge = np.exp(np.minimum(off, 0) / 0.7)[..., None] * 0.45                      # (darker toward its shore)
        land = land * (1 - edge) + INK * edge
        line = np.exp(-(off / 0.16) ** 2)[..., None] * 0.85
        there = smooth(-off, -0.08, 0.08)[..., None]
        rgb = near * (1 - there) + land * there
        rgb = rgb * (1 - line) + INK * line
        alpha = 1 - smooth(off, HATCH_TO[1] - 3, HATCH_TO[1])
        if over is not None:
            top, a = over[..., :3].astype(np.float32) / 255, over[..., 3:].astype(np.float32) / 255
            sea = self._at(self.sea, xs, ys, F, 1 / 255)[..., None]
            a = a * (1 - self._at(self.empty, xs, ys, F, 1 / 255)[..., None])          # (blank parchment gives way to mountains)
            theirs = np.maximum(self._at(self.own_sea, xs, ys, F, 1 / 255), 0.06)
            waves = np.clip((top @ np.array((0.3, 0.59, 0.11), np.float32)) / theirs, 0.05, 1.5)[..., None]
            waves = waves ** np.array((0.85, 1, 1.15), np.float32) * self._at(self.water, xs, ys, 1)
            names = self._at(self.names, xs, ys, F)[..., None]
            if names.any():                              # (a name keeps its colours, on the sea's as it is here)
                lit = np.clip(top / np.maximum(self._at(self.sea_there, xs, ys, F, 1 / 255), 0.06), 0, 1.6) * self._at(self.water, xs, ys, 1)
                waves = waves * (1 - names) + lit * names
            open_ = np.minimum(off, -self._at(self.painted, xs, ys, F))
            out = smooth(open_, 5, 9)[..., None] * (1 - names)                                    # (no stray patches of its waves out at sea)
            top = top * (1 - sea) + (waves * (1 - out) + water * out) * sea
            if holes:
                a = a * (1 - self._at(self.holes, xs, ys, F)[..., None])
            rgb = rgb * (1 - a) + top * a
            alpha = np.maximum(alpha, a[..., 0])
        own = self.hyjal(xs, ys)
        rgb = rgb * (1 - own[..., 3:]) + own[..., :3] * own[..., 3:]
        return np.dstack([np.clip(rgb, 0, 1), alpha]).astype(np.float32)

    def shore(self, xs, ys, drawn):
        """what goes over the terrain, close up: the sea from the coast as the terrain has it, and mountains, in the
        terrain's colours, over what the game never finished; and how much of it shows (0..1). drawn: draw()'s there"""
        water = self.open_sea(xs, ys)
        drawn = water * (1 - drawn[..., 3:]) + drawn[..., :3] * drawn[..., 3:]
        near, off = self.coast(xs, ys, water)
        terrain, paint = (self._at(v, xs, ys, F, 1 / 255) for v in (self.terrain, self.paint))
        put = np.zeros((*drawn.shape[:2], 1), np.float32)
        for left, top, right, bottom, *south in WORDS:
            word = np.outer(smooth(-np.abs(ys - (top + bottom) / 2), -(bottom - top) / 2 - 0.6, -(bottom - top) / 2),
                            smooth(-np.abs(xs - (left + right) / 2), -(right - left) / 2 - 0.6, -(right - left) / 2)).astype(np.float32)[..., None]
            if word.any():
                put = np.maximum(put, word)
                drawn = drawn * (1 - word) + paint * self.mountains(xs, ys + (south[0] if south else RANGE)) * word
        land = matched(drawn, paint, terrain, self._at(self.off, xs, ys, F))
        beach = self._at(self.sea, xs, ys, F, 1 / 255)[..., None] * (1 - put)            # (the zones paint sea there)
        land = land * (1 - beach) + terrain * beach
        edge = np.exp(np.minimum(off, 0) / 0.5)[..., None] * 0.35
        land = land * (1 - edge) + INK * edge
        there = smooth(-off, -0.08, 0.08)[..., None]
        line = np.exp(-(off / 0.13) ** 2)[..., None] * 0.7
        rgb = near * (1 - there) + land * there
        rgb = rgb * (1 - line) + INK * line
        cover = np.maximum(smooth(off, -0.3, 0.5) * (1 - self._at(self.bay, xs, ys, F, 1 / 255)), self._at(self.hide, xs, ys, F, 1 / 255))
        return np.clip(rgb, 0, 1).astype(np.float32), cover

    def far_sea(self, xs, ys):
        """the sea far from any zone, and Northrend as its own map has it (its zones aren't on this one yet)"""
        rgb = self.open_sea(xs, ys)
        left, top, wide, high = self.north_at
        at = np.meshgrid((ys - top) / high * self.north.shape[0] - 0.5, (xs - left) / wide * self.north.shape[1] - 0.5, indexing="ij")
        put = np.dstack([ndimage.map_coordinates(self.north[..., c], at, order=1, mode="constant", output=np.float32) for c in range(4)])
        return rgb * (1 - put[..., 3:]) + put[..., :3] * put[..., 3:]


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[2] not in ("fields", "mountains"):
        raise SystemExit(__doc__)
    {"fields": fields, "mountains": mountains}[sys.argv[2]](os.path.abspath(sys.argv[1]))
