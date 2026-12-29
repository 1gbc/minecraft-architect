"""Small, in-memory tables for the states used by one build."""

from math import gcd, hypot
from typing import NamedTuple

import numpy as np
from numba import njit

from ..states import SHAPES, split
from . import models
from .light import liquid_height
from .special import entity_light, partner

# WATER is signed (+1 water, -1 lava). Negative SHADE stores a baked entity brightness.
FACE, CULL, SHADE, AO, FLUSH, SPRITE, LAYER, WATER = range(8)
OPAQUE, CUTOUT, BLEND = range(3)
_WATER_RGB = (63, 118, 228)  # plains
_WHITE = (255, 255, 255)
_TRANSLUCENT = {"tinted_glass", "ice", "frosted_ice", "slime_block", "honey_block", "nether_portal"}
_GRASS = {
    "grass_block",
    "fern",
    "potted_fern",
    "large_fern",
    "short_grass",
    "tall_grass",
    "pink_petals",
    "sugar_cane",
}


class Table(NamedTuple):
    variants: np.ndarray
    ranges: np.ndarray
    vertices: np.ndarray
    normal: np.ndarray
    info: np.ndarray
    tint: np.ndarray
    full: np.ndarray
    merge: np.ndarray
    pair: np.ndarray
    water: np.ndarray
    bank: np.ndarray
    flow: np.ndarray
    atlas: np.ndarray
    sprites: np.ndarray


@njit(cache=True)
def ticket(x, y, z, total):
    """BlockPos seed, then the signed low word of LegacyRandomSource.nextLong()."""
    if total == 1:
        return 0
    n = np.int64(np.int32(x * 3129871)) ^ (z * 116129781) ^ y
    seed = (n * n * 42317861 + n * 11) >> 16
    mul, mask = 25214903917, (1 << 48) - 1
    seed = ((seed ^ mul) * mul + 11) & mask
    seed = (seed * mul + 11) & mask
    return abs(np.int64(np.int32(seed >> 16))) % total


def _mips(img):
    """MipmapGenerator averages with a 2.2 power curve, including the alpha channel."""
    transparent = np.any(img[:, :, 3] == 0)
    levels = [img.reshape(-1, 4)]
    for _ in range(4):
        h, w = img.shape[:2]
        if min(h, w) < 2 or h % 2 or w % 2:
            break
        f = (img.astype("f4") / 255) ** 2.2
        if transparent:
            f[img[..., 3] == 0] = 0
        m = (f[::2, ::2] + f[::2, 1::2] + f[1::2, ::2] + f[1::2, 1::2]) * 0.25
        img = np.uint8(np.power(m.astype(float), 1.0 / 2.2).astype("f4") * 255)
        if transparent:
            img[img[..., 3] < 96, 3] = 0
        levels.append(img.reshape(-1, 4))
    return levels


def _liquid(kind):
    """Opaque lava and translucent water share corner heights and side placement."""
    base = "block/lava" if kind < 0 else "block/water"
    for face in range(6):
        xyz = models._CORNERS[face].copy()
        uv = models._UV.copy()
        sprite = base + "_still"
        if face // 2 != 1:
            sprite = base + "_flow"
            uv *= 0.5
            if kind < 0:
                uv[:, 0] = 0.5 - uv[:, 0]
            xyz -= 0.001 * models._NORMAL[face]
        elif face == 3 and kind < 0:
            uv[:, 1] = 1 - uv[:, 1]
            xyz[:, 1] = 0.001
        yield models.Quad(xyz, uv, sprite, face, face, True, False, 0)
        if kind < 0 and face != 3:
            # Keep the same diagonal for the reverse winding of the sloping top.
            order = [0, 3, 2, 1]
            yield models.Quad(xyz[order], uv[order], sprite, face, face, True, False, 0)


_FLUID = {kind: tuple(_liquid(kind)) for kind in (-1, 1)}


