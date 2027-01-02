"""Putting the 3.3.5a addon together and into a client's folder."""
import os
import re
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import package  # noqa: E402


class Package(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addons = os.path.join(folder.name, "Interface", "AddOns")
        os.makedirs(os.path.join(self.addons, "Other"))

        # (installing is tried with a few of the textures: there are thousands)
        every = package.files
        self.addCleanup(setattr, package, "files", every)
        package.files = lambda addon="OpenMap": [f for f in every(addon) if not f[0].endswith(".blp") or f[0].startswith(("Media/Stain", "Media/World/"))]
        self.every = every

    def put(self, name, text):
        path = os.path.join(self.addons, *name.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def test_writes_only_its_folders(self):
        package.install(self.addons)
        self.assertEqual(sorted(os.listdir(self.addons)), ["OpenMap", "OpenMap_Places", "Other"])
        self.assertEqual(os.listdir(os.path.join(self.addons, "Other")), [])
        for name in ("OpenMap_Places.toc", "LICENSE", "README.md", "Places.lua"):
            self.assertTrue(os.path.isfile(os.path.join(self.addons, "OpenMap_Places", name)), name)
        with open(os.path.join(self.addons, "OpenMap_Places", "LICENSE"), encoding="utf-8") as f:
            self.assertIn("GNU GENERAL PUBLIC LICENSE", f.read())
        for name in ("OpenMap.toc", "Bindings.xml", "LICENSE", "CREDITS.md", "Media/NOTICE.md", "Media/Stain.blp", "Map/Window.lua"):
            self.assertTrue(os.path.isfile(os.path.join(self.addons, "OpenMap", *name.split("/"))), name)

    def test_again_over_itself(self):
        package.install(self.addons)
        toc = self.put("OpenMap/Map/Window.lua", "old")
        package.install(self.addons)
        with open(toc, encoding="utf-8") as f:
            self.assertGreater(len(f.read()), 100)

    def test_what_an_older_version_had_goes(self):
        package.install(self.addons)
        old, other, notes = self.put("OpenMap/Media/Sea.blp", "old"), self.put("Other/Media/Sea.blp", "theirs"), self.put("OpenMap/notes.txt", "the player's")
        package.install(self.addons)
        self.assertEqual([os.path.exists(p) for p in (old, other, notes)], [False, True, True])

    def test_a_folder_in_another_case_keeps_its_files(self):
        self.put("OpenMap/OpenMap.toc", package.OURS)
        self.put("OpenMap/map/window.lua", "old")
        package.install(self.addons)
        self.assertTrue(os.path.isfile(os.path.join(self.addons, "OpenMap", "Map", "Window.lua")))

    def test_stops_while_a_set_is_being_baked(self):
        half = os.path.join(self.addons, "OpenMap", "Media", "Far.old")
        os.makedirs(half)
        self.put("OpenMap/OpenMap.toc", package.OURS)
        self.addCleanup(setattr, package, "WOTLK", package.WOTLK)
        package.WOTLK = self.addons
        with self.assertRaises(SystemExit):
            package.install(self.addons)

    def test_stops_at_a_folder_that_is_not_this_ports(self):
        for name in ("OpenMap/OpenMap.toc", "OpenMap/notes.txt"):
            with self.subTest(name):
                path = self.put(name, "## Interface: 16001\n## Title: OpenMap\n")
                with self.assertRaises(SystemExit):
                    package.install(self.addons)
                self.assertEqual(os.listdir(os.path.join(self.addons, "OpenMap")), [os.path.basename(path)])
                os.remove(path)

    def test_stops_at_a_folder_that_is_not_addons(self):
        with self.assertRaises(SystemExit):
            package.install(os.path.dirname(self.addons))
        with self.assertRaises(SystemExit):
            package.install(os.path.join(self.addons, "missing", "AddOns"))

    def test_zip(self):
        package.files = self.every
        out = os.path.join(self.addons, "x.zip")
        package.pack(out)
        with zipfile.ZipFile(out) as z:
            names = z.namelist()
            toc = z.read("OpenMap/OpenMap.toc").decode("utf-8")
        self.assertTrue(all(n.startswith(("OpenMap/", "OpenMap_Places/")) for n in names))
        self.assertTrue({"OpenMap/OpenMap.toc", "OpenMap/LICENSE", "OpenMap/CREDITS.md", "OpenMap/Media/NOTICE.md", "OpenMap_Places/LICENSE"} <= set(names))
        version = re.search(r"^## Version: (\S+)", toc, re.M).group(1)
        self.assertIn("## X-Released: %s" % version, toc)
        with open(os.path.join(package.WOTLK, "OpenMap", "OpenMap.toc"), encoding="utf-8") as f:
            self.assertNotIn("X-Released", f.read())                # (installed from here it's only being tried)
        media = [f for d, _, files in os.walk(os.path.join(package.WOTLK, "OpenMap", "Media")) for f in files if f.endswith(".blp") and not d.endswith((".new", ".old"))]
        self.assertGreater(len(media), 1500)
        self.assertEqual(sum(n.endswith(".blp") for n in names), len(media))


if __name__ == "__main__":
    unittest.main()
