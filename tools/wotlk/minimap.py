"""Where the client's own minimap tiles go on the stitched map: the terrain the addon shows zoomed in.

    python tools/wotlk/minimap.py <client folder> <work folder>

writes wotlk/OpenMap/Data/Minimap.lua. The images stay in the client (Textures\\Minimap\\<name>.blp): only their
names and places are written. Run it after bake.py's owner step, whose table says whose land a tile is on, and made.py.

The minimap is square tiles on four grids: Kalimdor's, the Eastern Kingdoms', and two bits of the game map
the blood elves' and draenei's zones are on, moved to where their continents show them. The deep sea has one
colour. Only the tiles with land in them someone can walk on are listed: the addon draws its own painted sea, and
its mountains where there's nothing to see, over the rest (Media/Shore).
"""
import collections
import io
import math
import os
import re
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bake  # noqa: E402
import client as wow  # noqa: E402
import extract  # noqa: E402

TILE = 1600 / 3                         # yards a side
LIST = "textures\\Minimap\\md5translate.trs"
OCEAN = (0, 29, 40)                     # the deep sea's colour in them
MIDDLE = 500                            # units: Kalimdor's grid is west of it, the Eastern Kingdoms' east
MOVED = ("EversongWoods", "Ghostlands", "SilvermoonCity", "Sunwell", "AzuremystIsle", "BloodmystIsle", "TheExodar")
TONE = 0.25                             # how far a tile goes toward its zone's colour (upstream's Close.lua)
RUN = 9                                 # units the zones' colours run into each other over
MARGIN = 2                              # tiles of sea kept round the moved zones

# left, top: units, where column 0 and row 0 begin; size: units a tile; cols, rows: first and last;
# tiles: {(col, row): name}; none: the places in it where nothing is drawn
Grid = collections.namedtuple("Grid", "left top size cols rows tiles none")


def names(text):
    """{ game map (lower case): { (col, row): file name without its ending } }, from md5translate.trs"""
    out = collections.defaultdict(dict)
    for line in text.splitlines():
        m = re.match(r"(\w+)\\map(\d+)_(\d+)\.blp\t(\w+)\.blp\s*$", line, re.I)
        if m:
            out[m[1].lower()][int(m[2]), int(m[3])] = m[4]
    return out


def kind(rgb):
    """"sea" (the plain deep sea), "blank" (a filler: one flat grey, white or navy) or "drawn" """
    a = np.asarray(rgb, float).reshape(-1, 3)
    mean = a.mean(0)
    if a.std(0).max() >= 6:
        return "drawn"
    if np.abs(mean - OCEAN).max() < 4:
        return "sea"
    navy = np.abs(mean - (31, 36, 55)).max() < 4
    return "blank" if navy or mean.max() - mean.min() < 8 else "drawn"


def origin(part, north=0, west=0):
    """where column 0 and row 0 of a game map's grid begin on the plane, and a tile's size there"""
    left, top = extract.to_plane(part, 32 * TILE + west, 32 * TILE + north)
    right, bottom = extract.to_plane(part, 31 * TILE + west, 31 * TILE + north)
    return left, top, right - left, bottom - top


def share(mask, left, top, size, col, row):
    """how much of a tile's square is set in a mask of the whole plane"""
    k = mask.shape[1] / extract.WIDTH
    x0, y0 = left + col * size, top + row * size
    part = mask[max(0, int(y0 * k)):max(0, math.ceil((y0 + size) * k)), max(0, int(x0 * k)):max(0, math.ceil((x0 + size) * k))]
    return float(part.mean()) if part.size else 0.0


def moved_grid(tiles, kinds, place, land, theirs):
    """the grid of zones on another game map: the tiles on their land, and the sea round them"""
    left, top, size = place
    on = [(c, r) for (c, r) in tiles if share(theirs, left, top, size, c, r) > 0]
    cols = min(c for c, _ in on) - MARGIN, max(c for c, _ in on) + MARGIN
    rows = min(r for _, r in on) - MARGIN, max(r for _, r in on) + MARGIN
    keep, none = {}, set()
    for c in range(cols[0], cols[1] + 1):
        for r in range(rows[0], rows[1] + 1):
            all_land, own = (share(m, left, top, size, c, r) for m in (land, theirs))
            what = kinds.get(tiles.get((c, r)), "missing")
            if what == "drawn" and own >= all_land * 0.4:
                keep[c, r] = tiles[c, r]
            elif all_land > 0:
                none.add((c, r))
    return Grid(left, top, size, cols, rows, keep, none)


def main_grid(tiles, kinds, place, land, x0, x1, above):
    """a continent's grid between x0 and x1 (units), but for what the `above` grid covers"""
    left, top, size = place
    cols = math.floor((x0 - left) / size), math.ceil((x1 - left) / size) - 1
    rows = math.floor(-top / size), math.ceil((extract.HEIGHT - top) / size) - 1
    cover = np.zeros((extract.HEIGHT * 2, extract.WIDTH * 2), bool)
    for c in range(above.cols[0], above.cols[1] + 1):
        for r in range(above.rows[0], above.rows[1] + 1):
            if (c, r) not in above.none:
                x, y = above.left + c * above.size, above.top + r * above.size
                cover[max(0, round(y * 2)):max(0, round((y + above.size) * 2)), max(0, round(x * 2)):max(0, round((x + above.size) * 2))] = True
    keep, none = {}, set()
    for c in range(cols[0], cols[1] + 1):
        for r in range(rows[0], rows[1] + 1):
            what = kinds.get(tiles.get((c, r)), "missing")
            if share(cover, left, top, size, c, r) > 0.7:
                none.add((c, r))
            elif what == "drawn":
                keep[c, r] = tiles[c, r]
            elif what != "sea" and share(land, left, top, size, c, r) > 0.02:
                none.add((c, r))
    return Grid(left, top, size, cols, rows, keep, none)


