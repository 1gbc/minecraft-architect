"""Reusable static scene. The public camera uses world coordinates, in blocks."""

import json
import math
import weakref
from contextlib import nullcontext
from functools import lru_cache
from operator import index

import numpy as np
from numba import njit, prange
from PIL import Image

from ..client import find_client
from ..render import vectors
from ..states import AIR, canonical
from . import light, mesh, raster
from .models import Assets
from .palette import BLEND, LAYER, animated, compile_palette
from .special import classify


@njit(cache=True, parallel=True)
def _same_cells(a, b):
    """Exact comparison without a volume-sized boolean temporary on large builds."""
    count = 0
    h, d, w = a.shape
    for row in prange(h * d):
        y, z = row // d, row % d
        for x in range(w):
            count += a[y, z, x] != b[y, z, x]
    return count == 0


@njit(cache=True)
def _layers(faces, info):
    """Fill one index array from both ends without allocating a mask or 64-bit indices."""
    ids = np.empty(len(faces), np.int32)
    left, right = 0, len(faces)
    for i in range(len(faces)):
        if info[faces[i, 3], LAYER] == BLEND:
            right -= 1
            ids[right] = i
        else:
            ids[left] = i
            left += 1
    return ids[:left], ids[left:][::-1].copy()


def _rgb(code):
    return np.array([code >> 16, code >> 8 & 255, code & 255], float)


@lru_cache(maxsize=2, typed=True)
def _lookup(gamma, time, flicker):
    return light.sampled_map(light.lightmap(gamma, time, flicker))


