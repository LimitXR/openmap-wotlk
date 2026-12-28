"""Puts the 3.3.5a addon, with its licence and credits, into a client's AddOns folder or a zip.

    python tools/wotlk/package.py <AddOns folder>
    python tools/wotlk/package.py <out.zip>

Into AddOns it writes only the OpenMap folder, and stops if there's one that isn't this port's (OpenMap for
another client, say). Restart the game afterwards: it finds new files at start-up.
"""
import os
import shutil
import sys
import zipfile

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ADDON = os.path.join(REPO, "wotlk", "OpenMap")
OURS = "https://github.com/LimitXR/openmap-wotlk"          # the toc's X-Website


def files():
    """(path in the addon, file) for everything it needs"""
    out = [("LICENSE", os.path.join(REPO, "LICENSE")), ("CREDITS.md", os.path.join(REPO, "wotlk", "CREDITS.md"))]
    for folder, inside, names in os.walk(ADDON):
        inside[:] = [d for d in inside if not d.endswith((".new", ".old"))]       # (a set still being baked)
        for name in names:
            if name.endswith((".lua", ".toc", ".xml", ".blp", ".md")):
                path = os.path.join(folder, name)
                out.append((os.path.relpath(path, ADDON).replace(os.sep, "/"), path))
    return sorted(out)


def is_ours(folder):
    try:
        with open(os.path.join(folder, "OpenMap.toc"), encoding="utf-8") as f:
            return OURS in f.read()
    except (OSError, UnicodeDecodeError):
        return False


def install(addons):
    if os.path.basename(os.path.normpath(addons)).lower() != "addons" or not os.path.isdir(addons):
        sys.exit("not an AddOns folder: %s" % addons)
    out = os.path.join(addons, "OpenMap")
    if os.path.lexists(out) and not is_ours(out):
        sys.exit("%s is there already and isn't this port: nothing was written. Move it away first." % out)
    half = [n for n in os.listdir(os.path.join(ADDON, "Media")) if n.endswith((".new", ".old"))]
    if half:
        sys.exit("a set of textures is still being baked, or was cut short: %s" % ", ".join(half))
    # (the toc first: a copy cut short is still known as this port's)
    todo = sorted(files(), key=lambda f: f[0] != "OpenMap.toc")
    for name, path in todo:
        to = os.path.join(out, *name.split("/"))
        os.makedirs(os.path.dirname(to), exist_ok=True)
        shutil.copyfile(path, to)
    # what an older version had and this one hasn't: only its own kinds of files, only in this port's folder
    have = {name.casefold() for name, _ in todo}                  # (Windows keeps an older folder's capitals)
    for folder, _, names in os.walk(out):
        for name in names:
            path = os.path.join(folder, name)
            if name.endswith((".lua", ".xml", ".blp")) and os.path.relpath(path, out).replace(os.sep, "/").casefold() not in have:
                os.remove(path)
    return out, len(todo)


def pack(out):
    todo = files()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, path in todo:
            z.write(path, "OpenMap/" + name)
    return out, len(todo)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    print("%s: %d files" % (pack if sys.argv[1].lower().endswith(".zip") else install)(sys.argv[1]))
