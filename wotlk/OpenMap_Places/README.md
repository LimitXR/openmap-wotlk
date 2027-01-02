# OpenMap: places

Where the 3.3.5a world's vendors, repairers, innkeepers, bankers, auctioneers, stable masters, trainers, mailboxes, rare
mobs and portals are, for OpenMap to show. OpenMap works without this folder; those icons need it.

**This folder isn't MIT like OpenMap.** It's under the GNU General Public License, version 3 ([LICENSE](LICENSE)): you can use,
change and share it, keeping that licence and these credits. It comes with no warranty.

- The places are [AzerothCore](https://github.com/azerothcore/azerothcore-wotlk)'s, by its authors (GPL version 2 or later).
- They're read from the tables that Questie-335, the version for this client of
  [Questie](https://github.com/Questie/Questie) by its authors (GPL version 3), generates from AzerothCore's;
  the portals, straight from AzerothCore's `gameobject` table.
- Changed on 2026-12-31 and 2027-01-01 for OpenMap: only those people, placed on OpenMap's map; whoever walks about is at one place; people of
  holidays and the makers' tests are left out, and so are the portals that come and go with quests. The script that does it is
  [tools/wotlk/folk.py](https://github.com/LimitXR/openmap-wotlk/blob/main/tools/wotlk/folk.py): run it to make `Places.lua` again.

The names and characters are Blizzard Entertainment's. Not affiliated with or endorsed by Blizzard, AzerothCore or Questie.