class Scene:
    """Prepare once; share geometry, models, vertex AO and light levels across all views."""

    def __init__(
        self,
        data,
        palette,
        jar=None,
        *,
        origin=(0, 0, 0),
        ground=None,
        smooth=True,
        tile=0,
        _snapshot=False,
    ):
        h, d, w = data.shape
        ox, oy, oz = map(index, origin)
        # Mesh coordinates are signed 32-bit cells, later used for local array indices.
        if any(start < -(2**31) or start + size > 2**31 for start, size in ((ox, w), (oy, h), (oz, d))):
            raise ValueError("Scene cells must fit signed 32-bit coordinates")
        palette = [canonical(p) for p in palette]
        if not len(palette) or palette[0] != AIR or len(palette) > 65536:
            raise ValueError("Use a Java palette of up to 65536 states with air at index 0")
        if (
            min(data.shape) < 1
            or data.dtype.kind not in "iu"
            or data.max() >= len(palette)
            or (data.dtype.kind == "i" and data.min() < 0)
        ):
            raise ValueError("Expected a nonempty [Y,Z,X] array of valid integer palette IDs")
        if index(tile) < 0:
            raise ValueError("tile must be nonnegative")
        self._source = None
        self.size = w, h, d
        self.bounds = (ox, oz, ox + w, oz + d)
        self.origin = (ox, oy, oz)
        self.floor_id, self.surface = 0, 0
        if ground is not None:
            # World Y of the walkable plane, and the state's name, e.g. (64, "stone").
            self.surface, name = index(ground[0]), canonical(ground[1])
            if name not in palette:
                palette.append(name)
            self.floor_id = palette.index(name)
            if not oy <= self.surface <= oy + h or not self.floor_id or len(palette) > 65536:
                raise ValueError("ground must be a solid block at a height within the scene")
        self.palette = tuple(palette)
        self.approximations = {}
        for spec in self.palette:
            kind = classify(spec)
            if kind and kind[1]:
                self.approximations[spec] = kind[1]
        with nullcontext(jar) if isinstance(jar, Assets) else Assets(find_client(jar)) as assets:
            # Small edits usually preserve the ordered palette. Reuse model data
            # only, never a prior build's visible faces or light volumes.
            compiled = assets._compiled
            if compiled is None or compiled[0] != self.palette:
                animations = {}
                table = compile_palette(assets, self.palette, animations)
                biome = json.loads(assets.jar.read("data/minecraft/worldgen/biome/plains.json"))
                compiled = self.palette, table, animations, biome, light.properties(self.palette)
                assets._compiled = compiled
            _, self.table, self.animations, biome, props = compiled
            t = self.table
            self.sky = _rgb(biome["effects"]["sky_color"])
            self.fog = _rgb(biome["effects"]["fog_color"])
        if self.floor_id and not t.full[self.floor_id]:
            raise ValueError("ground requires a full cube")
        self.emission = props.emission
        if not tile and data.size > 32_000_000:
            tile = 256
        # Whole-volume bakes can use the interior of the padded grid as the
        # exact snapshot. A tiled bake needs its own copy before reading tiles.
        if _snapshot and tile and tile < max(d, w):
            data = data.astype(np.uint8 if len(palette) <= 256 else np.uint16, order="C", copy=True)
        f, levels, self.water, cells = mesh.bake(
            data, t, props, self.origin, self.floor_id, self.surface, smooth, index(tile)
        )
        if _snapshot:
            self._blocks = cells
        self.faces, self.levels = f, levels
        self.opaque, self.blend = _layers(f, t.info)
        self._centers = None

    @property
    def centers(self):
        # Studio has an additional clear-glass layer and doesn't need this CPU sort key.
        if self._centers is None:
            cells = self.faces[self.blend]
            centers = self.table.vertices[:, :, :3].mean(axis=1)
            self._centers = np.asfortranarray(cells[:, :3] + centers[cells[:, 3]])
        return self._centers

    @classmethod
    def from_build(cls, build, jar=None, **kw):
        """Snapshot a Build. Rendering a modified Build would mix different revisions."""
        data = build.data
        palette = tuple(build.palette)
        scene = cls(data, palette, jar, _snapshot=True, **kw)
        scene._source = weakref.ref(build)
        scene._dtype = data.dtype
        scene._states = palette
        return scene

    def check_build(self, build=None):
        """Reject stale scene bindings, including edits made directly through b.data."""
        if self._source is None:
            if build is not None:
                raise ValueError("A shared scene must be created with Scene.from_build()")
            return
        if build is None:
            build = self._source()
        if build is not None:
            a, b = self._blocks, build.data
            if (
                tuple(build.palette) != self._states
                or a.shape != b.shape
                or self._dtype != b.dtype
                or not (
                    _same_cells(a, b)
                    if a.size > 500_000 and b.dtype == np.uint16
                    else np.array_equal(a, b)
                )
            ):
                raise ValueError("Build changed. Prepare a new scene before rendering.")

    def camera(self, eye, target, fov=66, **options):
        """Use architect.Build's block-centre camera convention."""
        return self.render(
            np.add(eye, self.origin) + 0.5, np.add(target, self.origin) + 0.5, fov, **options
        )

    def render(
        self,
        eye,
        target,
        fov=70,
        *,
        size=(1280, 720),
        gamma=0.5,
        time=6000,
        chunks=None,
        mips=4,
        flicker=0.0,
        tick=0,
    ):
        """Return an RGB image for a world eye/target and horizontal FOV. Legacy chunks is ignored."""
        self.check_build()
        width, height = map(index, size)
        eye = np.asarray(eye, dtype=float)
        delta = np.subtract(target, eye)
        if (
            eye.shape != (3,)
            or delta.shape != (3,)
            or not np.isfinite([eye, delta]).all()
            or np.linalg.norm(delta) < 1e-7
        ):
            raise ValueError("Invalid camera")
        if (
            not 0 < fov < 180
            or min(width, height) < 1
            or width * height > 32_000_000
            or not 0 <= mips <= 4
        ):
            raise ValueError("Check FOV, resolution or mipmaps (0..4)")
        # Do not round the camera axes to float32 before projecting distant cells.
        basis = vectors(delta, dtype=float)
        focal = width / (2 * math.tan(math.radians(fov) * 0.5))
        lut = _lookup(gamma, time, flicker)
        day = min(1, max(0, 2 * light.sun_cos(time) + 0.5))
        sky = self.sky * day
        # Preserve the default plains horizon palette on the sky alone.
        horizon = self.fog * (day * np.array([0.94, 0.94, 0.91]) + np.array([0.06, 0.06, 0.09]))
        horizon = sky + (horizon - sky) * 0.625**0.25
        table = animated(self.table, self.animations, index(tick))
        image, depth = raster.background(
            width,
            height,
            eye,
            basis,
            focal,
            sky,
            horizon,
            self.bounds,
            self.surface,
            self.floor_id,
            table,
            lut,
            index(mips),
        )
        args = image, depth, eye, basis, focal, self.faces, self.levels, self.water, table, lut
        raster.draw(*args, self.opaque, index(mips))
        if len(self.blend):
            x, y, z = self.centers.T
            dist = (x - eye[0]) ** 2 + (y - eye[1]) ** 2 + (z - eye[2]) ** 2
            order = np.argsort(-dist, kind="stable")
            raster.draw(*args, self.blend[order], index(mips))
        result = Image.new("RGB", (width, height), None)
        result.frombytes(image, "raw", "RGB")
        return result
