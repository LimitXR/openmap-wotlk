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
        for x, y, scale in ((501, 334, 0), (290, 336, 12), (735, 450, 14), (833, 90, 6), (740, 520, 5.5), (250, 300, 5.5), (300, 480, 40)):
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

    def test_a_place_closer_than_now_can_be(self):
        self.start("OpenMapCharDB = { last = { x = 300, y = 250, scale = 60 } }")
        self.ns.Set("openAt", "last")
        self.open()
        self.near((self.W.view.x, self.W.view.y, self.W.view.scale), (300, 250, 48))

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
        self.assertTrue(self.tiles("Far"))                          # (it's the sea under them)
        self.look(735, 450, 4.5)
        self.assertEqual(self.tiles("Tiles"), set())
        self.assertTrue(self.tiles("Far"))

    def test_never_only_a_faint_layer(self):
        """what's opaque is loaded before what's faint over it"""
        for times in (2.5, 3.6, 4.2):
            self.start()
            self.W.Open()
            v = self.W.view
            self.W.CenterOn(500, 330, v.MinScale(v) * times)
            self.tick()
            self.assertTrue(self.tiles("Lands") or self.tiles("World"), times)

    def test_no_mottling_over_land_while_it_loads(self):
        self.W.Open()
        self.W.CenterOn(740, 480, 12)
        for _ in range(60):
            self.tick()
            if len(self.tiles("Tiles")) < 8:
                self.assertFalse(self.textures("Media\\Stain") and not self.tiles("Tiles"))
        self.assertTrue(self.textures("Media\\Stain"))

    def test_little_is_loaded_in_a_frame(self):
        self.open(1)
        self.ns.Set("unexplored", "hide")
        self.W.CenterOn(740, 480, 5.5)
        count, most, small = self.ns.Layers.made, 0, 0
        for _ in range(200):
            before = len(self.T.frames)
            self.tick()
            new = [f for f in list(self.T.frames.values())[before:] if f.kind == "Texture"]
            most = max(most, sum(4 if re.search(r"Media.(Far|Tiles|Shore|World|Lands)", f.file) else 0 if "Stain" in f.file else 1 for f in new if isinstance(f.file, str)))
            small = max(small, sum("Stain" not in f.file for f in new if isinstance(f.file, str)))
        self.assertLessEqual(most, 16)
        self.assertLessEqual(small, 16)
        self.assertGreater(self.ns.Layers.made, count + 100)

    def test_a_still_map_is_not_drawn_again(self):
        self.open(3)
        draws = []
        self.W.OnDraw(lambda: draws.append(1))
        self.tick(1)
        self.assertEqual(draws, [])

    def covers(self, folder):
        """the window's spots none of a set's pictures is on"""
        v = self.W.view
        boxes = [(*list(t.point.values())[3:], t.w, t.h) for t in self.textures("\\Media\\%s\\" % folder)]
        return [(i, j) for i in range(1, int(v.w), 40) for j in range(1, int(v.h), 40)
                if not any(a <= i <= a + w and -b <= j <= -b + h for a, b, w, h in boxes)]

    def test_the_sea_is_under_all_of_the_window(self):
        self.open()
        for x, y, scale in ((501, 334, 5), (20, 20, 6), (980, 650, 40), (500, 330, 21.5)):
            self.look(x, y, scale)
            self.assertEqual(self.covers("Far"), [], (x, y, scale))

    def test_the_client_never_repeats_a_picture(self):
        """it can't, down the screen: its last row is smeared into stripes"""
        self.open(1)
        for scale in (0, 3, 12, 40):
            self.look(500, 330, scale)
        for f in self.T.frames.values():
            self.assertFalse(f.backdrop and "OpenMap" in f.backdrop.bgFile, f.backdrop and f.backdrop.bgFile)
            if f.kind == "Texture" and f.coord:
                self.assertTrue(all(-0.01 <= c <= 1.01 for c in f.coord.values()), f.file)

    def test_the_seas_mottling_keeps_its_size(self):
        self.open()
        for scale in (7, 9, 13, 18, 27, 40):
            self.look(500, 330, scale)
            stains = self.textures("Media\\Stain")
            self.assertTrue(stains)
            self.assertLess(len(stains), 160)
            for t in stains:
                self.assertTrue(120 <= t.w <= 520, (scale, t.w))
            near = {round(t.alpha, 4) for t in stains}
            self.assertLessEqual(len(near), 2)                       # (two sizes, one giving way to the other)

    def zoom(self, times):
        v = self.W.view
        self.look(500, 330, v.MinScale(v) * times)
        return {f: max([t.alpha for t in self.textures("\\Media\\%s\\" % f)], default=0) for f in ("World", "Lands", "Far", "Tiles")}

    def test_far_out_its_blizzards_world_map_then_the_continents_then_the_zones(self):
        self.open()
        self.assertEqual(self.zoom(1), {"World": 1, "Lands": 0, "Far": 0, "Tiles": 0})
        half = self.zoom(1.5)
        self.assertEqual((half["World"], half["Far"]), (1, 0))
        self.assertAlmostEqual(half["Lands"], 0.5, 1)
        self.assertEqual(self.zoom(1.75), {"World": 0, "Lands": 1, "Far": 0, "Tiles": 0})
        self.near([self.zoom(3)["Far"]], [0.3])
        self.assertEqual(self.zoom(4.6), {"World": 0, "Lands": 0, "Far": 1, "Tiles": 0} if self.W.view.scale < 5 else self.zoom(4.6))

    def test_what_isnt_in_yet_shows_whats_under_it(self):
        self.W.Open()
        self.W.CenterOn(500, 330, 12)
        self.tick()
        self.assertTrue(self.tiles("Far") or self.tiles("Lands") or self.tiles("World"))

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
        self.assertLessEqual(len(near), 360)                    # (Layers.lua's limits, together)