def looks(g, covered, colours):
    """{ (col, row): its zone's colour there } of a grid's tiles that show, from ground.py's fields"""
    k, out = covered.shape[1] / extract.WIDTH, {}
    for c, r in g.tiles:
        x0, y0 = g.left + c * g.size, g.top + r * g.size
        box = slice(max(0, int(y0 * k)), max(0, math.ceil((y0 + g.size) * k))), slice(max(0, int(x0 * k)), max(0, math.ceil((x0 + g.size) * k)))
        if covered[box].size and (covered[box] < 0.97).mean() > 0.002:
            out[c, r] = colours[box].reshape(-1, 3).mean(0)
    return out


def tint(colour):
    """what a tile's image is multiplied by: the parchment's warmth, a quarter of the way to its zone's colour"""
    tone = np.asarray(colour, np.float32) / 255
    tone = tone / np.maximum(tone.max(-1, keepdims=True), 1e-3)
    return np.clip(np.array((1, 0.93, 0.80)) * (1 - TONE) + tone * TONE, 0, 1)


def lua(grids):
    def key(cell):
        return "[%d]" % (cell[0] * 100 + cell[1])
    out = ["-- Generated by tools/wotlk/minimap.py from a 3.3.5a client's tables; regenerate rather than edit.",
           "-- Where the client's own minimap tiles (Textures/Minimap/<name>.blp) go on the map. Each grid: where column 0",
           "-- and row 0 begin and a tile's size (units), its first and last column and row, and its tiles by",
           "-- column * 100 + row, each with the colour it's tinted (rrggbb). The grids marked `above` go over the others.",
           "", "local _, ns = ...", "", "ns.Minimap = {"]
    for g, above, look in grids:
        out.append("\t{ left = %.4f, top = %.4f, size = %.5f, cols = { %d, %d }, rows = { %d, %d },%s"
                   % (g.left, g.top, g.size, *g.cols, *g.rows, " above = true," if above else ""))
        out.append("\t\ttiles = {")
        cells = sorted(look)
        for i in range(0, len(cells), 4):
            out.append("\t\t\t" + " ".join('%s = "%s%s",' % (key(c), "%02x%02x%02x" % tuple(int(round(v * 255)) for v in tint(look[c])), g.tiles[c]) for c in cells[i:i + 4]))
        out.append("\t\t} },")
    return "\n".join(out + ["}", ""])


def zone_colours(colours, land):
    """the zones' colours run into each other, so two tiles side by side are never tinted much apart"""
    import scenery
    return scenery.spread(colours, land, RUN * colours.shape[1] / extract.WIDTH)


def grids(folder, work):
    """[(game map, Grid, whether it goes over the others)], those underneath first"""
    land = bake.lands(work)[1]
    with open(os.path.join(bake.DATA, "Owner.lua"), encoding="utf-8") as f:
        grid = bake.unpack_rows(re.findall(r'^\t"(.*)",$', f.read(), re.M), math.ceil(extract.WIDTH / bake.OWNER_STEP))
    ids = extract.listed()
    moved = np.kron(np.isin(grid, [ids["placed"][n] for n in MOVED]), np.ones((4, 4), bool))[:land.shape[0], :land.shape[1]]
    half = np.arange(land.shape[1]) < MIDDLE * bake.PLANE_PX
    with wow.Client(folder) as client:
        listed = names(client.read(LIST).decode("utf-8", "replace"))
        kinds = {}
        for name in {n for m in ("azeroth", "kalimdor", "expansion01") for n in listed[m].values()}:
            with Image.open(io.BytesIO(client.read("textures\\Minimap\\%s.blp" % name))) as img:
                kinds[name] = kind(img.convert("RGB").resize((32, 32), Image.BOX))
    out = []
    for part, home, x0, x1, side in ((1, "kalimdor", 0, MIDDLE, half), (0, "azeroth", MIDDLE, extract.WIDTH, ~half)):
        above = moved_grid(listed["expansion01"], kinds, origin(part, *ids["moved"][str(part)])[:3], land, moved & side)
        out += [("Kalimdor" if part else "Azeroth", main_grid(listed[home], kinds, origin(part)[:3], land, x0, x1, above), False), ("Expansion01", above, True)]
    return sorted(out, key=lambda g: g[2])


def run(folder, work, data=bake.DATA):
    import ground
    with np.load(os.path.join(work, "fields.npz")) as d:
        colours = d["land"].astype(np.float32)
    with np.load(os.path.join(work, "made.npz")) as d:
        covered, colours = ground.covered(d["away"], d["hide"], d["bay"]), zone_colours(colours, d["away"] > 0)
    out = [(g, above, looks(g, covered, colours)) for _, g, above in grids(folder, work)]
    with open(os.path.join(data, "Minimap.lua"), "w", encoding="utf-8", newline="\n") as f:
        f.write(lua(out))
    print("%d tiles" % sum(len(look) for _, _, look in out))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(sys.argv[1], sys.argv[2])
