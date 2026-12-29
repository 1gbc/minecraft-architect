"""Vanilla section studies. Coordinates are local to a Build or Pen, never world metres."""

from itertools import pairwise
from math import floor, sqrt
from operator import index

from .checks import full as full_block
from .model import xyz
from .states import AIR, block, canonical, split


def bay_axes(width, weights, *, start=0, min_clear=1, symmetric=None):
    """Centres of one-cell posts. Width includes both end posts; weights set pitches."""
    width, start, clear = map(index, (width, start, min_clear))
    w = tuple(map(index, weights))
    if not w or min(w) < 1 or clear < 0 or width < 2:
        raise ValueError("Use positive integer span weights, width >= 2 and min_clear >= 0")
    if symmetric is None:
        symmetric = w == w[::-1]
    n, total, span = len(w), sum(w), width - 1
    if symmetric and (w != w[::-1] or (n % 2 == 0 and span % 2)):
        raise ValueError(
            "Mirror symmetry needs mirrored weights and an odd width for even bay counts"
        )
    axes, part = [0], 0
    for i, weight in enumerate(w, 1):
        part += weight
        # Round the cumulative distance once. Reflect ties in the second half.
        pos = (2 * part * span + total) // (2 * total)
        axes.append(span - axes[n - i] if symmetric and i * 2 > n else pos)
    if any(b - a <= clear for a, b in pairwise(axes)):
        raise ValueError("Insufficient net width between posts. Reduce bay count or change weights")
    return tuple(start + x for x in axes)


