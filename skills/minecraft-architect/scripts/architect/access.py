"""Compare access and sight lines on an existing finished Build without changing it."""

from math import floor, inf, isclose, isfinite

from .checks import Paths
from .states import split


class _Access(Paths):
    def __init__(self, build, respect_doors, exclude):
        super().__init__(build)
        # Use a private collision entry for temporarily forbidden cells. It cannot be
        # used as a step. Real blocks, palette IDs and other routes remain untouched.
        self.stops = {tuple(build.inside(pt)) for pt in exclude}
        self.stop_id = len(self.s)
        self.s.append(("barrier", {}))
        self.floor.append(False)
        self.open.append(False)
        if respect_doors:
            for i, (name, props) in enumerate(self.s):
                if name.endswith("_door") and props.get("open") != "true":
                    self.open[i] = False

    def idx(self, point):
        if point in self.stops:
            return self.stop_id
        return super().idx(point)


def distance(build, start, goal, *, respect_doors=True, exclude=()):
    """Horizontal steps between valid feet, or None when disconnected. No jumping.

    By default closed doors block the way, including wooden doors. With
    respect_doors=False use ordinary Build.route semantics. Exclude individual
    XYZ cells to model a closure. Invalid start/end positions are errors.
    """
    paths = _Access(build, respect_doors, exclude)
    a, b = (tuple(build.inside(p)) for p in (start, goal))
    for p in (a, b):
        if not paths.ok(p):
            raise ValueError(f"Invalid endpoint {p}: need a floor, free feet and headroom")
    return paths.segment(a, b, False)[0]


def _cell(p):
    coords = tuple(map(float, p))
    if len(coords) != 3 or not all(map(isfinite, coords)):
        raise ValueError("Use three finite coordinates")
    return tuple(floor(v + 0.5) for v in coords)


def overhead(build, feet, *, lower=None, upper=None, materials=None):
    """First occupied Y above a standing player in a column, optionally filtered.

    lower and upper are inclusive block layers. This checks geometric coverage,
    not actual weather, daylight or whether the position is walkable.
    """
    from operator import index

    x, y, z = build.inside(feet)
    lo = y + 2 if lower is None else index(lower)
    hi = build.size[1] - 1 if upper is None else index(upper)
    if lo < y + 2 or hi >= build.size[1] or (lo > hi and (lower is not None or upper is not None)):
        raise ValueError("Use an ordered, in-bounds layer range above the player's head")
    selected = None
    if materials is not None:
        if isinstance(materials, str):
            materials = (materials,)
        selected = {split(s)[0] for s in materials}
        if not selected:
            raise ValueError("Supply one or more materials, or omit the filter")
    for level in range(lo, hi + 1):
        name = split(build.get((x, level, z)))[0]
        if name in ("air", "cave_air", "void_air", "light"):
            continue
        if selected is None or name in selected:
            return level
    return None


def first_blocker(build, eye, target, *, through=()):
    """First opaque cell strictly between a camera and target, or None.

    Coordinates are cell-centred as in Build.camera. This is a visual proxy.
    Clear/stained glass, glass panes and air are transparent. Other blocks
    are opaque full cells unless allowed explicitly by their short IDs.
    Face/edge grazing adopts the same half-open cells as floor(v + 0.5).
    """
    a, b = tuple(map(float, eye)), tuple(map(float, target))
    start, end = (tuple(build.inside(_cell(p))) for p in (a, b))
    allow = {split(s)[0] for s in ((through,) if isinstance(through, str) else through)}
    allow.update(("air", "cave_air", "void_air", "light", "glass", "glass_pane"))
    pos = list(start)
    delta = [t - s for s, t in zip(a, b, strict=True)]
    step = [(v > 0) - (v < 0) for v in delta]
    interval = [1 / abs(v) if v else inf for v in delta]
    nxt = [
        (c + 0.5 * sign - origin) / v if v else inf
        for c, sign, origin, v in zip(pos, step, a, delta, strict=True)
    ]
    # Every step moves one or more axes toward the target. Retire finished
    # axes, including those ending exactly on an integer-cell boundary.
    while tuple(pos) != end:
        crossing = min(nxt[k] for k in range(3) if pos[k] != end[k])
        for k in range(3):
            if pos[k] != end[k] and isclose(nxt[k], crossing, rel_tol=1e-12, abs_tol=1e-14):
                pos[k] += step[k]
                nxt[k] += interval[k]
        pt = tuple(pos)
        if pt != end:
            name = split(build.get(pt))[0]
            if name not in allow and not name.endswith(("_stained_glass", "_stained_glass_pane")):
                return pt
    return None
