"""Hyjal's map as Turtle WoW, a private server that had opened it, drew it, laid on the terrain the 3.3.5a client has there.

    python tools/wotlk/hyjal.py <the map's picture, 1002 x 668> <work folder>

writes <work>/hyjal.npz, which ground.py paints over the land with no map (extract.py's LANDS). Run it before bake.py's
tiles, and after its fields. 3.3.5a has no map of it. This one was drawn over the very ground this client has: the same
crater, roads, lake and pools. Where they are on both says how the map goes (FOUND).
"""
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bake  # noqa: E402
import extract  # noqa: E402
import ground  # noqa: E402

# the same spots on the map (px) and on the client's minimap (units): Darkhollow Pass's two pools, the Circle of Power, the
# ruins, the snowy tops either side of the lake's river, the southern road's way out, the crater and the lake's middle
FOUND = (((427, 542), (249.3, 278.0)), ((463, 490), (252.2, 274.6)), ((341, 268), (243.0, 258.6)), ((228, 310), (234.7, 262.4)),
         ((665, 325), (266.2, 262.8)), ((875, 290), (280.2, 261.6)), ((878, 470), (282.1, 273.3)), ((540, 215), (257.0, 254.4)), ((762, 215), (273.1, 254.1)))
DRAWN = 30, 25, 938, 640                    # px: the map inside its torn frame
PAPER = 60, 100, 250, 220                   # ... and a bare stretch of its paper, whose colour becomes that of the land round it
RIM, FADE = 4.2, 1.8                        # units past the outline its hills go, and how softly they end


def lie():
    """(px a unit across, and down, the map's left, its top)"""
    out = []
    for i in (0, 1):
        size, start = np.polyfit([p[i] for p, _ in FOUND], [at[i] for _, at in FOUND], 1)
        out.append((1 / size, start))
    return out[0][0], out[1][0], out[0][1], out[1][1]


def run(picture, work):
    with Image.open(picture) as img:
        art = np.asarray(img.convert("RGB")).astype(np.float32) / 255
    if art.shape != (668, 1002, 3):
        raise SystemExit("not a zone's map: %s" % (art.shape,))
    px, py, left, top = lie()
    off = [np.hypot(left + a / px - x, top + b / py - y) for (a, b), (x, y) in FOUND]
    print("%.2f x %.2f px a unit, from %.2f, %.2f; off by %.2f units at most" % (px, py, left, top, max(off)))
    outline = extract.LANDS["Hyjal"][1]
    across, down = zip(*outline)
    x0, y0, x1, y1 = (int(v) for v in (min(across) - 6, min(down) - 6, max(across) + 7, max(down) + 7))
    f, k = ground.F, bake.PX
    inside = ground.outlined(outline, (bake.HEIGHT * f, bake.WIDTH * f))[y0 * f:y1 * f, x0 * f:x1 * f]
    away = (ndimage.distance_transform_edt(~inside) - ndimage.distance_transform_edt(inside)) / f
    away = ndimage.gaussian_filter(away, 0.5 * f) + ground.noise(away.shape, 2.4 * f, 41) * 0.5
    with np.load(os.path.join(work, "fields.npz")) as d:
        land = d["land"][y0 * f:y1 * f, x0 * f:x1 * f][(away > 0) & (away < 3)].mean(0) / 255
    a, b, c, e = PAPER
    paper = np.median(art[b:e, a:c].reshape(-1, 3), 0)
    art = art * (land / paper)
    much = ndimage.zoom(1 - ground.smooth(away, RIM - FADE, RIM), k / f, order=1).astype(np.float32)
    at = np.meshgrid((y0 + (np.arange(much.shape[0]) + 0.5) / k - top) * py - 0.5, (x0 + (np.arange(much.shape[1]) + 0.5) / k - left) * px - 0.5, indexing="ij")
    a, b, c, e = DRAWN
    much *= ground.smooth(np.minimum(np.minimum(at[1] - a, c - at[1]), np.minimum(at[0] - b, e - at[0])) / px, 0, 1.5).astype(np.float32)
    got = np.dstack([ndimage.map_coordinates(art[..., c], at, order=3, mode="nearest", output=np.float32) for c in range(3)] + [much])
    np.savez(os.path.join(work, "hyjal.npz"), art=np.round(np.clip(got, 0, 1) * 255).astype(np.uint8), at=(x0, y0))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(sys.argv[1], os.path.abspath(sys.argv[2]))
