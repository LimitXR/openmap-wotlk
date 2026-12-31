"""The names of the places in each zone and city, and where they go: wotlk/OpenMap/Data/Places.lua.

    python tools/wotlk/places.py <client folder>

The addon letters them over the terrain, where the ones painted on the zones' maps are gone. A zone's are the client's
tables': the area each explored piece of its map is for (WorldMapOverlay, AreaTable), in the middle of where the
client's own map names it under the mouse. The tables have none for the cities: theirs are read off the cities' maps,
where they're too small to read, so bake.py makes copies without them (`unlettered`), for when the addon letters them there too.
"""
import os
import sys

import numpy as np
from scipy import ndimage

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bake  # noqa: E402
import client as wow  # noqa: E402
import extract  # noqa: E402
import lettering  # noqa: E402

# as they're lettered on each city's map, line by line, and the middle of the lettering (px of its 1002 x 668)
CITIES = {
    "Stormwind": (("Stormwind\nHarbor", 164, 248), ("Dwarven District", 648, 250), ("Stormwind\nKeep", 839, 266), ("Cathedral\nSquare", 529, 347),
                  ("The\nPark", 347, 406), ("Old Town", 762, 401), ("Trade District", 630, 468), ("Mage Quarter", 479, 545), ("Valley of Heroes", 720, 585)),
    "Ogrimmar": (("Valley of Honor", 736, 157), ("Valley of Wisdom", 385, 249), ("The Drag", 594, 289), ("Cleft of Shadow", 474, 334),
                 ("Valley of Strength", 524, 457), ("Valley of Spirits", 358, 549)),
    "ThunderBluff": (("Spirit Rise", 253, 134), ("Elder Rise", 770, 193), ("Hunter Rise", 592, 561)),
    "Darnassis": (("Cenarion Enclave", 355, 103), ("Craftsmen's\nTerrace", 616, 110), ("Warrior's\nTerrace", 631, 271), ("The Temple Gardens", 391, 291),
                  ("Tradesmen's\nTerrace", 638, 467), ("Temple of the Moon", 392, 521)),
    "SilvermoonCity": (("Sunfury Spire", 585, 208), ("Court of the Sun", 662, 252), ("Farstriders' Square", 882, 248), ("Murder Row", 757, 328),
                       ("The\nDead\nScar", 463, 368), ("The Royal Exchange", 870, 412), ("The Bazaar", 624, 455), ("Walk of Elders", 787, 538)),
    "Ironforge": (("The Great Forge", 488, 297), ("The Mystic Ward", 265, 146), ("The Forlorn Cavern", 493, 67), ("Hall of Explorers", 709, 127), ("Tinker Town", 691, 326),
                  ("The Deeprun Tram", 840, 366), ("The Commons", 286, 424), ("The Military Ward", 641, 500), ("The Gates of Ironforge", 178, 548)),
    "Undercity": (("Ruins of Lordaeron", 661, 67), ("War Quarter", 537, 176), ("Magic Quarter", 794, 176), ("The Sewers", 240, 190),
                  ("The Apothecarium", 530, 387), ("Rogues' Quarter", 800, 387)),
    "TheExodar": (("The Crystal Hall", 361, 200), ("Seat of the Naaru", 581, 279), ("The Vault of Lights", 367, 444), ("Traders' Tier", 591, 533)),
    "ShattrathCity": (("Terrace of Light", 556, 263), ("Aldor Rise", 255, 240), ("Lower City", 701, 195), ("Scryer's Tier", 414, 461)),
    "Dalaran": (("Antonidas\nMemorial", 454, 126), ("Magus\nCommerce\nExchange", 420, 231), ("Sunreaver's\nSanctuary", 582, 175), ("Krasus'\nLanding", 728, 275),
                ("The\nViolet Citadel", 236, 305), ("Runeweaver\nSquare", 498, 339), ("The\nEventide", 490, 436), ("The\nSilver Enclave", 351, 445),
                ("The\nViolet Hold", 678, 459)),
}


LETTER, UP, FOOT, LINE = 6.1, 8, 15, 13 # px: half a letter's width on a city's map, how far up and down from a line's middle it may be, and from line to line
MARGIN = 46                             # ... and round a name, what it may be mended with


