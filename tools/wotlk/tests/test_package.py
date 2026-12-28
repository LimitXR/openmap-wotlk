"""Putting the 3.3.5a addon together and into a client's folder."""
import os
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

    def put(self, name, text):
        path = os.path.join(self.addons, *name.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def test_writes_only_its_folder(self):
        package.install(self.addons)
        self.assertEqual(sorted(os.listdir(self.addons)), ["OpenMap", "Other"])
        self.assertEqual(os.listdir(os.path.join(self.addons, "Other")), [])
        for name in ("OpenMap.toc", "Bindings.xml", "LICENSE", "CREDITS.md", "Media/NOTICE.md", "Media/Sea.blp", "Map/Window.lua"):
            self.assertTrue(os.path.isfile(os.path.join(self.addons, "OpenMap", *name.split("/"))), name)

    def test_again_over_itself(self):
        package.install(self.addons)
        toc = self.put("OpenMap/Map/Window.lua", "old")
        package.install(self.addons)
        with open(toc, encoding="utf-8") as f:
            self.assertGreater(len(f.read()), 100)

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
        out = os.path.join(self.addons, "x.zip")
        package.pack(out)
        with zipfile.ZipFile(out) as z:
            names = z.namelist()
        self.assertTrue(all(n.startswith("OpenMap/") for n in names))
        self.assertTrue({"OpenMap/OpenMap.toc", "OpenMap/LICENSE", "OpenMap/CREDITS.md", "OpenMap/Media/NOTICE.md"} <= set(names))
        self.assertEqual(sum(n.endswith(".blp") for n in names), 1020)


if __name__ == "__main__":
    unittest.main()