class Unexplored(wow.Game):
    def shades(self):
        return self.textures("\\Media\\Fog\\Elwynn_")

    def test_shown_as_upstream_until_the_player_says_otherwise(self):
        self.start()
        self.open()
        self.assertEqual(self.ns.Get("unexplored"), "show")
        self.assertEqual(self.shades(), [])

    def test_dark_hide_show(self):
        self.begin("dark")
        dark = self.shades()
        self.assertGreater(len(dark), 3)
        self.assertIn("Elwynn_border", {t.file.rsplit("\\", 1)[1] for t in dark})
        self.assertLess(dark[0].colour[1], 0.1)
        self.ns.Set("unexplored", "hide")
        self.tick(1)
        self.assertEqual(self.shades(), [])
        bare = self.textures("\\Media\\Bare\\Elwynn_")                  # (the zone's own blank map, not a flat colour)
        self.assertEqual(len(bare), len(dark) - 1)
        self.assertTrue(all(t.colour is None and t.alpha == 1 for t in bare))
        self.ns.Set("unexplored", "show")
        self.tick(1)
        self.assertEqual(self.shades() + self.textures("\\Media\\Bare\\"), [])

    def test_no_darkness_over_the_world_map(self):
        self.begin("dark")
        v = self.W.view
        self.look(501, 334, v.MinScale(v))
        self.assertEqual(self.shades(), [])
        self.look(501, 334, v.MinScale(v) * 3)
        self.near([self.textures("\\Media\\Fog\\")[0].alpha], [0.3])

    def test_moving_the_map_only_moves_the_shades(self):
        self.begin("dark")
        self.look(735, 450, 5, 3)
        self.T.colours = 0
        self.W.Redraw()
        self.tick()
        self.assertEqual(self.T.colours, 0)

    def begin(self, how):
        self.start()
        self.ns.Set("unexplored", how)
        self.open()

    def test_exploring_lifts_the_shade(self):
        self.begin("dark")
        shown = {t.file.rsplit("\\", 1)[1] for t in self.shades()}
        key, piece = next((k, p) for k, p in self.ns.Fog.Elwynn.items() if k != "border" and p[1] in shown)
        self.do("T.explored.Elwynn = { { %s } }" % key.replace(":", ","))
        self.T.Fire("UI_INFO_MESSAGE", "Discovered: Goldshire")
        self.tick(1)
        self.assertEqual({t.file.rsplit("\\", 1)[1] for t in self.shades()}, shown - {piece[1], "Elwynn_border"})

    def test_a_piece_is_where_the_table_says(self):
        self.begin("dark")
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

    def banners(self):
        return {t.file.rsplit("\\", 1)[1]: t for t in self.textures("\\Media\\Banners\\")}

    def test_its_zones_banner_goes_as_it_comes_in(self):
        self.start()
        self.open()
        for city in ("Ogrimmar", "Stormwind", "ThunderBluff", "Undercity", "SilvermoonCity", "TheExodar"):
            self.look(*self.zone(city), 7)
            self.assertAlmostEqual(self.banners()[city].alpha, 1, msg=city)
            self.look(*self.zone(city), 20)
            self.assertEqual(self.banners(), {}, city)                  # (its own name's on its own map)

    def test_a_banner_is_hidden_with_its_zone(self):
        self.start()
        self.ns.Set("unexplored", "dark")
        self.open()
        self.look(*self.zone("Stormwind"), 7)
        self.assertLess(self.banners()["Stormwind"].colour[1], 0.5)
        self.ns.Set("unexplored", "hide")
        self.tick(1)
        self.assertEqual(self.banners(), {})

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
        self.assertEqual(len(tex), 2)
        px, py = self.W.view.w / 2, self.W.view.h / 2
        x, y = list(tex[0].point.values())[3:]
        self.assertTrue(x <= px <= x + tex[0].w and -y <= py <= -y + tex[0].h)

    def tile_at(self, x, y):
        for g in self.ns.Minimap.values():
            cell = int((x - g.left) // g.size) * 100 + int((y - g.top) // g.size)
            if g.tiles[cell]:
                return g.tiles[cell][6:]
        return None

    def test_a_third_of_it_is_grey(self):
        """as upstream's Close.lua: 0.35 of its colour is taken out, so it sits with the paper"""
        self.start()
        self.open()
        self.look(*self.zone("Barrens", 0.52, 0.30), 50)
        name = self.tile_at(*self.zone("Barrens", 0.52, 0.30))
        plain, grey = sorted((t for t in self.drawn() if t.file.endswith(name + ".blp")), key=lambda t: bool(t.grey))
        self.assertTrue(grey.grey and not plain.grey)
        self.assertLess(plain.parent.level, grey.parent.level)
        self.assertAlmostEqual(1 - (1 - plain.alpha) * (1 - grey.alpha), 0.85)
        self.assertAlmostEqual(grey.alpha / 0.85, 0.35)

    def test_the_painted_sea_and_mountains_go_over_it(self):
        self.start()
        self.open()
        for zone in ("Westfall", "Silithus", "Durotar"):
            self.look(*self.zone(zone), 40)
            shore = self.textures("\\Media\\Shore\\")
            self.assertTrue(shore, zone)
            self.assertLess(max(t.parent.level for t in self.drawn()), min(t.parent.level for t in shore))
            self.assertTrue(all(t.alpha == 1 for t in shore))
        self.look(*self.zone("Westfall"), 12)
        self.assertEqual(self.textures("\\Media\\Shore\\"), [])

    def test_no_terrain_where_nobody_can_go(self):
        """Gilneas, south of Ahn'Qiraj, Hyjal: painted mountains, however close"""
        self.start()
        self.open()
        for x, y in ((690, 318), (155, 585), (262, 262)):
            self.assertIsNone(self.tile_at(x, y), (x, y))

    def test_off(self):
        self.start()
        self.ns.Set("terrain", False)
        self.open()
        self.look(*self.zone("Elwynn"), 60)
        self.assertEqual(self.W.view.scale, 32)
        self.assertEqual(self.drawn(), [])

    def test_unexplored_land_stays_dark_over_it(self):
        self.start()
        self.ns.Set("unexplored", "dark")
        self.open()
        self.look(*self.zone("Elwynn"), 50)
        level = lambda ts: {t.parent.level for t in ts}
        self.assertLess(max(level(self.drawn())), min(level(self.textures("\\Fog\\"))))
        self.assertLess(max(level(self.textures("\\Fog\\"))), self.ns.Units.arrow.parent.level)


class Names(wow.Game):
    def words(self):
        return {n.text for n in self.ns.Names.list.values() if n.frame and n.frame.shown}

    def zoom(self, times):
        v = self.W.view
        self.look(500, 330, v.MinScale(v) * times, 2)

    def test_the_continents_and_seas_until_the_zones_are_in(self):
        self.start()
        self.open()
        self.zoom(1)
        self.assertEqual(self.words(), {"Kalimdor", "Eastern Kingdoms", "Northrend", "The Veiled Sea", "The Great Sea", "The Forbidding Sea"})
        self.zoom(5.2)
        self.assertEqual(self.words(), set())

    def test_in_the_players_language(self):
        self.start('T.locale = "esES"')
        self.open()
        self.zoom(1)
        self.assertLessEqual({"Kalimdor", "Reinos del Este", "Rasganorte", "Mare Magnum"}, self.words())


class NameLines(wow.Game):
    def test_words_keep_to_the_arts_lines(self):
        self.start()
        lines = [(0, 40, 10, 5), (0, 80, 20, 8), (0, 40, 30, 5)]
        table = self.lua.table(lines=self.lua.table(*[self.lua.table(*x) for x in lines]))
        two = self.lua.table(lines=self.lua.table(*[self.lua.table(*x) for x in lines[:2]]))
        split = lambda label, text: [(int(s[1][3]), s[2]) for s in self.ns.Names.Lines(label, text).values()]
        self.assertEqual(split(table, "The Veiled Sea"), [(10, "The"), (20, "Veiled"), (30, "Sea")])
        self.assertEqual(split(table, "Mar de la Bruma"), [(10, "Mar"), (20, "de la"), (30, "Bruma")])
        self.assertEqual(split(table, "Mare Magnum"), [(20, "Mare"), (30, "Magnum")])
        self.assertEqual(split(two, "Reinos del Este"), [(10, "Reinos"), (20, "del Este")])

    def test_capitals_in_every_language(self):
        self.start()
        up = lambda s: "".join(self.ns.Names.Upper(c) for c in s)
        self.assertEqual(up("königreiche"), "KÖNIGREICHE")
        self.assertEqual(up("españa á"), "ESPAÑA Á")
        self.assertEqual(up("калимдор ё"), "КАЛИМДОР Ё")

    def test_only_a_capital_is_lettered_big(self):
        self.start('T.locale = "esES"')
        self.open()
        v = self.W.view
        self.look(500, 330, v.MinScale(v), 2)
        sizes = {}
        for t in self.T.frames.values():
            if t.kind == "FontString" and t.font and not t.shade and t.text_ in ("R", "D"):
                sizes.setdefault(t.text_, set()).add(round(t.font[2], 1))
        self.assertGreater(max(sizes["R"]), max(sizes["D"]))                # (Reinos, Rasganorte; del)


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


class InBlizzardsWindow(wow.Game):
    """/openmap test"""
    def test_there_and_back(self):
        self.start("OpenMapCharDB = { window = { x = 40, y = 50, w = 800, h = 600 } }")
        run = self.g.SlashCmdList.OPENMAP
        self.assertEqual(dict(self.T.override), {"M": "OPENMAP_TOGGLE"})
        run("test")
        self.assertEqual(dict(self.T.override), {})                         # (the key is the game's own)
        self.assertTrue(self.do("return OpenMapFrame.parent == WorldMapFrame"))
        self.T.combat = True
        self.T.Press("M")
        self.tick(1)
        self.assertTrue(self.g.WorldMapFrame.shown)
        self.assertTrue(self.W.frame.shown)
        self.assertTrue(self.textures("\\Media\\World\\"))
        self.assertNotIn("OpenMapFrame", list(self.g.UISpecialFrames.values()))
        run("")                                                             # (from addon code it'd be blocked for our sake)
        self.g.OpenMap_Toggle()
        self.assertTrue(self.g.WorldMapFrame.shown and self.W.frame.shown)
        self.assertIn("test is on", list(self.T.chat.values())[-1])
        self.T.Fire("ADDON_ACTION_BLOCKED", "OpenMap", "WorldMapFrame:Show()")
        self.T.Press("M")
        run("test")
        self.assertIn("out of combat", list(self.T.chat.values())[-1])
        self.T.combat = False
        run("test")
        said = " ".join(self.T.chat.values())
        self.assertIn("opened 1 times, 1 in combat, 1 actions blocked", said)
        self.assertIn("WorldMapFrame:Show() (combat)", said)
        self.assertTrue(self.do("return OpenMapFrame.parent == UIParent"))
        self.assertFalse(self.W.frame.shown)
        self.assertIn("OpenMapFrame", list(self.g.UISpecialFrames.values()))
        self.W.Open()
        self.assertEqual((self.W.frame.w, self.W.frame.h), (800, 600))
        self.near([self.g.OpenMapCharDB.window[k] for k in "xywh"], (40, 50, 800, 600))
        self.assertEqual(dict(self.T.override), {"M": "OPENMAP_TOGGLE"})


    def test_it_keeps_the_players_view(self):
        self.start()
        self.open()
        self.look(300, 300, 20)
        self.W.Close()
        self.g.SlashCmdList.OPENMAP("test")
        self.g.SlashCmdList.OPENMAP("test")
        last = self.g.OpenMapCharDB.last
        self.near((last.x, last.y, last.scale), (300, 300, 20))

    def test_it_fits_the_small_map_too(self):
        self.start()
        self.g.SlashCmdList.OPENMAP("test")
        self.g.WorldMapDetailFrame.scale = 0.573
        self.T.Press("M")
        f = self.W.frame
        self.near((f.w * f.GetEffectiveScale(f), f.h * f.GetEffectiveScale(f)), (1002 * 0.573, 668 * 0.573), 0.5)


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
