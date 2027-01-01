"""OpenGL 3.3 Studio stills from a prepared Vanilla scene or an architect Build."""

import os
import sys
from contextlib import contextmanager
from functools import lru_cache
from math import isfinite, isqrt, radians, tan
from pathlib import Path
from threading import get_ident

import numpy as np
from numba import njit
from PIL import Image

from .daylight import lighting
from .preview import Scene, irradiance
from .preview.mesh import _SHADE, pack_instances
from .preview.palette import BLEND, CUTOUT, FACE, LAYER, SHADE, SPRITE, WATER, animated
from .render import PreviewError, ortho, vectors
from .states import split

REFRACTION_ROWS = 256  # Power of two, including both edges of the refraction footprint.
# Core GL 3.3 dual-source factors, not named by ModernGL.
SRC1_COLOR, ONE_MINUS_SRC1_ALPHA = 0x88F9, 0x88FB

SCREEN = """#version 330
out vec2 screen;
void main(){
    screen=vec2((gl_VertexID<<1)&2,gl_VertexID&2);
    gl_Position=vec4(screen*2.-1.,0.,1.);
}"""


@lru_cache(maxsize=16)
def shader(name):
    src = (Path(__file__).with_name("shaders") / name).read_text(encoding="utf8")
    for part in ("lighting.glsl", "contacts.glsl", "sprites.glsl", "depth.glsl", "water.glsl"):
        if f'#include "{part}"' in src:
            src = src.replace(f'#include "{part}"', shader(part))
    return src


def matrix(program, name, value):
    program[name].write(np.ascontiguousarray(value.T, dtype="f4"))


