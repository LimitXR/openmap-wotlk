"""The cities under the ground as the game's own minimap shows them from inside: Media/Inside/<city>_<n>.blp.

    python tools/wotlk/inside.py <client folder>

Run it after bake.py's `cities`: each picture lies just where that city's map does (Data/Cities.lua). A city like that
is one building (World/wmo/...wmo) of many rooms; the client has a picture of each room from above
(textures/Minimap, 2 px a yard, from the room's corner), and the terrain files say where the building stands and
how it's turned.
"""
import io
import math
import os
import re
import struct
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bake  # noqa: E402
import client as wow  # noqa: E402
import extract  # noqa: E402
import minimap  # noqa: E402

# city: the game map it stands on, whose ground that is on the plane, and its building
CITIES = {
    "Ironforge": ("azeroth", 0, "KhazModan\\Cities\\Ironforge\\ironforge"),
    "Undercity": ("azeroth", 0, "Lorderon\\Undercity\\Undercity"),
    "TheExodar": ("expansion01", 1, "Kalimdor\\DraeneiCity\\OL_Draenei_City"),
}
WIDE, HIGH = 1002, 668                  # px of a city's picture, as its map's
PX = 2                                  # px a yard of the client's pictures of rooms, and their tiles' most
ROOM = 256
CORNER = 32 * minimap.TILE              # yards from a game map's middle to the corner things are placed from
LIGHT, GREY, WARM = 1.5, 0.2, (1.0, 0.95, 0.84)      # they're dark: lit a little, and sat on the paper as the terrain is
SHADE, SHADE_PX = 0.55, 9               # the darkness round the rooms, and how far it goes


def chunks(data):
    at = 0
    while at + 8 <= len(data):
        size = struct.unpack_from("<I", data, at + 4)[0]
        yield data[at:at + 4][::-1], at + 8, size
        at += 8 + size


def rooms(data):
    """a building's own box, and each of its rooms' (yards: x, y, z of two corners)"""
    box, out = None, []
    for name, at, size in chunks(data):
        if name == b"MOHD":
            box = struct.unpack_from("<6f", data, at + 36)
        elif name == b"MOGI":
            out = [struct.unpack_from("<6f", data, at + i + 4) for i in range(0, size, 32)]
    return box, out


