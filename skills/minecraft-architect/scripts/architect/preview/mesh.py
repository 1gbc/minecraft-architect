"""Cull adjacent faces and cache Java-style vertex lighting in three bytes per vertex."""

import numpy as np
from numba import njit, prange

from .light import FULL_MASK, propagate
from .palette import AO, CULL, FACE, FLUSH, SHADE, WATER, ticket

# Face brightness order is east, west, up, down, south, north.
_SHADE = (0.6, 0.6, 1.0, 0.5, 0.8, 0.8)
_U_AXIS = (1, 1, 0, 0, 0, 1)
_V_AXIS = (2, 2, 2, 2, 1, 0)


@njit(cache=True)
def _open_above(i, grid, strides, table, solid, kind):
    """FluidState.shouldRenderBackwardUpFace tests the 3×3 layer above."""
    for dz in (0, strides[4], -strides[4]):
        for dx in (0, 1, -1):
            state = grid[i + strides[2] + dz + dx]
            if not solid[state] and kind * table.water[state] <= 0:
                return True
    return False


@njit(cache=True, parallel={"numpy": False, "fusion": False})
def _faces(grid, strides, size, pad, origin, table, solid, mask):
    """Count then fill disjoint Y slices. Never allocate an index volume per face."""
    w, h, d = size
    # A second prefix places fluids at the tail without permuting a finished mesh.
    starts = np.zeros(2 * (h + 1), "i4")
    faces = np.empty((0, 4), "i4")
    for phase in range(2):
        if phase:
            for j in range(1, len(starts)):
                starts[j] += starts[j - 1]
            faces = np.empty((starts[-1], 4), np.int32)
        for y in prange(h):
            dry = starts[y] if phase else 0
            wet = starts[h + 1 + y] if phase else 0
            for z in range(d):
                base = (y + 2) * strides[2] + (z + pad) * strides[4] + pad
                for x in range(w):
                    i = base + x
                    state = grid[i]
                    if state == 0:
                        continue
                    if solid[state]:
                        buried = True
                        for side in range(6):
                            if not solid[grid[i + strides[side]]]:
                                buried = False
                                break
                        if buried:
                            continue
                    begin = table.variants[state, 0]
                    total = table.variants[state, 1]
                    k = begin + ticket(x + origin[0], y + origin[1], z + origin[2], total)
                    for q in range(table.ranges[k, 0], table.ranges[k, 1]):
                        side = table.info[q, CULL]
                        if side >= 0:
                            adj = grid[i + strides[side]]
                            other = mask[adj, side ^ 1]
                            own = mask[state, side]
                            kind = table.info[q, WATER]
                            if kind < 0:
                                if table.water[adj] < 0:
                                    continue
                                if side != 2 and (solid[adj] or other == FULL_MASK):
                                    continue
                                if (
                                    table.normal[q, 1] < 0
                                    and side == 2
                                    and not _open_above(i, grid, strides, table, solid, kind)
                                ):
                                    continue
                            else:
                                group = table.merge[state, side]
                                if solid[adj] or (group and group == table.merge[adj, side ^ 1]):
                                    continue
                                if other == FULL_MASK or (own and own & other == own):
                                    continue
                                if kind > 0 and (table.water[adj] > 0 or own == FULL_MASK):
                                    continue
                        if table.info[q, WATER]:
                            offset = wet
                            wet += 1
                        else:
                            offset = dry
                            dry += 1
                        if phase:
                            faces[offset, 0] = x + origin[0]
                            faces[offset, 1] = y + origin[1]
                            faces[offset, 2] = z + origin[2]
                            faces[offset, 3] = q
            if not phase:
                starts[y + 1] = dry
                starts[h + 2 + y] = wet
    return faces, starts[h]


