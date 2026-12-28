"""Write only a new zipped Java 1.21.1 creative world; never locate a game folder."""

from __future__ import annotations

import gzip
import struct
import time
import zipfile
import zlib
from collections import defaultdict

import numpy as np

from . import nbt as n
from .formats import (
    DATA_VERSION,
    GAME,
    check_bits,
    compound,
    padded_bits,
    require,
    string_state,
)
from .states import canonical

GROUND = -60
LAYERS = ("bedrock", "dirt", "dirt", "grass_block")


def level(build, spawn):
    def noise(kind):
        biome = (
            {"type": "minecraft:the_end"}
            if kind == "end"
            else {"type": "minecraft:multi_noise", "preset": "minecraft:nether"}
        )
        return {
            "type": "minecraft:the_" + kind,
            "generator": {
                "type": "minecraft:noise",
                "biome_source": biome,
                "settings": "minecraft:" + kind,
            },
        }

    flat = {
        "type": "minecraft:overworld",
        "generator": {
            "type": "minecraft:flat",
            "settings": {
                "layers": [{"block": "minecraft:" + k, "height": 1} for k in LAYERS],
                "features": False,
                "lakes": False,
                "biome": "minecraft:plains",
                "structure_overrides": n.seq((), 8),
            },
        },
    }
    dim = {
        "minecraft:overworld": flat,
        "minecraft:the_nether": noise("nether"),
        "minecraft:the_end": noise("end"),
    }
    x, y, z = spawn
    return {
        "Data": {
            "DataVersion": DATA_VERSION,
            "Version": {"Id": DATA_VERSION, "Name": GAME, "Series": "main", "Snapshot": False},
            "version": 19133,
            "LevelName": build.name,
            "LastPlayed": n.long(int(time.time() * 1000)),
            "initialized": True,
            "GameType": 1,
            "hardcore": False,
            "allowCommands": True,
            "Difficulty": n.byte(0),
            "DifficultyLocked": False,
            "SpawnX": x,
            "SpawnY": y + GROUND,
            "SpawnZ": z,
            "SpawnAngle": n.real(build.yaw),
            "clearWeatherTime": 6000000,
            "thundering": False,
            "raining": False,
            "DayTime": n.long(4500),
            "Time": n.long(4500),
            "GameRules": {
                "spawnRadius": "0",
                "doMobSpawning": "false",
                "doFireTick": "false",
                "doWeatherCycle": "false",
                "doDaylightCycle": "false",
            },
            "DataPacks": {"Enabled": ["vanilla"], "Disabled": n.seq((), 8)},
            "WorldGenSettings": {
                "seed": n.long(42),
                "generate_features": False,
                "bonus_chest": False,
                "dimensions": dim,
            },
        }
    }


