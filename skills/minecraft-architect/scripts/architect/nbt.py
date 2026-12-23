"""Small big-endian NBT codec for our own generated files, not untrusted content."""

from __future__ import annotations

import struct

import numpy as np


class Tag(tuple):
    __slots__ = ()

    def __new__(cls, kind, data):
        return super().__new__(cls, (kind, data))


def _s(text):
    # DataOutput.writeUTF uses modified UTF-8, including encoded surrogate pairs.
    if text.isascii() and "\0" not in text:
        b = text.encode("ascii")
    else:
        raw = text.encode("utf-16-be")
        b = b"".join(
            chr(c[0]).encode("utf-8", "surrogatepass") for c in struct.iter_unpack(">H", raw)
        ).replace(b"\0", b"\xc0\x80")
    return struct.pack(">H", len(b)) + b


def byte(n):
    return Tag(1, struct.pack(">b", n))


def short(n):
    return Tag(2, struct.pack(">h", n))


def integer(n):
    return Tag(3, struct.pack(">i", n))


def long(n):
    return Tag(4, struct.pack(">q", n))


def real(n):
    return Tag(5, struct.pack(">f", n))


def double(n):
    return Tag(6, struct.pack(">d", n))


def octets(data):
    return Tag(7, struct.pack(">i", len(data)) + data)


def string(text):
    return Tag(8, _s(text))


def ints(values):
    seq = tuple(values)
    return Tag(11, struct.pack(">i" + "i" * len(seq), len(seq), *seq))


def longs(data):
    values = np.asarray(data, dtype=">u8").ravel()
    return Tag(12, struct.pack(">i", values.size) + values.tobytes())


def tag(obj):
    if isinstance(obj, Tag):
        return obj
    if isinstance(obj, str):
        return string(obj)
    if isinstance(obj, bool):
        return byte(int(obj))
    if isinstance(obj, (int, np.integer)):
        return integer(int(obj))
    if isinstance(obj, dict):
        return Tag(10, b"".join(named(key, value) for key, value in obj.items()) + b"\0")
    if isinstance(obj, (tuple, list)):
        return seq(obj)
    raise TypeError(f"No NBT tag for {type(obj)}")


def seq(items=(), kind=10):
    entries = [tag(element) for element in items]
    if entries:
        kind = entries[0][0]
        if any(t[0] != kind for t in entries):
            raise TypeError("NBT list types must match")
    return Tag(9, struct.pack(">Bi", kind, len(entries)) + b"".join(t[1] for t in entries))


def named(key, obj):
    k, data = tag(obj)
    return bytes([k]) + _s(key) + data


def root(obj, name=""):
    return named(name, obj)


class Reader:
    def __init__(self, raw):
        self.raw = memoryview(raw)
        self.pos = 0

    def get(self, n):
        if n < 0 or self.pos + n > len(self.raw):
            raise ValueError("Malformed NBT length")
        self.pos += n
        return self.raw[self.pos - n : self.pos]

    def number(self, fmt):
        return struct.unpack(">" + fmt, self.get(struct.calcsize(">" + fmt)))[0]

    def text(self):
        s = (
            bytes(self.get(self.number("H")))
            .replace(b"\xc0\x80", b"\0")
            .decode("utf-8", "surrogatepass")
        )
        return s.encode("utf-16-be", "surrogatepass").decode("utf-16-be")

    def read(self, t):
        if 1 <= t <= 6:
            return self.number("bhiqfd"[t - 1])
        if t == 8:
            return self.text()
        if t == 9:
            kind, count = self.number("B"), self.number("i")
            if count < 0:
                raise ValueError("Negative list length")
            return [self.read(kind) for _ in range(count)]
        if t == 10:
            obj = {}
            while kind := self.number("B"):
                key = self.text()
                obj[key] = self.read(kind)
            return obj
        if t in (7, 11, 12):
            dt = np.dtype({7: "u1", 11: ">i4", 12: ">u8"}[t])
            return np.frombuffer(self.get(dt.itemsize * self.number("i")), dt)
        raise ValueError(f"Unexpected NBT type {t}")


def unpack(raw):
    rd = Reader(raw)
    if rd.number("B") != 10:
        raise ValueError("Expected NBT compound")
    rd.text()
    obj = rd.read(10)
    if rd.pos != len(raw):
        raise ValueError("Trailing NBT data")
    return obj
