"""The window and what it draws, on the stand-in client."""
import os
import re
import unittest

import wow


class Drawing(wow.Game):
    def setUp(self):
        self.start()

    def tiles(self, folder):
        return {t.file.rsplit("\\", 1)[1] for t in self.textures("\\Media\\%s\\" % folder)}

    def test_every_picture_is_in_the_addon(self):
        self.ns.Set("unexplored", "hide")
        self.open(1)
        for x, y, scale in ((501, 334, 0), (290, 336, 12), (735, 450, 14), (833, 90, 6)):
            self.look(x, y, scale, 2)
        files = {f.file for f in self.T.frames.values() if f.kind == "Texture" and isinstance(f.file, str) and "\\OpenMap\\" in f.file}
        self.assertGreater(len(files), 300)
        for f in files:
            path = f.split("\\OpenMap\\")[1].replace("\\", os.sep) + ".blp"
            self.assertTrue(os.path.exists(os.path.join(wow.ADDON, path)), path)
        self.assertEqual(self.ns.Layers.failed, 0)

    def test_opens_on_the_player(self):
        self.W.Open()
        self.tick()
        v = self.W.view
        self.near((v.x, v.y, v.scale), (*self.zone("Elwynn"), 12))

    def test_opens_where_it_was_left(self):
        self.ns.Set("openAt", "last")
        self.open()
        self.look(300, 250, 7)
        self.W.Close()
        self.W.Open()
        self.near((self.W.view.x, self.W.view.y, self.W.view.scale), (300, 250, 7))

    def test_coarse_tiles_until_the_fine_ones_are_in(self):
        self.W.Open()
        self.tick()
        self.assertTrue(self.tiles("Far"))
        self.tick(1)
        self.assertTrue(self.tiles("Tiles"))
        self.assertEqual(self.tiles("Far"), set())
        self.look(735, 450, 3)
        self.assertEqual(self.tiles("Tiles"), set())
        self.assertTrue(self.tiles("Far"))

    def test_little_is_loaded_in_a_frame(self):
        self.open(1)
        self.W.CenterOn(501, 334, 0)
        count, most, small = self.ns.Layers.made, 0, 0
        for _ in range(200):
            before = len(self.T.frames)
            self.tick()
            new = [f for f in list(self.T.frames.values())[before:] if f.kind == "Texture"]
            most = max(most, sum(4 if "Far\\" in f.file or "Tiles\\" in f.file else 1 for f in new))
            small = max(small, len(new))
        self.assertLessEqual(most, 16)
        self.assertLessEqual(small, 16)
        self.assertGreater(self.ns.Layers.made, count + 300)

    def test_a_still_map_is_not_drawn_again(self):
        self.open(3)
        draws = []
        self.W.OnDraw(lambda: draws.append(1))
        self.tick(1)
        self.assertEqual(draws, [])

    def test_the_sea_covers_the_window(self):
        self.open()
        sea = next(f for f in self.T.frames.values() if f.backdrop and f.backdrop.bgFile.endswith("Media\\Sea"))
        for x, y, scale in ((501, 334, 0), (20, 20, 3), (735, 450, 12), (980, 650, 64), (300.3, 77.7, 21.5)):
            self.look(x, y, scale)
            left, up = list(sea.point.values())[3:]
            self.assertTrue(left <= 0 <= up)
            self.assertGreaterEqual(left + sea.w, self.W.view.w)
            self.assertGreaterEqual(sea.h - up, self.W.view.h)
            v = self.W.view                         # and it stays with the land: a repeat begins at whole multiples
            for at in v.ToWorld(v, left, -up):
                self.assertAlmostEqual(at / self.ns.SeaSize, round(at / self.ns.SeaSize), 2)

    def test_missing_picture(self):
        self.T.missing["23_14"] = True
        self.open()
        self.assertEqual(self.ns.Layers.failed, 1)
        self.assertNotIn("23_14", self.tiles("Tiles"))

    def test_textures_are_used_again(self):
        self.open(1)
        for k in range(60):
            self.look(150 + (k % 20) * 40, 120 + k // 20 * 180, 30, 0.4)
        near = [f for f in self.T.frames.values() if f.kind == "Texture" and isinstance(f.file, str) and "Minimap\\" in f.file and len(f.file) > 40]
        self.assertGreater(self.ns.Layers.made, 250)
        self.assertLess(len(near), 200)


class Unexplored(wow.Game):
    def shades(self):
        return self.textures("\\Media\\Fog\\Elwynn_")

    def test_dark_hide_show(self):
        self.start()
        self.open()
        dark = self.shades()
        self.assertGreater(len(dark), 3)
        self.assertIn("Elwynn_border", {t.file.rsplit("\\", 1)[1] for t in dark})
        self.ns.Set("unexplored", "hide")
        self.tick(1)
        self.assertEqual(len(self.shades()), 3 * len(dark))
        self.assertGreater(self.shades()[0].colour[1], 0.4)
        self.ns.Set("unexplored", "dark")
        self.tick(1)
        self.assertEqual(len(self.shades()), len(dark))
        self.assertLess(self.shades()[0].colour[1], 0.1)
        self.ns.Set("unexplored", "show")
        self.tick(1)
        self.assertEqual(self.shades(), [])

    def test_moving_the_map_only_moves_the_shades(self):
        self.start()
        self.open()
        cost = {}
        for how in ("dark", "hide"):
            self.ns.Set("unexplored", how)
            self.look(501, 334, 0, 3)
            self.T.points, self.T.colours = 0, 0
            self.W.Redraw()
            self.tick()
            cost[how] = self.T.points
            self.assertEqual(self.T.colours, 0)
        self.assertEqual(cost["hide"], cost["dark"])                # (the shades over a shade go with it)

    def test_exploring_lifts_the_shade(self):
        self.start()
        self.open()
        shown = {t.file.rsplit("\\", 1)[1] for t in self.shades()}
        key, piece = next((k, p) for k, p in self.ns.Fog.Elwynn.items() if k != "border" and p[1] in shown)
        self.do("T.explored.Elwynn = { { %s } }" % key.replace(":", ","))
        self.T.Fire("UI_INFO_MESSAGE", "Discovered: Goldshire")
        self.tick(1)
        self.assertEqual({t.file.rsplit("\\", 1)[1] for t in self.shades()}, shown - {piece[1], "Elwynn_border"})

    def test_a_piece_is_where_the_table_says(self):
        self.start()
        self.open()
        for key, piece in self.ns.Fog.Elwynn.items():
            tex = [t for t in self.shades() if key != "border" and t.file.endswith("\\" + piece[1])]
            if tex:
                w, h, x, y = map(int, key.split(":"))
                x0, y0, x1, y1 = self.ns.Geometry.Rect("Elwynn")
                sx, sy = self.W.view.ToScreen(self.W.view, x0 + (x1 - x0) * x / 1002, y0 + (y1 - y0) * y / 668)
                self.near(list(tex[0].point.values())[3:], (sx, -sy))
                self.near((tex[0].w, tex[0].h), (w / 1002 * (x1 - x0) * 12, h / 668 * (y1 - y0) * 12))


class Cities(wow.Game):
    def test_fades_in(self):
        self.start()
        self.ns.Set("terrain", False)
        alpha = self.ns.Layers.CityAlpha
        self.assertEqual([alpha("Stormwind", s) for s in (4, 8, 11, 14, 32)], [0, 0, 0.5, 1, 1])
        self.open()
        self.look(*self.zone("Stormwind"), 16)
        self.assertEqual(len(self.textures("\\Cities\\Stormwind_")), 12)
        self.look(*self.zone("Stormwind"), 7)
        self.assertEqual(self.textures("\\Cities\\"), [])

    def test_gives_way_to_the_terrain(self):
        self.start()
        self.assertAlmostEqual(self.ns.Layers.CityAlpha("Stormwind", 60), 0.5)
        self.assertEqual(self.ns.Layers.CityAlpha("Undercity", 60), 1)      # (what's above it isn't the city)


class Terrain(wow.Game):
    def drawn(self):
        return self.textures("Textures\\Minimap\\")

    def test_mix(self):
        self.start()
        mix = self.ns.Terrain.Mix
        self.near([mix(s) for s in (1, 20, 27, 34, 48, 64)], [0, 0, 0.225, 0.45, 0.85, 0.85])
        self.ns.Set("terrain", False)
        self.assertEqual(mix(64), 0)

    def test_the_players_own_tile_is_under_them(self):
        self.start()
        self.open()
        self.assertEqual(self.drawn(), [])
        self.look(*self.zone("Barrens", 0.52, 0.30), 50)
        name = self.tile_at(*self.zone("Barrens", 0.52, 0.30))
        tex = [t for t in self.drawn() if t.file.endswith("\\%s.blp" % name)]
        self.assertEqual(len(tex), 1)
        px, py = self.W.view.w / 2, self.W.view.h / 2
        x, y = list(tex[0].point.values())[3:]
        self.assertTrue(x <= px <= x + tex[0].w and -y <= py <= -y + tex[0].h)
        self.assertAlmostEqual(tex[0].alpha, 0.85)

    def tile_at(self, x, y):
        for g in self.ns.Minimap.values():
            if hasattr(g, "keys") and g.tiles:
                cell = int((x - g.left) // g.size) * 100 + int((y - g.top) // g.size)
                if g.tiles[cell]:
                    return g.tiles[cell]
        return None

    def test_all_of_a_coast_is_covered(self):
        self.start()
        self.open()
        for x, y in ((665, 500), (340, 430), (20, 230), (838, 40), (500, 300)):      # each has sea in view
            self.look(x, y, 50)
            v = self.W.view
            boxes = [(*list(t.point.values())[3:], t.w, t.h) for t in self.T.frames.values()
                     if t.kind == "Texture" and t.shown and abs(t.alpha - 0.85) < 1e-6 and t.point]
            for i in range(0, int(v.w), 60):
                for j in range(0, int(v.h), 60):
                    self.assertTrue(any(a <= i <= a + w + 1 and -b <= j <= -b + h + 1 for a, b, w, h in boxes), (x, y, i, j))

    def test_off(self):
        self.start()
        self.ns.Set("terrain", False)
        self.open()
        self.look(*self.zone("Elwynn"), 60)
        self.assertEqual(self.W.view.scale, 32)
        self.assertEqual(self.drawn(), [])

    def test_unexplored_land_stays_dark_over_it(self):
        self.start()
        self.open()
        self.look(*self.zone("Elwynn"), 50)
        level = lambda ts: {t.parent.level for t in ts}
        self.assertLess(max(level(self.drawn())), min(level(self.textures("\\Fog\\"))))
        self.assertLess(max(level(self.textures("\\Fog\\"))), self.ns.Units.arrow.parent.level)


class TheWindow(wow.Game):
    def setUp(self):
        self.start()

    def press(self):
        self.T.down = True
        self.script(self.W.area, "OnMouseDown", "LeftButton")

    def test_drag(self):
        self.open()
        x = self.W.view.x
        self.press()
        self.T.cursor[1] = 120
        self.tick()
        self.assertAlmostEqual(self.W.view.x, x - 10, 3)
        self.T.down = False                         # let go outside the window
        self.T.cursor[1] = 500
        self.tick(0.1)
        self.assertAlmostEqual(self.W.view.x, x - 10, 3)

    def test_reopening_mid_drag(self):
        self.open()
        self.press()
        self.W.Close()
        self.T.cursor[1] = 500
        self.W.Open()
        x = self.W.view.x
        self.tick()
        self.assertEqual(self.W.view.x, x)

    def test_wheel(self):
        self.open()
        self.T.cursor = self.lua.table(300, 700)
        v = self.W.view
        spot = v.ToWorld(v, 300, 200)
        for _ in range(3):
            self.script(self.W.area, "OnMouseWheel", 1)
        self.tick(2)
        self.assertAlmostEqual(v.scale, 12 * 1.25 ** 3, 3)
        self.near(v.ToWorld(v, 300, 200), spot)

    def test_place_and_full_screen_are_kept(self):
        self.open()
        f = self.W.frame
        f.ClearAllPoints(f)
        f.SetPoint(f, "TOPLEFT", self.g.UIParent, "TOPLEFT", 40, -50)
        f.SetWidth(f, 800)
        f.SetHeight(f, 600)
        self.assertEqual((self.W.view.w, self.W.view.h), (784, 534))
        self.W.Close()
        self.near([self.g.OpenMapCharDB.window[k] for k in "xywh"], (40, 50, 800, 600))
        self.W.Open()
        self.W.SetFull(True)
        self.assertEqual((f.w, f.h), (1600, 900))
        self.W.Close()
        self.near([self.g.OpenMapCharDB.window[k] for k in "xywh"], (40, 50, 800, 600))
        self.start("OpenMapCharDB = { full = true, window = { x = 40, y = 50, w = 800, h = 600 } }")
        self.open()
        self.assertEqual(self.W.frame.w, 1600)
        self.W.SetFull(False)
        self.assertEqual((self.W.frame.w, *list(self.W.frame.point.values())[3:]), (800, 40, -50))

    def test_a_place_off_the_screen(self):
        self.start("OpenMapCharDB = { window = { x = 5000, y = -300, w = 3000, h = 600 } }")
        self.open()
        self.assertEqual((self.W.frame.w, self.W.frame.h, *list(self.W.frame.point.values())[3:]), (1600, 600, 0, 0))

    def test_scale(self):
        self.ns.Set("scale", 0.8)
        self.open()
        self.W.SetFull(True)
        self.assertEqual((self.W.frame.w, self.W.frame.h), (2000, 1125))

    def test_escape_closes_it(self):
        self.assertIn("OpenMapFrame", list(self.g.UISpecialFrames.values()))


class ViewTest(wow.Game):
    def setUp(self):
        self.start()
        self.v = self.ns.View.New(800, 600, self.lua.table(669.375, 382.5, 828.75, 573.75))

    def call(self, name, *args):
        return self.v[name](self.v, *args)

    def settle(self):
        for _ in range(600):
            if not self.call("Step", 1 / 60):
                return
        self.fail("the zoom never settles")

    def test_zoom_stops_at_its_limits(self):
        self.call("CenterOn", 735, 465, 8)
        for _ in range(50):
            self.call("ZoomAt", 1.25, 400, 300)
        self.settle()
        self.assertAlmostEqual(self.v.scale, 32, 3)
        for _ in range(50):
            self.call("ZoomAt", 0.8, 100, 100)
        self.settle()
        self.assertAlmostEqual(self.v.scale, 600 / (573.75 - 382.5), 3)

    def test_zoom_keeps_the_cursors_spot(self):
        self.call("CenterOn", 735, 465, 8)
        self.call("ZoomAt", 2, 600, 200)
        for _ in range(5):
            self.call("Step", 1 / 60)
            self.near(self.call("ToWorld", 600, 200), (760, 452.5))

    def test_pan_stops_at_the_edge(self):
        self.call("CenterOn", 735, 465, 16)
        self.call("Pan", 100000, 0)
        self.assertAlmostEqual(self.call("ToWorld", 0, 0)[0], 669.375, 3)

    def test_pan_during_a_zoom(self):
        self.call("CenterOn", 735, 465, 8)
        self.call("ZoomAt", 2, 600, 200)
        self.call("Step", 1 / 60)
        self.call("Pan", 10, 0)
        held = self.call("ToWorld", 610, 200)
        self.call("Step", 1 / 60)
        self.near(self.call("ToWorld", 610, 200), held)


if __name__ == "__main__":
    unittest.main()
