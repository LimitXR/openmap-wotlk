"""The addon's images of the stitched map, from what extract.py and run_upstream.py left in the work folder.

    python tools/wotlk/bake.py <work folder> raw|sea|cities|fields|mountains|tiles|far|fog|owner|all [--only 23_14,24_14]

    raw        <work>/raw and <work>/bare: the zones as upstream's render.py joins them, nothing under them;
               explored, and as they are before anyone's been there
    sea        Media/Stain.blp: the open sea's mottling, repeating
    cities     Media/Cities/<city>_<n>.blp: the city maps, cut down to the city, and Media/Banners: the zones' name
               banners for them (banners.py, Data/Cities.lua)
    fields     where the land is, and its colours and the sea's (ground.py)
    mountains  the ranges where no zone's map goes (ground.py)
    tiles      Media/Tiles/<i>_<j>.blp: the zones on that ground, clear out at sea. 16 px a unit, 31.875 units
               each (Data/Tiles.lua). Media/Shore: what goes over the terrain, close up: the sea, and mountains
               where the game never finished its ground
    far        Media/Far: the same at 4 px a unit, the sea under it, for zoomed out views
    fog        Media/Fog/<zone>_<n>.blp: each explored-area piece's darkness, and Media/Bare: the zone's own blank
               map there (Data/Fog.lua)
    owner      Data/Owner.lua: whose land each 2 x 2 units is. After fields; then run made.py, and world.py after it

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
from PIL import Image, ImageDraw
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import extract  # noqa: E402
import run_upstream  # noqa: E402

sys.path.insert(0, os.path.join(run_upstream.UPSTREAM, "map-textures"))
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
FLAT_PX = 2                             # px a unit of the world's and the continents' maps (world.py)
BARE_PX = 8                             # px a unit of the zones' blank maps
SEA_IN_PIECES = {1957}                  # (Quel'Danas: its pieces are whole squares, sea and all)
# Gilneas, as Blizzard's maps paint it: the game has no land there past the hills behind the Greymane Wall (corners, units)
GONE = ((660, 285), (686.8, 289), (687, 296), (690, 298), (698, 300.2), (703, 298.5), (706, 292), (709, 289.5), (713.5, 293), (713.5, 340), (660, 340))
WORKERS = 4                             # (each keeps the art of the zones it draws: about 1 GB)


# ---------------------------------------------------------------- pixels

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


def gone(px):
    """where the maps paint land the game hasn't got (bool, the whole map at px a unit)"""
    out = Image.new("1", (int(WIDTH * px), int(HEIGHT * px)))
    ImageDraw.Draw(out).polygon([(x * px, y * px) for x, y in GONE], fill=1)
    return np.asarray(out)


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


def join_raw(work, keep, bare):
    """one worker's tiles of the zones alone, saved in the work folder"""
    g, made = renderer(work), {}
    if bare:                                             # (their maps with none of the explored areas' pieces)
        none = np.zeros((668, 1002, 4), np.float32)
        g["over"] = lambda m: none
    catch = types.ModuleType("blp")                      # (bake_tiles hands its tiles here, not to files)
    catch.write = lambda path, rgba: made.__setitem__(os.path.basename(path)[:-4], rgba)
    sys.modules["blp"] = catch
    folder = os.path.join(work, "bare" if bare else "raw")
    scratch = os.path.join(folder, "scratch_%d" % os.getpid())
    with open(os.devnull, "w") as null, contextlib.redirect_stdout(null):
        g["bake_tiles"](BARE_PX if bare else PX, scratch, {tuple(k) for k in keep})
    os.rmdir(scratch)
    for name, rgba in made.items():
        Image.fromarray(rgba).save(os.path.join(folder, name + ".png"), compress_level=1)
    return len(made)


_ground = None


def ground_of(work):
    """the ground (ground.py), read once a process"""
    global _ground
    if _ground is None:
        import ground
        _ground = ground.Ground(work)
    return _ground


def bake_near(work, i, j, tiles_out, shore_out):
    """a near tile, and what of it goes over the terrain; as it is into <work>/near too, for the far ones"""
    at = (np.arange(TILE) + 0.5 - 1) / PX
    name = "%d_%d" % (i, j)
    copy = os.path.join(work, "near", name + ".png")
    drawn = ground_of(work).draw(i * SIZE + at, j * SIZE + at, reader(os.path.join(work, "raw"))(i, j))
    rgba = np.round(drawn * 255).astype(np.uint8)
    if not rgba[..., 3].any():
        if os.path.exists(copy):
            os.remove(copy)
        return None
    rgba = filled(rgba)
    Image.fromarray(rgba).save(copy, compress_level=1)
    blp.write(os.path.join(tiles_out, name + ".blp"), rgba)
    k = 4                                                # (ground.py's fields' px a unit)
    if not ground_of(work).show[int(j * SIZE * k):int((j + 1) * SIZE * k), int(i * SIZE * k):int((i + 1) * SIZE * k)].any():
        return i, j, False                               # (out at sea)
    over, cover = ground_of(work).shore(i * SIZE + at, j * SIZE + at, drawn)
    if cover.max() < 0.03:
        return i, j, False                               # (all of it for the terrain)
    if cover.min() > 0.97:
        cover = np.ones_like(cover)
    shore = np.dstack([over * 255, cover * 255])
    blp.write(os.path.join(shore_out, name + ".blp"), filled(shore))
    return i, j, True


