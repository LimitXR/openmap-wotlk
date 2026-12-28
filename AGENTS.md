# Instructions for AI coding agents

These rules apply to any automated assistant working in this repository (and are a good summary for people too).
[wotlk/README.md](wotlk/README.md) says what the port does and how it's built and tested.

## What this is

A port of [OpenMap](https://github.com/openmap-world/openmap), the seamless world map addon for WoW Forever, to the
3.3.5a client (build 12340, Lua 5.1, `## Interface: 30300`).

- `wotlk/OpenMap/`: the addon.
- `tools/wotlk/`: the scripts that make its data and textures from a 3.3.5a client's files, and the tests.
- `tools/upstream/`: the few files of the original the scripts use, unchanged. The rest of the original isn't here:
  read it in its own repository.

## Hard rules

1. **True to the game.** The map stays true to the original game's art style and intent. Art starts from Blizzard's, in
   the client's files; edits only mend what's blurry or broken, and add no places, landmarks or detail the game's own
   maps don't have. Facts (names, positions, levels) come from the game's tables or a source cited in the file.
2. **True to OpenMap.** What the original has is ported from its code and look, not made up anew.
3. **Generated files are generated.** Don't hand-edit anything a script writes: `wotlk/OpenMap/Media` but its
   `NOTICE.md`, and `Data` but `Levels.lua`. Change the script and rerun it, and commit both together.
4. **`tools/upstream/` isn't edited.** Changes to its scripts are made in the work folder's copy (`run_upstream.py`).
5. **Art stays credited.** A new texture gets a line in `wotlk/OpenMap/Media/NOTICE.md` (what it's cut from, which
   script makes it).
6. **Only MIT-compatible contributions.** Don't copy code, data or art from other addons unless their licence allows it
   (many map addons are "all rights reserved").
7. **No secrets, no personal data** in the repo: no keys, tokens, real names, emails or local paths. Never push, tag or
   release without the maintainer's go-ahead.
8. **Don't weaken the tests** to make a change pass.

## Verify every change

```bash
python -m unittest discover -s tools/wotlk/tests
python tools/wotlk/check_art.py
```

Both must pass. For anything visual, take a picture with `tools/wotlk/tests/shot.py` before and after, and look at it.
You can't run the game: say plainly what still needs an in-game check (new textures need a full client restart).

## Things that break silently here

- Single backslashes in texture paths (`"Map\947"`): use `"Map\\947"`.
- `a and f()` drops `f`'s extra return values (Lua 5.1).
- Changing Blizzard's frames or calling protected functions in combat: taint.
- A region at alpha 0 still costs its full size to draw: hide it.
- When scripting edits, write the script to a file rather than a shell heredoc: shell quoting mangles Lua and regex
  backslashes.

## Style

Match the surrounding code: tabs in Lua, short comments that say why (not what), plain names, no new dependencies without
a reason. Text the player reads goes through `ns.L["..."]`, with its Spanish in `wotlk/OpenMap/Locales/es.lua`. Keep
changes focused. Docs are plain and specific: say what a thing does, not how great it is.