@njit(cache=True)
def _smooth(light, v, side, factor, center, c, grid, sky, block, strides, shade, view, corners):
    # Four samples per corner. Java checks the two blockers one step *further*
    # along the normal than the ring of brightness samples (MC-43968).
    u, w = _U_AXIS[side], _V_AXIS[side]
    for k in range(4):
        a = c + strides[2 * u + (k & 1)]
        b = c + strides[2 * w + (k >> 1)]
        da = view[grid[a + strides[side]]]
        db = view[grid[b + strides[side]]]
        diag = c + strides[(3, 2, 0, 1, 1, 2)[side]] if da and db else a + b - c
        # Packed zero is replaced as a pair, never separately per channel.
        s, t = int(sky[center]), int(block[center])
        f = float(shade[grid[c]])
        for j in (a, b, diag):
            n = j if sky[j] or block[j] else center
            s += sky[n]
            t += block[n]
            f += shade[grid[j]]
        corners[k, 0] = s * 4
        corners[k, 1] = t * 4
        corners[k, 2] = f * 0.25
    for j in range(4):
        x = min(1.0, max(0.0, v[j, u]))
        y = min(1.0, max(0.0, v[j, w]))
        for channel in range(3):
            hi = x * corners[0, channel] + (1 - x) * corners[1, channel]
            lo = x * corners[2, channel] + (1 - x) * corners[3, channel]
            f = y * hi + (1 - y) * lo
            light[j, channel] = int((f * factor if channel == 2 else f) + 1e-6)


