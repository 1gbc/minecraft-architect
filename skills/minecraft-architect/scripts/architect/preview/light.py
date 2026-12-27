"""Static Java 1.21.1 overworld light. Arrays are [Y,Z,X], faces +X,-X,+Y,-Y,+Z,-Z."""

from dataclasses import dataclass
from math import cos, isfinite, pi, sin, tau

import numpy as np
from numba import njit

from ..states import SHAPES, split

# Light emission is a block-state property, independent of the texture and model.
_LEVELS = {
    15: "beacon campfire conduit copper_bulb end_gateway end_portal fire glowstone jack_o_lantern "
    "lantern lava lava_cauldron ochre_froglight pearlescent_froglight redstone_lamp sea_lantern "
    "shroomlight verdant_froglight",
    14: "torch wall_torch end_rod",
    13: "furnace smoker blast_furnace",
    12: "exposed_copper_bulb",
    11: "nether_portal",
    10: "crying_obsidian soul_campfire soul_fire soul_lantern soul_torch soul_wall_torch",
    9: "redstone_ore deepslate_redstone_ore",
    8: "weathered_copper_bulb",
    7: "enchanting_table ender_chest redstone_torch redstone_wall_torch",
    6: "sculk_catalyst",
    5: "amethyst_cluster",
    4: "oxidized_copper_bulb large_amethyst_bud",
    3: "magma_block",
    2: "medium_amethyst_bud",
    1: "brewing_stand brown_mushroom calibrated_sculk_sensor dragon_egg end_portal_frame "
    "sculk_sensor small_amethyst_bud",
}
_EMISSION = {name: level for level, names in _LEVELS.items() for name in names.split()}
_FACES = ("east", "west", "up", "down", "south", "north")
FULL_MASK = 0xFFFF


def _emission(name, p):
    if p.get("lit") == "false":
        return 0
    if name == "light":
        return int(p["level"])
    if name.endswith(("candle", "candle_cake")):
        return 3 * int(p.get("candles", 1))
    if name == "sea_pickle":
        return (3 + 3 * int(p["pickles"])) if p["waterlogged"] == "true" else 0
    if name == "respawn_anchor":
        return int(p["charges"]) * 15 // 4
    if name == "glow_lichen":
        return 7 if any(p[d] == "true" for d in _FACES) else 0
    if name in ("cave_vines", "cave_vines_plant"):
        return 14 if p["berries"] == "true" else 0
    if name == "vault":
        return 6 if p["vault_state"] == "inactive" else 12
    if name == "trial_spawner":
        return {"inactive": 0, "cooldown": 0, "waiting_for_players": 4}.get(p["trial_spawner_state"], 8)
    return _EMISSION.get(name.removeprefix("waxed_"), 0)


# Side coverage in complete quarter-block rows.
_LOW = {
    "daylight_detector": 1,
    "dirt_path": 3,
    "farmland": 3,
    "lectern": 0,
    "stonecutter": 2,
    "enchanting_table": 3,
    "sculk_sensor": 2,
    "calibrated_sculk_sensor": 2,
    "sculk_shrieker": 2,
    "end_portal_frame": 3,
}


def _mask(name, p):
    """4×4 masks share a basis across opposite faces. Full coverage blocks passage.

    Narrow insets can affect mesh culling, but not closure with a neighbouring face.
    """
    if name.endswith("_slab") and p["type"] != "double":
        top = p["type"] == "top"
        side = 0xFF00 if top else 0x00FF
        return (side, side, FULL_MASK if top else 0, 0 if top else FULL_MASK, side, side)
    if name in _LOW or name == "snow":
        height = int(p["layers"]) // 2 if name == "snow" else _LOW[name]
        side = (1 << (height * 4)) - 1
        top = FULL_MASK if height == 4 else 0x0660 if p.get("eye") == "true" else 0
        return (side, side, top, FULL_MASK, side, side)
    if name.endswith("_stairs"):
        y, z, x = np.indices((4, 4, 4))
        sides = (z < 2, x >= 2, z >= 2, x < 2)
        direction = ("north", "east", "south", "west").index(p["facing"])
        high = sides[direction]
        shape = p["shape"]
        if shape != "straight":
            other = sides[(direction + (1 if shape.endswith("right") else -1)) % 4]
            high = high | other if shape.startswith("inner") else high & other
        b = high | ((y >= 2) if p["half"] == "top" else (y < 2))
    elif name == "piston_head" or p.get("extended") == "true":
        y, z, x = np.indices((4, 4, 4))
        head = (x == 3, x == 0, y == 3, y == 0, z == 3, z == 0)[_FACES.index(p["facing"])]
        b = head if name == "piston_head" else ~head
    else:
        return (0,) * 6
    faces = (b[:, :, -1], b[:, :, 0], b[-1], b[0], b[:, -1], b[:, 0])
    return [sum(1 << i for i, v in enumerate(face.flat) if v) for face in faces]


@dataclass(frozen=True)
class Properties:
    emission: np.ndarray
    opacity: np.ndarray
    solid: np.ndarray
    shade: np.ndarray
    mask: np.ndarray
    view: np.ndarray  # AO blocker: isViewBlocking and getLightBlock > 0
    emissive: np.ndarray


