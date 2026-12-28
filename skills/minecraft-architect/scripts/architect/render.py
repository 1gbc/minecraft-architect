"""CPU preview of the actual grid. Uses no game files or downloaded textures."""

from __future__ import annotations

import numpy as np

from .materials import CUBE, bounds, tint
from .states import split


def unit(v):
    length = np.linalg.norm(v)
    if length < 1e-7:
        raise ValueError("Camera position and target must differ")
    return v / length


def vectors(view, dtype="f4"):
    front = unit(np.asarray(view, dtype=float))
    right = np.cross(front, [0.0, 1.0, 0.0])
    if np.linalg.norm(right) < 1e-6:
        # Project east onto the image plane, even for an almost vertical view.
        right = np.array([1.0, 0.0, 0.0]) - front[0] * front
    right = unit(right)
    return np.array([right, -np.cross(right, front), front], dtype=dtype)


def materials(b, *, overrides=True):
    colors = b.colors if overrides else {}
    rgb, alpha, glow = zip(*(tint(key, colors) for key in b.palette), strict=True)
    shapes = [bounds(key) for key in b.palette]
    opaque = np.array([a == 255 and c == [CUBE] for a, c in zip(alpha, shapes, strict=True)])
    books = np.array([split(s)[0] == "bookshelf" for s in b.palette])
    return np.array(rgb, "f4"), np.array(alpha, "u1"), np.array(glow, bool), shapes, opaque, books


