# Where these images come from

World of Warcraft's map art is Blizzard Entertainment's; it isn't covered by OpenMap's MIT licence. All of it
here is cut from a World of Warcraft 3.3.5a (12340, enUS) client's own maps (`Interface\WorldMap`), by the scripts
in `tools/wotlk/`: `extract.py` reads it, `run_upstream.py` makes the masks with OpenMap's own tools, and
`bake.py` writes the images.

- `Tiles/`, `Far/`: Kalimdor and the Eastern Kingdoms, their zone maps joined (each zone's map and its explored-area
  pieces, colour-matched at their borders). Land no zone's map covers is the blank parchment of the Westfall map.
- `Sea.blp`: a stretch of the open sea of the Stranglethorn Vale map, made to repeat.
- `Cities/`: the city maps, their paper frame left out.
- `Fog/`: shades only (white, with a shape in the alpha), from the shapes of the zones' explored-area pieces.