def model_texture(scene, stride=1):
    """Nine RGBA32F texels per quad, grouped into rows for large palettes."""
    t = scene.table
    count = len(t.vertices)
    data = np.zeros((max(1, (count + stride - 1) // stride) * stride, 9, 4), "f4")
    if not count:
        return data
    rows = data[:count]
    rows[:, :4] = t.vertices[:, :, :4]
    rows[:, 4] = t.vertices[:, :, 4]
    rows[:, 5, :3] = t.tint / 255
    rows[:, 5, 3] = (t.info[:, FACE] + 1) / 8
    rows[:, 8] = t.sprites[t.info[:, SPRITE]]
    rows[:, 6, :3] = t.normal / np.maximum(1e-8, np.linalg.norm(t.normal, axis=1, keepdims=True))
    shade = t.info[:, SHADE]
    rows[:, 6, 3] = np.where(
        shade < 0,
        255.0 / np.maximum(-shade, 1),
        np.where(shade, 1.0 / np.take(_SHADE, t.info[:, FACE]), 1.0),
    )
    rows[:, 7, 1] = t.info[:, LAYER]
    rows[:, 7, 2] = t.info[:, WATER]
    for i, spec in enumerate(scene.palette):
        name = split(spec)[0]
        start, count = t.variants[i]
        first, last = t.ranges[start, 0], t.ranges[start + count - 1, 1]
        rows[first:last, 7, 0] = scene.emission[i] / 15.0
        transmission = 2 if name == "tinted_glass" else 0 if "glass" in name else 1
        rows[first:last, 7, 3] = transmission
    fluid = t.info[:, WATER]
    rows[fluid != 0, 7, 3] = 1
    rows[fluid != 0, 7, 0] = fluid[fluid != 0] < 0
    return data


def _contact_pairs(table, casts):
    """Match opposite cutouts within a variant. Leave layered quads two-sided."""
    mate = np.full(len(casts), -1, np.int32)
    cut = casts & (table.info[:, LAYER] == CUTOUT)
    for start, end in set(map(tuple, table.ranges)):
        if not cut[start:end].any():
            continue
        faces = {}
        for q in range(start, end):
            corners = frozenset(map(tuple, table.vertices[q, :, :3]))
            faces.setdefault(corners, []).append(q)
        for corners, group in faces.items():
            if len(corners) != 4 or len(group) != 2:
                continue
            a, b = group
            if (
                cut[a]
                and cut[b]
                and table.info[a, SPRITE] == table.info[b, SPRITE]
                and table.normal[a].any()
                and np.array_equal(table.normal[a], -table.normal[b])
            ):
                mate[a], mate[b] = b, a
    return mate


@njit(cache=True)
def _contact_tiles(faces, origin, size, casts, mate, width):
    """Offsets into visible dry quads, grouped by 4x4x4 tile, then by cell."""
    w, h, d = (size[0] + 3) // 4, (size[1] + 3) // 4, (size[2] + 3) // 4
    header = w * h * d + 1
    rows = (header + len(faces) + width - 1) // width
    data = np.zeros(rows * width, np.int32)
    for fill in range(2):
        if fill:
            end = header
            for i in range(header):
                end += data[i]
                data[i] = end
        # Fill backwards from each end offset to preserve the dry mesh order.
        for j in range(len(faces) - 1, -1, -1):
            px, py, pz, q = faces[j]
            if not casts[q]:
                continue
            x, y, z = px - origin[0], py - origin[1], pz - origin[2]
            tile = x // 4 + w * (z // 4 + d * (y // 4))
            if fill:
                data[tile] -= 1
                cell = (x & 3) + 4 * (z & 3) + 16 * (y & 3)
                data[data[tile]] = (cell << 25) | q
            else:
                data[tile] += 1
    # Mesh tiles visit cells in Y,Z,X order. A custom mesh tile boundary
    # can split one contact tile into several runs, so sort those lists.
    for tile in range(header - 1):
        first, end = data[tile], data[tile + 1]
        for j in range(first + 1, end):
            if (data[j] >> 25) < (data[j - 1] >> 25):
                data[first:end].sort()
                break
        # After neighbour culling, both sides must still exist in this cell.
        # Bit 24 flags the pair without reducing the 24-bit model index.
        for j in range(first, end):
            other = mate[data[j] & 0xFFFFFF]
            if other < 0:
                continue
            for k in range(j + 1, end):
                if data[k] >> 25 != data[j] >> 25:
                    break
                if data[k] & 0xFFFFFF == other:
                    data[j] |= 1 << 24
                    data[k] |= 1 << 24
                    break
    return data.reshape(rows, width)


def sprite_data(table):
    data = np.zeros((max(1, (len(table.atlas) + 1023) // 1024), 1024, 4), "u1")
    data.reshape(-1, 4)[: len(table.atlas)] = table.atlas
    return data


def flat_water(cells, water, top):
    """Only non-overlapping upper faces at one elevation. Exclude banks, glass and slopes."""
    return (
        len(water) == len(cells)
        and top[cells[:, 3]].all()
        and np.ptp(cells[:, 1]) == 0
        and np.ptp(water) == 0
    )


class Studio:
    """Render a Build on the creating thread. After render(), lift is the
    actual neutral-view shadow lift, or None for structural views.
    """

    def __init__(
        self,
        b,
        light="studio",
        samples=9,
        *,
        jar=None,
        origin=(0, 0, 0),
        ground=None,
        scene=None,
        tile=0,
        reflections=True,
        time=None,
        sun_elevation=None,
        sun_azimuth=None,
        exposure=None,
    ):
        try:
            import moderngl as gl
        except ImportError as exc:
            raise PreviewError(
                "Studio needs ModernGL 5.x. Use --vanilla or the basic CPU preview."
            ) from exc
        if not isinstance(samples, int) or not 1 <= samples <= 256:
            raise ValueError("samples must be in 1..256")
        sun = lighting(
            light, time=time, sun_elevation=sun_elevation, sun_azimuth=sun_azimuth, exposure=exposure
        )
        self.gl = gl
        if scene is None:
            scene = Scene.from_build(b, jar, origin=origin, ground=ground, tile=tile)
        else:
            if jar is not None or origin != (0, 0, 0) or ground is not None or tile:
                raise ValueError("Specify scene preparation options only on Scene.from_build()")
            scene.check_build(b)
        headless = sys.platform.startswith("linux") and not os.getenv("DISPLAY")
        try:
            ctx = gl.create_standalone_context(require=330, **({"backend": "egl"} if headless else {}))
        except Exception as exc:
            raise PreviewError(f"Studio needs a standalone OpenGL 3.3 context: {exc}") from exc
        self.ctx = ctx
        ctx.gc_mode = "context_gc"
        # Keep the strongest lamp code behind glass. Mirror masks write one over zero.
        ctx.blend_equation = gl.FUNC_ADD, gl.MAX
        self._owner = get_ident()
        self.size = None
        self.reflections = reflections
        self.planes = {}
        self.mirror = None
        self.bed = None
        self.unused_bed = 0
        self.pick = self.copy = self.pyramid = None
        self.shadow = None
        self.samples = samples
        self.grid = next((samples // b0, b0) for b0 in range(isqrt(samples), 0, -1) if samples % b0 == 0)
        try:
            vert = shader("terrain.vert")
            shadow = vert.replace("#version 330", "#version 330\n#define SHADOW")
            self.main = ctx.program(vertex_shader=vert, fragment_shader=shader("terrain.frag"))
            self.main["quantizeUV"].value = ctx.info["GL_VENDOR"].startswith("NVIDIA")
            self.main["mirrorTex"].value = 5
            self.depth = ctx.program(vertex_shader=shadow, fragment_shader=shader("shadow.frag"))
            self.sky = ctx.program(vertex_shader=SCREEN, fragment_shader=shader("sky.frag"))
            self.background = ctx.vertex_array(self.sky, [])
            self.post = ctx.program(vertex_shader=SCREEN, fragment_shader=shader("resolve.frag"))
            self.resolve = ctx.vertex_array(self.post, [])
            self.post["imageTex"].value = 3
            self.post["zTex"].value = 4
            self.post["meterTex"].value = 9
            self.meter = ctx.program(vertex_shader=SCREEN, fragment_shader=shader("meter.frag"))
            self.meter["imageTex"].value = 3
            self.meter["zTex"].value = 4
            self.meter["shadowMap"].value = 2
            self.measure = ctx.vertex_array(self.meter, [])
            self.blockers = ctx.sampler(
                repeat_x=False, repeat_y=False, compare_func="", filter=(gl.NEAREST, gl.NEAREST)
            )
            self.index = ctx.buffer(np.array([0, 1, 2, 0, 2, 3], "u2"))
            with self._active():
                self._bind(b, scene, sun)
        except BaseException as exc:
            self.close()
            if isinstance(exc, gl.Error):
                raise PreviewError(f"Cannot prepare the Studio scene: {exc}") from exc
            raise

    def set_scene(self, b, scene):
        """Bind a new Scene.from_build snapshot after an edit, retaining the GL pipeline."""
        with self._active():
            scene.check_build(b)
            self._bind(b, scene, self.sun)

    def _bind(self, b, sc, sun):
        ctx, gl = self.ctx, self.gl
        limit = ctx.info["GL_MAX_TEXTURE_SIZE"]
        # Pack horizontally as well as vertically. One quad per row can
        # exhaust the texture height even for modest sets of multipart states.
        stride = 64
        if len(sc.table.vertices) > stride * limit or len(sc.table.atlas) > 1024 * limit:
            raise PreviewError(f"Model or sprite atlas exceeds the GPU texture limit {limit}")
        self.b, self.scene = b, sc
        self._meter_key = self.lift = None
        self.phase = 0
        self.shadow_light = self.contact_grid = None
        if sun is None:
            # A retained shadow can only be used for the scene that cast it.
            self.shadow_target = self.shadow = None
        self.planes = {}
        self.dims = np.array(sc.size)
        m = model_texture(sc, stride)
        self.models = ctx.texture((stride * m.shape[1], len(m) // stride), 4, m, dtype="f4")
        self.models.filter = (gl.NEAREST, gl.NEAREST)
        self.models.use(0)
        rgba = sprite_data(sc.table)
        self.sprites = ctx.texture(rgba.shape[1::-1], 4, rgba)
        self.sprites.filter = (gl.NEAREST, gl.NEAREST)
        self.sprites.use(1)
        for prog in (self.main, self.depth):
            prog["models"].value = 0
            prog["sprites"].value = 1
            prog["origin"].value = sc.origin
        self.depth["center"].value = tuple(self.dims * 0.5)
        self.meter["center"].value = tuple(self.dims * 0.5)
        for prog in (self.main, self.sky):
            prog["shadowMap"].value = 2
            prog["blockerMap"].value = 6
            prog["contactGrid"].value = 10
            prog["center"].value = tuple(self.dims * 0.5)
        self.sky["models"].value = 0
        self.sky["sprites"].value = 1
        self.sky["surface"].value = (
            float(self.dims[0]),
            sc.surface - sc.origin[1],
            float(self.dims[2]),
        )
        ground_sprite = (0, 0, 0, 0)
        if sc.floor_id:
            r = sc.table.ranges[sc.table.variants[sc.floor_id, 0]]
            top = next(q for q in range(*r) if sc.table.info[q, FACE] == 2)
            ground_sprite = tuple(sc.table.sprites[sc.table.info[top, SPRITE]])
            self.sky["groundTint"].value = tuple(m[top, 5, :3])
        self.sky["ground"].value = ground_sprite
        # Only rigid quads have static corners. Displaced fluids stay in the depth pass.
        layer, fluid, transmission = m[: len(sc.table.vertices), 7, 1:].T
        self.contact_casters = (fluid == 0) & (
            (transmission == 2) | ((transmission == 1) & (layer != BLEND))
        )
        self._geometry(m[: len(sc.table.vertices)])
        self._set_light(sun)
        ctx.gc()

    @contextmanager
    def _active(self):
        # Another Studio may have been created or used since the previous view.
        # GL resource names only identify objects within their owning context.
        if self.ctx is None:
            raise RuntimeError("Studio is closed")
        if self._owner != get_ident():
            raise RuntimeError("Use Studio on the thread that created it")
        try:
            with self.ctx:
                yield
                error = self.ctx.error
                if error != "GL_NO_ERROR":
                    raise self.gl.Error(error)
        except (self.gl.Error, MemoryError) as exc:
            # A partial render or allocation may leave an unusable context.
            self.close()
            raise PreviewError(f"Studio render failed: {exc}. Reduce --width or --samples.") from exc

    def _geometry(self, model):
        sc = self.scene
        ctx = self.ctx

        def vao(program, attrs):
            return ctx.vertex_array(program, attrs, self.index, index_element_size=2)

        fmt = "3f1 3f1 3f1 3f1 /i"
        lights = ("light0", "light1", "light2", "light3")
        self.opaque = self.cast = self.transparent = None
        self.glass = self.probe = self.layers = self.centers = self.normals = self.water_top = None
        ctx.gc()
        self.water_count = 0
        # Sprite colours can change every tick. Only a changing alpha test
        # invalidates the cached silhouette (e.g. a campfire, not still water).
        self.animated_shadow = any(
            np.any((a.frames[1:, :, :, 3] >= 128) != (a.frames[:1, :, :, 3] >= 128))
            for a in sc.animations.values()
        )
        # The native cutout layer correctly leaves clear glass empty. Only Studio needs
        # transparent fragments there for a continuous reflection across the pane.
        clear = (model[:, 7, 3] == 0) & (model[:, 7, 1] < 2)
        opaque, blend = sc.opaque, sc.blend
        if clear.any():
            move = clear[sc.faces[opaque, 3]]
            blend = np.r_[opaque[move], blend]
            opaque = opaque[~move]
        # Fluids occupy the tail of the face array. Only lava needs heights in the
        # opaque pass. Keep ordinary buildings on the compact cell/lighting buffers.
        tinted = sc.blend[model[sc.faces[sc.blend, 3], 7, 3] == 2]
        water = sc.water
        heights = []
        if len(water):
            first = len(sc.faces) - len(water)
            kind = model[sc.faces[first:, 3], 7, 2]
            if np.any(kind < 0):
                liquid = np.zeros((len(opaque) + len(tinted), 4), "f4")
                lava = opaque >= first
                liquid[: len(opaque)][lava] = water[opaque[lava] - first]
                heights = [(ctx.buffer(liquid), "4f /i", "fluid")]
                water = water[kind > 0]
        levels = irradiance.fields(self.b, sc)
        self.count = len(opaque)
        self.casters = self.count + len(tinted)
        if self.casters:
            ids = np.r_[opaque, tinted] if len(tinted) else opaque
            raw = pack_instances(sc.faces, levels.reshape(-1, 12).view("i4"), ids)
            cells = ctx.buffer(raw)
            self.cast = vao(self.depth, [(cells, "4i 12x /i", "cell"), *heights])
        if self.count:
            self.opaque = vao(self.main, [(cells, "4i " + fmt, "cell", *lights), *heights])
        if not len(water):
            self._drop_bed()
        if not len(blend):
            self._drop_mirror()
        if len(blend):
            # Pack once. Each view only sorts front-facing quads in the camera frustum.
            a = self.layers = np.empty(
                len(blend), dtype=[("cell", "i4", 4), ("light", "u1", 12), ("fluid", "f4", 4)]
            )
            a["cell"] = sc.faces[blend]
            a["light"] = levels[blend].reshape(-1, 12)
            a["fluid"] = 1
            self.water_count = len(water)
            if len(water):
                if self.copy is None:
                    self.visibility = ctx.query(samples=True)
                    self.copy = ctx.program(
                        vertex_shader=SCREEN, fragment_shader=shader("snapshot.frag")
                    )
                    self.copy["opaqueColor"].value = 3
                    self.copy["opaqueDepth"].value = 4
                    self.snapshot = ctx.vertex_array(self.copy, [])
                a["fluid"][-len(water) :] = water
            self.water_top = (model[:, 7, 2] > 0.5) & (model[:, 6, 1] > 0.999)
            self.sheet = flat_water(a["cell"], water, self.water_top)
            q = a["cell"][:, 3]
            centers = sc.table.vertices[:, :, :3].mean(axis=1)
            self.centers = np.ascontiguousarray((a["cell"][:, :3] - sc.origin + centers[q]).T, "f4")
            self.normals = np.ascontiguousarray(model[q, 6, :3].T)
            # The nominal plane of a sloping fluid face is only an estimate.
            # Leave the exact back-face decision to the displaced GPU triangles.
            if len(water):
                self.normals[:, -len(water) :] = 0
            self.glass = ctx.buffer(reserve=a.nbytes, dynamic=True)
            self.transparent = vao(
                self.main,
                [(self.glass, "4i 3f1 3f1 3f1 3f1 4f /i", "cell", *lights, "fluid")],
            )
            if self.pick is None:
                self.pick = ctx.program(
                    vertex_shader=shader("terrain.vert"), fragment_shader=shader("plane.frag")
                )
                self.pick["models"].value = 0
                self.pick["opaqueDepth"].value = 4
                self.coverage = ctx.simple_framebuffer((80, 45), components=1, dtype="f4")
                self.pick["grid"].value = self.coverage.size
            self.pick["origin"].value = sc.origin
            self.probe = vao(self.pick, [(self.glass, "4i 12x 4f /i", "cell", "fluid")])

    def _upload_layers(self, eye, view, scale, span):
        rel = self.centers - np.asarray(eye, "f4")[:, None]
        x, y, z = view @ rel
        if span:
            facing = view[2] @ self.normals
            zlim = 1.0
        else:
            facing = np.einsum("ij,ij->j", rel, self.normals)
            zlim = z
        keep = (
            (facing <= 0.01)
            & (z > -1)
            & (np.abs(x) * scale[0] < zlim + 1 + scale[0])
            & (np.abs(y) * scale[1] < zlim + 1 + scale[1])
        )
        ids = np.flatnonzero(keep)
        if not self.sheet or self.sun is None:
            distance = z if span else np.einsum("ij,ij->j", rel, rel)
            ids = ids[np.argsort(-distance[ids], kind="stable")]
        layers = self.layers[ids]
        if len(layers):
            self.glass.write(layers)
        return layers

    def set_light(
        self, light="studio", *, time=None, sun_elevation=None, sun_azimuth=None, exposure=None
    ):
        """Select a complete shot. Omitted angles follow the orbit, never the previous view."""
        if self.ctx is None:
            raise RuntimeError("Studio is closed")
        sun = lighting(
            light, time=time, sun_elevation=sun_elevation, sun_azimuth=sun_azimuth, exposure=exposure
        )
        with self._active():
            if self.sun != sun:
                self._set_light(sun)

    def _set_light(self, sun):
        self.sun = sun
        self.light = "solid" if sun is None else "studio"
        if sun is None:
            self._drop_bed()
            self._drop_mirror()
        for prog in (self.main, self.sky):
            prog["structural"].value = sun is None
            if sun is not None:
                prog["solar"].value = sun.direction
                prog["clockPhase"].value = sun.clock
        self.post["structural"].value = sun is None
        if sun is not None:
            self.meter["solar"].value = sun.direction

    def _shadow(self):
        # The sky and moon share one shadow map. Update only after the cutout
        # sprites for this frame have been bound, also when reusing a context.
        ctx, gl = self.ctx, self.gl
        sun = np.array(self.sun.direction)
        if sun[1] < 0:
            sun = -sun
        key = tuple(sun), self.phase if self.animated_shadow else 0
        if key == self.shadow_light:
            return
        if self.contact_grid is None:
            limit = ctx.info["GL_MAX_TEXTURE_SIZE"]
            sc = self.scene
            header = np.prod((self.dims + 3) // 4) + 1
            # Power-of-two rows keep repeated lookups division-free.
            shift = limit.bit_length() - 1
            # Both endpoints of the binary search must fit in one signed sum.
            capacity = min(limit << shift, 1 << 30)
            if header + len(sc.faces) > capacity or len(sc.table.vertices) > 1 << 24:
                raise PreviewError("Studio contact geometry exceeds the GPU texture limit")
            mate = _contact_pairs(sc.table, self.contact_casters)
            data = _contact_tiles(sc.faces, sc.origin, sc.size, self.contact_casters, mate, 1 << shift)
            for prog in (self.main, self.sky):
                prog["contactShift"].value = shift
            self.contact_grid = ctx.texture(data.shape[::-1], 1, data, dtype="i4")
            self.contact_grid.filter = (gl.NEAREST, gl.NEAREST)
            self.contact_grid.use(10)
        # Align one shadow-map axis with the projected long edge. A kilometre-long
        # wall should not force both texture dimensions to scale with its length.
        axis = np.eye(3)[np.argmax(self.dims)]
        short = np.cross(-sun, axis)
        if np.linalg.norm(short) < 1e-6:
            short = np.cross(-sun, np.eye(3)[np.argmin(np.abs(sun))])
        short /= np.linalg.norm(short)
        basis = np.array([np.cross(short, -sun), short, -sun])
        span = np.abs(basis) @ self.dims + 2.0
        # Use one allocation throughout the orbit. The short axis is always
        # perpendicular to the longest edge, even for a kilometre-wide wall.
        extent = np.array([np.linalg.norm(self.dims), np.linalg.norm(self.dims * (1 - axis))]) + 2
        pitch = min(32, max(8, 2048 / extent[0]), 4096 / np.sqrt(extent.prod()))
        limit = min(16384, ctx.info["GL_MAX_TEXTURE_SIZE"], *ctx.info["GL_MAX_VIEWPORT_DIMS"])
        dims = tuple(int(np.clip(np.floor(v * pitch / 16) * 16, 128, limit)) for v in extent)
        for prog in (self.main, self.depth, self.sky, self.meter):
            matrix(prog, "sunProjection", 2 * basis / span[:, None])
        for prog in (self.main, self.sky):
            prog["shadowScale"].value = tuple(1.0 / span[:2])
            prog["sunDepth"].value = float(span[2])
        if self.shadow is None or self.shadow.size != dims:
            self.shadow = ctx.depth_texture(dims)
            self.shadow.compare_func = "<="
            self.shadow.filter = (gl.LINEAR, gl.LINEAR)
            self.shadow.repeat_x = self.shadow.repeat_y = False
            self.shadow_target = ctx.framebuffer(depth_attachment=self.shadow)
        self.shadow_target.use()
        ctx.gc()
        self.shadow_target.clear(depth=1.0)
        ctx.enable_only(gl.DEPTH_TEST)
        if self.cast is not None:
            self.cast.render(instances=self.casters)
        self.shadow.use(2)
        self.shadow.use(6)
        self.blockers.use(6)
        self.shadow_light = key

    def _drop_bed(self):
        if self.bed is not None:
            self.bed = self.bed_color = self.bed_depth = None
            self.ctx.gc()

    def _drop_mirror(self):
        if self.mirror is not None:
            self.mirror = self.reflected = self.mirror_z = None
            self.ctx.gc()

    def _buffers(self, w, h):
        ctx = self.ctx
        info = ctx.info
        limit = min(info["GL_MAX_TEXTURE_SIZE"], *info["GL_MAX_VIEWPORT_DIMS"])
        # A non-square grid may fit in portrait orientation on wide views.
        # Derive it from the requested size, independent of earlier cameras.
        sx, sy = sorted(self.grid, reverse=True)
        if w * sx > limit >= max(w * sy, h * sx):
            sx, sy = sy, sx
        aw, ah = w * sx, h * sy
        # Keep the conservative admission budget (including a full refraction
        # copy) even when the sliding window needs less. GL 3.3 has no free-VRAM query.
        pixels = aw * ah
        peak = pixels * (16 if self.water_count and self.sun is not None else 8)
        peak += w * h * 10
        # RGBA16F metering pyramid, including its mip levels.
        if self.sun is not None:
            peak += min(768, (w + 3) // 4) * min(768, (h + 3) // 4) * 12
        if (
            min(aw, ah) < 1
            or max(aw, ah) > limit
            or max(w, h) > info["GL_MAX_RENDERBUFFER_SIZE"]
            or pixels * 8 > 1024**3
            or peak > 2 * 1024**3
        ):
            raise PreviewError(
                f"{w}x{h}, {self.samples} samples needs {aw}x{ah} targets "
                f"(GPU limit {limit}, budget {peak // 2**20} MiB). "
                "Reduce --width or use a square --samples value such as 4 or 9."
            )
        if self.size == (w, h):
            return
        self.grid = sx, sy
        self.post["samples"].value = self.grid
        # Allow the common 16:10 and 16:9 pair to share targets. Release
        # the taller orthographic allocation before a perspective batch.
        self._drop_mirror()
        if self.size is not None:
            cw, ch = self.target.size
            if (
                cw >= aw
                and ch >= ah
                and self.final.size[0] >= w
                and self.final.size[1] >= h
                and cw * ch <= pixels * 1.15
                and peak + (cw * ch - pixels) * 8 <= 2 * 1024**3
            ):
                self._viewport(w, h)
                return
            self.final.use()
            self._drop_bed()
            self.target = self.color = self.z = None
            ctx.gc()
        self.color = ctx.texture((aw, ah), 4)
        self.color.filter = (self.gl.LINEAR, self.gl.LINEAR)
        self.z = ctx.depth_texture((aw, ah))
        self.z.compare_func = ""
        self.z.filter = (self.gl.NEAREST, self.gl.NEAREST)
        self.z.repeat_x = self.z.repeat_y = False
        self.target = ctx.framebuffer([self.color], self.z)
        self.target.use()
        self.final_color = ctx.renderbuffer((w, h))
        self.final = ctx.framebuffer([self.final_color])
        self.pixels = np.empty(w * h * 3, "u1")
        self._viewport(w, h)
        ctx.gc()

    def _viewport(self, w, h):
        self.size = w, h
        self.frame = w * self.grid[0], h * self.grid[1]
        self.target.viewport = (0, 0, *self.frame)
        self.final.viewport = (0, 0, w, h)
        self.post["frame"].value = self.frame

    def _measure(self):
        """A quarter-size highlight and brightness pyramid, bounded even on large stills."""
        ctx = self.ctx
        size = tuple(min(768, (v + 3) // 4) for v in self.size)
        if self.pyramid is None or self.pyramid.size != size:
            self.meter["grid"].value = size
            self.pyramid = ctx.texture(size, 4, dtype="f2")
            self.pyramid.repeat_x = self.pyramid.repeat_y = False
            self.meter_target = ctx.framebuffer([self.pyramid])
            ctx.gc()
        self.meter_target.use()
        self.meter["frame"].value = self.frame
        self.measure.render(vertices=3)
        self.pyramid.build_mipmaps()
        self.pyramid.use(9)

    def _read_lift(self):
        # Drivers can overweight the centre of odd mip levels. Keep at least
        # 128 samples on the shorter side, or the full grid for small images.
        level = max(0, min(self.pyramid.size).bit_length() - 8)
        readings = np.frombuffer(self.pyramid.read(level=level), "f2")
        mean = float(readings[3::4].mean(dtype=np.float32))
        x = max(0.0, min(1.0, (mean - 0.09) / 0.32))
        return float(np.float32(0.57 * (1.0 - x * x * (3.0 - 2.0 * x))))

    def _camera(self, eye, view, scale, span, mirrored=False):
        self.sky["mirrored"].value = mirrored
        far = float(np.linalg.norm(eye) + np.linalg.norm(self.dims) + 10.0)
        for prog in (self.main, self.sky, self.meter):
            matrix(prog, "view", view)
            prog["eye"].value = tuple(eye)
            prog["scale"].value = scale
            prog["span"].value = span
        # Keep perspective precision when the entire building is kilometres away.
        # Leave headroom for block models extending beyond their own cells.
        front = (self.dims * 0.5 - eye) @ view[2] - self.dims @ np.abs(view[2]) * 0.5
        self.near = max(0.05, float(front) - 2)
        self.main["nearZ"].value = self.near
        self.main["farZ"].value = far
        self.ctx.front_face = "cw" if mirrored else "ccw"
        return far

    def _base(self, target):
        ctx, gl = self.ctx, self.gl
        target.use()
        target.clear(depth=1.0, viewport=target.viewport)
        ctx.enable_only(0)
        self.background.render(vertices=3)
        ctx.enable_only(gl.DEPTH_TEST | gl.CULL_FACE)
        if self.opaque is not None:
            self.opaque.render(instances=self.count)

    def _water_visible(self, layers, eye, view, scale, span, far):
        """Test sub-grid water at full resolution before allocating the refraction copy."""
        if not self.water_count or not len(layers) or self.sun is None:
            return False
        if "water" in self.planes:
            return True
        if not self.sheet and not self.water_top[layers["cell"][:, 3]].any():
            return False
        # A tiny pond may fall between the coarse reflection probes. Test actual
        # fragments against opaque depth, with both colour and depth writes disabled.
        # The optional glass mirror used a widened projection. Restore the real camera.
        self._pick_camera(eye, view, scale, span, far)
        self.sprites.use(4)
        self.pick["maskPlane"].value = (0, -1, 0, 0)
        self.ctx.enable_only(self.gl.DEPTH_TEST | self.gl.CULL_FACE)
        self.target.color_mask = (False,) * 4
        self.target.depth_mask = False
        self.target.use()
        try:
            with self.visibility:
                self.probe.render(instances=len(layers))
            return self.visibility.samples > 0
        finally:
            self.target.color_mask = (True,) * 4
            self.target.depth_mask = True
            self.target.use()

    def _snapshot_water(self, layers):
        """Stream untouched opaque rows into a small, wrapping refraction buffer."""
        w, h = self.frame
        ctx, gl = self.ctx, self.gl
        self.unused_bed = 0
        stride = 1 << (w - 1).bit_length()
        height = 1 << (h - 1).bit_length()
        # Tall sample grids need longer strips to avoid hundreds of draws.
        # The two attachments together never exceed 32 MiB.
        rows = min(height, max(REFRACTION_ROWS, height // 32), (1 << 22) // stride)
        if self.bed is None or self.bed.size != (stride, rows):
            self._drop_bed()
            self.bed_color = ctx.texture((stride, rows), 4)
            self.bed_depth = ctx.texture((stride, rows), 1, dtype="f4")
            self.bed_color.repeat_x = False
            self.bed_color.repeat_y = True
            self.bed_color.filter = (gl.LINEAR, gl.LINEAR)
            self.bed = ctx.framebuffer([self.bed_color, self.bed_depth])
            self.main["bedColor"].value = 7
            self.main["bedDepth"].value = 8
        self.bed_color.use(7)
        self.bed_depth.use(8)
        self.color.use(3)
        self.z.use(4)
        # water.glsl limits the offset to 0.0025 of the height. Keep the
        # neighbouring rows and bilinear taps alive across both strip edges.
        margin = (h + 399) // 400 + 2 if rows < h else 0
        step = max(1, rows - 2 * margin)
        copied = 0
        for start in range(0, h, step):
            end = min(h, start + step)
            stop = min(h, end + margin)
            # The copy has two draw buffers. Dual-source blending is only
            # guaranteed for a single target, even when GL_BLEND is disabled.
            ctx.blend_func = gl.ONE, gl.ZERO
            self.bed.use()
            ctx.enable_only(0)
            while copied < stop:
                y = copied % rows
                count = min(rows - y, stop - copied)
                self.bed.viewport = (0, y, w, count)
                self.copy["row"].value = copied - y
                self.snapshot.render(vertices=3)
                copied += count
            self.target.use()
            self.target.scissor = (0, start, w, end - start)
            self._blend(layers)
        self.target.scissor = None

    def _blend(self, layers):
        if len(layers):
            ctx, gl = self.ctx, self.gl
            ctx.enable_only(gl.DEPTH_TEST | gl.CULL_FACE | gl.BLEND)
            ctx.blend_func = SRC1_COLOR, ONE_MINUS_SRC1_ALPHA
            self.transparent.render(instances=len(layers))

    def _pick_camera(self, eye, view, scale, span, far):
        matrix(self.pick, "view", view)
        self.pick["eye"].value = tuple(eye)
        self.pick["scale"].value = scale
        self.pick["span"].value = span
        self.pick["nearZ"].value = self.near
        self.pick["farZ"].value = far
        self.pick["frame"].value = self.frame

    def _choose_planes(self, layers, eye, view, scale, span, far):
        """Use one plane per material, only when enough of it is actually visible."""
        self._pick_camera(eye, view, scale, span, far)
        self.pick["maskPlane"].value = (0, 0, 0, 0)
        self.coverage.use()
        self.coverage.clear()
        self.z.use(4)
        self.probe.render(instances=len(layers))
        raw = self.coverage.read(components=1, dtype="f4")
        ids, counts = np.unique(np.frombuffer(raw, "f4").astype("i4"), return_counts=True)
        planes = {}
        for i in counts.argsort()[::-1]:
            cell, face = divmod(int(ids[i]), 8)
            if not face:
                continue
            key = "water" if face == 3 else "glass"
            # About 0.5% water or 9% glass in the 80x45 coverage grid.
            if key in planes or counts[i] < (18 if face == 3 else 324):
                continue
            if key == "glass":
                self.main["glassCoverage"].value = float(counts[i]) / counts.sum()
            normal = [0, 0, 0]
            sign = 1 if face % 2 else -1
            normal[(face - 1) // 2] = sign
            height = cell / 16 + (8 / 9 - 0.001 if face == 3 else 0)
            planes[key] = (*normal, -sign * height)
        return planes

    def _reflection(self, eye, view, scale, span, layers):
        """Reflect the camera, reverse winding and clip to the observer's side."""
        w, h = (max(1, x // 2) for x in self.size)
        # The water reflection occupies the bottom viewport. Preserve the upper
        # viewport for glass only if actually used; don't shrink it between views.
        if self.mirror is not None and "glass" in self.planes and self.mirror.size[1] == h:
            self._drop_mirror()
        if self.mirror is None:
            # Keep the original sampler grid at extreme sizes and allow filter
            # taps to reach the other viewport at very low resolutions.
            compact = "glass" not in self.planes and 128 <= h <= 4096 and w <= 8192
            size = (w, h if compact else 2 * h)
            self.reflected = self.ctx.texture(size, 4, dtype="f2")
            self.reflected.repeat_x = self.reflected.repeat_y = False
            self.mirror_z = self.ctx.depth_renderbuffer(size)
            self.mirror = self.ctx.framebuffer([self.reflected], self.mirror_z)
        lens = tuple(v * 0.96 for v in scale)
        self.sprites.use(5)  # No framebuffer feedback or recursive reflections.
        for key, plane in self.planes.items():
            normal = np.asarray(plane[:3])
            origin = eye - 2 * (eye @ normal + plane[3]) * normal
            basis = view * (1 - 2 * np.abs(normal)).astype("f4")
            self._camera(origin, basis, lens, span, True)
            self.main["clipPlane"].value = plane
            self.mirror.viewport = (0, h if key == "glass" else 0, w, h)
            self._base(self.mirror)
            # A single horizontal sheet cannot reflect itself.
            if not self.sheet:
                self._blend(self._upload_layers(origin, basis, lens, span))
        self.main["clipPlane"].value = (0, 0, 0, 0)
        self._camera(eye, view, scale, span)
        # Mark only the projected mirror surface in alpha. A shifted water sample
        # must never import background from beyond a bank or a window frame.
        gl = self.gl
        if not self.sheet:
            self.glass.write(layers)  # Restore the main camera after the reflected pass.
        self.pick["scale"].value = lens
        self.ctx.enable_only(gl.CULL_FACE | gl.BLEND)
        self.ctx.blend_func = gl.ZERO, gl.ONE, gl.ONE, gl.ZERO
        for key, plane in self.planes.items():
            self.main[key + "Plane"].value = plane
            self.pick["maskPlane"].value = plane
            self.mirror.viewport = (0, h if key == "glass" else 0, w, h)
            self.probe.render(instances=len(layers))
        self.main["shortMirror"].value = h == self.mirror.size[1]
        self.reflected.use(5)

    def render(
        self,
        path=None,
        *,
        width=2560,
        eye=None,
        target=None,
        fov=66,
        direction=None,
        aspect=1.6,
        tick=0,
        png_level=2,
    ):
        """Render to PIL and optionally PNG. Eye and target are local block centres."""
        if self.ctx is None:
            raise RuntimeError("Studio is closed")
        self.scene.check_build(self.b)
        if (
            not isinstance(width, int)
            or width < 1
            or not 0 < fov < 180
            or not isfinite(aspect)
            or not aspect > 0
        ):
            raise ValueError("Invalid width, FOV or aspect")
        if path is not None and (not isinstance(png_level, int) or not 0 <= png_level <= 9):
            raise ValueError("Use a PNG compression level from 0 to 9")
        if eye is None:
            if (
                np.shape(direction) != (3,)
                or not np.isfinite(direction).all()
                or not np.linalg.norm(direction) > 0
            ):
                raise ValueError("Provide an orthographic direction or a perspective camera")
            basis, eye, span, h = ortho(self.b, direction, width)
        else:
            if np.shape(eye) != (3,) or np.shape(target) != (3,) or not np.isfinite([eye, target]).all():
                raise ValueError("Expected two finite camera coordinates")
            delta = np.subtract(target, eye)
            if np.linalg.norm(delta) < 1e-7:
                raise ValueError("Camera faces no direction")
            basis = vectors(delta)
            if width > self.ctx.info["GL_MAX_RENDERBUFFER_SIZE"] or aspect < width / 32768:
                raise PreviewError("Studio target too large. Reduce --width or change the aspect.")
            span, h = 0.0, round(width / aspect)
        with self._active():
            self._buffers(width, h)
            image = self._draw(eye, basis, span, fov, tick)
        if path is not None:
            image.save(path, compress_level=png_level)
        return image

    def _draw(self, eye, basis, span, fov, tick):
        width, h = self.size
        if tick != self.phase and self.scene.animations:
            table = animated(self.scene.table, self.scene.animations, tick)
            self.sprites.write(sprite_data(table))
            self.phase = tick
        if self.sun is not None:
            self._shadow()
        eye = np.asarray(eye) + 0.5
        front = basis.copy()
        front[1] *= -1
        focal = 2 / span if span else 1 / tan(radians(fov) / 2)
        scale = (focal, focal * width / h)
        far = self._camera(eye, front, scale, span)
        matrix(self.post, "view", front)
        self.post["scale"].value = scale
        self.post["span"].value = span
        self.meter["nearZ"].value = self.near
        self.meter["farZ"].value = far
        self.post["nearZ"].value = self.near
        self.post["farZ"].value = far
        view = eye, front, scale, span, far, tick
        sun = self.sun
        if sun is None:
            self._meter_key = self.lift = None
            self._picture(*view, 1.0)
        else:
            # Meter the neutral view, including mirrors and glass. RGBA8 clipping
            # cannot be undone. Reuse only the scalar for an identical bracket.
            key = (
                tuple(eye),
                front.tobytes(),
                scale,
                span,
                self.size,
                tick,
                self.reflections,
                sun.time,
                sun.elevation,
                sun.azimuth,
            )
            if not sun.exposure or key != self._meter_key:
                self._picture(*view, 1.0)
                self.lift = self._read_lift()
                self._meter_key = key
            self.post["lift"].value = self.lift
            if sun.exposure:
                self._picture(*view, 2.0 ** (sun.exposure * 0.5))
        self.final.use()
        self.resolve.render(vertices=3)
        self.final.read_into(self.pixels, viewport=self.final.viewport, components=3, alignment=1)
        image = Image.new("RGB", (width, h), None)
        image.frombytes(self.pixels, "raw", "RGB", 0, -1)
        return image

    def _picture(self, eye, front, scale, span, far, tick, gain):
        ctx = self.ctx
        for program in (self.main, self.sky, self.meter):
            program["gain"].value = gain
        self.planes = {}
        self.main["waterPlane"].value = self.main["glassPlane"].value = (0, 0, 0, 0)
        self.main["frame"].value = self.frame
        self.main["waveTime"].value = float(tick)
        self._base(self.target)
        if self.transparent is not None:
            layers = self._upload_layers(eye, front, scale, span)
            if len(layers) and self.reflections and self.sun is not None:
                self.planes = self._choose_planes(layers, eye, front, scale, span, far)
                if self.planes:
                    self._reflection(eye, front, scale, span, layers)
                self.target.use()
            if self._water_visible(layers, eye, front, scale, span, far):
                self._snapshot_water(layers)
            else:
                if self.bed is not None:
                    self.unused_bed += 1
                    if self.unused_bed > 3:
                        self._drop_bed()
                self._blend(layers)
        ctx.enable_only(0)
        self.color.use(3)
        self.z.use(4)
        if self.sun is not None:
            self._measure()

    def close(self):
        """Release the context and large CPU snapshots even if the caller keeps this handle."""
        if self.ctx is not None:
            if self._owner != get_ident():
                raise RuntimeError("Close Studio on the thread that created it")
            ctx, self.ctx = self.ctx, None
            try:
                with ctx:
                    ctx.fbo = None
                    for key in tuple(vars(self)):
                        if getattr(vars(self)[key], "ctx", None) is ctx:
                            setattr(self, key, None)
                    ctx.gc()
            finally:
                ctx.release()
            self.scene = self.b = self.pixels = None
            self.layers = self.centers = self.normals = self.water_top = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
