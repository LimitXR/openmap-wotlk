import hashlib
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import run_upstream  # noqa: E402

REPO = run_upstream.REPO


def fingerprint():
    out = {}
    for top in ("tools", "OpenMap", "art"):
        for folder, dirs, files in os.walk(os.path.join(REPO, top)):
            dirs[:] = [d for d in dirs if d not in ("__pycache__", "wotlk")]
            for f in files:
                p = os.path.join(folder, f)
                out[p] = (os.path.getsize(p), os.path.getmtime(p))
                if f.endswith(".py"):
                    with open(p, "rb") as h:
                        out[p] += (hashlib.sha256(h.read()).hexdigest(),)
    return out


class UpstreamTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.before = fingerprint()
        cls.home = run_upstream.prepare(cls.dir.name)

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def script(self, text):
        path = os.path.join(self.home, "tools", "probe.py")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return subprocess.run(run_upstream.command(self.dir.name, "tools/probe.py"), capture_output=True, text=True)

    def test_upstream_files_are_untouched(self):
        self.assertEqual(fingerprint(), self.before)

    def test_tools_see_only_the_work_folder(self):
        r = self.script("import clients, os\nprint(os.path.realpath(clients.DATA)); print(os.path.realpath(clients.TEX))")
        self.assertEqual(r.returncode, 0, r.stderr)
        for line in r.stdout.splitlines():
            self.assertTrue(line.startswith(os.path.realpath(self.dir.name)), line)

    def test_nothing_is_fetched(self):      # upstream's tools download what they miss: Forever's art, here
        r = self.script("import urllib.request\nurllib.request.urlopen('http://127.0.0.1:9/')")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("no network", r.stderr)

    def test_no_forever_art(self):
        self.assertFalse(os.path.exists(os.path.join(self.home, "art")))        # hand edits of Forever's maps
        with open(os.path.join(self.home, "tools", "map-preview", "gapfill.py"), encoding="utf-8") as f:
            text = f.read()
        self.assertIn("\nCOAST_SOURCES = []\n", text)
        self.assertNotIn("308492", text)
        textures = sorted(os.listdir(os.path.join(self.dir.name, "tex")))
        self.assertEqual(textures, ["MapFeather.tga", "MapFeatherRound.tga", "MapFeatherThin.tga", "MapFeatherWide.tga"])

    def test_a_changed_upstream_tool_is_noticed(self):
        with self.assertRaises(SystemExit):
            run_upstream.without_sources("nothing of what's expected")
        with self.assertRaises(SystemExit):
            run_upstream.by_ground("nor of this")

    def test_a_zone_is_on_one_continent(self):  # (Azshara's middle is on both continents' maps)
        with open(os.path.join(self.home, "tools", "map-preview", "render.py"), encoding="utf-8") as f:
            self.assertIn('mine = [m for m in zones if assign[m["id"]][0]["MapID"] == assign[c["id"]][0]["MapID"]', f.read())


if __name__ == "__main__":
    unittest.main()
