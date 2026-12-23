"""Minecraft Java 1.21.1 state validation and horizontal rigid transforms."""

from __future__ import annotations

import json
import re
from difflib import get_close_matches
from functools import lru_cache
from pathlib import Path

_rows = json.loads(Path(__file__).with_name("states-1.21.1.json").read_text(encoding="utf8"))
SCHEMAS = {key: (p, d) for names, p, d, shape in _rows for key in names.split()}
SHAPES = {key: shape for names, p, d, shape in _rows for key in names.split()}
del _rows
DIRS = ("north", "east", "south", "west")
VECTORS = dict(zip(DIRS, ((0, -1), (1, 0), (0, 1), (-1, 0))))
AIR = "minecraft:air"
EMPTY = {"air", "cave_air", "void_air"}


# Short aliases for air are collapsed to one representation at the boundary.
def pack(name, props):
    name = name.removeprefix("minecraft:")
    if name in EMPTY:
        return AIR
    suffix = ",".join(f"{k}={v}" for k, v in sorted(props.items()))
    return "minecraft:" + name + (f"[{suffix}]" if suffix else "")


@lru_cache(8192)
def canonical(spec):
    if not isinstance(spec, str):
        raise TypeError(f"Expected a block state string, got {spec!r}")
    match = re.fullmatch(r"(?:minecraft:)?([a-z0-9_]+)(?:\[([a-z0-9_=,]+)\])?", spec.strip())
    if not match:
        raise ValueError(f"Invalid Java edition block state: {spec!r}")
    name, raw = match.groups()
    if name not in SCHEMAS:
        suggestion = get_close_matches(name, SCHEMAS, n=4)
        raise ValueError(f"No vanilla 1.21.1 block {name!r}. Nearby names: {suggestion}")
    options, defaults = SCHEMAS[name]
    values = defaults.copy()
    seen = set()
    if raw:
        for pair in raw.split(","):
            k, sep, v = pair.partition("=")
            if not sep or k in seen or k not in options or v not in options[k]:
                raise ValueError(f"{spec} has invalid or duplicate {pair!r}. Allowed: {options}")
            seen.add(k)
            values[k] = v
    return pack(name, values)


@lru_cache(8192)
def split(spec):
    """Return base name and properties. Treat the properties dict as read-only."""
    name, sep, props = canonical(spec).removeprefix("minecraft:").partition("[")
    return name, dict(item.split("=") for item in props[:-1].split(",")) if sep else {}


def block(spec, **props):
    name, current = split(spec)
    return canonical(pack(name, {**current, **{k: str(v).lower() for k, v in props.items()}}))


def direction(direction, turns, flip_x):
    if direction not in DIRS:
        return direction
    i = DIRS.index(direction)
    return DIRS[((-i if flip_x else i) + turns) % 4]


@lru_cache(32768)
def rotate(spec, turns=1, flip_x=False):
    """Reflect across local x=0, then rotate clockwise on the X/Z plan."""
    n, attrs = split(spec)
    turns %= 4
    if not (flip_x or turns) or not attrs:
        return canonical(spec)

    def d(s):
        return direction(s, turns, flip_x)

    out = {}
    for k, v in attrs.items():
        if k in DIRS:
            k = d(k)
        elif k == "facing":
            v = d(v)
        elif k == "axis" and v in ("x", "z") and turns % 2:
            v = "z" if v == "x" else "x"
        elif k == "rotation":
            v = str(((int(v) * (-1 if flip_x else 1)) + 4 * turns) % 16)
        elif k == "shape" and n.endswith("rail"):
            if v.startswith("ascending_"):
                v = "ascending_" + d(v.split("_")[1])
            else:
                axis = set(map(d, v.split("_")))
                v = next(x for x in SCHEMAS[n][0]["shape"] if set(x.split("_")) == axis)
        elif k == "orientation":
            v = "_".join(map(d, v.split("_")))
        elif k in ("type", "shape", "hinge") and flip_x:
            if v.endswith("left"):
                v = v[:-4] + "right"
            elif v.endswith("right"):
                v = v[:-5] + "left"
        out[k] = v
    return canonical(pack(n, out))