def geometry(a, mats, eye, look):
    rgb, alpha, glow, shapes, opaque, books = mats
    h, d, w = a.shape
    full = np.zeros((h + 2, d + 2, w + 2), bool)
    for y, layer in enumerate(a):
        full[y + 1, 1:-1, 1:-1] = opaque[layer]
    # Enumerate potential faces in slabs so empty world volume does not become vertex storage.
    counts = np.array(list(map(len, shapes)))
    table = np.empty((len(shapes), max(counts), 6), dtype="f4")
    for i, shape in enumerate(shapes):
        table[i, : len(shape)] = shape
    for y0 in range(0, h, max(1, 1500000 // (d * w))):
        y1 = min(h, y0 + max(1, 1500000 // (d * w)))
        live = alpha[a[y0:y1]] != 0
        visible = np.zeros_like(live)
        for axis, (start, stop) in enumerate(((0, w), (y0, y1), (0, d))):
            for s in (-1, 1):
                if eye is None and look[axis] * s >= 0:
                    continue
                if eye is not None and (
                    s == 1 and eye[axis] < start - 0.5 or s == -1 and eye[axis] > stop - 0.5
                ):
                    continue
                x, y, z = np.eye(3, dtype=int)[axis] * s + 1
                visible |= ~full[y0 + y : y1 + y, z : z + d, x : x + w]
        yy, zz, xx = np.nonzero(live & visible)
        if not len(xx):
            continue
        yy += y0
        ix = a[yy, zz, xx]
        ids = np.repeat(np.arange(len(ix)), counts[ix])
        local = np.arange(len(ids)) - np.repeat(np.cumsum(counts[ix]) - counts[ix], counts[ix])
        state = ix[ids]
        center = np.column_stack((xx[ids], yy[ids], zz[ids])).astype("i4")
        shape = table[state, local]
        lo = center.astype("f4") + shape[:, :3] - 0.5
        hi = center.astype("f4") + shape[:, 3:] - 0.5
        for axis in range(3):
            u = (axis + 1) % 3
            v = (axis + 2) % 3
            for s in (-1, 1):
                if eye is None and look[axis] * s >= 0:
                    continue
                dx, dy, dz = np.eye(3, dtype=int)[axis] * s
                x, y, z = center.T
                adjacent = full[y + 1 + dy, z + 1 + dz, x + 1 + dx]
                border = (shape[:, axis + 3] == 1) if s > 0 else (shape[:, axis] == 0)
                selected = ~border | ~adjacent
                plane = (hi if s > 0 else lo)[:, axis]
                if eye is not None:
                    selected &= (eye[axis] - plane) * s > 1e-4
                if not selected.any():
                    continue
                idx = state[selected]
                xx1, yy1, zz1 = center[selected].T
                # Adjacent transparent blocks of the same material share no visible internal face.
                tx, ty, tz = xx1 + dx, yy1 + dy, zz1 + dz
                valid = (tx >= 0) & (tx < w) & (ty >= 0) & (ty < h) & (tz >= 0) & (tz < d)
                skip = (
                    (alpha[idx] < 255)
                    & valid
                    & (a[ty.clip(0, h - 1), tz.clip(0, d - 1), tx.clip(0, w - 1)] == idx)
                )
                if skip.any():
                    selected[np.flatnonzero(selected)[skip]] = False
                    idx = idx[~skip]
                    tx, ty, tz = tx[~skip], ty[~skip], tz[~skip]
                if len(idx) == 0:
                    continue
                lower, upper = lo[selected], hi[selected]
                vertices = np.repeat(lower[:, None, :], 4, axis=1)
                vertices[:, :, axis] = plane[selected, None]
                vertices[:, 1:3, u] = upper[:, u, None]
                vertices[:, 2:4, v] = upper[:, v, None]
                # Occlusion in the four cells tangent to each visible surface.
                occ = np.zeros(len(idx), "f4")
                for j in (u, v):
                    for side in (-1, 1):
                        vx, vy, vz = np.eye(3, dtype=int)[j] * side
                        occ += full[ty + 1 + vy, tz + 1 + vz, tx + 1 + vx]
                light = (
                    (0.76 if s > 0 else 0.88),
                    (1.06 if s > 0 else 0.61),
                    (0.92 if s > 0 else 0.81),
                )[axis]
                jitter = (((tx * 7919) ^ (ty * 8581) ^ (tz * 5407)) % 13 - 6) * 0.0035
                factor = np.where(glow[idx], 1.08, light * (1 - occ * 0.078 + jitter))
                base = rgb[idx]
                if books.any():
                    part = local[selected]
                    mask = books[idx] & (part >= 3)
                    dyes = np.array(
                        [
                            (99, 60, 51),
                            (52, 107, 107),
                            (138, 72, 50),
                            (124, 130, 83),
                            (171, 120, 63),
                            (67, 84, 100),
                            (104, 47, 46),
                        ],
                        dtype="f4",
                    )
                    base[mask] = dyes[(part[mask] + 3 * tx[mask] + ty[mask] + 2 * tz[mask]) % len(dyes)]
                color = base * factor[:, None]
                color += np.array([1.0, 3.0, 7.0]) * np.maximum(0, 1 - factor[:, None])
                rgba = np.column_stack((color.clip(0, 255), alpha[idx])).astype("u1")
                yield vertices, rgba


class EmptyView(ValueError):
    """There is no geometry to frame in this view."""


class PreviewError(RuntimeError):
    """An optional renderer is unavailable or the requested view exceeds its limits."""


def _fit(size, width, height):
    """Fit an orthographic view and crop empty margins on wide elevations."""
    zoom = 0.93 * min(width / size[0], height / size[1])
    if size[1] * zoom < height * 0.72:
        height = max(round(height * 0.36), round(size[1] * zoom + 0.08 * height))
    return zoom, height


def ortho(b, direction, width):
    """Frame Studio like the CPU preview without retaining every projected face."""
    basis = vectors(-np.asarray(direction, dtype=float))
    lo = np.full(2, np.inf)
    hi = -lo
    for faces, _ in geometry(b.data, materials(b, overrides=False), None, basis[2]):
        flat = faces.reshape(-1, 3) @ basis[:2].T
        lo = np.minimum(lo, flat.min(axis=0))
        hi = np.maximum(hi, flat.max(axis=0))
    if not np.isfinite(lo).all():
        raise EmptyView("No visible geometry")
    size = np.maximum(hi - lo, 1e-4)
    zoom, h = _fit(size, width, round(width * 0.74))
    center = ((lo + hi) * 0.5) @ basis[:2]
    return basis, center - np.linalg.norm(b.size) * 1.1 * basis[2], width / zoom, h


def render(
    b,
    path,
    *,
    eye=None,
    target=None,
    direction=(0.56, 0.45, 1.0),
    fov=66,
    width=980,
    cut=None,
    aspect=1.6,
):
    """Orthographic from direction, or rectilinear perspective from an explicit eye."""
    from PIL import Image, ImageDraw

    a = b.data
    if cut:
        x, y, z = cut
        a = a[:y, :z, :x]
    if not np.any(a):
        raise ValueError("Nothing visible in the selected cut")
    perspective = eye is not None
    height = round(width / aspect if perspective else width * 0.74)
    scale = 2 if width < 1600 else 1
    W, H = scale * width, scale * height
    if perspective:
        eye = np.array(eye, "f4")
        basis = vectors(np.array(target) - eye)
        focus = 0.5 * W / np.tan(np.radians(fov * 0.5))
        origin = eye
    else:
        basis = vectors(-np.array(direction))
        origin = np.array([0, 0, 0], "f4")
    look = basis[2]
    mats = materials(b)
    items = []
    for faces, rgba in geometry(a, mats, eye, look):
        view = (faces - origin) @ basis.T
        if perspective:
            z = view[:, :, 2]
            # Near camera: clamp the projection, discard quads completely behind the eye.
            front = z.max(axis=1) > 0.055
            points = view[:, :, :2] * (focus / np.maximum(z, 0.055))[:, :, None]
            points += np.array([W / 2, H / 2], dtype="f4")
            front &= (
                (points[:, :, 0].max(axis=1) >= 0)
                & (points[:, :, 0].min(axis=1) < W)
                & (points[:, :, 1].max(axis=1) >= 0)
                & (points[:, :, 1].min(axis=1) < H)
            )
            mid = view[front].mean(axis=1)
            key = np.sum(mid * mid, axis=1)
            if np.any(front):
                items.append((points[front], rgba[front], key))
        else:
            items.append((view[:, :, :2], rgba, view[:, :, 2].mean(axis=1)))
    if not items:
        raise EmptyView(f"Camera sees no geometry: {path.name}")
    quads, colors, depths = (np.concatenate(group) for group in zip(*items, strict=True))
    del items
    if not perspective:
        left = quads.min(axis=(0, 1))
        size = (quads.max(axis=(0, 1)) - left).clip(1e-4)
        zoom, cropped = _fit(size, W, H)
        quads = (quads - left) * zoom + ([W, H] - size * zoom) * 0.5
        if cropped != H:
            quads[:, :, 1] -= (H - cropped) / 2
            H = cropped
    top, bottom = (
        ((148, 191, 217), (240, 234, 215)) if perspective else ((222, 230, 236), (247, 245, 238))
    )
    bg = np.linspace(top, bottom, H, dtype="u1")
    im = Image.fromarray(np.repeat(bg[:, None, :], W, axis=1))
    draw = ImageDraw.Draw(im, "RGBA")
    coords = np.rint(quads).clip(-1e7, 1e7).astype("i4").reshape(-1, 8)
    for n in np.argsort(-depths, kind="stable"):
        draw.polygon(coords[n].tolist(), fill=tuple(colors[n].tolist()))
    im.resize((width, round(H / scale)), Image.Resampling.LANCZOS).save(path, compress_level=5)


def floorplan(b, path, y, scale=0):
    """North at top. One horizontal layer of the final field."""
    from PIL import Image

    raw = b.data[y]
    w, _h, d = b.size
    rgb, alpha, _, _, _, _ = materials(b)
    colors = rgb[raw].clip(0, 255).astype("u1")
    colors[alpha[raw] == 0] = (238, 240, 243)
    scale = scale or max(1, min(24, 1024 // max(w, d)))
    pic = Image.fromarray(colors).resize((w * scale, d * scale), Image.Resampling.NEAREST)
    if scale >= 7:
        grid = np.asarray(pic).copy()
        grid[::scale, :, :] = (grid[::scale, :, :] * 0.87).astype("u1")
        grid[:, ::scale, :] = (grid[:, ::scale, :] * 0.87).astype("u1")
        pic = Image.fromarray(grid)
    pic.save(path)
