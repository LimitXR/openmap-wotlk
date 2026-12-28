# OpenMap for WoW 3.3.5a

**An unofficial port of [OpenMap](https://github.com/openmap-world/openmap), the open-source, seamless world map addon for WoW Forever, to Wrath of the Lich King 3.3.5a (build 12340).** In English and Spanish.

OpenMap stitches every zone map into one continuous map. Scroll out of Elwynn and you're looking at Westfall, Duskwood and Redridge, then the whole continent, then the world. No more clicking in and right-clicking out between zones, and it keeps the look of Blizzard's own maps.

The idea, the design and the original addon are the work of the [OpenMap contributors](https://github.com/openmap-world/openmap/graphs/contributors). This fork brings them to a client the original doesn't support.

> **Work in progress (0.3.1).** Kalimdor and the Eastern Kingdoms work from the world map down to a single camp. Northrend is on the world map, but its zones aren't in up close yet, and Outland isn't in at all.

## What it does

- **One seamless map.** Drag to move, wheel to zoom toward the cursor. Up close, the game's own terrain images come in over the painted map, so you see the roads, trees and buildings.
- **Zones that join up.** Neighbouring zones fade into each other. Ground the game never finished is covered with mountains painted in the colours of the land round it.
- **3.3.5a's own world.** The zones, cities and coasts are where this client has them, the draenei and blood elf lands included.
- **Unexplored land your way.** Shown, darkened, or hidden under its zone's blank map.
- **You and your group.** Your arrow, your group in class colours, coordinates, the zone under the cursor with its levels, and a search box.
- **Quests.** Your quest log beside the map and, with Questie (Questie-335), its icons, tooltips and clicks.
- **OpenMap's own menu.** What the map shows, its look, sizes and zoom, with a star to keep an option at hand on the map.
- **Resizable or full screen,** and it opens in combat.

Not in yet from the original: Outland, Northrend up close, flight paths, dungeons, caves, map pins and drawing. [wotlk/README.md](wotlk/README.md) has the details.

## Install

1. Close the game: it only finds new files at start-up.
2. Download this repository (**Code**, then **Download ZIP**) from the `wotlk-3.3.5a` branch.
3. Copy the `OpenMap` folder that's inside **`wotlk`** into your client's `Interface/AddOns`. Not the `OpenMap` folder at the top: that one is the original, for other clients.

The world map key opens it. `/openmap` does too.

With Python, from the repository's folder:

```bash
python tools/wotlk/package.py "<your client>/Interface/AddOns"
```

## What's in this repository

- `wotlk/OpenMap`: the 3.3.5a addon.
- `tools/wotlk`: the scripts that make its data and textures from a 3.3.5a client's files, and their tests.
- Everything else is the original project's, kept as it is so this fork can follow it: its addon (`OpenMap/`), [how its map works](ARCHITECTURE.md), and its docs, which are about the original and not this port.

## Help build it

Pull requests are welcome, and so is a screenshot of a spot that looks off. [wotlk/README.md](wotlk/README.md) says how to build and test the port. Please don't report 3.3.5a problems to the original project: they're this fork's.

Playing WoW Forever? Get [the original](https://github.com/openmap-world/openmap). To support its author, there's their [Ko-fi](https://ko-fi.com/jigrobbulus).

## About Claude

The port is written with Claude (Anthropic's AI) as a coding partner, as the original is. The map's art is Blizzard's, not AI's.

## Licence and credits

The code, data tables and tools are MIT, see [LICENSE](LICENSE). The map art, minimap images and icons are Blizzard Entertainment's and aren't covered by it: [wotlk/OpenMap/Media/NOTICE.md](wotlk/OpenMap/Media/NOTICE.md) lists each texture and the script that makes it. Full credits are in [wotlk/CREDITS.md](wotlk/CREDITS.md).

This is a fan project, not affiliated with or endorsed by Blizzard Entertainment or the OpenMap project.
