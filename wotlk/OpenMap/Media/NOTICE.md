# Where these images come from

World of Warcraft's map art is Blizzard Entertainment's; it isn't covered by OpenMap's MIT licence. All of it
here, but for Hyjal (below), is cut from a World of Warcraft 3.3.5a (12340, enUS) client's own maps (`Interface\WorldMap`), by the scripts
in `tools/wotlk/`: `extract.py` reads it, `run_upstream.py` makes the masks with OpenMap's own tools, and `world.py`
and `bake.py` write the images.

- `Tiles/`, `Far/`: Kalimdor and the Eastern Kingdoms, their zone maps joined (each zone's map and its explored-area
  pieces, colour-matched at their borders). Where no zone's map goes there are mountains, woven by `ground.py` and
  `scenery.py` from the ranges drawn on the Arathi Highlands, Hinterlands and Wetlands maps, in the colours of the
  zones round them. The sea is the world map's, with the shading lines the zones' maps have along their coasts.
  Hyjal, which has no map in this client, is Turtle WoW's: drawn by that private server's team, not by Blizzard, over the same ground.
  `hyjal.py` lays it where that ground is and gives its paper the colour of the land round it. It isn't under OpenMap's MIT licence.
- `Shore/`: what goes over the terrain, close up: the same sea from the game's own coast, and those mountains, in the colours
  of the minimap round them, over ground the game never finished (`tools/wotlk/made.py` finds it in the terrain files).
- `World/`, `Lands/`: the world map and the maps of Kalimdor, the Eastern Kingdoms and Northrend, on one sea, without
  the big names lettered on them, which the addon letters itself. What was under the letters is mended from the art
  round them (`lettering.py`) and, for Kalimdor and part of the Eastern Kingdoms, from OpenMap's own cleaned copies
  of Blizzard's maps (`tools/upstream/art`). `world.py` moves each land whole to where the game has it, and takes away
  Gilneas, which this client's world hasn't got.
- `Outland/`: Outland, by `outland.py`, in folders as those above. `Lands/`: the game's map of it, whose lettered name is covered
  with a piece of the same map's void, as the addon letters it itself. `Tiles/`: its zones' maps joined where the
  client has them and cut along the edge of the land in the game's own pictures (`textures\Minimap`), on that map's void. Where a
  zone's map stops short of that edge, the tone of the land next to it goes on. `Shore/`: that void alone, for over the terrain's black one. `Cities/`,
  `Plain/`: Shattrath's map, cut down to the city. `Fog/`, `Bare/`: as below.
- `Northrend/`: Northrend's zones, by `northrend.py`, in folders as those above. `Tiles/`: their maps joined where the client has
  them, each on the land its terrain files give it, and cut along the coast those have, on Azeroth's sea. Names lettered across a
  border or the coast are carried over it from their own map, and the torn frames of the maps are mended in the tone of the land next to them.
  `Shore/`: the sea alone, for over the terrain. `Cities/`, `Plain/`: Dalaran's map, cut down to the city. `Inside/`: the game's
  own minimap picture of the city from above. `Fog/`, `Bare/`: as below.
- `Names/`: the names of the continents, Outland and the seas, lettered by `names.py` with the client's own font (`Fonts/FRIZQT__.TTF`),
  in English and Spanish.
- `Stain.blp`: the mottling of the open sea of the Stranglethorn Vale map, made to repeat.
- `Inside/`: Ironforge, the Undercity and the Exodar from inside, for close up: the game's own minimap pictures of their rooms
  (`textures\Minimap`), put together by `inside.py` where the terrain files say each city stands.
- `Caves/`: caves and mines from inside, for close up: the game's own minimap pictures of their rooms (`textures\Minimap`), put
  together by `caves.py` where the terrain files say each stands; rooms the client has all but black are lit so they can be seen.
  Dire Maul's buildings, which aren't under the ground, are there too.
- `Cities/`: the city maps, cut down to the city. `Plain/`: the same without the names lettered on them, for when the addon letters
  them itself (`places.py`, `lettering.py`: mended with pieces of the same map from round each name). `Banners/`: the zones' maps' name banners for them (`banners.py`,
  mostly with the outlines OpenMap traced).
- `Dungeons/`: the maps of the classic and Burning Crusade dungeons and raids, as Blizzard drew them for later versions of the
  game, unchanged. This client hasn't got them: `points.py` copies them from the archive players share as `patch-enUS-M.MPQ`.
- `Marks/Boat.blp`: the boats' icon, a later client's `Interface\Garrison\ShipsCargoShipMap.blp` (the one OpenMap uses there),
  unchanged but for the smaller sizes `points.py` adds.
- `Marks/Vendor.blp`: Blizzard's later cursor (`Buy`), as NeticSoul's
  [Retail Cursor Pack](https://github.com/NeticSoul/retail-cursor-pack) (`patch-y.mpq`) has it for this client. `points.py` takes the
  pointer out of its corner and centres it.
- `Marks/Dungeon.blp`, `Raid.blp`: Blizzard's later whirls, cut by `points.py`, unscaled, from
  [DragonUI](https://github.com/NeticSoul/DragonUI)'s `Textures/WorldMap/mappins.blp`.
- `Marks/Quest.blp`, `QuestLit.blp`, `QuestDone.blp`, `QuestDoneLit.blp`: the round marks of your own quests, from
  [Questie](https://github.com/Aldori15/Questie)'s version for this client (`Icons/poi_*.blp`), given smaller sizes by `quests.py`. Questie says
  their licence is unclear and to take them as all rights reserved: they aren't Blizzard's, nor under this addon's licence.
- `Marks/QuestRim.blp`: the edge of a quest's area, the client's `Interface\WorldMap\UI-QuestBlob-Outside.blp` with clear px
  round it, by `quests.py`.
- `Marks/Spirit.blp`, `Rare.blp`: pieces of a later client's sheet of map icons
  (`Interface\Minimap\ObjectIconsAtlas`), cut by `points.py`, unscaled, from the copy that comes with Questie-335
  (`Icons/instance_icons.blp`).
- `Marks/Portal*.blp`: the portals' icons, the client's own for the mages' portals (`Interface\Icons\Spell_Arcane_Portal*.blp`), cut round
  by `points.py` along their ring, without the black corners and the button's rim.
- `Bare/`: the zones' own maps as they are before each area is explored.
- `Fog/`: shades only (white, with a shape in the alpha), from the shapes of the zones' explored-area pieces.
