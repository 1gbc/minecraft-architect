"""Small CPU triangle rasterizer for Java terrain. Pixel centres; no artistic post pass."""

from math import ceil, floor, log2, sqrt

import numpy as np
from numba import njit, prange

from .palette import BLEND, CUTOUT, FACE, LAYER, SPRITE, WATER, ticket

_NEAR = 0.05


@njit(cache=True)
def _texel(base, width, height, level, u, v):
    w, h = width >> level, height >> level
    at = base + 4 * (width * height - w * h) // 3
    return at + min(h - 1, max(0, int(v * h))) * w + min(w - 1, max(0, int(u * w)))


@njit(cache=True)
def _sample(atlas, w, h, base, u, v, footprint, mip):
    scale = 0.0
    if mip > 0 and footprint > 1:
        scale = min(float(mip), 0.5 * log2(footprint))
    a = int(scale)
    i = _texel(base, w, h, a, u, v)
    if a == mip or scale == 0.0:
        return (float(atlas[i, 0]), float(atlas[i, 1]), float(atlas[i, 2]), float(atlas[i, 3]))
    j = _texel(base, w, h, a + 1, u, v)
    f = scale - a
    return (
        atlas[i, 0] * (1 - f) + atlas[j, 0] * f,
        atlas[i, 1] * (1 - f) + atlas[j, 1] * f,
        atlas[i, 2] * (1 - f) + atlas[j, 2] * f,
        atlas[i, 3] * (1 - f) + atlas[j, 3] * f,
    )


