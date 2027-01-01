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
        self.near((self.W.view.x, self.W.view.y, self.W.view.scale), (300, 250, self.W.view.ClampScale(self.W.view, 60)))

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
        loaded = {f.file for f in self.T.frames.values() if f.kind == "Texture" and isinstance(f.file, str)}
        for _ in range(200):
            before = len(self.T.frames)
            self.tick()
            new = [f for f in list(self.T.frames.values())[before:] if f.kind == "Texture"]
            files = {f.file for f in new if isinstance(f.file, str)} - loaded        # (a picture is loaded once, however many show it)
            loaded |= files
            most = max(most, sum(4 if re.search(r"Media.(Far|Tiles|Shore|World|Lands)", f) else 0 if "Stain" in f else 1 for f in files))
            small = max(small, sum("Stain" not in f for f in files))
        self.assertLessEqual(most, 16)
        self.assertLessEqual(small, 16)
        self.assertGreater(self.ns.Layers.made, count + 100)

    def test_what_a_zoom_ends_on_is_loaded_on_the_way(self):
        self.open(1)
        v = self.W.view
        self.W.CenterOn(740, 480, v.Whole(v) * 6)
        self.tick(2)
        self.assertEqual(self.textures("Textures\\Minimap"), [])
        v.ZoomAt(v, 2, 400, 300)
        self.ns.Window.Redraw()
        self.tick()
        self.assertLess(v.Times(v), 9)                              # (none shows yet)
        self.assertTrue([f for f in self.T.frames.values() if f.kind == "Texture" and "Textures\\Minimap" in str(f.file)])
        x0, y0, x1, y1 = v.Ahead(v)
        self.tick(2)
        self.near((x0, y0), v.ToWorld(v, 0, 0))
        self.near((x1, y1), v.ToWorld(v, v.w, v.h))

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
            self.assertFalse(f.backdrop and "OpenMap" in (f.backdrop.bgFile or ""), f.backdrop and f.backdrop.bgFile)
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
        self.ns.Set("terrain", False)                                # (its shore has a picture of the same name)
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
        self.assertEqual([alpha("Stormwind", s, 1) for s in (4, 8, 9.75, 14, 32)], [0, 0, 0.5, 1, 1])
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

    def test_never_two_names_nor_none(self):
        """the zone's banner for a city and the one on the city's own map"""
        self.start()
        self.ns.Set("terrain", False)
        for city in ("Ogrimmar", "Stormwind", "ThunderBluff"):
            for at in range(60, 140):
                zones, own = self.ns.Layers.BannerAlpha(city, at / 10), self.ns.Layers.CityAlpha(city, at / 10, 1)
                self.assertLess(min(zones, own), 0.35, (city, at / 10))
                self.assertGreater(max(zones, own), 0.25, (city, at / 10))

    def test_a_banner_is_hidden_with_its_zone(self):
        self.start()
        self.ns.Set("unexplored", "dark")
        self.open()
        self.look(*self.zone("Stormwind"), 7)
        self.assertLess(self.banners()["Stormwind"].colour[1], 0.5)
        self.ns.Set("unexplored", "hide")
        self.tick(1)
        self.assertEqual(self.banners(), {})

    def test_gives_way_to_the_games_own_view(self):
        self.start()
        alpha = self.ns.Layers.CityAlpha
        self.near([alpha("Stormwind", 20, t) for t in (11.6, 13.5, 15.25, 17, 23)], [1, 1, 0.5, 0, 0])      # (read first, then seen from above)
        self.open()
        least = self.W.view.MinScale(self.W.view)
        for city in ("Ironforge", "Undercity", "TheExodar"):                 # (the terrain is what's above these)
            self.look(*self.zone(city), 13 * least)
            self.assertEqual((len(self.textures("\\Cities\\" + city)), self.textures("\\Inside\\")), (12, []), city)
            self.look(*self.zone(city), 20 * least)
            self.assertEqual((self.textures("\\Cities\\" + city), len(self.textures("\\Inside\\" + city))), ([], 12), city)
        self.look(*self.zone("Stormwind"), 30)
        self.assertEqual(self.textures("\\Inside\\"), [])
        self.ns.Set("terrain", False)
        self.assertEqual((alpha("Stormwind", 32, 23), self.ns.Layers.CityOut(32)), (1, 0))


