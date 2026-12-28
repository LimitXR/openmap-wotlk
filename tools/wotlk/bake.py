"""The addon's images of the stitched map, from what extract.py and run_upstream.py left in the work folder.

    python tools/wotlk/bake.py <work folder> tiles|far|sea|fog|cities|owner|all [--only 23_14,24_14]

    tiles    Media/Tiles/<i>_<j>.blp: the zones as upstream's render.py joins them, blank paper where land
             has no zone; the open sea is clear. 16 px a unit, 31.875 units each (Data/Tiles.lua)
    far      Media/Far: the same at 4 px a unit, for zoomed out views
    sea      Media/Sea.blp: the open sea, repeating, under both
    fog      Media/Fog/<zone>_<n>.blp: each explored-area piece's darkness (Data/Fog.lua)
    cities   Media/Cities/<city>_<n>.blp: the city maps, round, their paper frame left out (Data/Cities.lua)
    owner    Data/Owner.lua: whose land each 2 x 2 units is

--only bakes just those near tiles, over the set there is. A set is replaced once the new one is whole.
"""
import concurrent.futures
import contextlib
import math
import os
import re
import shutil
import sys
import types

import numpy as np
from PIL import Image
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import extract  # noqa: E402
import run_upstream  # noqa: E402

sys.path.insert(0, os.path.join(run_upstream.REPO, "tools", "map-textures"))
import blp  # noqa: E402

ADDON = os.path.join(run_upstream.REPO, "wotlk", "OpenMap")
MEDIA, DATA = os.path.join(ADDON, "Media"), os.path.join(ADDON, "Data")
WIDTH, HEIGHT = extract.WIDTH, extract.HEIGHT
PX, TILE, STEP = 16, 512, 510           # near: px a unit, px a tile, px from one to the next (2 shared)
SIZE = STEP / PX
COLS, ROWS = math.ceil(WIDTH / SIZE), math.ceil(HEIGHT / SIZE)
SHRINK = 4                              # far tiles' px are this many near ones
OWNER_STEP, OWNER_REACH = 2, 24         # units: a square of Owner.lua, and how far past its own land a zone's goes
SEA_FROM, SEA_BOX = "Stranglethorn Vale", (400, 580, 630, 810)  # a clean stretch of its sea (rows, columns)
SEA_CUT, SEA_PX = 148, 256              # how much of it repeats, and the texture's size
SEA_STRENGTH = 0.55                     # its mottling's: any more and the repeat shows, zoomed out
PLANE_PX = 2                            # px a unit what covers the whole map is worked out at
UNDER_LAND = 3                          # units inside the coast from where paper lies under the zones
PAST_LAND = 6                           # units past the land the shades follow what's painted
SEA_IN_PIECES = {1957}                  # (Quel'Danas: its pieces are whole squares, sea and all)
WORKERS = 4                             # (each keeps the art of the zones it draws: about 1 GB)


# ---------------------------------------------------------------- pixels

def over(top, under):
    """top drawn over under (uint8 RGBA)"""
    t, u = top.astype(np.float32) / 255, under.astype(np.float32) / 255
    ta, ua = t[..., 3:4], u[..., 3:4] * (1 - t[..., 3:4])
    a = ta + ua
    rgb = (t[..., :3] * ta + u[..., :3] * ua) / np.maximum(a, 1e-6)
    return np.round(np.dstack([np.where(a > 0, rgb, t[..., :3]), a]) * 255).astype(np.uint8)


