"""Runs upstream's own map tools (tools/upstream) for the 3.3.5a zones extract.py laid out.

    python tools/wotlk/run_upstream.py <work folder> [step ...]     (all steps if none is named)

They run from a copy in the work folder, as a client of their own there: upstream's files stay as they
are, and what's made for WoW Forever's maps (hand edits, banner and city cuts, painted gaps) isn't
there to be picked up. They download what they miss, which would be Forever's art: here they can't.
"""
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
UPSTREAM = os.path.join(REPO, "tools", "upstream")
TOOLS = ("map-preview/render.py", "map-preview/gapfill.py", "map-preview/zoneart.py", "map-grade/grade.py", "map-textures/blp.py")
FEATHERS = ("MapFeather.tga", "MapFeatherRound.tga", "MapFeatherThin.tga", "MapFeatherWide.tga")   # (make.py's: no game art)

CLIENTS = '''import os
HOME = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
NAME, FOLDER, BUILD, PRODUCT = "wotlk", "Wotlk", "3.3.5.12340", ""
REPO = os.path.join(HOME, "upstream")
DATA, TEX = os.path.join(HOME, "data"), os.path.join(HOME, "tex")
CLIENTS = {NAME: {"folder": FOLDER, "build": BUILD, "product": PRODUCT}}
'''

RUN = '''import os, runpy, socket, sys
def closed(*a, **k): raise RuntimeError("no network: a texture the 3.3.5a client should have is missing")
socket.socket.connect = socket.create_connection = closed
import urllib.request
urllib.request.urlopen = closed
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "tools"))
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
'''

# what each step runs; a line's steps run together, once the line before is done
STEPS = (
    {"grade": ("tools/map-grade/grade.py", "{data}/Reveal.lua", "{cache}", "{data}/Grade.lua", "{tex}/MapBand", "{out}")},
    {"land": ("tools/map-preview/render.py", "{db2}", "{cache}", "{out}", "--bake-land")},
    {"edges": ("tools/map-preview/render.py", "{db2}", "{cache}", "{out}", "--bake-edges")},
    {"territory": ("tools/map-preview/render.py", "{db2}", "{cache}", "{out}", "--bake-territory"),
     "zoneland": ("tools/map-preview/render.py", "{db2}", "{cache}", "{out}", "--bake-zone-land")},
    {"gapfill": ("tools/map-preview/gapfill.py", "{db2}", "{cache}", "--rerender"),
     "fog": ("tools/map-preview/render.py", "{db2}", "{cache}", "{out}", "--bake-fog")},
)


def without_sources(text):
    """gapfill.py without its classic maps from other clients: 3.3.5a's own zone maps are those"""
    text, found = re.subn(r"\nCOAST_SOURCES = \[\{\n.*?\n\}\]\n", "\nCOAST_SOURCES = []\n", text, count=1, flags=re.S)
    if not found:
        raise SystemExit("gapfill.py: COAST_SOURCES isn't where it was; look at what changed upstream")
    return text


def by_ground(text):
    """render.py taking a zone for the continent whose ground it's on: the two continents' maps overlap
    on the plane, and Azshara's middle is on both"""
    was = 'mine = [m for m in zones if reveal.get(m["art"])'
    if text.count(was) != 2:              # (zone_borders, terr_shared)
        raise SystemExit("render.py: a continent's zones aren't picked as they were; look at what changed upstream")
    return text.replace(was, 'mine = [m for m in zones if assign[m["id"]][0]["MapID"] == assign[c["id"]][0]["MapID"] and reveal.get(m["art"])')


CHANGES = {"map-preview/gapfill.py": without_sources, "map-preview/render.py": by_ground}


def prepare(work):
    """the tools' copy, <work>/upstream; what they read and write is <work>/data and <work>/tex"""
    home = os.path.join(work, "upstream")
    if os.path.isdir(home):
        shutil.rmtree(home)
    for name in TOOLS:
        target = os.path.join(home, "tools", name)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(os.path.join(UPSTREAM, name), encoding="utf-8") as f:
            text = f.read()
        with open(target, "w", encoding="utf-8", newline="\n") as f:
            f.write(CHANGES.get(name, str)(text))
    for name, text in (("tools/clients.py", CLIENTS), ("run.py", RUN)):
        with open(os.path.join(home, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    data, tex = os.path.join(work, "data"), os.path.join(work, "tex")
    for d in (data, tex):
        os.makedirs(d, exist_ok=True)
    for name in FEATHERS:
        shutil.copyfile(os.path.join(UPSTREAM, "art", name), os.path.join(tex, name))
    for name in ("Gaps", "Banners", "Minimap"):       # (none of these here, but the tools open them)
        with open(os.path.join(data, name + ".lua"), "w", encoding="utf-8") as f:
            f.write("-- (none)\n")
    return home


def command(work, script, *args):
    home = os.path.join(os.path.abspath(work), "upstream")
    return [sys.executable, "-P", os.path.join(home, "run.py"), os.path.join(home, *script.split("/")), *args]


def run(work, only=()):
    work = os.path.abspath(work)
    if not only or not os.path.isdir(os.path.join(work, "upstream")):
        prepare(work)
    folders = {n: os.path.join(work, n) for n in ("data", "tex", "cache", "db2")}
    folders["out"], logs = os.path.join(work, "preview"), os.path.join(work, "logs")
    os.makedirs(logs, exist_ok=True)
    for together in STEPS:
        running = {}
        for name, (script, *args) in together.items():
            if only and name not in only:
                continue
            log = open(os.path.join(logs, name + ".log"), "w", encoding="utf-8")
            running[name] = (subprocess.Popen(command(work, script, *(a.format(**folders) for a in args)),
                                              stdout=log, stderr=subprocess.STDOUT, env=dict(os.environ, PYTHONUTF8="1")), log)
        for name, (process, log) in running.items():
            process.wait()
            log.close()
        for name, (process, _) in running.items():
            print(name, "done" if process.returncode == 0 else "FAILED: logs/%s.log" % name, flush=True)
        if any(p.returncode for p, _ in running.values()):
            raise SystemExit(1)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    run(sys.argv[1], sys.argv[2:])