@njit(cache=True)
def _smoothstep(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


@njit(cache=True, parallel={"numpy": False, "fusion": False})
def background(
    width, height, eye, basis, focal, sky, fog, distance, bounds, surface, floor_id, table, lut, mips
):
    """Plain sky disc and optional superflat top outside the supplied volume."""
    color = np.empty((height, width, 3), "u1")
    depth = np.empty((height, width), "f4")
    fade = min(64.0, max(4.0, distance * 0.1))
    for y in prange(height):
        for x in range(width):
            depth[y, x] = 0
            dx, dy = (x + 0.5 - width / 2) / focal, (y + 0.5 - height / 2) / focal
            u = basis[2, 0] + dx * basis[0, 0] + dy * basis[1, 0]
            v = basis[2, 1] + dx * basis[0, 1] + dy * basis[1, 1]
            w = basis[2, 2] + dx * basis[0, 2] + dy * basis[1, 2]
            f = 1.0
            if v > 1e-7:
                d = (
                    16
                    + (1 - 16 / 512) * 16 * (max(abs(u), abs(w)) + 0.41421356 * min(abs(u), abs(w))) / v
                )
                f = _smoothstep(d / distance)
            for c in range(3):
                color[y, x, c] = int(sky[c] * (1 - f) + fog[c] * f + 0.5)
            if not floor_id or v >= -1e-7:
                continue
            t = (surface - eye[1]) / v
            if t < _NEAR:
                continue
            px, pz = eye[0] + u * t, eye[2] + w * t
            if bounds[0] <= px < bounds[2] and bounds[1] <= pz < bounds[3]:
                continue
            dist = max(sqrt(u * u + w * w), abs(v)) * t
            depth[y, x] = 1 / t
            if dist >= distance:
                continue
            # Up face, with Java block-position variants. The floor is never drawn inside a cut.
            bx, bz = floor(px), floor(pz)
            start, count = table.variants[floor_id]
            first, last = table.ranges[start + ticket(bx, surface - 1, bz, count)]
            q = first
            while q < last and table.info[q, FACE] != 2:
                q += 1
            if q == last:
                continue
            m = table.vertices[q]
            s = m[0, 3] + (px - bx) * (m[3, 3] - m[0, 3]) + (pz - bz) * (m[1, 3] - m[0, 3])
            r = m[0, 4] + (px - bx) * (m[3, 4] - m[0, 4]) + (pz - bz) * (m[1, 4] - m[0, 4])
            tex = table.info[q, SPRITE]
            footprint = (t / focal / v) ** 2 * table.sprites[tex, 0] * table.sprites[tex, 1]
            tw, th, count, base = table.sprites[tex]
            rgba = _sample(table.atlas, tw, th, base, s, r, footprint, min(count, mips))
            f = _smoothstep((dist - distance + fade) / fade)
            for c in range(3):
                val = rgba[c] * lut[240, 0, c] * table.tint[q, c] / 255
                color[y, x, c] = int(val * (1 - f) + fog[c] * f + 0.5)
    return color, depth


@njit(cache=True)
def _grad(a, b, c, x, y):
    return (b - a) * x + (c - a) * y


@njit(cache=True)
def _triangle(out, depth, a, b, c, atlas, sprites, tex, layer, mips, fog, distance, fade):
    """Interpolate UV, vertex RGB and fog distance in perspective. One depth per sample."""
    h, w = depth.shape
    dx1, dy1 = b[0] - a[0], b[1] - a[1]
    dx2, dy2 = c[0] - a[0], c[1] - a[1]
    det = dx1 * dy2 - dx2 * dy1
    if det >= -1e-9:
        return
    x0, x1 = max(0, ceil(min(a[0], b[0], c[0]) - 0.5)), min(w, floor(max(a[0], b[0], c[0]) - 0.5) + 1)
    y0, y1 = max(0, ceil(min(a[1], b[1], c[1]) - 0.5)), min(h, floor(max(a[1], b[1], c[1]) - 0.5) + 1)
    if x0 >= x1 or y0 >= y1:
        return
    bx, by, cx, cy = dy2 / det, -dx2 / det, -dy1 / det, dx1 / det
    # Half-open edges keep a translucent quad's shared diagonal from blending twice.
    ei = -1e-10 if dy2 > dy1 or (dy2 == dy1 and dx2 < dx1) else 1e-10
    ej = -1e-10 if dy2 < 0 or (dy2 == 0 and dx2 > 0) else 1e-10
    ek = -1e-10 if dy1 > 0 or (dy1 == 0 and dx1 < 0) else 1e-10
    zx, zy = _grad(a[2], b[2], c[2], bx, cx), _grad(a[2], b[2], c[2], by, cy)
    ux, uy = _grad(a[3], b[3], c[3], bx, cx), _grad(a[3], b[3], c[3], by, cy)
    vx, vy = _grad(a[4], b[4], c[4], bx, cx), _grad(a[4], b[4], c[4], by, cy)
    # Derivatives in texels. Entity textures are often twice as wide as they are tall.
    tw, th, count, base = sprites[tex]
    mip = min(mips, count) if layer != CUTOUT else 0
    for y in range(y0, y1):
        sy = y + 0.5 - a[1]
        for x in range(x0, x1):
            sx = x + 0.5 - a[0]
            j = sx * bx + sy * by
            k = sx * cx + sy * cy
            i = 1.0 - j - k
            if j < ej or k < ek or i < ei:
                continue
            inv = i * a[2] + j * b[2] + k * c[2]
            if inv < depth[y, x] or inv <= 0:
                continue
            z = 1 / inv
            u, v = (i * a[3] + j * b[3] + k * c[3]) * z, (i * a[4] + j * b[4] + k * c[4]) * z
            rho = (
                max(
                    ((ux - zx * u) * tw) ** 2 + ((vx - zx * v) * th) ** 2,
                    ((uy - zy * u) * tw) ** 2 + ((vy - zy * v) * th) ** 2,
                )
                * z
                * z
            )
            rgba = _sample(atlas, tw, th, base, u, v, rho, mip)
            if rgba[3] < (25.5 if layer == CUTOUT else 127.5) and layer != BLEND:
                continue
            dist = (i * a[8] + j * b[8] + k * c[8]) * z
            fogmix = _smoothstep((dist - distance + fade) / fade) if dist > distance - fade else 0.0
            alpha = rgba[3] / 255 if layer == BLEND else 1.0
            for ch in range(3):
                s = ch + 5
                tint = (i * a[s] + j * b[s] + k * c[s]) * z
                color = rgba[ch] * tint
                if fogmix:
                    color = color * (1 - fogmix) + fog[ch] * fogmix
                if layer == BLEND:
                    color = color * alpha + out[y, x, ch] * (1 - alpha)
                out[y, x, ch] = int(min(255.0, max(0.0, color)) + 0.5)
            depth[y, x] = inv


@njit(cache=True)
def _clip(src, dest):
    """Clip the polygon in camera space before perspective division."""
    count = 0
    for j in range(4):
        a, b = src[j - 1], src[j]
        if (a[2] >= _NEAR) != (b[2] >= _NEAR):
            ratio = (_NEAR - a[2]) / (b[2] - a[2])
            for k in range(9):
                dest[count, k] = a[k] + ratio * (b[k] - a[k])
            count += 1
        if b[2] >= _NEAR:
            for k in range(9):
                dest[count, k] = b[k]
            count += 1
    return count


@njit(cache=True, parallel={"numpy": False, "fusion": False})
def _bands(h, w, step, eye, basis, focal, faces, table, order):
    """Bin in original order so different CPU threads can draw disjoint scanlines."""
    band_count = (h + step - 1) // step
    # Each chunk owns its offsets. Prefix sums keep the global face order,
    # including ties between translucent quads, independent of scheduling.
    step_faces = 4096
    parts = (len(order) + step_faces - 1) // step_faces
    counts = np.zeros((parts, band_count), np.int64)
    # draw() uses at most 32 bands. Empty intervals stay (0, 0).
    span = np.zeros((len(order), 2), np.uint8)
    radius = np.empty(len(table.vertices), np.float32)
    for q in range(len(radius)):
        radius[q] = 1.0
        for j in range(4):
            v = table.vertices[q, j]
            radius[q] = max(radius[q], sqrt((v[0] - 0.5) ** 2 + (v[1] - 0.5) ** 2 + (v[2] - 0.5) ** 2))
    for part in prange(parts):
        start = part * step_faces
        for ii in range(start, min(start + step_faces, len(order))):
            n = order[ii]
            x = faces[n, 0] - eye[0]
            y = faces[n, 1] - eye[1]
            z = faces[n, 2] - eye[2]
            q = faces[n, 3]
            v = table.vertices[q]
            normal = table.normal[q]
            # Fluid heights are applied later. A camera can be between the
            # actual water surface and the top of the block.
            if (
                not table.info[q, WATER]
                and (x + v[0, 0]) * normal[0] + (y + v[0, 1]) * normal[1] + (z + v[0, 2]) * normal[2]
                >= 0
            ):
                continue
            x += 0.5
            y += 0.5
            z += 0.5
            r = radius[q]
            center = basis[2, 0] * x + basis[2, 1] * y + basis[2, 2] * z
            far = center + r
            if (
                far <= _NEAR
                or abs(basis[0, 0] * x + basis[0, 1] * y + basis[0, 2] * z) > far * w / (2 * focal) + r
            ):
                continue
            sy = basis[1, 0] * x + basis[1, 1] * y + basis[1, 2] * z
            if abs(sy) > far * h / (2 * focal) + r:
                continue
            near = max(_NEAR, center - r)
            lo = max(0, floor((h / 2 + focal * (sy - r) / (near if sy < r else far)) / step))
            hi = min(
                band_count, 1 + floor((h / 2 + focal * (sy + r) / (near if sy > -r else far)) / step)
            )
            if lo >= hi:
                continue
            span[ii, 0], span[ii, 1] = lo, hi
            for k in range(lo, hi):
                counts[part, k] += 1
    ends = np.empty(band_count, np.int64)
    total = 0
    for band in range(band_count):
        for part in range(parts):
            n = counts[part, band]
            counts[part, band] = total
            total += n
        ends[band] = total
    items = np.empty(total, np.int32)
    for part in prange(parts):
        start = part * step_faces
        for ii in range(start, min(start + step_faces, len(order))):
            for j in range(span[ii, 0], span[ii, 1]):
                items[counts[part, j]] = order[ii]
                counts[part, j] += 1
    return items, ends


@njit(cache=True)
def _strip(
    out, depth, cy, eye, basis, focal, fog, distance, faces, lights, water, table, lut, order, mips
):
    w = depth.shape[1]
    src, clipped = np.empty((4, 9)), np.empty((6, 9))
    fade = min(64.0, max(4.0, distance * 0.1))
    for n in order:
        x, y, z = faces[n, 0] - eye[0], faces[n, 1] - eye[1], faces[n, 2] - eye[2]
        q = faces[n, 3]
        v = table.vertices[q]
        meta = table.info[q]
        near = False
        for j in range(4):
            a, b, c = x + v[j, 0], y + v[j, 1], z + v[j, 2]
            src[j, 3], src[j, 4] = v[j, 3], v[j, 4]
            if meta[WATER] and v[j, 1] > 0.5:
                height = water[n - (len(faces) - len(water)), j]
                b = y + height
                if meta[FACE] // 2 != 1:
                    src[j, 4] = (1 - height) * 0.5
            for k in range(3):
                src[j, k] = basis[k, 0] * a + basis[k, 1] * b + basis[k, 2] * c
                shade = int(lights[n, j, 2] * table.tint[q, k] / 255)
                src[j, 5 + k] = shade / 255 * lut[lights[n, j, 0], lights[n, j, 1], k]
            src[j, 8] = max(sqrt(a * a + c * c), abs(b))
            near |= src[j, 2] < _NEAR
        points, count = src, 4
        if near:
            count = _clip(src, clipped)
            points = clipped
        for j in range(count):
            inv = 1 / points[j, 2]
            points[j, 0] = points[j, 0] * focal * inv + w / 2
            points[j, 1] = points[j, 1] * focal * inv + cy
            points[j, 2] = inv
            for k in range(3, 9):
                points[j, k] *= inv
        for j in range(1, count - 1):
            _triangle(
                out,
                depth,
                points[0],
                points[j],
                points[j + 1],
                table.atlas,
                table.sprites,
                meta[SPRITE],
                meta[LAYER],
                mips,
                fog,
                distance,
                fade,
            )


def draw(out, depth, eye, basis, focal, fog, distance, faces, lights, water, table, lut, order, mips):
    h, w = depth.shape
    step = max(16, (h + 31) // 32)
    items, ends = _bands(h, w, step, eye, basis, focal, faces, table, order)
    bands = step, items, ends
    _draw(out, depth, eye, basis, focal, fog, distance, faces, lights, water, table, lut, bands, mips)


@njit(cache=True, parallel={"numpy": False, "fusion": False})
def _draw(out, depth, eye, basis, focal, fog, distance, faces, lights, water, table, lut, bands, mips):
    h = depth.shape[0]
    step, items, ends = bands
    # Interleave top and bottom halves so a dense horizon is shared.
    for k in prange(len(ends)):
        i = k // 2 + (k % 2) * ((len(ends) + 1) // 2)
        y = i * step
        offset = ends[i - 1] if i else 0
        _strip(
            out[y : y + step],
            depth[y : y + step],
            h / 2 - y,
            eye,
            basis,
            focal,
            fog,
            distance,
            faces,
            lights,
            water,
            table,
            lut,
            items[offset : ends[i]],
            mips,
        )
