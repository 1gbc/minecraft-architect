"""Integer building geometry with an explicit X,Y,Z boundary and a Y,Z,X buffer."""

from __future__ import annotations

import math
import operator

import numpy as np

from .states import AIR, block, canonical, rotate, split


def xyz(p):
    try:
        x, y, z = map(operator.index, p)
        return x, y, z
    except (TypeError, ValueError):
        raise ValueError(f"Use three integer block coordinates, got {p!r}") from None


def horizontal(x, z, quarter, mirror):
    if mirror:
        x = -x
    return ((x, z), (-z, x), (-x, -z), (z, -x))[quarter % 4]


class Pen:
    """Draw in a local frame. All extents are inclusive."""

    def __init__(self, root, origin=(0, 0, 0), turn=0, mirror=False):
        self.root, self.origin = root, xyz(origin)
        self.turn, self.mirror = operator.index(turn) % 4, bool(mirror)

    def point(self, p):
        x, y, z = xyz(p)
        dx, dz = horizontal(x, z, self.turn, self.mirror)
        a, b, c = self.origin
        return a + dx, b + y, c + dz

    def frame(self, origin, turn=0, mirror=False):
        """A translated child frame. Turn=1 sends local north to east."""
        return Pen(
            self.root,
            self.point(origin),
            self.turn + (-turn if self.mirror else turn),
            self.mirror ^ mirror,
        )

    def put(self, p, material):
        self.root._write(self.point(p), rotate(material, self.turn, self.mirror))

    def get(self, p):
        """Read a world-oriented state."""
        x, y, z = self.root.inside(self.point(p))
        return self.root.palette[int(self.root.data[y, z, x])]

    def box(self, a, b, material):
        x1, y1, z1 = self.root.inside(self.point(a))
        x2, y2, z2 = self.root.inside(self.point(b))
        n = self.root.index(rotate(material, self.turn, self.mirror))
        self.root.data[
            min(y1, y2) : max(y1, y2) + 1, min(z1, z2) : max(z1, z2) + 1, min(x1, x2) : max(x1, x2) + 1
        ] = n

    def cut(self, a, b):
        self.box(a, b, AIR)

    def shell(self, a, b, material, thickness=1, *, floor=True, ceiling=True):
        """Wall surface of a cuboid. Does not erase a previous interior."""
        (x, u), (y, v), (z, w) = [sorted(t) for t in zip(xyz(a), xyz(b))]
        t = operator.index(thickness)
        if t <= 0 or t > min(u - x, w - z, v - y) + 1:
            raise ValueError("Shell thickness outside box")
        for lo, hi in ((x, x + t - 1), (u - t + 1, u)):
            self.box((lo, y, z), (hi, v, w), material)
        for lo, hi in ((z, z + t - 1), (w - t + 1, w)):
            self.box((x, y, lo), (u, v, hi), material)
        if floor:
            self.box((x, y, z), (u, y + t - 1, w), material)
        if ceiling:
            self.box((x, v - t + 1, z), (u, v, w), material)

    def line(self, a, b, material, *, joined=True):
        """A 3D line. joined=True makes even diagonal runs face-connected."""
        a, b = xyz(a), xyz(b)
        steps = max(abs(v - u) for u, v in zip(a, b))
        prev = a
        self.put(a, material)
        for i in range(1, steps + 1):
            p = tuple(u + round((v - u) * i / steps) for u, v in zip(a, b))
            if joined:
                here = list(prev)
                for j in (0, 2, 1):
                    if here[j] != p[j]:
                        here[j] = p[j]
                        self.put(here, material)
            else:
                self.put(p, material)
            prev = p

    def drum(self, center, radius, height, material, *, wall=None):
        """Solid disk/cylinder or a closed, hollow annulus on XZ."""
        x, y, z = xyz(center)
        r = operator.index(radius)
        h = operator.index(height)
        if r < 0 or h <= 0 or (wall is not None and operator.index(wall) < 1):
            raise ValueError("Need radius >= 0, height > 0 and wall >= 1")

        def width(rad, k):
            return math.floor(math.sqrt((rad + 0.5) ** 2 - k * k)) if abs(k) <= rad else -1

        for k in range(-r, r + 1):
            outer = width(r, k)
            inner = (
                -1
                if wall is None
                else min(width(r - wall, k), width(r, k - 1), width(r, k + 1), outer - 1)
            )
            spans = [(-outer, outer)] if inner < 0 else [(-outer, -inner - 1), (inner + 1, outer)]
            for left, right in spans:
                self.box((x + left, y, z + k), (x + right, y + h - 1, z + k), material)

    def dome(self, center, radius, rise, material, *, wall=1, opening=0):
        """Elliptic cap. Layers overlap to avoid detached rings."""
        x, y, z = xyz(center)
        r, h, t, o = map(operator.index, (radius, rise, wall, opening))
        if h < 1 or r < 1 or t < 1 or not 0 <= o < r:
            raise ValueError("Invalid cap dimensions")
        previous = r
        for dy in range(h + 1):
            next_r = round(r * math.sqrt(max(0.0, 1 - ((dy + 1) / (h + 1)) ** 2)))
            inner = max(o - 1, next_r - t)
            if previous > inner:
                self.drum((x, y + dy, z), previous, 1, material, wall=previous - inner)
            previous = next_r
            if previous < o:
                break

    def arch(self, base, radius, jamb, material, *, band=1, depth=1, rise=None, carve=True):
        """Arch in local XY, bottom center at base; depth extends along local +Z."""
        x, y, z = xyz(base)
        r, j, b, d = map(operator.index, (radius, jamb, band, depth))
        h = r if rise is None else operator.index(rise)
        if min(r, j, b, d, h) <= 0:
            raise ValueError("Arch dimensions must be positive")

        def crown(dx, w, a):
            return j + round(a * math.sqrt(max(0, 1 - (dx / (w + 0.5)) ** 2)))

        for k in range(-r - b, r + b + 1):
            top = crown(k, r + b, h + b)
            gap = crown(k, r, h) if abs(k) <= r else 0
            gap = min(gap, crown(min(abs(k) + 1, r + b), r + b, h + b) - 1)
            if carve and gap:
                self.cut((x + k, y, z), (x + k, y + gap - 1, z + d - 1))
            self.box((x + k, y + gap, z), (x + k, y + top - 1, z + d - 1), material)

    def door(self, base, material="oak_door", *, facing="south", hinge="left"):
        name, _ = split(material)
        if not name.endswith("_door"):
            raise ValueError("Choose a door block")
        x, y, z = xyz(base)
        for k, half in enumerate(("lower", "upper")):
            self.put((x, y + k, z), block(material, half=half, facing=facing, hinge=hinge))

    def route(self, name, *feet, jumps=False):
        if len(feet) < 2:
            raise ValueError("A route needs at least two waypoints")
        self.root.routes.append((str(name), [self.root.inside(self.point(p)) for p in feet], jumps))

    def walk(self, name, *feet):
        """Require the exact consecutive steps, including on rotated stair modules."""
        if len(feet) < 2:
            raise ValueError("An exact walk needs at least two positions")
        self.root.walks.append((str(name), [self.root.inside(self.point(p)) for p in feet]))

    def footings(self, name, *spans):
        """Register vertical (bottom, top) pairs expected to carry solid support."""
        if not spans:
            raise ValueError("Supply at least one support column")
        columns = [(self.root.inside(self.point(a)), self.root.inside(self.point(b))) for a, b in spans]
        self.root.supports.append((str(name), columns))


