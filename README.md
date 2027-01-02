# OpenMap for WoW 3.3.5a

**A Wrath of the Lich King 3.3.5a (build 12340) backport of [OpenMap](https://github.com/openmap-world/openmap), the seamless, open-source world map addon for WoW Forever.** It keeps Blizzard's classic art style. In English and Spanish.

### [⬇ Download openmap-wotlk 0.4.0](https://github.com/LimitXR/openmap-wotlk/releases/download/v0.4.0/openmap-wotlk-0.4.0.zip)

The addon's ZIP, 194 MB. [How to install it](#install) · [All releases](https://github.com/LimitXR/openmap-wotlk/releases)

OpenMap stitches every zone map into one continuous map. Scroll out of Elwynn and you're looking at Westfall, Duskwood and Redridge, then the whole continent, then the world. No more clicking in and right-clicking out between zones.

The idea, the design and the original addon are the work of the [OpenMap contributors](https://github.com/openmap-world/openmap/graphs/contributors). This port brings them to a client the original doesn't support: it's a backport of OpenMap, with features of its own.

> **Work in progress (0.4.0).** Kalimdor, the Eastern Kingdoms, Northrend and Outland all work from the whole map down to a single camp.

## What it does

- **One seamless map.** Drag to move, wheel to zoom toward the cursor. Click a zone to go into it, right-click to go back out, middle-click to find yourself.
- **Northrend too.** Its zones joined on Azeroth's sea, with Dalaran in its place over Crystalsong Forest.
- **And Outland.** Its seven zones and Shattrath joined on Blizzard's starry void. Right-click with the whole world in view for the game's cosmic map, and pick Azeroth or Outland.
- **Hyjal on the map.** Its painted map by the Turtle WoW team, then the game's own terrain up close.
- **The game's own terrain up close.** Its images come in over the painted map, so you see the roads, trees and buildings.
- **Cities in place.** Their maps appear as you get closer, then give way to the terrain. Ironforge, the Undercity and the Exodar show the game's pictures from inside, and Dalaran its own from above.
- **Zones that join up.** Neighbouring zones fade into each other. Ground the game never finished is covered with mountains painted in the colours of the land round it.
- **3.3.5a's own world.** The zones, cities and coasts are where this client has them, the draenei and blood elf lands included.
- **Place names, if you want them.** Readable up close, in the zones and the cities. Off until you turn them on in the menu.
- **Unexplored land your way.** Shown, darkened, or hidden under its zone's blank map.
- **You and your group.** Your arrow, your group in class colours, your body while you're a ghost, coordinates, the zone under the cursor lit up, with its levels, a list of zones and a search box.
- **Services, trainers and rare mobs.** Vendors, repair, innkeepers, mailboxes, trainers, spirit healers and more, with no other addon needed. Each has its own option in the menu; only innkeepers and mailboxes are on to begin with.
- **Boats, zeppelins, portals and flight masters.** Where each boat, zeppelin and portal goes, and your faction's flight masters.
- **World PvP towers and camps.** In the zone you're in they show who holds them. Off until you turn them on.
- **Dungeons and raids.** Their entrances, and their maps, floor by floor. Inside one, the map key opens its map, with you and your group on it.
- **Caves.** Zoom in on a cave, mine or crypt past the map's usual zoom, and its inside comes up, as the game's minimap shows it. Dungeons in one are marked at their own portals. Dire Maul's buildings come up too, with each wing's way in.
- **Quests.** Your quest log beside the map, with each quest's goals, story and rewards. Search it, and track, share or abandon a quest. Your quests are marked on the map, and a click shades where each is done; with Questie (Questie-335), its icons, tooltips and clicks instead.
- **GatherMate's places.** The veins, herbs, fishing pools, gas clouds and treasures saved or imported in GatherMate, each kind and each vein or herb with its own option. Off until you turn them on.
- **A short welcome.** The first time, it asks for your style and what you want on the map. `/openmap welcome` brings it back.
- **A settings window.** What the map shows, its look, sizes and zoom, in a window of its own. Open it from the map, a button by the minimap or the game's Interface options.
- **Two styles.** WoW Forever's, or a dark one like ElvUI's.
- **Fades while you move,** if you want it to, and as much as you say.
- **Resizable or full screen,** and it opens in combat.

Not in yet: map pins. In battlegrounds, the map key opens Blizzard's map. [wotlk/README.md](wotlk/README.md) has the details.

## Install

Download [openmap-wotlk-0.4.0.zip](https://github.com/LimitXR/openmap-wotlk/releases/download/v0.4.0/openmap-wotlk-0.4.0.zip) and unzip it into `Interface/AddOns`.

The world map key opens it. `/openmap` does too.

Or, from a copy of this repository, with Python:

```bash
python tools/wotlk/package.py "<your client>/Interface/AddOns"
```

## What's in this repository

- `wotlk/OpenMap`: the 3.3.5a addon.
- `wotlk/OpenMap_Places`: where the townsfolk are, for it. GPL version 3, from AzerothCore's data.
- `tools/wotlk`: the scripts that make its data and textures from a 3.3.5a client's files, and their tests.
- `tools/upstream`: the few scripts and images of the original that those use, unchanged. For the original addon and its docs, see [its own repository](https://github.com/openmap-world/openmap).

## Help build it

Pull requests are welcome, and so is a screenshot of a spot that looks off. [wotlk/README.md](wotlk/README.md) says how to build and test the port. Please don't report 3.3.5a problems to the original project: they belong here.

Playing WoW Forever? Get [the original](https://github.com/openmap-world/openmap).

## About Claude

The port is written with Claude (Anthropic's AI) as a coding partner, as the original is. The map's art is Blizzard's, not AI's.

## Licence and credits

The code, data tables and tools are MIT, see [LICENSE](LICENSE), but for `wotlk/OpenMap_Places`, which is under the [GPL version 3](wotlk/OpenMap_Places/LICENSE). The map art, minimap images and icons are Blizzard Entertainment's and aren't covered by it: [wotlk/OpenMap/Media/NOTICE.md](wotlk/OpenMap/Media/NOTICE.md) lists each texture and the script that makes it. Full credits are in [wotlk/CREDITS.md](wotlk/CREDITS.md).

This is a fan project, not affiliated with or endorsed by Blizzard Entertainment or the OpenMap project.
