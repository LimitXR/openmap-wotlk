# OpenMap for WoW 3.3.5a

One seamless map of Azeroth, Northrend with it, and one of Outland, for the 3.3.5a client (build 12340), a backport of
[OpenMap](https://github.com/openmap-world/openmap). In English and Spanish.

- Drag to move, wheel to zoom toward the cursor, from Blizzard's world map down to a single camp. Click a zone to go
  into it, right-click to go back out, middle-click to find yourself. The path at the top does the same, and the Zones button
  lists each continent's zones with their levels. The zone a click would go into lights up under the cursor.
- Northrend's zones are joined on Azeroth's sea, cut along the coasts its terrain files have, with Dalaran in its place.
- Outland is a map of its own, its seven zones and Shattrath joined on Blizzard's starry void. With a whole world in view, a
  right click opens the game's cosmic map: click Azeroth or Outland there. The map opens on the world you're in.
- Zoomed in, the game's own terrain images come in over the painted map, cut along its coasts.
  City maps appear in place as you get closer, and give way to the terrain a little later; Ironforge, the Undercity and the Exodar show the game's pictures from inside, and Dalaran its own from above.
- Caves, mines and other places underground: zoom in on one, past where the map's zoom ends elsewhere, and it comes up from under the ground, as the game's minimap shows it inside. Open
  the map in one and it's there. An option in the menu turns them off.
- Place names, if you turn them on in the menu, stay readable up close: zones' as you've explored them, and cities'.
- Where the game has no zone, there are mountains, as on Blizzard's maps, however close you look. Hyjal is there, though nobody can go in: its map,
  and close up the ground the game has for it.
- Land you haven't explored is shown, darkened, or hidden under its zone's blank map, as you like.
- Your arrow, your group in class colours, your body while you're a ghost, the zone under the cursor with its levels, coordinates and a search box.
- Boats and zeppelins with where they go (click one to see its other end), your faction's flight masters, and the ways into
  dungeons and raids, once you're zoomed in on a zone. Ways in by one another are one icon until you're closer; one deep in a cave is
  marked at the way down to it, and at its own portal once the cave shows. Dire Maul's wings are a list at its gate, each with its own map; zoom in past it and its buildings come up, as caves do, with each wing's doors. Its back door is marked too.
- The towers and camps the two sides fight over out in the world, Wintergrasp's too, an option that's off to begin with. In the zone you're in they show who holds them, as the
  client knows it; elsewhere they're grey.
- The maps of dungeons and raids: click a way in, or search for one, for its map, and the button by its
  name lists its floors; a right click goes back. Inside, the map key opens
  that map with you and your group on it. In Classic's and the Burning Crusade's, whose maps come with the addon, it can be the world map if you'd rather (an option in the menu). For you to show in the older ones the client needs their maps too (`patch-enUS-M.MPQ`).
- Vendors, repairers, innkeepers, mailboxes, trainers by profession, spirit healers, rare mobs, portals (click one to see where it comes out) and more, each its own option in
  the menu, all but innkeepers, mailboxes and portals off to begin with. No other addon is needed: where they are comes in the `OpenMap_Places` folder.
- Your quest log beside the map, each quest with its goals: search it, tick a quest to track it, and set its letters' size in
  the menu. Click one to read it, with its rewards, and, with Questie, to go to where its goals are; there, or with a
  right click on the list, you can share, track or abandon it.
- Without Questie, your own quests are on the map as the client knows them: three dots where each is done, a "?" where it's handed in. Click one for its page, and for where it's done, shaded blue.
- Questie's quest icons (Questie-335), with Questie's own tooltips and clicks. Its settings for them apply here too, but for the
  colour it tints each quest's with, which darkens them. The trainers,
  auction houses and other services you have it mark can show too, an option in the menu that's off to begin with, but for the ones OpenMap's own icons already show.
- With GatherMate or GatherMate2, what it has saved or imported: veins, herbs, fishing pools, gas clouds and treasures, off to begin with. They're picked in the
  menu, one by one if you like, apart from GatherMate's own filters; those close together are one icon. They have a size of their own. GatherMate's data is only read.
- The menu is a window of its own: what the map shows, its look, sizes and zoom. The OpenMap button on the map's edge opens it,
  and so do the minimap button and the game's Interface options, under AddOns.
- Over the OpenMap button, three more: find me, the quest log and the fade while you move. The arrow folds them away. They go in the
  corner of the map you pick, at the size you like.
- The first time, a short welcome asks for the style and what you want on the map, with the usual choices ticked. `/openmap welcome` brings it back.
- Two styles in the menu: WoW Forever's, and a dark one like ElvUI's, in the colour yours has.
- The map can fade while you move, as much as you say: both are in the menu, under Look.
- Resizable or full screen; it remembers its place for each character.

It has a window of its own rather than a place inside Blizzard's map, unlike the original: that's what lets it open and
be resized in combat on this client.

The world map key opens it wherever it can show you. In battlegrounds the key opens Blizzard's map. If you'd rather it opened the game's map or another addon's, that's in the menu, under More.
`/openmap` opens it too; `/openmap status` says how many images are loaded.

## Install

Download the [latest release](https://github.com/LimitXR/openmap-wotlk/releases/latest) and put its two folders, `OpenMap` and `OpenMap_Places`, into your client's `Interface/AddOns`. Or, from a
copy of this repository:

```bash
python tools/wotlk/package.py "<your client>/Interface/AddOns"
```

Close the game first: it only finds new files at start-up. The script writes only the `OpenMap` and `OpenMap_Places`
folders and stops if there's one that isn't this port's.

## Build and test

The tools need Python 3.12+ with `pillow`, `numpy`, `scipy` and `lupa`. The data and textures under
`wotlk/OpenMap/Data` and `Media` are made from a 3.3.5a client's own archives by the scripts in `tools/wotlk`
(`extract.py`, `run_upstream.py`, `bake.py`, `world.py`, `outland.py`, `northrend.py`, `names.py`, `made.py`, `hyjal.py`, `minimap.py`, `inside.py`, `caves.py`, `places.py`, `points.py`, `quests.py`): don't edit them by hand. `wotlk/OpenMap_Places/Places.lua` is
`folk.py`'s, from Questie-335's tables and AzerothCore's.

```bash
python -m unittest discover -s tools/wotlk/tests     # the addon on a stand-in client, and the tools
python tools/wotlk/check_art.py                      # the baked textures
python tools/wotlk/tests/shot.py out.png Elwynn 12   # a picture of the addon as it lays itself out
OPENMAP_PLAYS=2000 OPENMAP_SEEDS=5 python tools/wotlk/tests/test_play.py   # a longer go of the one that does anything in any order
```

Some tests need the client's folder in `OPENMAP_WOTLK` and the tools' work folder in `OPENMAP_WORK`, and are
skipped without them.

Credits: [CREDITS.md](CREDITS.md). `OpenMap_Places` is under the GPL version 3, not MIT: see [its README](OpenMap_Places/README.md).
