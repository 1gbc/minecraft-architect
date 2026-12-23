"""Optional, read-only spot checks for specific walks and solid bearing columns.

All coordinates are global Build (x, y, z) indices. These checks deliberately
inspect a requested alignment, not every possible route or load-bearing shape.
"""

from itertools import pairwise

from .checks import Paths, full
from .states import VECTORS, split

_SIDES = {step: side for side, step in VECTORS.items()}


def check_walk(build, feet):
    """Return defects along an ordered, cell-by-cell walk, without jumps or detours.

    Use the same static collision and stair approximations as Build.route.
    A bad foot position is reported once per occurrence, not again on both
    adjacent steps. A single position or an empty path cannot prove a walk.
    """
    points = [build.inside(p) for p in feet]
    if len(points) < 2:
        raise ValueError("Supply at least two successive foot positions")
    paths = Paths(build)
    bad = []
    open_at = [paths.ok(p) for p in points]
    for p, ok in zip(points, open_at):
        if not ok:
            bad.append({"kind": "blocked_or_no_floor", "at": p})
    for i, (a, b) in enumerate(pairwise(points)):
        lo, hi = (a, b) if a[1] <= b[1] else (b, a)
        side = _SIDES.get((hi[0] - lo[0], hi[2] - lo[2]))
        rise = hi[1] - lo[1]
        if side is None or rise > 1:
            bad.append({"kind": "non_adjacent", "from": a, "to": b})
        elif rise and open_at[i] and open_at[i + 1] and not paths.can_step(lo, hi, side, False):
            bad.append({"kind": "bad_step_or_headroom", "from": a, "to": b})
    return bad


def check_footings(build, spans):
    """Find voids and flag other non-full blocks in designated supports.

    Give a lower and upper point for each column. The caller chooses the
    actual bearing ground and wall sill, excluding doors, voids and overhangs.
    This is a conservative full-block test, not a structural simulation.
    """
    bad = []
    found = False
    for bottom, top in spans:
        x, low, z = build.inside(bottom)
        u, high, v = build.inside(top)
        if (x, z) != (u, v) or high < low:
            raise ValueError(f"Expected an upright column from {bottom} to {top}")
        found = True
        for y in range(low, high + 1):
            point = (x, y, z)
            state = build.get(point)
            name, props = split(state)
            if name in {"air", "light", "water", "lava"}:
                kind = "footing_gap"
            elif name.endswith("_leaves") or not full(name, props):
                kind = "inspect_footing"
            else:
                continue
            bad.append({"kind": kind, "at": point, "state": state})
    if not found:
        raise ValueError("Supply at least one support column")
    return bad