def inked(rgb, names):
    """where a city's names are lettered on its map (bool): what's the letters' gold, and the dark edge round it"""
    light = rgb.mean(2)
    round_ = ndimage.median_filter(light, 21)
    gold = (light - round_ > 0.03) & (rgb[..., 0] - rgb[..., 2] > 0.15)
    out = np.zeros(light.shape, bool)
    for name, x, y in names:
        lines = name.split("\n")
        first = y - LINE * (len(lines) - 1) / 2
        rows = [(first + LINE * n, len(line)) for n, line in enumerate(lines)] + [(first - 12, 3)]       # ("the" is a small line over it)
        for at, long in rows:
            box = slice(max(0, round(at - UP)), round(at + FOOT) + 1), slice(max(0, round(x - long * LETTER - 5)), round(x + long * LETTER + 5))
            out[box] |= ndimage.binary_dilation(gold[box] | (light - round_ < -0.05)[box], iterations=1)
    return ndimage.binary_closing(out, iterations=1)


def unlettered(rgb, names):
    """a city's map without its names, mended with pieces of what's near them"""
    pad = lettering.PATCH                                # (a piece has to fit on the sheet)
    out = np.pad(rgb, ((pad, pad), (pad, pad), (0, 0)), mode="edge")
    hole = np.pad(inked(rgb, names), pad)
    parts, _ = ndimage.label(ndimage.binary_dilation(hole, iterations=8))
    for n, (y, x) in enumerate(ndimage.find_objects(parts), 1):          # (one by one: much sooner than all at once)
        near = slice(max(0, y.start - MARGIN), y.stop + MARGIN), slice(max(0, x.start - MARGIN), x.stop + MARGIN)
        mine = hole[near] & (parts[near] == n)
        out[near] = np.where(mine[..., None], lettering.mend(out[near], mine), out[near])
    return out[pad:-pad, pad:-pad]


def middle(box):
    """of a box on a map's art: top, left, bottom, right"""
    return (box[1] + box[3]) / 2, (box[0] + box[2]) / 2


def of_zones(client, zones):
    """{ zone: [(name, x, y (px of its art), its piece's "w:h:x:y")] }, those of the biggest pieces first"""
    areas = {r.int(0): r.text(11) for r in client.dbc("AreaTable")}
    maps = {r.int(0): r.text(3) for r in client.dbc("WorldMapArea")}
    cities = {z.title for z in zones if z.city}
    known, out = {z.name for z in zones}, {}
    for r in client.dbc("WorldMapOverlay"):
        zone, name = maps.get(r.int(1)), areas.get(r.int(2))
        if zone in known and name and name not in cities and r.text(8) and r.int(16) > r.int(14):
            w, h, x, y = (r.int(i) for i in range(9, 13))
            out.setdefault(zone, []).append((w * h, name, *middle([r.int(i) for i in range(13, 17)]), "%d:%d:%d:%d" % (w, h, x, y)))
    return {z: [p[1:] for p in sorted(ps, key=lambda p: (-p[0], p[1]))] for z, ps in out.items()}


def lua(zones, places):
    """places: { zone: [(name, px, px, piece or None)] }"""
    out = ["-- Generated by tools/wotlk/places.py from a 3.3.5a client's tables; regenerate rather than edit.",
           "-- The names of the places in each zone and city: the name, where its middle goes on the map, and the explored",
           "-- piece of the zone's map it's on, if there's one (\"w:h:x:y\", as in Data/Fog.lua). First come, first shown.",
           "", "local _, ns = ...", "", "ns.PlaceNames = {"]
    for z in sorted(zones, key=lambda z: z.name):
        l, t, r, b = z.rect
        row = ['{ "%s", %.2f, %.2f%s }' % (name, l + x / 1002 * (r - l), t + y / 668 * (b - t), ', "%s"' % piece if piece else "") for name, x, y, piece in places.get(z.name, ())]
        if row:
            out.append("\t%s = { %s }," % (z.name, ", ".join(row)))
    return "\n".join(out + ["}", ""])


def run(folder, data=bake.DATA):
    with wow.Client(folder) as client:
        zones = extract.placed(client)
        places = of_zones(client, zones)
    here = {z.name for z in zones}
    for city in here & set(CITIES):                      # (Shattrath's are outland.py's, Dalaran's northrend.py's)
        names = CITIES[city]
        places[city] = [(name.replace("\n", " "), x, y, None) for name, x, y in names]
    with open(os.path.join(data, "Places.lua"), "w", encoding="utf-8", newline="\n") as f:
        f.write(lua(zones, places))
    print("%d names" % sum(map(len, places.values())))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    run(sys.argv[1])
