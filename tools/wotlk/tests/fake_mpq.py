"""Builds small MPQ archives for the tests: the storage kinds a 3.3.5a client uses, nothing more."""
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))


def _encrypt(data, key):
    import mpq
    out, seed = [], 0xEEEEEEEE
    for v in struct.unpack("<%dI" % (len(data) // 4), data):
        seed = (seed + mpq.CRYPT[0x400 + (key & 255)]) & 0xFFFFFFFF
        out.append(v ^ ((key + seed) & 0xFFFFFFFF))
        key = ((~key << 21) + 0x11111111) & 0xFFFFFFFF | (key >> 11)
        seed = (v + seed + (seed << 5) + 3) & 0xFFFFFFFF
    return struct.pack("<%dI" % len(out), *out)


SECTOR = 4096


def write(path, files):
    """files: { name: (kind, bytes) }, kind one of stored, zlib, single, sectors, deleted"""
    import mpq
    body, blocks = b"", []
    for name, (kind, data) in files.items():
        flags, blob = 0x80000000, data
        if kind == "single":
            flags |= 0x01000200
            blob = b"\x02" + zlib.compress(data)
        elif kind in ("zlib", "sectors"):
            flags |= 0x200
            parts = []
            for i in range(0, len(data), SECTOR):
                raw = data[i:i + SECTOR]
                packed = b"\x02" + zlib.compress(raw)
                parts.append(packed if len(packed) < len(raw) else raw)
            at, table = 4 * (len(parts) + 1), []
            for p in parts:
                table.append(at)
                at += len(p)
            blob = struct.pack("<%dI" % (len(table) + 1), *table, at) + b"".join(parts)
        elif kind == "deleted":
            flags, blob = 0x82000000, b""
        blocks.append((32 + len(body), len(blob), len(data), flags))
        body += blob
    count = 16
    slots = [(0xFFFFFFFF, 0xFFFFFFFF, 0xFFFF, 0xFFFF, 0xFFFFFFFF)] * count
    for i, name in enumerate(files):
        at = mpq.hash_name(name, 0) % count
        while slots[at][4] != 0xFFFFFFFF:
            at = (at + 1) % count
        slots[at] = (mpq.hash_name(name, 1), mpq.hash_name(name, 2), 0, 0, i)
    hashes = _encrypt(b"".join(struct.pack("<IIHHI", *s) for s in slots), mpq.hash_name("(hash table)", 3))
    table = _encrypt(b"".join(struct.pack("<4I", *b) for b in blocks), mpq.hash_name("(block table)", 3))
    hash_at = 32 + len(body)
    head = struct.pack("<4sIIHHIIII", b"MPQ\x1a", 32, hash_at + len(hashes) + len(table), 0, 3,
                       hash_at, hash_at + len(hashes), count, len(blocks))
    with open(path, "wb") as f:
        f.write(head + body + hashes + table)
