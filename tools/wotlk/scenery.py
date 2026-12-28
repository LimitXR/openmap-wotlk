"""Blizzard's painting carried on where no zone's map goes: mountains over land nobody can reach, and its coast.

bake.py draws with it. Nothing here is drawn new: the mountains are pieces of the big ranges on the Arathi,
Hinterlands and Wetlands maps, laid over each other along the line where they differ least ("quilting"), and
tinted with the colours of the zones round them. No places, roads or names: only mountains.
"""
import numpy as np
from PIL import Image
from scipy import ndimage

# clean stretches of mountains: zone id: boxes in its art (left, top, right, bottom)
RANGES = {                              # (nothing on them but mountains: no camp, name, road or water comes along)
    1417: ((338, 40, 720, 190), (770, 285, 895, 512)),            # Arathi Highlands
    1425: ((40, 470, 308, 620), (40, 508, 540, 620), (390, 470, 540, 620), (385, 80, 560, 195)),        # The Hinterlands
    1437: ((224, 365, 420, 570), (115, 446, 420, 570), (760, 95, 874, 268), (760, 156, 930, 268)),      # Wetlands
}
BLOCK, LAP = 112, 40                    # px: a piece's side, and how much of it lies over the one before
TRIES = 700                             # places in the ranges looked at for each piece
ROUGH = 4                               # ... at a size this much smaller
SMOOTH = 34                             # px: what counts as colour (wider) and what as drawing (finer)