def _lava_flow(water, top, vertices, info, tint, ids):
    """Bake each lava UV rotation once. Keep the existing studio water model.

    FlowingFluid uses differences of amounts (1..8), with an extra drop of 8
    when the neighbour spills to the layer below. Each component is in [-15, 15].
    """
    if top is None:
        return np.empty((0, 0), "i4")
    flow = np.zeros((31, 31), "i4")
    amounts = np.rint(np.array(water) * -9).astype(int)
    a = np.unique(amounts[amounts > 0])
    effective = np.r_[a, a - 8]
    delta = np.unique(effective[:, None] - effective)
    sprite = ids["block/lava_flow"]
    directions = {}
    for dx in delta:
        for dz in delta:
            g = gcd(dx, dz)
            if not g:
                continue
            direction = dx // g, dz // g
            if direction not in directions:
                directions[direction] = len(vertices)
                rotate = np.array([[dz, dx], [-dx, dz]]) / (2 * hypot(dx, dz))
                for i in (top, top + 1):
                    v = vertices[i].copy()
                    v[:, 3:] = (v[:, 3:] - 0.5) @ rotate + 0.5
                    vertices.append(v)
                    info.append((*info[i][:SPRITE], sprite, *info[i][LAYER:]))
                    tint.append(tint[i])
            flow[dx + 15, dz + 15] = directions[direction]
    return flow


def _color(assets, name, props, index):
    if isinstance(index, tuple):
        return index
    if index < 0 or name == "cherry_leaves" or (name == "pink_petals" and index == 0):
        return _WHITE
    if name in ("water", "bubble_column", "water_cauldron"):
        return _WATER_RGB
    if name == "spruce_leaves":
        return 97, 153, 97
    if name == "birch_leaves":
        return 128, 167, 85
    if name == "redstone_wire":
        p = int(props["power"]) / 15
        return (
            int(255 * (0.6 * p + (0.4 if p else 0.3))),
            int(255 * max(0, p * p * 0.7 - 0.5)),
            int(255 * max(0, p * p * 0.6 - 0.7)),
        )
    if name in ("attached_melon_stem", "attached_pumpkin_stem"):
        return 224, 199, 28
    if name in ("melon_stem", "pumpkin_stem"):
        age = int(props["age"])
        return 32 * age, 255 - 8 * age, 4 * age
    if name == "lily_pad":
        return 32, 128, 48
    if name.endswith("_leaves") or name == "vine":
        kind = "foliage"
    elif name in _GRASS:
        kind = "grass"
    else:
        return _WHITE
    # Plains temperature 0.8 and downfall 0.4, no biome blending.
    return tuple(assets.texture("colormap/" + kind)[int(0.68 * 255), int(0.2 * 255), :3])


def _full(quads):
    sides = [q for q in quads if q.cull == q.face]
    if len({q.face for q in sides}) != 6:
        return False
    if len(sides) == 6:
        return np.allclose([q.xyz for q in sides], models._CORNERS[[q.face for q in sides]])
    return len({q.face for q in sides if np.allclose(q.xyz, models._CORNERS[q.face])}) == 6