def bake_far(work, i, j, folder):
    """a far tile: the near ones made small, on the open sea. All of the map has them"""
    at = (np.arange(TILE) + 0.5 - 1) / (PX / SHRINK)
    xs, ys = i * SIZE * SHRINK + at, j * SIZE * SHRINK + at
    rgb, tile = ground_of(work).far_sea(xs, ys), far_tile(i, j, reader(os.path.join(work, "near")))
    if tile is not None:
        a = tile[..., 3:].astype(np.float32) / 255
        rgb = rgb * (1 - a) + tile[..., :3].astype(np.float32) / 255 * a
    rgba = np.round(np.dstack([np.clip(rgb, 0, 1), np.ones(rgb.shape[:2])]) * 255).astype(np.uint8)
    blp.write(os.path.join(folder, "%d_%d.blp" % (i, j)), rgba)
    Image.fromarray(rgba).save(os.path.join(work, "far", "%d_%d.png" % (i, j)))


# ---------------------------------------------------------------- the steps

def raw(work):
    for folder in ("raw", "bare"):
        shutil.rmtree(os.path.join(work, folder), ignore_errors=True)
        os.makedirs(os.path.join(work, folder))
    todo = []
    for bare, n in ((False, 1), (True, PX // BARE_PX)):
        some = [(i, j) for i in range(math.ceil(COLS / n)) for j in range(math.ceil(ROWS / n))]
        size = math.ceil(len(some) / (WORKERS * 2))      # (by columns: neighbours share their zones' art)
        todo += [(some[k:k + size], bare) for k in range(0, len(some), size)]
    with concurrent.futures.ProcessPoolExecutor(WORKERS, max_tasks_per_child=1) as pool:
        jobs = [pool.submit(join_raw, work, *t) for t in todo]
        for n, job in enumerate(concurrent.futures.as_completed(jobs), 1):
            print("raw: part %d of %d, %d drawn" % (n, len(jobs), job.result()), flush=True)
    import mend
    mend.run(work)


def fields(work):
    import ground
    lands(work, fresh=True)
    ground.fields(work)


def mountains(work):
    import ground
    ground.mountains(work)


def tiles(work, only=None):
    os.makedirs(os.path.join(work, "near"), exist_ok=True)
    finals = [os.path.join(MEDIA, d) for d in ("Tiles", "Shore")]
    if only:
        sets = [contextlib.nullcontext(f) for f in finals]
    else:
        only, sets = [(i, j) for i in range(COLS) for j in range(ROWS)], [new_set(f) for f in finals]
    with sets[0] as out, sets[1] as shore, concurrent.futures.ProcessPoolExecutor(WORKERS * 2) as pool:
        done = [job.result() for job in [pool.submit(bake_near, work, i, j, out, shore) for i, j in only]]
    print("tiles: %d drawn, %d with a shore" % (sum(d is not None for d in done), sum(bool(d and d[2]) for d in done)), flush=True)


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
    write_lua("Tiles", "-- The stitched map's tiles, Media/<Tiles, Far, Shore, Lands or World>/<i>_<j>.blp: px a unit, the units from one to the next, and\n"
              "-- the ones there are (i * 256 + j). Each is 512 px and shares its outermost with its neighbours: draw it\n"
              "-- from texture coordinate 1/512 to 511/512.\n\n"
              "local _, ns = ...\n\nns.Tiles = {\n\tnear = { px = %d, size = %s, list = { %s } },\n\tfar = { px = %d, size = %s, list = { %s } },\n"
              "\tshore = { px = %d, size = %s, list = { %s } },\n"
              "\tlands = { px = %d, size = %s, list = { %s } },\n\tworld = { px = %d, size = %s, list = { %s } },\n}\n"
              % (PX, SIZE, keys("Tiles"), PX // SHRINK, SIZE * SHRINK, keys("Far"), PX, SIZE, keys("Shore"),
                 FLAT_PX, STEP / FLAT_PX, keys("Lands"), FLAT_PX, STEP / FLAT_PX, keys("World")))


def sea(work):
    g = renderer(work)
    m = next(m for m in g["zones"] if m["name"] == SEA_FROM)
    y0, y1, x0, x1 = SEA_BOX
    patch = g["base"](m)[y0:y1, x0:x1, :3]
    tile = sea_tile(patch, g["SEA"], SEA_CUT, SEA_STRENGTH)
    wide = Image.fromarray(np.tile(tile, (3, 3, 1))).resize((SEA_PX * 3,) * 2, Image.LANCZOS)   # (so it still repeats)
    image = np.asarray(wide)[SEA_PX:SEA_PX * 2, SEA_PX:SEA_PX * 2]
    os.makedirs(MEDIA, exist_ok=True)
    Image.fromarray(image).save(os.path.join(work, "sea.png"))
    light = image[..., :3].astype(np.float32).mean(2)
    stain = np.zeros((*light.shape, 4), np.float32)      # (its dark spots, to lie over the sea's own colours)
    stain[..., :3] = 40, 34, 24
    stain[..., 3] = np.clip((np.percentile(light, 85) - light) / light.mean(), 0, 1) * 255
    blp.write(os.path.join(MEDIA, "Stain.blp"), np.round(stain).astype(np.uint8))
    write_lua("Sea", "-- The open sea's mottling, Media/Stain.blp: how many units it covers before it repeats.\n\n"
              "local _, ns = ...\n\nns.SeaSize = %.2f\n" % (SEA_CUT * (m["rect"][1] - m["rect"][0])))


def zone_names():
    return {i: n for n, i in extract.listed()["placed"].items()}


def fog(work):
    names, lines, g = zone_names(), [], renderer(work)
    zones, land_there = {m["id"]: m for m in g["zones"]}, lands(work, g)[1]
    shape = land_there.shape
    # the land as it's drawn (ground.py): to the game's own coast, whatever the zones' maps paint past it
    with np.load(os.path.join(work, "made.npz")) as d:
        drawn = d["away"][1::2, 1::2]
    land_there = (land_there & (drawn > -2)) | (drawn > 0)
    coast = np.clip(1.5 - ndimage.distance_transform_edt(~land_there) / PLANE_PX / 4, 0, 1)     # (gone 6 units off it)
    bare = np.zeros((HEIGHT * BARE_PX, WIDTH * BARE_PX, 4), np.uint8)
    for name in os.listdir(os.path.join(work, "bare")):
        i, j = (int(v) * STEP for v in name[:-4].split("_"))
        part = bare[j:j + STEP, i:i + STEP]
        part[...] = np.asarray(Image.open(os.path.join(work, "bare", name)))[1:-1, 1:-1][:part.shape[0], :part.shape[1]]

    def blank(target, piece, place):
        """a zone's own map as it is before that piece is explored, over the piece's place"""
        w, h = (min(256, 2 ** math.ceil(math.log2(max(16, v * BARE_PX)))) for v in (place[2] - place[0], place[3] - place[1]))
        xs = place[0] + (np.arange(w) + 0.5) / w * (place[2] - place[0])
        ys = place[1] + (np.arange(h) + 0.5) / h * (place[3] - place[1])
        iy, ix = (np.clip((v * BARE_PX).astype(int), 0, n - 1) for v, n in ((ys, bare.shape[0]), (xs, bare.shape[1])))
        rgba = ground_of(work).draw(xs, ys, bare[np.ix_(iy, ix)], holes=False)
        seen = np.clip(piece / max(piece.max(), 1e-3) * 1.6, 0, 1).astype(np.float32)       # (all of what the piece adds, hidden)
        rgba[..., 3] *= np.asarray(Image.fromarray(seen).resize((w, h), Image.BILINEAR))
        blp.write(target, filled(rgba * 255))

    def alpha(*path):
        return np.asarray(Image.open(os.path.join(work, "tex", *path)).convert("RGBA"))[..., 3].astype(np.float32) / 255

    with open(os.path.join(work, "data", "Fog.lua"), encoding="utf-8") as f:
        found = sorted((int(z), body) for z, body in re.findall(r"^\t\[(\d+)\] = \{ (.*) \},", f.read(), re.M))
    through, near, reach = np.ones(shape, np.float32), {}, g["BORDER_REACH"]
    with new_set(os.path.join(MEDIA, "Fog")) as out, new_set(os.path.join(MEDIA, "Bare")) as bare_out:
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
                blank(os.path.join(bare_out, "%s_%s.blp" % (name, n)), piece[:int(h), :int(w)], place)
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
              "-- across and down (Media/Bare has the zone's own blank map for it, all of that file). border: the rest of a zone's darkness, round its pieces, while none of them is explored:\n"
              "-- its file, and its left, top, right and bottom on the map.\n\nlocal _, ns = ...\n\nns.Fog = {\n"
              + "\n".join("\t%s = { %s }," % (n, ", ".join(e)) for n, e in lines) + "\n}\n")


def cities(work):
    import banners
    import inside
    import places
    g, names, lines = renderer(work), zone_names(), []
    with new_set(os.path.join(MEDIA, "Banners")) as out:
        placed = banners.write(g, work, out, names)
    plans = banners.outlines()[1]
    towns = sorted((m for m in g["zones"] if not g["reveal"].get(m["art"])), key=lambda m: m["id"])
    with concurrent.futures.ProcessPoolExecutor(4) as pool:
        bare = pool.map(places.unlettered, [g["base"](m)[..., :3] for m in towns], [places.CITIES[names[m["id"]]] for m in towns])
        bare = {m["id"]: rgb for m, rgb in zip(towns, bare)}
    with new_set(os.path.join(MEDIA, "Cities")) as out, new_set(os.path.join(MEDIA, "Plain")) as plain:
        for m in towns:
            name = names[m["id"]]
            cut = banners.city_cut(plans[m["name"]]) if m["name"] in plans else g["M_ROUND"]
            for folder, rgb in ((out, g["base"](m)[..., :3]), (plain, bare[m["id"]])):
                sheet = np.zeros((768, 1024, 4), np.uint8)
                sheet[:668, :1002] = np.round(np.dstack([rgb, cut]) * 255).astype(np.uint8)
                for n in range(12):
                    y, x = n // 4 * 256, n % 4 * 256
                    blp.write(os.path.join(folder, "%s_%d.blp" % (name, n + 1)), sheet[y:y + 256, x:x + 256])
            l, r, t, b = m["rect"]
            zone, at = placed.get(name, (None, None))
            more = ', early = true' if m["name"] in banners.EARLY else ""
            if name in inside.CITIES:
                more += ", inside = true"
            if zone:
                more += ',\n\t\tbanner = { %s, zone = "%s" }' % (", ".join("%.4g" % v for v in at), zone)
            lines.append("\t%s = { %.2f, %.2f, %.2f, %.2f, cols = 4, rows = 3%s }," % (name, l * WIDTH, t * HEIGHT, r * WIDTH, b * HEIGHT, more))
    write_lua("Cities", "-- The city maps, Media/Cities/<city>_<n>.blp (256 px, row by row; Media/Plain: without names): left, top, right and bottom on the map.\n"
              "-- The art is 1002 x 668 of their 1024 x 768. early: it comes in sooner. inside: it's\n"
              "-- under the ground, and Media/Inside has the game's own pictures of it, cut the same. banner: Media/Banners/<city>.blp, its\n"
              "-- zone's name for it: left, top, right and bottom on the map, and how much of the file is used, across and down.\n\nlocal _, ns = ...\n\nns.Cities = {\n" + "\n".join(lines) + "\n}\n")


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
    land &= ~gone(1)[1::OWNER_STEP, 1::OWNER_STEP][:h, :w]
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
    for id_, outline in extract.LANDS.values():
        picture = Image.new("L", (w, h))
        ImageDraw.Draw(picture).polygon([(x / OWNER_STEP - 0.5, y / OWNER_STEP - 0.5) for x, y in outline], fill=1)
        grid[np.asarray(picture) > 0] = id_
    write_lua("Owner", "-- Whose land each `step` x `step` units of the map is, row by row from the top: runs of \"count:zone id\".\n"
              "-- 0 is the sea, as is a row with nothing.\n\nlocal _, ns = ...\n\nns.Owner = { step = %d, rows = {\n%s\n} }\n"
              % (OWNER_STEP, "\n".join('\t"%s",' % r for r in pack_rows(grid))))


STEPS = {"raw": raw, "sea": sea, "cities": cities, "fields": fields, "mountains": mountains, "tiles": tiles, "far": far, "fog": fog, "owner": owner}


def main(args):
    if len(args) < 2 or args[1] not in (*STEPS, "all"):
        raise SystemExit(__doc__)
    work, step = os.path.abspath(args[0]), args[1]
    if "--only" in args:
        tiles(work, [tuple(map(int, t.split("_"))) for t in args[args.index("--only") + 1].split(",")])
        return
    for name, run in STEPS.items():
        if step == "all" and name == "mountains" and not os.path.exists(os.path.join(work, "water.npy")):
            raise SystemExit("run world.py now, then the steps from mountains on")
        if step == "all" and name == "tiles" and not os.path.exists(os.path.join(work, "made.npz")):
            raise SystemExit("run made.py now, then the steps from tiles on")
        if step in (name, "all"):
            run(work)
            print(name, "done", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
