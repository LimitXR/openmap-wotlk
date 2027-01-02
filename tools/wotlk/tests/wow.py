"""The addon in Lua 5.1 on a stand-in for the 3.3.5a client (client.lua)."""
import os
import unittest

from lupa.lua51 import LuaRuntime

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
ADDON = os.path.join(REPO, "wotlk", "OpenMap")


def read(*path):
    with open(os.path.join(ADDON, *path), encoding="utf-8") as f:
        return f.read()


def modules():
    """the files the toc lists, in order"""
    return [line.replace("\\", "/") for line in read("OpenMap.toc").splitlines() if line and not line.startswith("#")]


class Game(unittest.TestCase):
    """a character in Elwynn who logs in with the addon; `before` is Lua run first. It's not their first time with it, unless fresh"""

    def start(self, before="", login=True, measure=None, fresh=False):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        with open(os.path.join(HERE, "client.lua"), encoding="utf-8") as f:
            self.lua.execute(f.read())
        self.lua.execute(before)
        if not fresh:
            self.lua.execute("if OpenMapDB == nil then OpenMapDB = {} end")
        self.g, self.ns = self.lua.globals(), self.lua.table()
        self.T = self.g.T
        self.T.measure = measure
        run = self.lua.eval("function(src, name, ns) assert(loadstring(src, '@' .. name))('OpenMap', ns) end")
        for name in modules():
            run(read(*name.split("/")), name, self.ns)
        if login:
            self.T.Fire("ADDON_LOADED", "OpenMap")
            self.T.Fire("PLAYER_ENTERING_WORLD")
            self.assertEqual(self.errors(), [])
        self.W = self.ns.Window

    def do(self, text):
        return self.lua.execute(text)

    def tick(self, seconds=1 / 60):
        for _ in range(max(1, round(seconds * 60))):
            self.T.Tick(1 / 60)
        self.assertEqual(self.errors(), [])

    def errors(self):
        return list(self.T.errors.values())

    def open(self, seconds=2):
        self.W.Open()
        self.tick(seconds)

    def look(self, x, y, scale, seconds=1):
        self.W.CenterOn(x, y, scale)
        self.tick(seconds)

    def textures(self, part):
        """the shown textures whose file has part in it"""
        return [f for f in self.T.frames.values()
                if f.kind == "Texture" and f.shown and isinstance(f.file, str) and part in f.file]

    def script(self, widget, name, *args):
        return widget.scripts[name](widget, *args)

    def near(self, got, want, delta=0.01):
        for g, w in zip(got, want, strict=True):
            self.assertAlmostEqual(g, w, delta=delta)

    def zone(self, name, mx=0.5, my=0.5):
        return self.ns.Geometry.FromZone(name, mx, my)
