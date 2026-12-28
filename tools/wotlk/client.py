"""A 3.3.5a client's files and tables, as its own archives have them.

Blizzard's archives only, newest first: custom patches (patch-A.MPQ and the like) are never opened,
so what is built from here is the same whatever a player has added.
"""
import os
import struct

import mpq


class NotAClient(Exception):
    """the folder lacks an archive every 3.3.5a client has"""


class Missing(Exception):
    """a file none of the client's archives has"""


def archives(locale):
    """the client's archives under Data/, the one that wins first"""
    return [n % ((locale,) * n.count("%s")) for n in (
        "%s/patch-%s-3.MPQ", "%s/patch-%s-2.MPQ", "%s/patch-%s.MPQ",
        "%s/lichking-locale-%s.MPQ", "%s/expansion-locale-%s.MPQ", "%s/locale-%s.MPQ",
        "patch-3.MPQ", "patch-2.MPQ", "patch.MPQ", "lichking.MPQ", "expansion.MPQ", "common-2.MPQ", "common.MPQ")]


class Row:
    """a table's row: its fields by position, as whole numbers, decimals or text"""

    def __init__(self, data, at, strings):
        self._data, self._at, self._strings = data, at, strings

    def int(self, i):
        return struct.unpack_from("<i", self._data, self._at + i * 4)[0]

    def float(self, i):
        return struct.unpack_from("<f", self._data, self._at + i * 4)[0]

    def text(self, i):
        start = self.int(i)
        return self._strings[start:self._strings.index(b"\0", start)].decode("utf-8")


class Client:
    def __init__(self, folder, locale="enUS"):
        self._open = []
        try:
            for name in archives(locale):
                path = os.path.join(folder, "Data", *name.split("/"))
                if not os.path.isfile(path):
                    raise NotAClient("%s: no Data/%s, so not a full 3.3.5a client (%s)" % (folder, name, locale))
                self._open.append((name, mpq.Archive(path)))
        except Exception:
            self.close()
            raise

    def close(self):
        for _, archive in self._open:
            archive.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def _find(self, name):
        for where, archive in self._open:
            if archive.deletes(name):
                break
            data = archive.read(name)
            if data is not None:
                return where, data
        raise Missing(name)

    def read(self, name):
        return self._find(name)[1]

    def source(self, name):
        """the archive the file comes from"""
        return self._find(name)[0]

    def dbc(self, name):
        data = self.read("DBFilesClient\\%s.dbc" % name)
        try:
            magic, rows, fields, size, strings = struct.unpack_from("<4s4I", data)
        except struct.error as e:
            raise mpq.Damaged("%s.dbc: %s" % (name, e)) from e
        end = 20 + rows * size
        if magic != b"WDBC" or size != fields * 4 or len(data) != end + strings:
            raise mpq.Damaged("%s.dbc: not a table of this client's kind" % name)
        return [Row(data, 20 + i * size, data[end:]) for i in range(rows)]