def _geometry(q, entity, fluid):
    """Bake immutable model-local data once, independent of the palette's sprite indices."""
    uv = q.uv
    if not entity and (fluid >= 0 or q.face == 2):
        uv = uv + (uv.mean(0) - uv) * (4 / 1024)
    pos = q.xyz[:, q.face // 2]
    flat = np.ptp(pos) < 1e-6 and not entity
    boundary = abs(pos[0] - (1 - q.face % 2)) < 1e-4
    shade = -max(1, round(entity_light(q.xyz) * 255)) if entity else q.shade
    return np.column_stack([q.xyz, uv]), flat, boundary, shade


def compile_palette(assets, palette, animations=None):
    """Flatten weighted models and sprites, including different sprite sizes."""
    variants, ranges, vertices, tint, info = [], [], [], [], []
    full, merge, pair, water, bank = [], [], [], [], []
    ids, sprites, pixels, groups = {}, [], [], {}
    alpha, lava_top = {}, None
    cursor = 0
    for spec in palette:
        name, props = split(spec)
        choices = assets.model(spec)
        water.append(liquid_height(name, props))
        kind = 1 if water[-1] > 0 else -1 if water[-1] < 0 else 0
        # Approximate Java's collision bounds for lava banks, including glass and slabs.
        bank.append(SHAPES[name] != "empty" and not name.endswith("_carpet"))
        full.append(_full(choices[0][1]))
        side = partner(name, props)
        family = groups.setdefault((name, props["facing"]), len(groups) + 1) if side >= 0 else 0
        pair.append((side, family))
        # Identical transparent cubes and connected panes suppress their interior endcaps.
        if name.endswith("glass") or name in {"ice", "frosted_ice", "slime_block", "honey_block"}:
            merge.append([groups.setdefault(name, len(groups) + 1)] * 6)
        elif name.endswith("glass_pane") or name == "iron_bars":
            family = groups.setdefault(name, len(groups) + 1)
            merge.append([family if props.get(key, "true") == "true" else 0 for key in models._NAMES])
        else:
            merge.append([0] * 6)
        variants.append((len(ranges), sum(w for w, _ in choices)))
        for weight, quads in choices:
            start = len(vertices)
            model = [*quads, *_FLUID[kind]] if kind else quads
            for j, q in enumerate(model):
                key = q.texture
                entity = key.startswith("entity/")
                # A cauldron can reference a liquid sprite but has static model geometry.
                fluid = kind if j >= len(quads) else 0
                if fluid < 0 and q.face == 2 and lava_top is None:
                    lava_top = len(vertices)
                if key not in ids:
                    ids[key] = len(sprites)
                    tex = assets.texture(key)
                    if key not in assets._levels:
                        assets._levels[key] = np.any(tex[:, :, 3] < 255), _mips(tex)
                    alpha[key], levels = assets._levels[key]
                    if animations is not None and key in assets.animations:
                        animations[cursor] = assets.animations[key]
                    pixels.extend(levels)
                    height, width = tex.shape[:2]
                    sprites.append([width, height, len(levels) - 1, cursor])
                    cursor += sum(map(len, levels))
                layer = OPAQUE
                if fluid > 0 or "stained_glass" in name or name in _TRANSLUCENT:
                    layer = BLEND
                elif name.endswith(("_door", "_trapdoor")) or (
                    alpha[key]
                    and name not in ("iron_bars", "glass_pane", "grass_block")
                    and not name.endswith("_leaves")
                ):
                    layer = CUTOUT
                if q not in assets._geometry:
                    assets._geometry[q] = _geometry(q, entity, fluid)
                vertex, flat, boundary, shade = assets._geometry[q]
                vertices.append(vertex)
                flush = flat and (full[-1] or boundary)
                if name in ("end_gateway", "end_portal"):
                    shade = q.shade
                info.append((q.face, q.cull, shade, q.ao, flush, ids[key], layer, fluid))
                color = _WATER_RGB if fluid > 0 else _WHITE
                tint.append(color if fluid else _color(assets, name, props, q.tint))
            ranges.extend([(start, len(vertices))] * weight)
    flow = _lava_flow(water, lava_top, vertices, info, tint, ids)
    v = np.array(vertices, "f4").reshape(-1, 4, 5)
    n = np.cross(v[:, 1, :3] - v[:, 0, :3], v[:, 2, :3] - v[:, 0, :3])
    return Table(
        np.array(variants, "i4"),
        np.array(ranges, "i4"),
        v,
        n,
        np.array(info, "i4").reshape(-1, 8),
        np.array(tint, "f4").reshape(-1, 3),
        np.array(full, bool),
        np.array(merge, "i4"),
        np.array(pair, "i4"),
        np.array(water, "f4"),
        np.array(bank, bool),
        flow,
        np.concatenate(pixels) if pixels else np.empty((0, 4), "u1"),
        np.array(sprites, "i4").reshape(-1, 4),
    )


def animated(table, animations, tick):
    if not tick or not animations:
        return table
    atlas = table.atlas.copy()
    for offset, sprite in animations.items():
        for level in _mips(sprite.at(tick)):
            atlas[offset : offset + len(level)] = level
            offset += len(level)
    return table._replace(atlas=atlas)
