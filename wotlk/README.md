# OpenMap for WoW 3.3.5a

One seamless map of Azeroth for the 3.3.5a client (build 12340), ported from
[OpenMap](https://github.com/openmap-world/openmap). In English and Spanish.

- Drag to move, wheel to zoom toward the cursor, from Blizzard's world map down to a single camp.
- Zoomed in, the game's own terrain images come in over the painted map, cut along its coasts.
- Where the game has no zone, there are mountains, as on Blizzard's maps, however close you look.
- City maps appear in place as you get closer.
- Land you haven't explored is shown, darkened, or hidden under its zone's blank map, as you like.
- Your arrow, your group in class colours, zone levels, coordinates, a search box and "Find me".
- Resizable or full screen; it remembers its place for each character.

The world map key opens it wherever it can show you. In instances, battlegrounds, Outland and Northrend the key
opens Blizzard's map. If another addon has a world map of its own, OpenMap asks once which the key should open.
`/openmap` opens it too; `/openmap status` says how many images are loaded. `/openmap test` tries the map inside
Blizzard's own map window until you type it again, and then says whether the game blocked anything.

Not in yet: Outland, Northrend's zones up close, quests, flight paths, dungeons and caves.

## Install

```bash
python tools/wotlk/package.py "<your client>/Interface/AddOns"
```

Close the game first: it only finds new files at start-up. The script writes only the `OpenMap` folder and stops
if there's one that isn't this port's.

## Build and test

The tools need Python 3.12+ with `pillow`, `numpy`, `scipy` and `lupa`. The data and textures under
`wotlk/OpenMap/Data` and `Media` are made from a 3.3.5a client's own archives by the scripts in `tools/wotlk`
(`extract.py`, `run_upstream.py`, `bake.py`, `world.py`, `minimap.py`): don't edit them by hand.

```bash
python -m unittest discover -s tools/wotlk/tests     # the addon on a stand-in client, and the tools
python tools/wotlk/check_art.py                      # the baked textures
python tools/wotlk/tests/shot.py out.png Elwynn 12   # a picture of the map as the addon places it
```

Some tests need the client's folder in `OPENMAP_WOTLK` and the tools' work folder in `OPENMAP_WORK`, and are
skipped without them.

Credits: [CREDITS.md](CREDITS.md).