def arch_radii(radius, rise, kind):
    """Half-width of the clear opening on each curved row, bottom up. Centre stays open."""
    r, h = map(index, (radius, rise))
    if min(r, h) < 1 or kind not in ("round", "pointed", "horseshoe", "corbel"):
        raise ValueError("Choose positive radius/rise and round, pointed, horseshoe or corbel")
    if kind == "corbel":
        return tuple(r - (i * r + h - 1) // h for i in range(1, h + 1))
    # True side boundaries lie halfway between block centres.
    a = r + 0.5
    if kind in ("pointed", "horseshoe") and h <= a:
        raise ValueError("Pointed and horseshoe arches need rise > radius + 0.5")
    dx = (h * h - a * a) / (2 * a)
    cy = (h * h - a * a) / (2 * h)
    rows = []
    for i in range(h):
        v = i + 0.5
        if kind == "round":  # ellipse if the two semi-axes differ
            x = a * sqrt(1 - (v / h) ** 2)
        elif kind == "pointed":  # two circular arcs with centres on the spring line
            x = sqrt((a + dx) ** 2 - v * v) - dx
        else:  # one circular arc with its centre above the spring line
            x = sqrt((h - cy) ** 2 - (v - cy) ** 2)
        rows.append(max(0, floor(x)))
    if kind == "horseshoe" and max(rows) <= r:
        raise ValueError("No visible horseshoe return at this scale. Increase rise")
    return tuple(rows)


def _bounds(pen, a, b):
    # A quarter-turn/reflection preserves axis-aligned boxes.
    for corner in a, b:
        pen.root.inside(pen.point(corner))


def portal(pen, base, radius, jamb, rise, material, *, kind, depth=1, band=1, carve=True):
    """A framed opening on local XY extended along +Z. Returns clear radii below the cap."""
    x, y, z = xyz(base)
    r, j, d, b = map(index, (radius, jamb, depth, band))
    if min(j, d, b) < 1:
        raise ValueError("jamb, depth and band must be positive")
    rows = (r,) * j + arch_radii(r, rise, kind)
    extent, end = max(rows) + b, z + d - 1
    _bounds(pen, (x - extent, y, z), (x + extent, y + len(rows) + b - 1, end))
    state = canonical(material)
    for i, gap in enumerate(rows):
        below = rows[max(0, i - 1)]
        above = rows[min(len(rows) - 1, i + 1)]
        outer = max(gap, below, above) + b  # overlap even at steep steps
        if carve:
            pen.cut((x - gap, y + i, z), (x + gap, y + i, end))
        for sign in (-1, 1):
            pen.box((x + sign * (gap + 1), y + i, z), (x + sign * outer, y + i, end), state)
    top = rows[-1] + b
    pen.box((x - top, y + len(rows), z), (x + top, y + len(rows) + b - 1, end), state)
    return rows


def pitched_roof(pen, origin, width, rises, solid, slab, *, hip=0, gable=None):
    """Ridge on local X. Nondecreasing rises in half-blocks from the low edge to ridge.

    The first edge is a bottom slab at origin. hip counts four-sided rings before
    switching to a gable. hip == len(rises)-1 gives a full hip. Ends may be left open.
    """
    x0, y0, z0 = xyz(origin)
    w, h = map(index, (width, hip))
    steps = tuple(map(index, rises))
    n = len(steps) - 1
    if n < 1 or steps[0] != 0 or any(u > v for u, v in pairwise(steps)):
        raise ValueError("Use a nondecreasing half-block profile beginning at 0")
    if not 0 <= h <= n or w <= h * 2:
        raise ValueError("Require 0 <= hip < len(rises) and width > 2 * hip")
    _bounds(pen, (x0, y0, z0), (x0 + w - 1, y0 + steps[-1] // 2, z0 + 2 * n))
    if not split(slab)[0].endswith("_slab"):
        raise ValueError("Expected a vanilla slab")
    full, half = canonical(solid), block(slab, type="bottom", waterlogged=False)
    end = canonical(gable) if gable is not None else None

    def profile(x, z):
        side, cross = min(x, w - 1 - x), min(z, 2 * n - z)
        return steps[min(side, cross) if side < h else cross]

    for x in range(w):
        for z in range(2 * n + 1):
            k = profile(x, z)
            top = k // 2
            side = min(x, w - 1 - x)
            at_gable = side == h and h < n and min(z, 2 * n - z) > h
            low = top
            for u, v in ((x - 1, z), (x + 1, z), (x, z - 1), (x, z + 1)):
                if not (0 <= u < w and 0 <= v <= 2 * n):
                    continue
                if at_gable and min(u, w - 1 - u) < h:
                    continue
                low = min(low, profile(u, v) // 2)
            if at_gable and end:
                low = min(low, steps[max(0, h - 1)] // 2)
            a, c = x0 + x, z0 + z
            if low < top:
                pen.box((a, y0 + low, c), (a, y0 + top - 1, c), end if at_gable and end else full)
            pen.put((a, y0 + top, c), half if k % 2 == 0 else full)


def dogleg_stair(
    pen,
    origin,
    rise,
    stairs="spruce_stairs",
    solid="spruce_planks",
    *,
    width=2,
    landing=2,
    name="折返梯",
):
    """Two flights around a spine. Origin is the near left floor block.

    Reserve the shaft above the floor through rise + 2. Build from the bottom
    up, then connect the floors at local z < 0 and enclose the outside edges.
    Returns (total width, total depth). All dimensions are in blocks.
    """
    h, w, d = map(index, (rise, width, landing))
    if h < 4 or min(w, d) < 1:
        raise ValueError("Use rise >= 4, width >= 1 and landing >= 1")
    if not split(stairs)[0].endswith("_stairs") or not full_block(*split(solid)):
        raise ValueError("Expected a vanilla stair and a full block for landings and spine")
    outgoing, returning = (h + 1) // 2, h // 2
    far = d + outgoing
    span, depth = 2 * w + 1, far + d
    p = pen.frame(origin)
    _bounds(p, (0, 0, 0), (span - 1, h + 2, depth - 1))
    # Refuse an occupied shaft before writing any blocks, including the bottom landing.
    for y in range(1, h + 3):
        for z in range(depth):
            for x in range(span):
                if p.get((x, y, z)) != AIR:
                    raise ValueError(f"Stairwell occupied at {p.point((x, y, z))}")
    for y in (0, h):
        p.box((0, y, 0), (span - 1, y, d - 1), solid)
    p.box((w, 1, d), (w, h, far - 1), solid)
    p.box((0, outgoing, far), (span - 1, outgoing, depth - 1), solid)
    for i in range(outgoing):
        step = block(stairs, facing="south", half="bottom", shape="straight", waterlogged=False)
        p.box((0, i + 1, d + i), (w - 1, i + 1, d + i), step)
    for i in range(returning):
        step = block(stairs, facing="north", half="bottom", shape="straight", waterlogged=False)
        y, z = outgoing + i + 1, far - 1 - i
        p.box((w + 1, y, z), (span - 1, y, z), step)
    if outgoing > returning:
        p.box((w + 1, h, d), (span - 1, h, d), solid)

    for x in range(w):
        other = span - 1 - x
        # Separate the turning lanes when a full-width landing is available.
        turn = far + min(d - 1, w - 1 - x)
        path = [(x, 1, z) for z in range(d)]
        path += [(x, i + 2, d + i) for i in range(outgoing)]
        path += [(x, outgoing + 1, z) for z in range(far, turn)]
        path += [(j, outgoing + 1, turn) for j in range(x, other + 1)]
        path += [(other, outgoing + 1, z) for z in range(turn - 1, far - 1, -1)]
        path += [(other, outgoing + i + 2, far - 1 - i) for i in range(returning)]
        path += [(other, h + 1, z) for z in range(far - returning - 1, -1, -1)]
        p.walk(f"{name}·{x + 1}↑", *path)
        p.walk(f"{name}·{x + 1}↓", *reversed(path))
    return span, depth