def _shrunk(a, k):
    h, w = a.shape[0] // k * k, a.shape[1] // k * k
    return a[:h, :w].reshape(h // k, k, w // k, k, -1).mean((1, 3))


def ponds(rgb, px):
    """small waters: bluer than the ground round them (px a unit), and what's right by them"""
    share = ndimage.gaussian_filter(rgb[..., 2] / np.maximum(rgb.sum(2), 0.05), 0.3 * px)
    small = share - ndimage.median_filter(share[::px, ::px], 15).repeat(px, 0).repeat(px, 1)[:share.shape[0], :share.shape[1]] > 0.05
    return ndimage.binary_dilation(small, iterations=px // 2)


def spread(values, seen, sigma):
    """values (h, w, c) blurred over the seen spots only, and carried on past them"""
    h, w = seen.shape
    k = max(1, int(sigma // 2.5))                        # (a wide blur is worked out small)
    pad = (-h % k, -w % k)
    seen = np.pad(seen.astype(np.float32), ((0, pad[0]), (0, pad[1])), mode="edge")
    v = np.pad(values.astype(np.float32), ((0, pad[0]), (0, pad[1]), (0, 0)), mode="edge") * seen[..., None]
    v, seen = _shrunk(v, k), _shrunk(seen, k)[..., 0]
    out, done = np.zeros_like(v), np.zeros(seen.shape, np.float32)
    for wide in (1, 3, 9, 27):                           # (wider and wider, each only where the one before found nothing)
        s = sigma * wide / k
        weight = ndimage.gaussian_filter(seen, s)
        a = np.clip(weight * 4, 0, 1) * (1 - done) if wide < 27 else 1 - done
        for c in range(v.shape[2]):
            out[..., c] += a * ndimage.gaussian_filter(v[..., c], s) / np.maximum(weight, 1e-7)
        done += a
    if k > 1:
        out = np.dstack([np.asarray(Image.fromarray(out[..., c]).resize((w + pad[1], h + pad[0]), Image.BICUBIC)) for c in range(out.shape[2])])
    return out[:h, :w]


def drawing(rgb, sigma=SMOOTH):
    """a picture (0..1) without its colours: how light each px is beside what's round it (1: the same)"""
    light = rgb @ np.array((0.3, 0.59, 0.11), np.float32)
    return light / np.maximum(ndimage.gaussian_filter(light, sigma, mode="reflect"), 0.02)


def ranges(art, px, zones, boxes=RANGES):
    """the clean mountains as drawings, all at px a unit. art(zone): its picture; zones: id -> px a unit it has"""
    out = []
    for zone, stretches in boxes.items():
        for x0, y0, x1, y1 in stretches:
            k = px / zones[zone]
            cut = Image.fromarray(np.round(art(zone)[y0:y1, x0:x1, :3] * 255).astype(np.uint8))
            big = cut.resize((round((x1 - x0) * k), round((y1 - y0) * k)), Image.BICUBIC)
            out.append(drawing(np.asarray(big).astype(np.float32) / 255))
    return out


def seam(cost):
    """the cheapest way down a cost table (h, w), one step aside a row at most: each row's column"""
    total = cost.astype(np.float64).copy()
    for y in range(1, len(total)):
        up = np.pad(total[y - 1], 1, constant_values=np.inf)
        total[y] += np.minimum(np.minimum(up[:-2], up[1:-1]), up[2:])
    at = np.empty(len(total), int)
    at[-1] = total[-1].argmin()
    for y in range(len(total) - 2, -1, -1):
        lo = max(0, at[y + 1] - 1)
        at[y] = lo + total[y, lo:at[y + 1] + 2].argmin()
    return at


def cut_mask(old, new, left, top, lap=LAP):
    """where a new piece shows over the old ones it lies on: 1 past the seams on its left and top"""
    h, w = new.shape[:2]
    cost, mask = (old - new) ** 2, np.ones((h, w), np.float32)
    if left:
        mask = np.minimum(mask, np.arange(w)[None, :] >= seam(cost[:, :lap])[:, None])
    if top:
        mask = np.minimum(mask, np.arange(h)[:, None] >= seam(cost[:lap].T)[None, :])
    soft = ndimage.gaussian_filter(mask, 1.2)
    if left:
        soft[:, 0] = 0
    if top:
        soft[0] = 0
    return soft


def quilt(want, sources, seed=1):
    """mountains (a drawing) over the wanted spots of a sheet (h, w bool): (h, w), 1 where there are none"""
    h, w = want.shape
    rng, step = np.random.default_rng(seed), BLOCK - LAP
    sheet, done = np.ones((h + BLOCK, w + BLOCK), np.float32), np.zeros((h + BLOCK, w + BLOCK), bool)
    small = [s[:s.shape[0] // ROUGH * ROUGH, :s.shape[1] // ROUGH * ROUGH].reshape(s.shape[0] // ROUGH, ROUGH, -1, ROUGH).mean((1, 3)) for s in sources]
    room = np.array([max(0, s.shape[0] - BLOCK) * max(0, s.shape[1] - BLOCK) for s in sources], float)
    n, used = BLOCK // ROUGH, []
    for y in range(0, h, step):
        for x in range(0, w, step):
            if not want[y:y + BLOCK, x:x + BLOCK].any():
                continue
            box = slice(y, y + BLOCK), slice(x, x + BLOCK)
            old, known = sheet[box], done[box]
            old_s = old.reshape(n, ROUGH, n, ROUGH).mean((1, 3))
            known_s = known[ROUGH // 2::ROUGH, ROUGH // 2::ROUGH]
            best = None
            for which in rng.choice(len(sources), TRIES, p=room / room.sum()):
                s = small[which]
                r, c = rng.integers(0, s.shape[0] - n + 1), rng.integers(0, s.shape[1] - n + 1)
                diff = ((s[r:r + n, c:c + n] - old_s)[known_s] ** 2).sum() / max(1, known_s.sum())
                # (not what was just used close by: a repeat shows)
                near = sum(1 for k, a, b in used[-40:] if k == which and abs(a - r) < n // 2 and abs(b - c) < n // 2)
                diff += near * 0.007 + rng.random() * 1e-3
                if best is None or diff < best[0]:
                    best = diff, which, r, c
            _, which, r, c = best
            used.append((which, r, c))
            new = sources[which][r * ROUGH:r * ROUGH + BLOCK, c * ROUGH:c * ROUGH + BLOCK]
            left, top = known[LAP:, :LAP].all(), known[:LAP, LAP:].all()
            m = np.where(known, cut_mask(old, new, left, top), 1)
            sheet[box] = old * (1 - m) + new * m
            done[box] = True
    return sheet[:h, :w]
