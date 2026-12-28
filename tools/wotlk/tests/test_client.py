import os
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fake_mpq  # noqa: E402  (puts tools/wotlk on the path)
import client  # noqa: E402
import mpq  # noqa: E402

REAL = os.environ.get("OPENMAP_WOTLK")
LONG = bytes(range(256)) * 50   # over three sectors
NOISE = os.urandom(5000)        # doesn't compress: its sectors are kept as they are


class ArchiveTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.dir.name, "a.MPQ")

    def tearDown(self):
        self.dir.cleanup()

    def test_reads_each_storage(self):
        fake_mpq.write(self.path, {"A\\stored": ("stored", LONG), "A\\zlib": ("zlib", b"x" * 100),
                                   "A\\single": ("single", LONG), "A\\sectors": ("sectors", LONG),
                                   "A\\noise": ("sectors", NOISE)})
        with mpq.Archive(self.path) as a:
            self.assertEqual(a.read("A\\stored"), LONG)
            self.assertEqual(a.read("a/ZLIB"), b"x" * 100)     # names ignore case and slash direction
            self.assertEqual(a.read("A\\single"), LONG)
            self.assertEqual(a.read("A\\sectors"), LONG)
            self.assertEqual(a.read("A\\noise"), NOISE)
            self.assertIsNone(a.read("A\\absent"))

    def test_truncated_archive_is_damaged(self):
        fake_mpq.write(self.path, {"a": ("stored", LONG)})
        with open(self.path, "r+b") as f:
            f.truncate(100)
        with self.assertRaises(mpq.Damaged):
            mpq.Archive(self.path)

    def test_corrupt_file_is_damaged(self):
        fake_mpq.write(self.path, {"a": ("single", LONG)})
        with open(self.path, "r+b") as f:
            f.seek(40)
            f.write(b"\xff" * 30)
        with mpq.Archive(self.path) as a, self.assertRaises(mpq.Damaged) as e:
            a.read("a")
        self.assertIn("a.MPQ", str(e.exception))


class ClientTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        os.makedirs(os.path.join(self.dir.name, "Data", "enUS"))
        for name in client.archives("enUS"):
            self.put(name, {})

    def tearDown(self):
        self.dir.cleanup()

    def put(self, name, files):
        fake_mpq.write(os.path.join(self.dir.name, "Data", *name.split("/")), files)

    def test_patch_wins(self):
        self.put("common.MPQ", {"f": ("stored", b"old")})
        self.put("enUS/patch-enUS-3.MPQ", {"f": ("stored", b"new")})
        with client.Client(self.dir.name) as c:
            self.assertEqual(c.read("f"), b"new")
            self.assertEqual(c.source("f"), "enUS/patch-enUS-3.MPQ")

    def test_deleted_by_a_patch_is_missing(self):
        self.put("common.MPQ", {"f": ("stored", b"old")})
        self.put("patch.MPQ", {"f": ("deleted", b"")})
        with client.Client(self.dir.name) as c, self.assertRaises(client.Missing) as e:
            c.read("f")
        self.assertIn("f", str(e.exception))

    def test_custom_patches_are_not_opened(self):
        with open(os.path.join(self.dir.name, "Data", "patch-A.mpq"), "wb") as f:
            f.write(b"not an archive")
        with client.Client(self.dir.name) as c, self.assertRaises(client.Missing):
            c.read("f")

    def test_a_folder_that_is_no_client_is_named(self):
        os.remove(os.path.join(self.dir.name, "Data", "lichking.MPQ"))
        with self.assertRaises(client.NotAClient) as e:
            client.Client(self.dir.name)
        self.assertIn("lichking.MPQ", str(e.exception))

    def test_dbc_rows(self):
        table = struct.pack("<4s4I", b"WDBC", 2, 3, 12, 5) + struct.pack("<ifi", 7, 1.5, 1) + struct.pack("<ifi", -1, 0, 0)
        self.put("common.MPQ", {"DBFilesClient\\T.dbc": ("stored", table + b"\0abc\0")})
        with client.Client(self.dir.name) as c:
            a, b = c.dbc("T")
        self.assertEqual((a.int(0), a.float(1), a.text(2)), (7, 1.5, "abc"))
        self.assertEqual((b.int(0), b.text(2)), (-1, ""))

    def test_cut_dbc_is_damaged(self):
        self.put("common.MPQ", {"DBFilesClient\\T.dbc": ("stored", struct.pack("<4s4I", b"WDBC", 9, 3, 12, 1))})
        with client.Client(self.dir.name) as c, self.assertRaises(mpq.Damaged):
            c.dbc("T")


@unittest.skipUnless(REAL, "OPENMAP_WOTLK: a 3.3.5a client's folder")
class RealClientTest(unittest.TestCase):
    def test_real_client(self):
        with client.Client(REAL) as c:
            self.assertEqual([len(c.dbc(n)) for n in ("WorldMapArea", "WorldMapOverlay", "WorldMapTransforms")],
                             [108, 988, 9])
            art = c.read("Interface\\WorldMap\\Elwynn\\Elwynn1.blp")
        self.assertEqual(art[:4], b"BLP2")
        self.assertEqual(struct.unpack("<2I", art[12:20]), (256, 256))


if __name__ == "__main__":
    unittest.main()