_FILTER = {"ice", "frosted_ice", "slime_block", "beacon", "spawner"}
_POROUS = {"chorus_flower", "mangrove_roots", "trial_spawner", "vault"}
_WATER = {"water", "bubble_column", "seagrass", "tall_seagrass", "kelp", "kelp_plant"}
_DIM = _WATER | {
    "lava",
    "cobweb",
    "honey_block",
    "powder_snow",
    "chorus_plant",
    "sculk_shrieker",
    "end_gateway",
}


def liquid_height(name, props):
    """Signed FluidState.getOwnHeight(): positive water, negative lava."""
    if name in ("water", "lava"):
        level = int(props.get("level", 0))
        # LiquidBlock maps all the falling states (8..15) to amount 8.
        return (8 - (level if level < 8 else 0)) / (9 if name == "water" else -9)
    if name in _WATER or props.get("waterlogged") == "true":
        return 8 / 9
    return 0.0


def properties(palette):
    """Derive physical properties from the state library, not the visible model bounds."""
    n = len(palette)
    emission = np.zeros(n, np.uint8)
    opacity = np.zeros(n, np.uint8)
    solid = np.zeros(n, bool)
    shade = np.ones(n, np.float32)
    mask = np.zeros((n, 6), np.uint16)
    view = np.zeros(n, bool)
    emissive = np.zeros(n, bool)
    for i, spec in enumerate(palette):
        name, p = split(spec)
        cube = SHAPES[name] == "solid" or p.get("type") == "double" or p.get("extended") == "false"
        emission[i] = _emission(name, p)
        # Static portal projections approximate the client's unlit portal shader.
        emissive[i] = (
            name in ("magma_block", "end_gateway", "end_portal")
            or p.get("sculk_sensor_phase") == "active"
        )
        mask[i] = _mask(name, p)
        wet = p.get("waterlogged") == "true"
        if name.endswith(("glass", "copper_grate")):
            opacity[i] = 15 if name == "tinted_glass" else 0
        elif name in _FILTER or name.endswith("shulker_box"):
            opacity[i], shade[i], view[i] = 1, 0.2, True
        elif name in _POROUS or name.endswith("_leaves"):
            opacity[i], shade[i] = 1, 0.2
        elif name in _DIM or (name == "sculk_vein" and not any(p[d] == "true" for d in _FACES)):
            opacity[i] = 1
        elif name in ("air", "barrier", "light", "structure_void"):
            opacity[i], view[i] = int(wet), name == "barrier" and wet
        elif cube or name in ("mud", "soul_sand") or p.get("layers") == "8":
            solid[i], opacity[i], shade[i], view[i] = True, 15, 0.2, True
        else:
            opacity[i] = int(wet)
    return Properties(emission, opacity, solid, shade, mask, view, emissive)


@njit(cache=True)
def _spread(grid, level, queue, sources, end, depth, width, opacity, mask):
    """Descending six-neighbour flood. Only a previously dark cell needs a new queue entry."""
    plane = depth * width
    strides = (1, -1, plane, -plane, width, -width)
    start = sources
    for light in range(15 if sources else 14, 1, -1):
        # Mixed-strength emitters stay in the prefix until their level comes up.
        stop = end
        for k in range(sources + stop - start):
            i = int(queue[k if k < sources else start + k - sources])
            if level[i] != light:
                continue
            x = i % width
            pos = i % plane
            bounds = (
                x + 1 < width,
                x > 0,
                i + plane < grid.size,
                i >= plane,
                pos + width < plane,
                pos >= width,
            )
            for d in range(6):
                if not bounds[d]:
                    continue
                j = i + strides[d]
                if level[j] >= light - 1 or opacity[grid[j]] == 15:
                    continue
                if mask[grid[i], d] | mask[grid[j], d ^ 1] == FULL_MASK:
                    continue
                if level[j] == 0:
                    queue[end] = j
                    end += 1
                level[j] = light - 1
        start = stop
        if sources == 0 and start == end:
            break


