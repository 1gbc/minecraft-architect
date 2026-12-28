"""Static Studio inputs. Keep the Vanilla mesh and its Java lighting bytes intact."""

from dataclasses import replace
from math import sqrt

import numpy as np
from numba import njit, prange

from ..states import split
from .light import FULL_MASK, propagate, properties
from .mesh import _U_AXIS, _V_AXIS
from .palette import FACE, FLUSH


@njit(cache=True, parallel=True)
def _bounce(sky):
    """Carry weak diffuse light along open rows. A closed cell stops the path."""
    h, d, w = sky.shape
    for y in prange(h):
        for step in (-1, 1):
            for k in range(1, d):
                z = k if step > 0 else d - 1 - k
                for x in range(w):
                    a = sky[y, z - step, x]
                    v = np.uint8(a - 1) if 0 < a < 255 else np.uint8(0)
                    sky[y, z, x] = max(sky[y, z, x], min(np.uint8(52), v))


@njit(cache=True, parallel=True)
def _sky(data, transmission, floor):
    """Propagate four oblique sky directions and one diffuse overhead component.

    Keep only two layers of directions. Each cell retains a single byte for
    vertex sampling (0..254 square-root light, 255 solid). The inner border is
    the air or ground outside the Build. Two further cells cover the stencil.
    """
    h, d, w = data.shape
    result = np.empty((h + 2, d + 2, w + 2), np.uint8)
    result[0] = 255
    result[h + 1] = 254
    up = np.full((d + 2, w + 2, 5), 254, np.uint8)
    src = np.full((d + 6, w + 6, 5), 254, np.uint8)
    air = np.ones((d + 6, w + 6), np.uint8)
    for y in range(h, 0, -1):
        for z in prange(d + 2):
            for x in range(w + 2):
                if z == 0 or z > d or x == 0 or x > w:
                    t = 0 if y <= floor else 255
                else:
                    t = transmission[data[y - 1, z - 1, x - 1]]
                air[z + 2, x + 2] = int(t > 0)
                for k in range(5):
                    src[z + 2, x + 2, k] = (up[z, x, k] * t + 127) // 255
        for z in prange(2, d + 4):
            for x in range(2, w + 4):
                c = src[z, x, 4]
                a, b = src[z, x - 1, 4], src[z, x + 1, 4]
                u, v = src[z - 1, x, 4], src[z + 1, x, 4]
                # Follow the open side of deep roof slots as well as the average.
                high = (7 * c + 2 * (a + b + u + v) + max(c, a, b, u, v) + 8) // 16
                up[z - 2, x - 2, 4] = high * air[z, x]
                total = 0
                for k in range(4):
                    dx, dz = ((1, 0), (-1, 0), (0, 1), (0, -1))[k]
                    # A long tap cannot jump over a one-block wall.
                    far = src[z + 2 * dz, x + 2 * dx, k] * air[z + dz, x + dx]
                    value = (5 * src[z, x, k] + 3 * src[z + dz, x + dx, k] + 7 * far + high + 8) // 16
                    up[z - 2, x - 2, k] = value * air[z, x]
                    total += value
                incident = (total + high + 2) // 5
                result[y, z - 2, x - 2] = round(sqrt(254 * incident)) if air[z, x] else 255
    return result


@njit(cache=True, parallel=True)
def _corners(faces, levels, origin, table, sky, cold):
    """Repack the same three bytes. Six bits of lamp level and two of colour before interpolation."""
    result = np.empty_like(levels)
    w, plane = sky.shape[2], sky.shape[2] * sky.shape[1]
    steps = (1, -1, plane, -plane, w, -w)
    sky = sky.ravel()
    cold = cold.ravel()
    for i in prange(len(faces)):
        x, y, z, q = faces[i]
        face = table.info[q, FACE]
        at = x - origin[0] + 1 + (z - origin[2] + 1) * w + (y - origin[1] + 1) * plane
        if table.info[q, FLUSH]:
            at += steps[face]
        u, v = _U_AXIS[face], _V_AXIS[face]
        for j in range(4):
            a = steps[2 * u + int(table.vertices[q, j, u] < 0.5)]
            b = steps[2 * v + int(table.vertices[q, j, v] < 0.5)]
            local, lamp, count = 0, 0, 0
            # Two closed neighbours also occlude the diagonal sample.
            diagonal = at + a if sky[at + a] == sky[at + b] == 255 else at + a + b
            for k in (at, at + a, at + b, diagonal):
                if sky[k] != 255:
                    local += sky[k] * sky[k]
                    count += 1
                    if cold.size:
                        lamp += cold[k]
            # The raw path level provides a narrow vertical opening hint and
            # a fallback for inset models. Never apply the Java colour lightmap.
            path = levels[i, j, 0] / 240.0
            access = local / (254 * 254 * count) if count else path * path
            result[i, j, 0] = round(240 * sqrt(0.90 * access + 0.10 * path**4))
            level = levels[i, j, 1]
            # The solid vertical sky mask also covers recessed steps and bottom
            # slabs. A lamp can still reach the inset face from the adjacent cell.
            if cold.size and not count and not table.info[q, FLUSH]:
                lamp = max(cold[at], cold[at + steps[face]])
                count = 1
            fraction = min(1.0, 16 * lamp / (count * level)) if count and level else 0.0
            result[i, j, 1] = round(level / 4.0) + 64 * round(3 * fraction**5)
            result[i, j, 2] = levels[i, j, 2]
    return result


@njit(cache=True)
def _has_lamp(data, emission):
    # The palette can still contain lamps removed during an edit.
    for state in data.flat:
        if emission[state]:
            return True
    return False


def fields(b, scene):
    props = properties(scene.palette)
    transmission = np.choose(np.minimum(props.opacity, 2), [255, 190, 0]).astype("u1")
    transmission[(props.mask[:, 2] | props.mask[:, 3]) == FULL_MASK] = 0
    cool = np.zeros_like(props.emission)
    for i, spec in enumerate(scene.palette):
        name = split(spec)[0]
        if name in (
            "sea_lantern",
            "end_rod",
            "pearlescent_froglight",
            "verdant_froglight",
        ) or name.startswith("soul_"):
            cool[i] = props.emission[i]
        if name.endswith("_leaves"):
            transmission[i] = 130
    y = scene.surface - scene.origin[1] if scene.floor_id else 0
    cold = np.empty((0, 0, 0), "u1")
    if cool.any() and (cool[scene.floor_id] or _has_lamp(b.data, cool)):
        # A lamp on a boundary can illuminate the exterior of its own wall.
        shape = tuple(x + 2 for x in b.data.shape)
        cells = np.zeros(shape, "u1" if len(scene.palette) <= 256 else "u2")
        cells[: y + 1] = scene.floor_id
        cells[1:-1, 1:-1, 1:-1] = b.data
        cold = propagate(cells, replace(props, emission=cool))[1]
        del cells
    sky = _sky(b.data, transmission, y)
    # Limit the extra bounce to about 4% of open sky. Work in the same
    # byte grid. Two passes let light follow two turns in any axis order.
    vertical = sky.transpose(1, 0, 2)
    for _ in range(2):
        _bounce(vertical)
        _bounce(sky)
        _bounce(sky.transpose(0, 2, 1))
    _bounce(vertical)
    return _corners(scene.faces, scene.levels, scene.origin, scene.table, sky, cold)
