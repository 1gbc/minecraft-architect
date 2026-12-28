"""Sponge v3 and Litematica v6 writers; decode exported arrays back to blocks."""

from __future__ import annotations

import gzip
import time
from functools import lru_cache

import numpy as np

from . import nbt as n
from .states import pack, split

DATA_VERSION = 3955
GAME = "1.21.1"


@lru_cache(8192)
def compound(spec):
    name, props = split(spec)
    state = {"Name": "minecraft:" + name}
    if props:
        state["Properties"] = props
    return state


def string_state(c):
    return pack(c["Name"], c.get("Properties", {}))


def require(test, message):
    if not test:
        raise ValueError("Export verification failed: " + message)


def varints(data, count):
    flat = data.ravel()
    if count <= 128:
        return flat.astype("u1").tobytes()
    out = bytearray()
    for i in range(0, flat.size, 1 << 19):
        a = flat[i : i + (1 << 19)]
        use = np.column_stack((np.ones(len(a), bool), a >= 128, a >= 16384))
        enc = np.column_stack(
            (
                (a & 127) | ((a >= 128).astype("u1") * 128),
                (a >> 7) & 127 | ((a >= 16384).astype("u1") * 128),
                a >> 14,
            )
        )
        out.extend(enc[use].astype("u1").tobytes())
    return bytes(out)


def verify_varints(data, raw):
    flat = data.ravel()
    if len(raw) == flat.size:
        require(np.array_equal(raw, flat) and np.max(raw) < 128, "Sponge palette indices")
        return
    start = 0
    for end in range(0, flat.size, 1 << 19):
        target = flat[end : end + (1 << 19)]
        size = len(target) + np.count_nonzero(target >= 128) + np.count_nonzero(target >= 16384)
        group = raw[start : start + size]
        starts = np.r_[0, np.flatnonzero((group & 128) == 0) + 1]
        lengths = np.diff(starts)
        require(
            len(lengths) == len(target) and starts[-1] == len(group) and max(lengths) <= 3,
            "varint lengths",
        )
        values = (group[starts[:-1]] & 127).astype("u4")
        for j in (1, 2):
            take = np.flatnonzero(lengths > j)
            values[take] |= (group[starts[take] + j] & 127).astype("u4") << (7 * j)
        require(np.array_equal(values, target), "Sponge block order")
        start += size
    require(start == len(raw), "varint data length")


def dense_bits(data, bits):
    """Litematic packs continuous bits across long boundaries."""
    flat = data.ravel()
    shifts = np.arange(bits, dtype="u2")
    raw = bytearray()
    for start in range(0, flat.size, 1 << 18):
        rows = flat[start : start + (1 << 18), None]
        raw.extend(np.packbits((rows >> shifts).astype("u1") & 1, bitorder="little").tobytes())
    raw.extend(bytes((-len(raw)) % 8))
    return np.frombuffer(raw, "<u8")


def check_bits(data, words, bits, padded):
    flat = data.ravel()
    per_word = 64 // bits
    expected = (len(flat) + per_word - 1) // per_word if padded else (len(flat) * bits + 63) // 64
    require(len(words) == expected, "long array length")
    for start in range(0, len(flat), 1 << 18):
        src = flat[start : start + (1 << 18)]
        pos = np.arange(start, start + len(src), dtype=np.uint64)
        bit = (pos // per_word) * 64 + (pos % per_word) * bits if padded else pos * bits
        index, shift = bit >> 6, bit & 63
        value = words[index].astype("u8") >> shift
        spill = shift + bits > 64
        if np.any(spill):
            value[spill] |= words[index[spill] + 1].astype("u8") << (64 - shift[spill])
        require(np.array_equal(value & ((1 << bits) - 1), src), "packed block mismatch")


def padded_bits(data, bits):
    """Java Anvil 1.16+ starts a fresh word instead of crossing a long."""
    flat = np.asarray(data, dtype="u8").ravel()
    span = 64 // bits
    a = np.pad(flat, (0, (-len(flat)) % span)).reshape(-1, span)
    return np.bitwise_or.reduce(a << (np.arange(span, dtype="u8") * bits), axis=1)


def sponge(build, path):
    w, h, d = build.size
    stamp = n.long(int(time.time() * 1000))
    pal = {state: i for i, state in enumerate(build.palette)}
    root = {
        "Schematic": {
            "Version": 3,
            "DataVersion": DATA_VERSION,
            "Width": n.short(w),
            "Height": n.short(h),
            "Length": n.short(d),
            "Offset": n.ints((0, 0, 0)),
            "Metadata": {"Name": build.name, "Author": "Minecraft Architect", "Date": stamp},
            "Blocks": {
                "Palette": pal,
                "Data": n.octets(varints(build.data, len(pal))),
                "BlockEntities": [],
            },
            "Entities": [],
        }
    }
    path.write_bytes(gzip.compress(n.root(root), compresslevel=6, mtime=0))
    del root
    with gzip.open(path, "rb") as f:
        check = n.unpack(f.read())["Schematic"]
    require((check["Width"], check["Height"], check["Length"]) == build.size, "dimensions")
    require(
        check["Blocks"]["Palette"] == pal
        and check["Version"] == 3
        and tuple(check["Offset"]) == (0, 0, 0)
        and check["DataVersion"] == DATA_VERSION,
        "Sponge header",
    )
    verify_varints(build.data, check["Blocks"]["Data"])


def litematic(build, path):
    stamp = n.long(int(time.time() * 1000))
    dims = dict(zip("xyz", build.size, strict=True))
    count = len(build.palette)
    bits = max(2, (count - 1).bit_length())
    region = {
        "Size": dims,
        "Position": dict.fromkeys("xyz", 0),
        "BlockStatePalette": [compound(s) for s in build.palette],
        "BlockStates": n.longs(dense_bits(build.data, bits)),
        "Entities": [],
        "TileEntities": [],
        "PendingBlockTicks": [],
        "PendingFluidTicks": [],
    }
    root = {
        "Version": 6,
        "SubVersion": 1,
        "MinecraftDataVersion": DATA_VERSION,
        "Metadata": {
            "Name": build.name,
            "Author": "Minecraft Architect",
            "Description": "",
            "TimeCreated": stamp,
            "TimeModified": stamp,
            "EnclosingSize": dims,
            "RegionCount": 1,
            "TotalVolume": build.data.size,
            "TotalBlocks": int(np.count_nonzero(build.data)),
        },
        "Regions": {"Main": region},
    }
    path.write_bytes(gzip.compress(n.root(root), compresslevel=6, mtime=0))
    del root, region
    with gzip.open(path, "rb") as f:
        check = n.unpack(f.read())
    r = check["Regions"]["Main"]
    require(
        (check["Version"], check["SubVersion"], check["MinecraftDataVersion"]) == (6, 1, DATA_VERSION)
        and r["Size"] == dims
        and r["Position"] == dict.fromkeys("xyz", 0),
        "Litematica header",
    )
    require([string_state(s) for s in r["BlockStatePalette"]] == build.palette, "Litematica palette")
    check_bits(build.data, r["BlockStates"], bits, False)