@njit(cache=True, nogil=True)
def _solve(grid, depth, width, emission, opacity, mask):
    plane = depth * width
    sky = np.zeros(grid.size, np.uint8)
    block = np.empty(grid.size, np.uint8)
    queue = np.empty(grid.size, np.int32)
    floor = np.zeros(plane, np.int32)
    seeds = np.int64(0)
    # Direct sky stays at 15 only until the first obstructing face or filtering block.
    for y in range(grid.size // plane - 1, -1, -1):
        for column in range(plane):
            i = y * plane + column
            state = grid[i]
            block[i] = emission[state]
            if floor[column]:
                continue
            top = i + plane
            above = mask[grid[top], 3] if top < grid.size else 0
            if above | mask[state, 2] == FULL_MASK or opacity[state] == 15:
                floor[column] = y + 1
            elif opacity[state] == 1:
                floor[column] = y + 1
                sky[i] = 14
                queue[seeds] = i
                seeds += 1
            else:
                sky[i] = 15

    # Only height differences can produce new lateral 14s. Avoid queuing the entire sky.
    for a in range(plane):
        for d in (0, 4):
            b = a + (1 if d == 0 else width)
            if b >= plane or (d == 0 and b % width == 0) or floor[a] == floor[b]:
                continue
            low, high, side = (a, b, d) if floor[a] < floor[b] else (b, a, d ^ 1)
            for y in range(floor[low], floor[high]):
                j = y * plane + high
                if sky[j] or opacity[grid[j]] == 15:
                    continue
                if mask[grid[y * plane + low], side] | mask[grid[j], side ^ 1] != FULL_MASK:
                    sky[j] = 14
                    queue[seeds] = j
                    seeds += 1
    if seeds:
        _spread(grid, sky, queue, np.int64(0), seeds, depth, width, opacity, mask)
    seeds = np.int64(0)
    for i in range(grid.size):
        if block[i]:
            queue[seeds] = i
            seeds += 1
    if seeds:
        _spread(grid, block, queue, seeds, seeds, depth, width, opacity, mask)
    return sky, block


def propagate(data, props):
    """Supply full-height columns with a 14-block horizontal halo, plus any AO neighbourhood."""
    if data.ndim != 3 or data.dtype.kind not in "iu" or not data.size or data.size >= 2**31:
        raise ValueError("Expected a nonempty [Y,Z,X] integer block window below 2^31 cells")
    if (data.dtype.kind == "i" and data.min() < 0) or data.max() >= len(props.emission):
        raise ValueError("Block index outside the palette")

    def solve(grid):
        a, b = _solve(grid.ravel(), *grid.shape[1:], props.emission, props.opacity, props.mask)
        return a.reshape(grid.shape), b.reshape(grid.shape)

    length = max(data.shape[1:])
    if data.size < 750_000 or length < 96:
        return solve(data)

    # A light level can travel at most 14 horizontal blocks. Use full-height
    # stripes with that margin so even the longest light shaft stays intact.
    from concurrent.futures import ThreadPoolExecutor

    from numba import get_num_threads

    # Bound temporary light queues and keep each core at least as wide as its two margins.
    workers = min(8, get_num_threads(), length // 28)
    if workers == 1:
        return solve(data)
    step = (length + workers - 1) // workers
    sky, block = np.empty(data.shape, "u1"), np.empty(data.shape, "u1")
    axis = 1 if data.shape[1] >= data.shape[2] else 2

    def stripe(start):
        stop = min(length, start + step)
        left = max(start - 14, 0)
        src = (slice(None),) * axis + (slice(left, stop + 14),)
        dst = (slice(None),) * axis + (slice(start, stop),)
        core = (slice(None),) * axis + (slice(start - left, stop - left),)
        a, b = solve(data[src])
        sky[dst], block[dst] = a[core], b[core]

    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(stripe, range(0, length, step)))
    return sky, block


def sun_cos(time):
    """DimensionType.timeOfDay and Mth.cos, including the 65,536-entry phase quantisation."""
    if not isfinite(time):
        raise ValueError("World time must be finite")
    t = (time / 24000 - 0.25) % 1
    angle = np.float32(t * 2 + 0.5 - 0.5 * cos(t * pi)) / 3
    phase = int(angle * np.float32(tau) * 10430.378 + 16384) & 65535
    return float(np.float32(sin(phase * tau / 65536)))


def lightmap(gamma=0.5, time=6000, flicker=0.0):
    """1.21.1 LightTexture [sky,block,RGB], clear overworld without vision effects."""
    if not 0 <= gamma <= 1:
        raise ValueError("Brightness must be in [0,1]")
    if not isfinite(flicker):
        raise ValueError("Flicker must be finite")
    day = 0.2 + 0.8 * min(1.0, max(0.0, 2 * sun_cos(time) + 0.2))
    t = np.arange(16, dtype=np.float32) / 15
    curve = t / (4 - 3 * t)
    sky = curve[:, None] * (0.95 * day + 0.05)
    tint = np.array([0.65 * day + 0.35, 0.65 * day + 0.35, 1.0], np.float32)
    red = curve * (1.5 + flicker)
    block = np.stack((red, red * (0.36 * red + 0.64), red * (0.6 * red**2 + 0.4)), axis=-1)
    c = np.clip(0.96 * ((sky * tint)[:, None, :] + block) + 0.03, 0, 1)
    c += gamma * (1 - (1 - c) ** 4 - c)
    return np.floor((0.96 * c + 0.03) * 255).astype(np.float32) / 255


def sampled_map(texture):
    """GL_LINEAR sampling at packed UV2 / 256 as used by the stock terrain vertex shaders."""
    x = np.maximum(np.arange(241, dtype=np.float32) / 16 - 0.5, 0)
    i = x.astype(np.int32)
    f = (x - i).astype(np.float32)
    rows = texture[i] + (texture[i + 1] - texture[i]) * f[:, None, None]
    return rows[:, i] + (rows[:, i + 1] - rows[:, i]) * f[None, :, None]
