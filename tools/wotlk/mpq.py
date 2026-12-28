"""Reads files from the MPQ archives a 3.3.5a client keeps its data in (read only).

Only what that client's own archives use: format 0 and 1, files stored, deflated or bzip2ed, whole
or in sectors. No dependencies.
"""
import bz2
import os
import struct
import zlib


class Damaged(Exception):
    """an archive, or a file in one, that doesn't hold what it says"""


def _crypt_table():
    table, seed = [0] * 0x500, 0x100001
    for i in range(256):
        for j in range(5):
            seed = (seed * 125 + 3) % 0x2AAAAB
            high = (seed & 0xFFFF) << 16
            seed = (seed * 125 + 3) % 0x2AAAAB
            table[i + j * 256] = high | (seed & 0xFFFF)
    return table


CRYPT = _crypt_table()
EXISTS, DELETED, SINGLE, ENCRYPTED, COMPRESSED, IMPLODED = 0x80000000, 0x02000000, 0x01000000, 0x10000, 0x200, 0x100
HEADER = struct.Struct("<4sIIHHIIII")
SLOT = struct.Struct("<IIHHI")
BLOCK = struct.Struct("<4I")
EMPTY, REMOVED = 0xFFFFFFFF, 0xFFFFFFFE


def hash_name(name, kind):
    """kind: 0 the slot, 1 and 2 the name's two checks, 3 a table's key"""
    a, b = 0x7FED7FED, 0xEEEEEEEE
    for ch in name.upper().replace("/", "\\").encode("latin-1"):
        a = CRYPT[kind * 256 + ch] ^ ((a + b) & 0xFFFFFFFF)
        b = (ch + a + b + (b << 5) + 3) & 0xFFFFFFFF
    return a


def _decrypt(data, key):
    out, seed = [], 0xEEEEEEEE
    for v in struct.unpack("<%dI" % (len(data) // 4), data):
        seed = (seed + CRYPT[0x400 + (key & 255)]) & 0xFFFFFFFF
        v ^= (key + seed) & 0xFFFFFFFF
        key = ((~key << 21) + 0x11111111) & 0xFFFFFFFF | (key >> 11)
        seed = (v + seed + (seed << 5) + 3) & 0xFFFFFFFF
        out.append(v)
    return struct.pack("<%dI" % len(out), *out)


def _expand(data, size):
    if len(data) == size:       # (what doesn't shrink is kept as it is)
        return data
    kind = data[0]
    if kind == 0x02:
        return zlib.decompress(data[1:])
    if kind == 0x10:
        return bz2.decompress(data[1:])
    raise ValueError("compression 0x%x" % kind)


class Archive:
    def __init__(self, path):
        self.path = path
        self._file = open(path, "rb")
        try:
            self._open()
        except (struct.error, ValueError, OSError) as e:
            self._file.close()
            raise Damaged("%s: %s" % (path, e)) from e

    def _at(self, offset, size):
        self._file.seek(offset)
        data = self._file.read(size)
        if len(data) != size:
            raise ValueError("cut short")
        return data

    def _open(self):
        magic, _, _, version, shift, hashes, blocks, self._slots, count = HEADER.unpack(self._at(0, HEADER.size))
        if magic != b"MPQ\x1a" or version > 1:
            raise ValueError("not an MPQ of the client's kind")
        self._sector = 512 << shift
        high = 0
        if version == 1:        # (archives past 4 GB)
            high, hashes_high, blocks_high = struct.unpack("<QHH", self._at(HEADER.size, 12))
            hashes += hashes_high << 32
            blocks += blocks_high << 32
        self._hash = _decrypt(self._at(hashes, self._slots * SLOT.size), hash_name("(hash table)", 3))
        self._block = _decrypt(self._at(blocks, count * BLOCK.size), hash_name("(block table)", 3))
        self._high = struct.unpack("<%dH" % count, self._at(high, count * 2)) if high else (0,) * count

    def close(self):
        self._file.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def _find(self, name):
        """the file's (offset, packed size, size, flags), or None"""
        start, a, b = (hash_name(name, k) for k in range(3))
        for i in range(self._slots):
            x, y, _, _, block = SLOT.unpack_from(self._hash, (start + i) % self._slots * SLOT.size)
            if block == EMPTY:
                return None
            if block != REMOVED and (x, y) == (a, b):
                offset, packed, size, flags = BLOCK.unpack_from(self._block, block * BLOCK.size)
                return offset + (self._high[block] << 32), packed, size, flags
        return None

    def deletes(self, name):
        """whether this archive, a patch, takes the file away"""
        found = self._find(name)
        return bool(found and found[3] & DELETED)

    def read(self, name):
        """the file's bytes, or None if it isn't here"""
        try:
            found = self._find(name)
            if not found or not found[3] & EXISTS or found[3] & DELETED:
                return None
            data = self._read(*found)
            if len(data) != found[2]:
                raise ValueError("%d bytes, not %d" % (len(data), found[2]))
            return data
        except (struct.error, ValueError, IndexError, OSError, EOFError, zlib.error) as e:
            raise Damaged("%s: %s: %s" % (self.path, name, e)) from e

    def _read(self, offset, packed, size, flags):
        if flags & (ENCRYPTED | IMPLODED):
            raise ValueError("stored in a way not read here (0x%x)" % flags)
        if not size:
            return b""
        data = self._at(offset, packed)
        if not flags & COMPRESSED:
            return data
        if flags & SINGLE:
            return _expand(data, size)
        count = -(-size // self._sector)
        starts = struct.unpack_from("<%dI" % (count + 1), data)
        return b"".join(_expand(data[starts[i]:starts[i + 1]], min(self._sector, size - i * self._sector))
                        for i in range(count))