def far_tile(i, j, near):
    """far tile (i, j) from near(i, j) (uint8 RGBA, or None): each pixel the mean of its 4 x 4; None if clear"""
    side = TILE * SHRINK
    x0, y0 = i * STEP * SHRINK - SHRINK, j * STEP * SHRINK - SHRINK     # (near pixels, over the whole map)
    big, found = np.zeros((side, side, 4), np.float32), False
    for tj in range(y0 // STEP, (y0 + side - 1) // STEP + 1):
        for ti in range(x0 // STEP, (x0 + side - 1) // STEP + 1):
            if (tile := near(ti, tj)) is None:
                continue
            found = True
            tx, ty = ti * STEP - x0, tj * STEP - y0
            left, top, right, bottom = max(0, tx), max(0, ty), min(side, tx + STEP), min(side, ty + STEP)
            big[top:bottom, left:right] = tile[top - ty + 1:bottom - ty + 1, left - tx + 1:right - tx + 1]
    if not found:
        return None
    big[..., :3] *= big[..., 3:4] / 255
    small = big.reshape(TILE, SHRINK, TILE, SHRINK, 4).mean((1, 3))
    small[..., :3] /= np.maximum(small[..., 3:4] / 255, 1e-6)
    return filled(small) if small[..., 3].max() >= 1 else None


def filled(rgba):
    """clear pixels take the nearest seen colour, so filtering at soft edges doesn't darken them"""
    seen = rgba[..., 3] >= 1
    if not seen.all():
        rgba = rgba.copy()
        rgba[..., :3] = rgba[..., :3][tuple(ndimage.distance_transform_edt(~seen, return_indices=True)[1])]
    return np.round(np.clip(rgba, 0, 255)).astype(np.uint8)


def sea_tile(patch, colour, size, strength=1.0):
    """a stretch of painted sea (0..1) made to repeat: its fine mottling only, in one even colour"""
    fade = patch.shape[0] - size
    detail = patch - ndimage.gaussian_filter(patch, (24, 24, 0), mode="reflect")
    limit = 2.2 * detail.std()
    detail = np.clip(detail, -limit, limit)              # (an odd ink spot would show the repeat)
    w = np.linspace(0, 1, fade + 2)[1:-1].reshape(-1, 1, 1)
    for _ in range(2):                                   # its last rows crossfaded into its first; then the columns
        detail[:fade] = (detail[size:] * (1 - w) + detail[:fade] * w) / np.sqrt(w ** 2 + (1 - w) ** 2)
        detail = detail[:size].transpose(1, 0, 2).copy()
    detail = (detail - detail.mean((0, 1))) * strength
    rgb = np.clip(np.asarray(colour, np.float32) + detail, 0, 1)
    return np.round(np.dstack([rgb, np.ones((size, size))]) * 255).astype(np.uint8)


def border_shades(through, land, near, shade):
    """what each zone's border shade must be for all the land to come to one darkness. through: the light
    all the zones' pieces let past (0..1); land: where it's land; near: zone -> its say in each spot"""
    extra = 1 - np.clip((1 - shade * land) / np.maximum(through, 1e-3), 0, 1)
    total = np.maximum(sum(near.values()), 1e-6)
    return {i: 1 - (1 - extra) ** (w / total) for i, w in near.items()}


def pack_rows(grid):
    """each row as "count:zone" runs; an empty one as nothing"""
    out = []
    for row in grid:
        ends = np.flatnonzero(np.diff(row, append=-1)) + 1
        runs = ("%d:%d" % (n, row[e - 1]) for n, e in zip(np.diff(ends, prepend=0), ends))
        out.append(" ".join(runs) if row.any() else "")
    return out


def unpack_rows(rows, width):
    out = np.zeros((len(rows), width), int)
    for line, row in zip(out, rows):
        at = 0
        for run in row.split():
            n, zone = map(int, run.split(":"))
            line[at:at + n] = zone
            at += n
    return out


# ---------------------------------------------------------------- files

@contextlib.contextmanager
def new_set(final):
    """an empty folder that takes final's place once it's whole; if it's cut short, final stays"""
    temp, old = final + ".new", final + ".old"
    for d in (temp, old):
        if os.path.isdir(d):
            shutil.rmtree(d)
    os.makedirs(temp)
    try:
        yield temp
    except BaseException:
        shutil.rmtree(temp)
        raise
    if os.path.isdir(final):
        os.rename(final, old)
    os.rename(temp, final)
    if os.path.isdir(old):
        shutil.rmtree(old)


def write_lua(name, text):
    os.makedirs(DATA, exist_ok=True)
    with open(os.path.join(DATA, name + ".lua"), "w", encoding="utf-8", newline="\n") as f:
        f.write("-- Generated by tools/wotlk/bake.py; regenerate rather than edit.\n" + text)


def reader(folder):
    """tile (i, j) of a folder of plain copies, or None"""
    def read(i, j):
        path = os.path.join(folder, "%d_%d.png" % (i, j))
        return np.asarray(Image.open(path)) if os.path.exists(path) else None
    return read


# ---------------------------------------------------------------- upstream's renderer

def renderer(work):
    """render.py's own functions and tables (the work folder's copy), as its other tools take them"""
    work = os.path.abspath(work)
    home = os.path.join(work, "upstream")
    path = os.path.join(home, "tools", "map-preview", "render.py")
    sys.modules.pop("clients", None)
    sys.path.insert(0, os.path.join(home, "tools"))
    argv, sys.argv = sys.argv, [path, os.path.join(work, "db2"), os.path.join(work, "cache"), os.path.join(work, "preview")]
    try:
        with open(path, encoding="utf-8") as f:
            source = f.read()
        g = {"__name__": "render", "__file__": path}
        exec(compile(source[:source.index("views = sys.argv[4:]")], path, "exec"), g)
    finally:
        sys.argv = argv

    def missing(*_, **__):
        raise RuntimeError("a texture isn't in the work folder's cache")
    g["urllib"].request.urlopen = missing
    return g


def lay(img, *rect):
    """an image (0..1) stretched over a rectangle (units: left, top, right, bottom) of the whole map, at PLANE_PX"""
    x0, y0, x1, y1 = (int(round(v * PLANE_PX)) for v in rect)
    a = np.asarray(Image.fromarray(img.astype(np.float32)).resize((x1 - x0, y1 - y0), Image.BILINEAR))
    out = np.zeros((HEIGHT * PLANE_PX, WIDTH * PLANE_PX), np.float32)
    left, top, right, bottom = max(0, x0), max(0, y0), min(out.shape[1], x1), min(out.shape[0], y1)
    out[top:bottom, left:right] = a[top - y0:bottom - y0, left - x0:right - x0]
    return out


def units(m):
    l, r, t, b = m["rect"]
    return l * WIDTH, t * HEIGHT, r * WIDTH, b * HEIGHT


def lands(work, g=None, fresh=False):
    """where there's land, lakes and all (the whole map, at PLANE_PX): what the continents' maps have, and
    that with what only zones' maps do (Quel'Danas, some coasts). Kept in the work folder, as it takes a while"""
    path = os.path.join(work, "lands.npy")
    if os.path.exists(path) and not fresh:
        return np.load(path)
    g = g or renderer(work)
    main = np.maximum.reduce([lay(g["field_img"](m)[..., 3], *units(m)) for m in g["maps"] if m["kind"] == 2]) > 0.5
    sea, own = np.zeros(main.shape, bool), np.zeros(main.shape, bool)
    for m in g["zones"]:
        if g["reveal"].get(m["art"]):
            open_sea = lay(g["zone_sea_found"](m), *units(m)) >= 0.3
            mine = lay(g["own_land"](m), *units(m)) > 0.5
            if m["id"] in SEA_IN_PIECES:            # (without the strips of its square no sea was found in)
                mine = ndimage.binary_opening(mine & ~open_sea, iterations=5)
            sea, own = sea | open_sea, own | mine
    both = np.stack([ndimage.binary_fill_holes(land & ~sea) for land in (main, main | own)])
    np.save(path, both)
    return both


def paper_layer(work, g):
    """draws the gaps' blank paper for the pixels at xs, ys (units)"""
    land = []
    for m in g["maps"]:
        tiles = g["gap_tiles"](m["id"]) if m["kind"] == 2 else None
        if tiles:
            w, h = max(c for c, _ in tiles) + 1, max(r for _, r in tiles) + 1
            sheet = np.zeros((h * 256, w * 256), np.float32)
            for (c, r), a in tiles.items():
                sheet[r * 256:r * 256 + 256, c * 256:c * 256 + 256] = a
            land.append((m["rect"][0] * WIDTH, m["rect"][2] * HEIGHT, sheet))
    # and under the zones too, well inside the coast: their art is a touch see-through where their edges meet
    inland = np.clip(ndimage.distance_transform_edt(lands(work)[0]) / PLANE_PX - UNDER_LAND, 0, 1).astype(np.float32)
    paper = np.asarray(Image.open(os.path.join(g["TEXDIR"], "MapPaper.tga")).convert("RGB")).astype(np.float32)
    scale, per = 256 / g["GAP_TILE"], 256 / g["paper_world"]()

    def draw(xs, ys):
        at = np.meshgrid(ys * PLANE_PX - 0.5, xs * PLANE_PX - 0.5, indexing="ij")
        alpha = ndimage.map_coordinates(inland, at, order=1, mode="constant")
        for left, top, sheet in land:
            at = np.meshgrid((ys - top) * scale - 0.5, (xs - left) * scale - 0.5, indexing="ij")
            alpha = np.maximum(alpha, ndimage.map_coordinates(sheet, at, order=1, mode="constant"))
        at = np.meshgrid(ys * per - 0.5, xs * per - 0.5, indexing="ij")
        rgb = [ndimage.map_coordinates(paper[..., c], at, order=1, mode="grid-wrap") for c in range(3)]
        return np.round(np.dstack(rgb + [alpha * 255])).astype(np.uint8)
    return draw


def bake_near(work, keep, folder):
    """one worker's near tiles: into folder as .blp, and as they are into <work>/near for the far ones"""
    g, made = renderer(work), {}
    catch = types.ModuleType("blp")                      # (bake_tiles hands its tiles here, not to files)
    catch.write = lambda path, rgba: made.__setitem__(os.path.basename(path)[:-4], rgba)
    sys.modules["blp"] = catch
    scratch = os.path.join(work, "near", "scratch_%d" % os.getpid())
    with open(os.devnull, "w") as null, contextlib.redirect_stdout(null):
        g["bake_tiles"](PX, scratch, {tuple(k) for k in keep})
    os.rmdir(scratch)
    paper, done = paper_layer(work, g), []
    at = (np.arange(TILE) + 0.5 - 1) / PX
    for i, j in keep:
        rgba, under = made.pop("%d_%d" % (i, j), None), paper(i * SIZE + at, j * SIZE + at)
        rgba = under if rgba is None else over(rgba, under)
        raw = os.path.join(work, "near", "%d_%d.png" % (i, j))
        if not rgba[..., 3].any():
            if os.path.exists(raw):
                os.remove(raw)
            continue
        rgba = filled(rgba)
        Image.fromarray(rgba).save(raw, compress_level=1)
        blp.write(os.path.join(folder, "%d_%d.blp" % (i, j)), rgba)
        done.append((i, j))
    return done


def bake_far(work, i, j, folder):
    tile = far_tile(i, j, reader(os.path.join(work, "near")))
    if tile is not None:
        blp.write(os.path.join(folder, "%d_%d.blp" % (i, j)), tile)
        Image.fromarray(tile).save(os.path.join(work, "far", "%d_%d.png" % (i, j)))


# ---------------------------------------------------------------- the steps

def tiles(work, only=None):
    os.makedirs(os.path.join(work, "near"), exist_ok=True)
    lands(work, fresh=not only)
    final = os.path.join(MEDIA, "Tiles")
    if only:
        os.makedirs(final, exist_ok=True)
        folder = contextlib.nullcontext(final)
    else:
        only, folder = [(i, j) for i in range(COLS) for j in range(ROWS)], new_set(final)
    size = math.ceil(len(only) / (WORKERS * 2))          # (by columns: neighbours share their zones' art)
    with folder as out, concurrent.futures.ProcessPoolExecutor(WORKERS, max_tasks_per_child=1) as pool:
        jobs = [pool.submit(bake_near, work, only[k:k + size], out) for k in range(0, len(only), size)]
        for n, job in enumerate(concurrent.futures.as_completed(jobs), 1):
            print("tiles: part %d of %d, %d drawn" % (n, len(jobs), len(job.result())), flush=True)


def far(work):
    copies = os.path.join(work, "far")
    shutil.rmtree(copies, ignore_errors=True)
    os.makedirs(copies)
    with new_set(os.path.join(MEDIA, "Far")) as out, concurrent.futures.ProcessPoolExecutor(WORKERS) as pool:
        jobs = [pool.submit(bake_far, work, i, j, out)
                for i in range(math.ceil(COLS / SHRINK)) for j in range(math.ceil(ROWS / SHRINK))]
        for job in jobs:
            job.result()

    def keys(folder):
        names = [n[:-4].split("_") for n in os.listdir(os.path.join(MEDIA, folder)) if n.endswith(".blp")]
        return ", ".join(str(k) for k in sorted(int(i) * 256 + int(j) for i, j in names))
    write_lua("Tiles", "-- The stitched map's tiles, Media/<Tiles or Far>/<i>_<j>.blp: px a unit, the units from one to the next, and\n"
              "-- the ones there are (i * 256 + j). Each is 512 px and shares its outermost with its neighbours: draw it\n"
              "-- from texture coordinate 1/512 to 511/512.\n\n"
              "local _, ns = ...\n\nns.Tiles = {\n\tnear = { px = %d, size = %s, list = { %s } },\n\tfar = { px = %d, size = %s, list = { %s } },\n}\n"
              % (PX, SIZE, keys("Tiles"), PX // SHRINK, SIZE * SHRINK, keys("Far")))


def sea(work):
    g = renderer(work)
    m = next(m for m in g["zones"] if m["name"] == SEA_FROM)
    y0, y1, x0, x1 = SEA_BOX
    patch = g["base"](m)[y0:y1, x0:x1, :3]
    tile = sea_tile(patch, g["SEA"], SEA_CUT, SEA_STRENGTH)
    wide = Image.fromarray(np.tile(tile, (3, 3, 1))).resize((SEA_PX * 3,) * 2, Image.LANCZOS)   # (so it still repeats)
    image = np.asarray(wide)[SEA_PX:SEA_PX * 2, SEA_PX:SEA_PX * 2]
    os.makedirs(MEDIA, exist_ok=True)
    blp.write(os.path.join(MEDIA, "Sea.blp"), image)
    Image.fromarray(image).save(os.path.join(work, "sea.png"))
    write_lua("Sea", "-- The open sea, Media/Sea.blp: how many units it covers before it repeats.\n\n"
              "local _, ns = ...\n\nns.SeaSize = %.2f\n" % (SEA_CUT * (m["rect"][1] - m["rect"][0])))


def zone_names():
    return {i: n for n, i in extract.listed()["placed"].items()}


def fog(work):
    names, lines, g = zone_names(), [], renderer(work)
    zones, land_there = {m["id"]: m for m in g["zones"]}, lands(work, g)[1]
    shape = land_there.shape
    coast = np.clip(1.5 - ndimage.distance_transform_edt(~land_there) / PLANE_PX / 4, 0, 1)     # (gone 6 units off it)

    # the painted land a little past that (mountains along a coast) is dark too
    painted = np.zeros((HEIGHT * PLANE_PX, WIDTH * PLANE_PX), bool)
    side, far_px = SIZE * SHRINK, PX // SHRINK
    for name in os.listdir(os.path.join(work, "far")):
        i, j = map(int, name[:-4].split("_"))
        solid = np.asarray(Image.open(os.path.join(work, "far", name)))[1:-1, 1:-1, 3] > 230
        ys, xs = (np.arange(n) for n in painted.shape)
        ty, tx = (((v + 0.5) / PLANE_PX - k * side) * far_px for v, k in ((ys, j), (xs, i)))
        iy, ix = (np.flatnonzero((t >= 0) & (t < STEP)) for t in (ty, tx))
        painted[np.ix_(iy, ix)] = solid[np.ix_(ty[iy].astype(int), tx[ix].astype(int))]
    for m in g["zones"]:
        if g["reveal"].get(m["art"]):
            painted &= lay(g["zone_sea_found"](m), *units(m)) < 0.3
    land_there = land_there | (painted & (ndimage.distance_transform_edt(~land_there) / PLANE_PX < PAST_LAND))

    def alpha(*path):
        return np.asarray(Image.open(os.path.join(work, "tex", *path)).convert("RGBA"))[..., 3].astype(np.float32) / 255

    with open(os.path.join(work, "data", "Fog.lua"), encoding="utf-8") as f:
        found = sorted((int(z), body) for z, body in re.findall(r"^\t\[(\d+)\] = \{ (.*) \},", f.read(), re.M))
    through, near, reach = np.ones(shape, np.float32), {}, g["BORDER_REACH"]
    with new_set(os.path.join(MEDIA, "Fog")) as out:
        for zone, body in found:
            name, entries, (x0, y0, x1, y1) = names[zone], [], units(zones[zone])
            kx, ky = (x1 - x0) / 1002, (y1 - y0) / 668
            for key, n, w, h, across, down in re.findall(r'\["([\d:]+)"\] = \{ (\d+), (\d+), (\d+), (\d+), (\d+) \}', body):
                source = "%d_%s.blp" % (zone, n)
                target, pw, ph, px, py = os.path.join(out, "%s_%s.blp" % (name, n)), *map(int, key.split(":"))
                place = x0 + px * kx, y0 + py * ky, x0 + (px + pw) * kx, y0 + (py + ph) * ky
                piece = alpha("MapFog", source)
                if zone in SEA_IN_PIECES:
                    part = [int(round(v * PLANE_PX)) for v in place]
                    shore = Image.fromarray(coast[part[1]:part[3], part[0]:part[2]].astype(np.float32)).resize((int(w), int(h)), Image.BILINEAR)
                    piece[:int(h), :int(w)] *= np.asarray(shore)
                    rgba = np.full((*piece.shape, 4), 255, np.uint8)
                    rgba[..., 3] = np.round(piece * 255)
                    blp.write(target, rgba)
                else:
                    shutil.copyfile(os.path.join(work, "tex", "MapFog", source), target)
                entries.append('["%s"] = { "%s_%s", %.4g, %.4g }' % (key, name, n, int(w) / int(across), int(h) / int(down)))
                through *= 1 - lay(piece[:int(h), :int(w)], *place)
            own = lay(alpha("MapZoneLand", "%d.tga" % zone), x0, y0, x1, y1)
            own += lay(alpha("MapZoneBorder", "%d.tga" % zone), x0 - reach, y0 - reach, x1 + reach, y1 + reach)
            if zone in SEA_IN_PIECES:
                own *= coast
            near[zone] = own
            lines.append((name, entries))
        # what's left of the land goes to the nearest zone
        ids = list(near)
        most = np.stack([near[i] for i in ids])
        have, best = most.max(0), most.argmax(0)
        best = best[tuple(ndimage.distance_transform_edt(have < 0.5, return_indices=True)[1])]
        for k, i in enumerate(ids):
            left_over = (land_there & (have < 0.95) & (best == k)).astype(np.float32)
            near[i] = np.maximum(near[i], ndimage.gaussian_filter(left_over, 1.5))
        land = np.maximum(np.minimum(sum(near.values()), 1), ndimage.gaussian_filter(land_there.astype(np.float32), 1))
        shades = border_shades(through, land, near, g["FOG_S"])
        for (zone, _), (name, entries) in zip(found, lines):
            ys, xs = np.nonzero(shades[zone] > 1 / 255)
            if not len(ys):                 # (its pieces leave nothing over: a shade of nothing, where it is)
                left, top, right, bottom = (int(v * PLANE_PX) for v in units(zones[zone]))
                ys, xs = np.array([top, bottom - 1]), np.array([left, right - 1])
            top, bottom, left, right = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
            small = Image.fromarray(shades[zone][top:bottom, left:right].astype(np.float32)).resize((128, 128), Image.BILINEAR)
            rgba = np.full((128, 128, 4), 255, np.uint8)
            rgba[..., 3] = np.round(np.asarray(small) * 255)
            blp.write(os.path.join(out, name + "_border.blp"), rgba)
            entries.insert(0, 'border = { "%s_border", %s }' % (name, ", ".join("%.2f" % (v / PLANE_PX) for v in (left, top, right, bottom))))
    write_lua("Fog", "-- Each explored-area piece's share of its zone's darkness: by zone and by the size and place\n"
              "-- GetMapOverlayInfo gives (\"w:h:x:y\", of 1002 x 668), its file in Media/Fog and how much of it is used,\n"
              "-- across and down. border: the rest of a zone's darkness, round its pieces, while none of them is explored:\n"
              "-- its file, and its left, top, right and bottom on the map.\n\nlocal _, ns = ...\n\nns.Fog = {\n"
              + "\n".join("\t%s = { %s }," % (n, ", ".join(e)) for n, e in lines) + "\n}\n")


def cities(work):
    g, names, lines = renderer(work), zone_names(), []
    with new_set(os.path.join(MEDIA, "Cities")) as out:
        for m in sorted((m for m in g["zones"] if not g["reveal"].get(m["art"])), key=lambda m: m["id"]):
            name, sheet = names[m["id"]], np.zeros((768, 1024, 4), np.uint8)
            sheet[:668, :1002] = np.round(np.dstack([g["base"](m)[..., :3], g["M_ROUND"]]) * 255).astype(np.uint8)
            for n in range(12):
                y, x = n // 4 * 256, n % 4 * 256
                blp.write(os.path.join(out, "%s_%d.blp" % (name, n + 1)), sheet[y:y + 256, x:x + 256])
            l, r, t, b = m["rect"]
            lines.append("\t%s = { %.2f, %.2f, %.2f, %.2f, cols = 4, rows = 3 }," % (name, l * WIDTH, t * HEIGHT, r * WIDTH, b * HEIGHT))
    write_lua("Cities", "-- The city maps, Media/Cities/<city>_<n>.blp (256 px, row by row): left, top, right and bottom on the map.\n"
              "-- The art is 1002 x 668 of their 1024 x 768.\n\nlocal _, ns = ...\n\nns.Cities = {\n" + "\n".join(lines) + "\n}\n")


def owner(work):
    g = renderer(work)
    w, h = math.ceil(WIDTH / OWNER_STEP), math.ceil(HEIGHT / OWNER_STEP)
    xs, ys = (np.arange(w) + 0.5) * OWNER_STEP, (np.arange(h) + 0.5) * OWNER_STEP
    best, grid, land = np.full((h, w), np.inf), np.zeros((h, w), int), np.zeros((h, w), bool)

    def squares(img, m):
        l, r, t, b = m["rect"]
        at = np.meshgrid((ys / HEIGHT - t) / (b - t) * 668 - 0.5, (xs / WIDTH - l) / (r - l) * 1002 - 0.5, indexing="ij")
        return ndimage.map_coordinates(img.astype(np.float32), at, order=1, mode="constant") > 0.5
    for m in g["maps"]:
        if m["kind"] == 2:
            land |= squares(g["field_img"](m)[..., 3], m)
    for m in g["zones"]:                # the zone it's deepest in, or, for land no zone has, the nearest
        own = squares(g["own_land"](m), m) if g["reveal"].get(m["art"]) else np.zeros((h, w), bool)
        if m["id"] in SEA_IN_PIECES:
            own &= lands(work, g)[1][1::4, 1::4][:h, :w]
            land |= own
        if own.any():
            away = (ndimage.distance_transform_edt(~own) - ndimage.distance_transform_edt(own)) * OWNER_STEP
            take = away < best
            best[take], grid[take] = away[take], m["id"]
    grid[(best > OWNER_REACH) | (~land & (best > 0))] = 0
    for m in g["zones"]:
        if not g["reveal"].get(m["art"]):
            grid[squares(g["M_ROUND"], m)] = m["id"]
    write_lua("Owner", "-- Whose land each `step` x `step` units of the map is, row by row from the top: runs of \"count:zone id\".\n"
              "-- 0 is the sea, as is a row with nothing.\n\nlocal _, ns = ...\n\nns.Owner = { step = %d, rows = {\n%s\n} }\n"
              % (OWNER_STEP, "\n".join('\t"%s",' % r for r in pack_rows(grid))))


STEPS = {"tiles": tiles, "far": far, "sea": sea, "fog": fog, "cities": cities, "owner": owner}


def main(args):
    if len(args) < 2 or args[1] not in (*STEPS, "all"):
        raise SystemExit(__doc__)
    work, step = os.path.abspath(args[0]), args[1]
    if "--only" in args:
        tiles(work, [tuple(map(int, t.split("_"))) for t in args[args.index("--only") + 1].split(",")])
        return
    for name, run in STEPS.items():
        if step in (name, "all"):
            run(work)
            print(name, "done", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