@njit(cache=True, parallel={"numpy": False, "fusion": False})
def _vertices(
    faces, grid, sky, block, strides, base, origin, table, solid, shade, view, emission, emissive, smooth
):
    out = np.empty((len(faces), 4, 3), np.uint8)
    for chunk in prange((len(faces) + 511) // 512):
        corners = np.empty((4, 3), np.float32)
        for n in range(chunk * 512, min(chunk * 512 + 512, len(faces))):
            i = base + (faces[n, 0] - origin[0]) + (faces[n, 1] - origin[1]) * strides[2]
            i += (faces[n, 2] - origin[2]) * strides[4]
            state, q = grid[i], faces[n, 3]
            f = table.info[q]
            side = f[FACE]
            factor = 255 * (_SHADE[side] if f[SHADE] else 1.0)
            if f[SHADE] < 0:
                factor = -f[SHADE]
            adj = i + strides[side]
            c = adj if f[FLUSH] else i
            if smooth and f[AO] and not emission[state]:
                center = i if not f[FLUSH] and solid[grid[adj]] else adj
                _smooth(
                    out[n],
                    table.vertices[q],
                    side,
                    factor,
                    center,
                    c,
                    grid,
                    sky,
                    block,
                    strides,
                    shade,
                    view,
                    corners,
                )
            else:
                if f[WATER]:
                    j = i - strides[2] if side == 3 else i
                    s = max(sky[j], sky[j + strides[2]])
                    t = max(block[j], block[j + strides[2]])
                elif emissive[state]:
                    s, t = 15, 15
                elif f[SHADE] < 0:
                    s, t = sky[i], block[i]
                    # Beds and double chests combine both light channels across the seam.
                    d = table.pair[state, 0]
                    if d >= 0:
                        j = i + strides[d]
                        other = grid[j]
                        if (
                            table.pair[other, 0] == (d ^ 1)
                            and table.pair[other, 1] == table.pair[state, 1]
                        ):
                            s, t = max(s, sky[j]), max(t, block[j])
                else:
                    if f[CULL] >= 0:
                        c = i + strides[f[CULL]]
                    s, t = sky[c], max(block[c], emission[state])
                for j in range(4):
                    out[n, j, 0] = s * 16
                    out[n, j, 1] = t * 16
                    out[n, j, 2] = int(factor)
    return out


@njit(cache=True, inline="always")
def _drop(i, j, up, kind, grid, table):
    """Horizontal FlowingFluid contribution, in integer ninths of a block."""
    h = kind * table.water[grid[j]]
    if h > 0:
        return round(9 * (kind * table.water[grid[i]] - h))
    if h == 0 and not table.bank[grid[j]]:
        below = kind * table.water[grid[j - up]]
        if below > 0:
            return 8 + round(9 * (kind * table.water[grid[i]] - below))
    return 0


@njit(cache=True)
def _water(faces, grid, strides, base, origin, table, solid):
    """Four shared corner heights, with the source-fluid weight and solid-bank exclusion."""
    out = np.empty((len(faces), 4), np.float32)
    for j in range(len(faces)):
        x, y, z, q = faces[j]
        i = base + (x - origin[0]) + (y - origin[1]) * strides[2] + (z - origin[2]) * strides[4]
        kind = table.info[q, WATER]
        up, row = strides[2], strides[4]
        if kind * table.water[grid[i + up]] > 0:
            # The lower segment of a waterfall joins the next one without an inset.
            out[j, :] = 1.0
            continue
        if kind < 0 and table.info[q, FACE] == 2:
            fx = _drop(i, i + 1, up, kind, grid, table) - _drop(i, i - 1, up, kind, grid, table)
            fz = _drop(i, i + row, up, kind, grid, table) - _drop(i, i - row, up, kind, grid, table)
            if fx or fz:
                front = table.flow[fx + 15, fz + 15]
                faces[j, 3] = front + int(table.normal[q, 1] < 0)
        for v in range(4):
            dx = 1 if table.vertices[q, v, 0] > 0.5 else -1
            dz = row if table.vertices[q, v, 2] > 0.5 else -row
            height, weight = 0.0, 0.0
            for a in (i, i + dx, i + dz, i + dx + dz):
                if (
                    a == i + dx + dz
                    and kind * table.water[grid[i + dx]] <= 0
                    and kind * table.water[grid[i + dz]] <= 0
                ):
                    continue
                h = max(0.0, kind * table.water[grid[a]])
                if h > 0 and kind * table.water[grid[a + up]] > 0:
                    height, weight = 1.0, 1.0
                    break
                state = grid[a]
                bank = table.bank[state] if kind < 0 else (solid[state] or table.full[state])
                if h > 0 or not bank:
                    mul = 10 if h >= 0.8 else 1
                    height += mul * h
                    weight += mul
            out[j, v] = height / weight - 0.001
    return out


def bake(data, table, props, origin, floor_id, floor_y, smooth, tile):
    """Keep complete vertical columns. A tile gets 14 propagation steps plus two AO cells."""
    h, depth, width = data.shape
    tiles = []
    dtype = np.uint8 if len(props.emission) <= 256 else np.uint16
    step = tile or max(width, depth)
    pad = 16 if step < max(width, depth) else 2
    for z in range(0, depth, step):
        for x in range(0, width, step):
            d, w = min(step, depth - z), min(step, width - x)
            a = np.zeros((h + 4, d + pad * 2, w + pad * 2), dtype)
            if floor_id:
                a[: max(0, floor_y - origin[1] + 2)] = floor_id
            li, lo = max(0, x - pad), max(0, z - pad)
            ri, ro = min(width, x + w + pad), min(depth, z + d + pad)
            a[2:-2, lo - z + pad : ro - z + pad, li - x + pad : ri - x + pad] = data[:, lo:ro, li:ri]
            sky, block = propagate(a, props)
            s, p = a.shape[2], a.shape[2] * a.shape[1]
            strides = np.array([1, -1, p, -p, s, -s], "i8")
            base = 2 * p + pad * s + pad
            at = (origin[0] + x, origin[1], origin[2] + z)
            f, first = _faces(a.ravel(), strides, (w, h, d), pad, at, table, props.solid, props.mask)
            levels = _vertices(
                f,
                a.ravel(),
                sky.ravel(),
                block.ravel(),
                strides,
                base,
                at,
                table,
                props.solid,
                props.shade,
                props.view,
                props.emission,
                props.emissive,
                smooth,
            )
            wet = (
                _water(f[first:], a.ravel(), strides, base, at, table, props.solid)
                if first < len(f)
                else np.empty((0, 4), "f4")
            )
            if step >= max(width, depth):
                return f, levels, wet, a[2:-2, 2:-2, 2:-2]
            tiles.append((f, levels, wet, first))
            del sky, block, a

    def joined(k):
        # Preserve tile order within each group, including coincident translucent faces.
        return np.concatenate([t[k][: t[3]] for t in tiles] + [t[k][t[3] :] for t in tiles])

    return joined(0), joined(1), np.concatenate([t[2] for t in tiles]), data


@njit(cache=True, parallel=True)
def pack_instances(faces, lights, ids):
    """Interleave cell coordinates, quad index and 12 packed light bytes for one upload."""
    out = np.empty((len(ids), 7), np.int32)
    for i in prange(len(ids)):
        n = ids[i]
        for j in range(4):
            out[i, j] = faces[n, j]
        for j in range(3):
            out[i, j + 4] = lights[n, j]
    return out