def tile(build, cx, cz, floor_ids):
    w, h, d = build.size
    a = np.zeros((((h + 19) // 16) * 16, 16, 16), dtype=np.uint32)
    a[:4] = np.array(floor_ids, dtype="u4")[:, None, None]
    x, z = cx * 16, cz * 16
    if 0 <= x < w and 0 <= z < d:
        sub = build.data[:, z : z + 16, x : x + 16]
        a[4 : h + 4, : sub.shape[1], : sub.shape[2]] = sub
    return a.reshape(-1, 16, 16, 16)


def encode_chunk(sections, palette, cx, cz):
    rows = []
    for i, data in enumerate(sections):
        if not np.any(data):
            continue
        distinct, inv = np.unique(data, return_inverse=True)
        states = {"palette": [compound(palette[int(k)]) for k in distinct]}
        if len(distinct) > 1:
            b = max(4, (len(distinct) - 1).bit_length())
            states["data"] = n.longs(padded_bits(inv, b))
        rows.append(
            {"Y": n.byte(i - 4), "block_states": states, "biomes": {"palette": ["minecraft:plains"]}}
        )
    # Leave heightmaps and lighting absent so the game rebuilds them from blocks.
    doc = {
        "DataVersion": DATA_VERSION,
        "xPos": cx,
        "zPos": cz,
        "yPos": -4,
        "Status": "minecraft:full",
        "LastUpdate": n.long(0),
        "InhabitedTime": n.long(0),
        "block_entities": [],
        "block_ticks": [],
        "fluid_ticks": [],
        "PostProcessing": n.seq((), 9),
        "structures": {"starts": {}, "References": {}},
        "Heightmaps": {},
        "isLightOn": False,
        "sections": rows,
    }
    return zlib.compress(n.root(doc), 6)


def check_chunk(record, build, palette, x, z, floor_ids):
    root = n.unpack(zlib.decompress(record))
    require(
        (root["xPos"], root["zPos"], root["DataVersion"]) == (x, z, DATA_VERSION), "chunk coordinates"
    )
    require(root["yPos"] == -4 and root["Status"] == "minecraft:full", "Anvil chunk header")
    expected = tile(build, x, z, floor_ids)
    rows = {s["Y"] + 4: s["block_states"] for s in root["sections"]}
    require(len(rows) == len(root["sections"]), "duplicate Anvil section")
    require(set(rows) == set(np.flatnonzero(np.any(expected, axis=(1, 2, 3)))), "Anvil section indices")
    for idx, states in rows.items():
        distinct, inverse = np.unique(expected[idx], return_inverse=True)
        require(
            [string_state(s) for s in states["palette"]] == [palette[int(k)] for k in distinct],
            "Anvil palette",
        )
        if len(distinct) > 1:
            check_bits(inverse, states["data"], max(4, (len(distinct) - 1).bit_length()), True)


def world(build, path, folder, spawn):
    w, h, d = build.size
    if h > 320 - GROUND:
        raise ValueError(
            "World height exceeds 380 cells at Y=-60. Split, rescale or export a schematic only."
        )
    if spawn is None:
        raise ValueError("A safe exterior spawn is required for world export")
    palette = list(build.palette)
    floor_ids = []
    for floor in LAYERS:
        key = canonical(floor)
        if key not in palette:
            palette.append(key)
        floor_ids.append(palette.index(key))
    groups = defaultdict(list)
    for cz in range(-1, (d + 15) // 16 + 1):
        for cx in range(-1, (w + 15) // 16 + 1):
            groups[(cx // 32, cz // 32)].append((cx, cz))

    def member(rx, rz):
        return f"{folder}/region/r.{rx}.{rz}.mca"

    now = int(time.time())
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=5) as out:
        out.writestr(folder + "/level.dat", gzip.compress(n.root(level(build, spawn)), mtime=0))
        for (rx, rz), coords in groups.items():
            data = bytearray(8192)
            for cx, cz in coords:
                comp = encode_chunk(tile(build, cx, cz, floor_ids), palette, cx, cz)
                record = struct.pack(">IB", len(comp) + 1, 2) + comp
                pos = 4 * ((cx % 32) + (cz % 32) * 32)
                pages = (len(record) + 4095) // 4096
                if pages > 255:
                    raise ValueError("Oversize Anvil record")
                struct.pack_into(">I", data, pos, ((len(data) // 4096) << 8) | pages)
                struct.pack_into(">I", data, pos + 4096, now)
                data.extend(record)
                data.extend(b"\0" * ((-len(record)) % 4096))
            out.writestr(member(rx, rz), data)
    with zipfile.ZipFile(path) as src:
        meta = n.unpack(gzip.decompress(src.read(folder + "/level.dat")))["Data"]
        require(meta["LevelName"] == build.name and meta["DataVersion"] == DATA_VERSION, "level header")
        require((meta["SpawnX"], meta["SpawnY"] - GROUND, meta["SpawnZ"]) == tuple(spawn), "spawn")
        for (rx, rz), coords in groups.items():
            data = src.read(member(rx, rz))
            for cx, cz in coords:
                loc = struct.unpack_from(">I", data, 4 * ((cx % 32) + (cz % 32) * 32))[0]
                base = (loc >> 8) * 4096
                size, encoding = struct.unpack_from(">IB", data, base)
                require(
                    base >= 8192 and encoding == 2 and size + 4 <= (loc & 255) * 4096, "Anvil header"
                )
                check_chunk(data[base + 5 : base + 4 + size], build, palette, cx, cz, floor_ids)
    return sum(map(len, groups.values()))
