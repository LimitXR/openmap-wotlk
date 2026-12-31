# From the original OpenMap

What the port's scripts use of [OpenMap](https://github.com/openmap-world/openmap), unchanged, as of its commit
`cb40f458` (2026-12-18). By the OpenMap contributors, MIT licence (`LICENSE` at the top of this repository).

| Here | There |
|---|---|
| `map-preview/`, `map-grade/`, `map-textures/` | `tools/`, the same folders |
| `art/MapFeather*.tga`, `art/MapHatch.tga` | `OpenMap/Media/Textures/Forever/` |
| `data/` | `OpenMap/Data/Forever/` |
| `art/1414 Kalimdor.png`, `art/1415 Eastern Kingdoms.png` | `art/edits/edited/` |

`map-preview`, `map-grade`: how the zones are placed, joined and shaded. `tools/wotlk/run_upstream.py` runs them from a
copy in the work folder and makes its few changes there. `map-textures/blp.py` writes the game's image format.

`data`: where the bosses are on the older dungeons' maps, and those maps' floors (`tools/wotlk/points.py`).

The two maps are Blizzard Entertainment's art, with the names painted out by OpenMap, and `MapHatch.tga` is the wave
strokes cut from Blizzard's map of Kalimdor: the MIT licence doesn't cover those. The feathers are plain masks.

Don't edit these files: to bring in a newer version, copy it over and update the commit above.