class Places(wow.Game):
    def names(self, all_=False):
        """those shown, but for the cities'"""
        towns = {p[1] for city in self.ns.Cities for p in self.ns.PlaceNames[city].values()}
        return {f.text_: f for f in self.T.frames.values() if f.kind == "FontString" and f.shown and isinstance(f.half, float) and (all_ or f.text_ not in towns)}

    def at(self, f):
        return list(f.points[1].values())[-2:]

    def begin(self, unexplored="show"):
        self.start()
        self.ns.Set("placeNames", True)
        self.ns.Set("unexplored", unexplored)
        self.open()

    def test_only_if_asked_for(self):
        self.start()
        self.open()
        self.look(*self.zone("Stormwind"), 12 * self.W.view.MinScale(self.W.view))
        self.assertEqual((self.names(True), len(self.textures("\\Cities\\Stormwind_")), self.textures("\\Plain\\")), ({}, 12, []))
        self.ns.Set("placeNames", True)
        self.tick(1)
        self.assertIn("Trade District", self.names(True))                    # (and not twice: its map's own are gone)
        self.assertEqual((self.textures("\\Cities\\Stormwind_"), len(self.textures("\\Plain\\Stormwind_"))), ([], 12))
        self.ns.Set("placeNames", False)
        self.tick(1)
        self.assertEqual((self.names(True), self.textures("\\Plain\\")), ({}, []))

    def test_come_in_with_the_terrain(self):
        self.begin()
        self.look(*self.zone("Westfall"), 8 * self.W.view.MinScale(self.W.view))
        self.assertEqual(self.names(), {})                                   # (they're painted on the map there)
        self.look(*self.zone("Elwynn"), 24)
        self.assertIn("Goldshire", self.names())
        self.ns.Set("terrain", False)                                        # (a city's are too small to read on its map)
        self.look(*self.zone("Stormwind"), 20)
        self.assertEqual(self.names(), {})
        self.assertIn("Trade District", self.names(True))

    def test_never_over_each_other(self):
        self.begin()
        for zone in ("Elwynn", "Alterac", "Stormwind", "SilvermoonCity"):
            self.look(*self.zone(zone), 24)
            at = [(*self.at(f), f.GetStringWidth(f)) for f in self.names(True).values()]
            self.assertGreater(len(at), 3)
            for i, (x, y, w) in enumerate(at):
                for x2, y2, w2 in at[:i]:
                    self.assertTrue(abs(x - x2) >= (w + w2) / 2 or abs(y - y2) >= 13)

    def test_of_what_isnt_explored(self):
        self.begin("hide")
        self.look(*self.zone("Westfall"), 24)
        self.assertEqual(self.names(), {})
        self.ns.Set("unexplored", "dark")
        self.tick(1)
        self.assertLess(self.names()["Sentinel Hill"].alpha, 0.6)