class Build(Pen):
    def __init__(self, size, name="Build", *, spawn=None, yaw=180.0):
        super().__init__(self)
        self.size = w, h, d = xyz(size)
        if min(self.size) < 1 or max(self.size) > 32767 or w * h * d > 100_000_000:
            raise ValueError("Use positive extents up to 32767 and <=100 million cells per module")
        self.name = str(name)
        self.data = np.zeros((h, d, w), dtype=np.uint16)
        self.palette = [AIR]
        self._ids = {AIR: 0}
        self.routes = []
        self.walks = []
        self.supports = []
        self.shots = {}
        self.weathering = []
        self.spawn = self.inside(spawn) if spawn is not None else None
        self.yaw = float(yaw)
        self.cameras = []
        self.colors = {}

    def camera(self, label, eye, target, fov=66):
        self.cameras.append((str(label), *self._lens(eye, target, fov)))

    def shot(self, name, eye, target, fov=60, *, left_right=None):
        """A named 16:9 view, optionally with two actual landmarks in screen order."""
        if name not in ("cover", "detail") or name in self.shots:
            raise ValueError("Provide cover or detail once each")
        anchors = None
        if left_right is not None:
            left, right = left_right
            anchors = (self.inside(left), self.inside(right))
        self.shots[name] = (*self._lens(eye, target, fov), anchors)

    @staticmethod
    def _lens(eye, target, fov):
        if (
            len(eye) != 3
            or len(target) != 3
            or not 15 <= fov <= 125
            or not (np.isfinite(eye).all() and np.isfinite(target).all())
            or np.linalg.norm(np.subtract(eye, target)) < 1e-7
        ):
            raise ValueError("Provide valid camera vectors and horizontal FOV in 15..125")
        return tuple(map(float, eye)), tuple(map(float, target)), float(fov)

    def inside(self, p):
        x, y, z = xyz(p)
        w, h, d = self.size
        if 0 <= x < w and 0 <= y < h and 0 <= z < d:
            return x, y, z
        raise IndexError(f"{p} outside X,Y,Z extents {self.size}; increase canvas or move the frame")

    def index(self, state):
        n = self._ids.get(state)
        if n is None:
            name = canonical(state)
            n = self._ids.get(name)
            if n is None:
                n = len(self.palette)
                if n >= 65536:
                    raise ValueError("Too many block states")
                self._ids[name] = n
                self.palette.append(name)
        return n

    def _write(self, p, state):
        x, y, z = self.inside(p)
        self.data[y, z, x] = self.index(state)

    def put(self, p, material):
        self._write(p, canonical(material))

    def compact(self):
        """Drop superseded states, always retaining air at palette index zero."""
        used = np.bincount(self.data.reshape(-1), minlength=len(self.palette)) > 0
        used[0] = True
        if np.all(used):
            return
        remap = (np.cumsum(used) - 1).astype(np.uint16)
        for layer in self.data:
            layer[:] = remap[layer]
        self.palette = [p for p, keep in zip(self.palette, used) if keep]
        self._ids = {p: i for i, p in enumerate(self.palette)}