def stands(data, building):
    """where a terrain file has a building: its place, turn and box, as the file gives them, or None"""
    if os.path.basename(building.replace("\\", "/")).lower().encode() not in data.lower():
        return None
    part = {name: (at, size) for name, at, size in chunks(data) if name in (b"MWMO", b"MWID", b"MODF")}
    names = data[part[b"MWMO"][0]:sum(part[b"MWMO"])]
    starts = struct.unpack_from("<%dI" % (part[b"MWID"][1] // 4), data, part[b"MWID"][0])
    for i in range(0, part[b"MODF"][1], 64):
        which, _, *numbers = struct.unpack_from("<2I12f", data, part[b"MODF"][0] + i)
        if names[starts[which]:].split(b"\0")[0].decode("latin1").lower() == building.lower():
            return numbers[:3], numbers[3:6], numbers[6:]
    return None


def turned(place, turn):
    """a building's middle (yards north and west of the game map's) and the angle its x axis is turned from north"""
    return CORNER - place[2], CORNER - place[0], math.radians(turn[1] + 180)


def compose(shape, spots, boxes, pictures):
    """rooms seen from above, the higher over the lower. spots: each px's x and y in the building (yards);
    pictures: { room: { (across, up): RGBA 0..1 } }. RGB and how much is covered"""
    rgb, there = np.zeros((*shape, 3), np.float32), np.zeros(shape, np.float32)
    x, y = spots
    for room in sorted(pictures, key=lambda r: boxes[r][2] + boxes[r][5]):
        for (i, j), img in pictures[room].items():
            u, v = (x - boxes[room][0]) * PX - i * ROOM, img.shape[0] - ((y - boxes[room][1]) * PX - j * ROOM)
            on = (u >= 0) & (u < img.shape[1]) & (v >= 0) & (v < img.shape[0])
            if on.any():
                at = [v[on] - 0.5, u[on] - 0.5]
                r, g, b, a = (ndimage.map_coordinates(img[..., c], at, order=1, mode="nearest") for c in range(4))
                rgb[on] = rgb[on] * (1 - a[:, None]) + np.stack([r, g, b], 1) * a[:, None]
                there[on] += (1 - there[on]) * a
    return rgb, there


def finish(rgb, there, lit=LIGHT):
    """lit, in the terrain's tones, and with a shade round the rooms so they stand off the ground over them"""
    rgb = np.clip(rgb * lit, 0, 1)
    light = rgb @ np.array((0.3, 0.59, 0.11), np.float32)
    rgb = (rgb * (1 - GREY) + light[..., None] * GREY) * np.array(WARM, np.float32)
    shade = np.clip(ndimage.gaussian_filter(ndimage.maximum_filter(there, SHADE_PX), SHADE_PX / 2), 0, 1) * SHADE
    alpha = there + (1 - there) * shade
    return np.dstack([rgb * (there / np.maximum(alpha, 1e-3))[..., None], alpha])


def look(client, listed, building, rect, plane, moved=(0, 0)):
    """a building's rooms as they lie on a map. building: its game map and its file; rect: the map's, on the plane; plane: where the game
    map's middle is on it, and what a yard west and a yard north move there; moved: yards north and west it's drawn from where it is"""
    name, building = building
    path = "World\\wmo\\%s.wmo" % building
    whole, boxes = rooms(client.read(path))
    for col, row in minimap.names(listed)[name.lower()]:
        try:
            found = stands(client.read("World\\Maps\\%s\\%s_%d_%d.adt" % (name, name, col, row)), path)
        except wow.Missing:
            continue
        if found:
            break
    else:
        raise RuntimeError("the terrain has no " + building)
    north, west, angle = turned(*found[:2])
    left, top, right, bottom = rect
    x, y = np.meshgrid(left + (np.arange(WIDE) + 0.5) / WIDE * (right - left), top + (np.arange(HIGH) + 0.5) / HIGH * (bottom - top))
    a = (y - plane[1]) / plane[3] - north - moved[0]
    b = (x - plane[0]) / plane[2] - west - moved[1]
    spots = a * math.cos(angle) + b * math.sin(angle), b * math.cos(angle) - a * math.sin(angle)
    pictures = {}
    for m in re.finditer(r"(?im)^WMO\\%s_(\d+)_(\d+)_(\d+)\.blp\t(\S+)" % re.escape(building), listed):
        with Image.open(io.BytesIO(client.read("textures\\Minimap\\" + m[4]))) as img:
            pictures.setdefault(int(m[1]), {})[int(m[2]), int(m[3])] = np.asarray(img.convert("RGBA")).astype(np.float32) / 255
    if len(boxes) in pictures:                           # (one of all of it from outside: Dalaran, under the sky)
        return finish(*compose((HIGH, WIDE), spots, [*boxes, whole], {len(boxes): pictures[len(boxes)]}), 1)
    return finish(*compose((HIGH, WIDE), spots, boxes, pictures))


def picture(client, listed, city, rect):
    name, part, building = CITIES[city]
    x0, y0 = extract.to_plane(part, 0, 0)
    plane = x0, y0, extract.to_plane(part, 1, 0)[0] - x0, extract.to_plane(part, 0, 1)[1] - y0
    moved = extract.listed()["moved"][str(part)][:2] if name == "expansion01" else (0, 0)
    return look(client, listed, (name, building), rect, plane, moved)


def run(folder):
    with open(os.path.join(bake.DATA, "Cities.lua"), encoding="utf-8") as f:
        rects = {m[1]: tuple(map(float, m.groups()[1:])) for m in re.finditer(r"(?m)^\t(\w+) = \{ ([\d.]+), ([\d.]+), ([\d.]+), ([\d.]+)", f.read())}
    with wow.Client(folder) as client, bake.new_set(os.path.join(bake.MEDIA, "Inside")) as out:
        listed = client.read(minimap.LIST).decode("utf-8", "replace")
        for city in CITIES:
            sheet = np.zeros((768, 1024, 4), np.uint8)
            sheet[:HIGH, :WIDE] = np.round(picture(client, listed, city, rects[city]) * 255).astype(np.uint8)
            for n in range(12):
                y, x = n // 4 * 256, n % 4 * 256
                bake.blp.write(os.path.join(out, "%s_%d.blp" % (city, n + 1)), sheet[y:y + 256, x:x + 256])
    print("%d cities from inside" % len(CITIES))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    run(sys.argv[1])