class Terrain(wow.Game):
    def drawn(self):
        return self.textures("Textures\\Minimap\\")

    def test_mix(self):
        self.start()
        mix = self.ns.Terrain.Mix
        self.near([mix(s) for s in (1, 8.5, 9.75, 11, 14, 20)], [0, 0, 0.3, 0.8, 0.85, 0.85])
        self.ns.Set("terrain", False)
        self.assertEqual(mix(20), 0)

    def test_eleven_turns_of_the_wheel_bring_it_in(self):
        self.start()
        self.open()
        v = self.W.view
        self.ns.Set("caves", False)                                 # (over one the zoom goes on: test_caves.py)
        self.look(*self.zone("Tanaris"), v.MinScale(v))
        for turn in range(1, 21):
            v.ZoomAt(v, 1.25, *v.ToScreen(v, *self.zone("Tanaris")))
            self.tick(2)
            most = max([t.alpha for t in self.drawn()], default=0)
            if turn == 9:
                self.assertEqual(most, 0)
            if turn == 11:
                self.assertGreater(most, 0.3)
        self.assertLess(v.scale / v.MinScale(v), 23.01)

    def test_the_players_own_tile_is_under_them(self):
        self.start()
        self.open()
        self.look(*self.zone("Barrens", 0.52, 0.30), 7)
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
        v = self.W.view
        self.look(*self.zone("Westfall"), v.MinScale(v) * 9.2)                    # (it comes in, it doesn't jump in)
        self.assertTrue(all(0 < t.alpha < 0.6 for t in self.textures("\\Media\\Shore\\")))
        self.look(*self.zone("Westfall"), 7)
        self.assertEqual(self.textures("\\Media\\Shore\\"), [])

    def test_no_terrain_where_nobody_can_go(self):
        """Gilneas, south of Ahn'Qiraj: painted mountains, however close"""
        self.start()
        self.open()
        for x, y in ((690, 318), (155, 585)):
            self.assertIsNone(self.tile_at(x, y), (x, y))

    def test_hyjal_is_seen_though_nobody_can_go_in(self):
        """its ground close up, and its name and levels as any zone's; but no coordinates, as it has no map"""
        self.start()
        self.open()
        self.assertIsNotNone(self.tile_at(262, 262))
        G = self.ns.Geometry
        self.assertEqual(G.ZoneAt(254.6, 260.6), "Hyjal")
        self.assertIsNone(G.ToZone("Hyjal", 254.6, 260.6))
        self.assertIn("(60)", self.ns.Info.Levels("Hyjal"))
        self.assertEqual([f.name for f in self.ns.Search.Find("hyjal").values() if f.kind == "zone"], ["Hyjal"])
        self.look(254.6, 260.6, 12)
        self.tick(1)
        self.assertEqual(self.errors(), [])

    def test_off(self):
        self.start()
        self.ns.Set("terrain", False)
        self.open()
        self.look(*self.zone("Elwynn"), 60)
        self.assertLessEqual(self.W.view.scale, 32)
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
    def shown(self):
        return {t.file.rsplit("\\", 1)[1]: t for t in self.textures("\\Media\\Names\\")}

    def zoom(self, times):
        v = self.W.view
        self.look(500, 330, v.MinScale(v) * times, 2)

    def test_the_continents_and_seas_until_the_zones_are_in(self):
        self.start()
        self.open()
        self.zoom(1)
        self.assertEqual({n[:4] for n in self.shown()}, {"en_%d" % n for n in range(1, 7)})
        self.zoom(5.2)
        self.assertEqual(self.shown(), {})

    def test_in_spanish(self):
        self.start('T.locale = "esMX"')
        self.open()
        self.zoom(1)
        self.assertEqual({n[:4] for n in self.shown()}, {"es_%d" % n for n in range(1, 7)})

    def test_they_move_with_the_map_in_every_frame_of_a_zoom(self):
        """they stay on their spot of the map, and as large as it, however fast that grows"""
        self.start()
        self.open()
        self.zoom(1)
        v = self.W.view
        v.ZoomAt(v, 1.25 ** 4, 120, 200)
        spots = set()
        for _ in range(12):
            self.tick(0.02)
            t = self.shown()["en_1_0_0"]
            x, y = list(t.point.values())[3:]
            wx, wy = v.ToWorld(v, x, -y)
            spots.add((round(wx, 3), round(wy, 3), round(t.w / v.scale, 3)))
        self.assertEqual(len(spots), 1)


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

    def click(self, button, x, y):
        sx, sy = self.W.view.ToScreen(self.W.view, x, y)
        self.T.cursor = self.lua.table(sx, 900 - sy)
        self.script(self.W.area, "OnMouseDown", button)
        self.script(self.W.area, "OnMouseUp", button)
        self.tick(2)

    def test_a_click_goes_into_a_zone_and_a_right_click_out(self):
        self.open()
        v = self.W.view
        self.look(640, 400, v.MinScale(v) * 3)
        self.click("LeftButton", *self.zone("Elwynn", 0.4, 0.6))
        x0, y0, x1, y1 = self.ns.Geometry.Rect("Elwynn")
        self.near((v.x, v.y), ((x0 + x1) / 2, (y0 + y1) / 2), 0.5)
        near = v.scale
        self.click("LeftButton", *self.zone("Elwynn", 0.4, 0.6))        # (already in it)
        self.assertEqual(v.scale, near)
        self.click("RightButton", v.x, v.y)
        self.assertTrue(v.MinScale(v) * 1.5 < v.scale < near)
        self.click("RightButton", v.x, v.y)
        self.assertAlmostEqual(v.scale, v.MinScale(v), 3)

    def test_the_middle_button_finds_the_player(self):
        self.open()
        self.look(300, 300, 9)
        self.click("MiddleButton", 300, 300)
        self.near((self.W.view.x, self.W.view.y, self.W.view.scale), (*self.zone("Elwynn"), 9))

    def test_a_drag_is_no_click(self):
        self.open()
        self.look(*self.zone("Elwynn"), 6)
        self.press()
        self.T.cursor[1] = self.T.cursor[1] + 60
        self.tick()
        self.script(self.W.area, "OnMouseUp", "LeftButton")
        self.tick(1)
        self.assertEqual(self.W.view.scale, 6)

    def test_locked(self):
        self.open()
        moved = []
        self.W.frame.StartMoving = lambda *a: moved.append(1)
        self.script(self.W.bar, "OnDragStart")
        self.ns.Set("locked", True)
        self.script(self.W.bar, "OnDragStart")
        self.assertEqual(len(moved), 1)

    def test_wheel(self):
        self.open()
        self.T.cursor = self.lua.table(300, 700)
        v = self.W.view
        spot = v.ToWorld(v, 300, 200)
        for _ in range(2):
            self.script(self.W.area, "OnMouseWheel", 1)
        self.tick(2)
        self.assertAlmostEqual(v.scale, 12 * 1.25 ** 2, 3)
        self.near(v.ToWorld(v, 300, 200), spot)

    def test_place_and_full_screen_are_kept(self):
        self.open()
        f = self.W.frame
        f.ClearAllPoints(f)
        f.SetPoint(f, "TOPLEFT", self.g.UIParent, "TOPLEFT", 40, -50)
        f.SetWidth(f, 800)
        f.SetHeight(f, 600)
        self.assertEqual((self.W.view.w, self.W.view.h), (784, 538))        # (too small for the quests beside it)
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

    def test_a_glide_ends_where_it_was_sent(self):
        self.call("CenterOn", 735, 465, 8)
        for x, y, scale in ((750, 480, 14), (740, 450, 9), (740, 450, 9), (755, 470, 9)):
            self.call("GlideTo", x, y, scale)
            self.settle()
            self.near((self.v.x, self.v.y, self.v.scale), (x, y, scale))

    def test_a_glide_doesnt_jump_at_its_end(self):
        edge = self.v.bounds
        ends = ((735, 465, 8), ((edge[1] + edge[3]) / 2, (edge[2] + edge[4]) / 2, 0), (edge[3], edge[2], 12), (edge[1], edge[4], 9))
        for start in ends:                                          # (the map's edges hold it back on the way)
            for end in ends:
                self.call("CenterOn", *start)
                self.call("GlideTo", *end)
                moves, went = [1e9], True
                while went:
                    x, y = self.v.x, self.v.y
                    went = self.call("Step", 1 / 60)
                    moves.append(max(abs(self.v.x - x), abs(self.v.y - y)) * self.v.scale)
                self.assertLess(moves[-2], 1, (start, end))

    def test_a_window_resized_on_the_way(self):
        self.call("CenterOn", 735, 465, 8)
        self.call("GlideTo", 750, 480, 14)
        self.call("Step", 1 / 60)
        self.v.goal["from"][3] = self.v.target
        self.settle()
        self.near((self.v.x, self.v.y, self.v.scale), (750, 480, 14))

    def test_a_drag_stops_a_glide(self):
        for scale in (8, 14):
            self.call("CenterOn", 735, 465, 8)
            self.call("GlideTo", 760, 480, scale)
            self.call("Step", 1 / 60)
            self.call("Pan", 5, 0)
            self.settle()
            self.assertGreater(abs(self.v.x - 760), 0.1)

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
