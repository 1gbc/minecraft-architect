"""Addressed, coherent substitutions in real blocks, independent of rendering."""

from __future__ import annotations

import operator

import numpy as np

from .states import SCHEMAS, SHAPES, pack, split


def _field(x, y, z, seed):
    """Smooth value noise sampled at cell centers. Never use process-randomized hash()."""
    u, v, w = (x + 0.5) / 4.8, (y + 0.5) / 3.8, (z + 0.5) / 4.8

    def lerp(t, a, b):
        d = t - np.floor(t)
        return a + (b - a) * d * d * (3 - 2 * d)

    def plane(j):
        def edge(k):
            def point(i):
                n = ((i * 33961 + j * 982451653 + k * 190027 + seed * 13007) % 2147483647).astype(
                    np.int64
                )
                n = ((n ^ (n >> 16)) * 73244475) & 0xFFFFFFFF
                n = ((n ^ (n >> 16)) * 73244475) & 0xFFFFFFFF
                return (n ^ (n >> 16)) / 4294967296

            return lerp(u, point(np.floor(u)), point(np.floor(u) + 1))

        return lerp(w, edge(np.floor(w)), edge(np.floor(w) + 1))

    return lerp(v, plane(np.floor(v)), plane(np.floor(v) + 1))


def weather(b, a, c, source, worn, *, strength=0.45, fade=4, drips=(), seed=0):
    """Replace patches of one block family inside an inclusive world-space box.

    The base of the box sets the damp band. Each optional (x,z) outlet extends
    a narrow stain up the wall. Windows, trim and unrelated IDs are untouched.
    """
    if "[" in source or "[" in worn:
        raise ValueError("Pass two bare material names. Existing states are retained.")
    src, dst = split(source)[0], split(worn)[0]

    def family(n):
        return next(
            (suffix for suffix in ("_stairs", "_slab", "_wall") if n.endswith(suffix)),
            "cube" if SHAPES[n] == "solid" else None,
        )

    if (
        src == dst
        or not family(src)
        or family(src) != family(dst)
        or SCHEMAS[src][0] != SCHEMAS[dst][0]
    ):
        raise ValueError("Choose distinct compatible cubes, stairs, walls or slabs")
    if not 0 <= strength <= 1 or not np.isfinite(fade) or fade <= 0:
        raise ValueError("Use strength in 0..1 and a positive fade distance")
    seed = operator.index(seed) % 1000003
    (x0, x1), (y0, y1), (z0, z1) = [sorted(pair) for pair in zip(b.inside(a), b.inside(c))]
    outlets = [(operator.index(x), operator.index(z)) for x, z in drips]
    pairs = [
        (i, pack(dst, props)) for i, s in enumerate(b.palette) for n, props in [split(s)] if n == src
    ]
    if not pairs or strength == 0:
        return 0
    lut = np.arange(len(b.palette), dtype=np.uint16)
    for i, s in pairs:
        lut[i] = b.index(s)
    changed = 0
    for y in range(y0, y1 + 1):
        area = b.data[y, z0 : z1 + 1, x0 : x1 + 1]
        ids = lut[area]
        zz, xx = np.nonzero(ids != area)
        if not len(xx):
            continue
        x, z = xx + x0, zz + z0
        noise = _field(x, y, z, seed)
        damp = max(0, 1 - (y - y0) / fade)
        streak = np.zeros_like(noise)
        for u, v in outlets:
            streak = np.maximum(streak, np.maximum(0, 1 - ((x - u) ** 2 + (z - v) ** 2) / 4.5))
        select = noise < np.minimum(1.0, strength * (0.48 + 0.8 * damp + 0.8 * streak))
        area[zz[select], xx[select]] = ids[zz[select], xx[select]]
        changed += int(select.sum())
    b.weathering.append(
        {
            "source": src,
            "worn": dst,
            "bounds": [(x0, y0, z0), (x1, y1, z1)],
            "strength": float(strength),
            "fade": float(fade),
            "drips": outlets,
            "seed": seed,
            "changed": changed,
        }
    )
    return changed
