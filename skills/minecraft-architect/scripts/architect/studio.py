"""Optional GPU stills of the verified voxel field. No world import or game assets."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

from .materials import CUBE, bounds, tint
from .render import geometry, materials, vectors
from .states import split


def _surface(name, lit):
    """IDs are shared with studio.frag. All marks on the faces are procedural."""
    if name in {"lantern", "soul_lantern"}:
        return 13
    if lit:
        return 12
    if name == "water":
        return 10
    if "glass" in name or name == "ice":
        return 9
    if name.endswith("_leaves") or name in ("azalea", "flowering_azalea"):
        return 8
    if name == "bookshelf":
        return 7
    if name.startswith("potted_"):
        return 14
    if name.endswith(("_log", "_wood", "_stem", "_hyphae")):
        return 1
    if name.endswith(("_door", "_trapdoor")):
        return 15
    if "deepslate_tile" in name:
        return 5
    if "brick" in name or "tiles" in name or "cut_copper" in name:
        return 4
    if name.endswith(("_planks", "_stairs", "_slab", "_fence", "_wall")):
        if any(
            name.startswith(w + "_")
            for w in (
                "oak",
                "birch",
                "spruce",
                "dark_oak",
                "jungle",
                "mangrove",
                "bamboo",
                "cherry",
                "crimson",
                "warped",
                "acacia",
            )
        ):
            return 2
        return 3
    if name in {"smooth_sandstone", "sandstone", "sand", "calcite", "smooth_quartz"}:
        return 6
    if name.endswith(("_carpet", "_wool")):
        return 11
    if name == "grass_block":
        return 16
    if name in {
        "oxeye_daisy",
        "poppy",
        "dandelion",
        "cornflower",
        "blue_orchid",
        "allium",
    } or name.endswith("_tulip"):
        return 17
    if any(
        m in name
        for m in ("stone", "tuff", "andesite", "granite", "polished", "cut_", "copper", "quartz")
    ):
        return 3
    return 0


def _pack(rows):
    table = np.zeros(((len(rows) + 255) // 256, 256, 4), dtype="f4")
    table.reshape(-1, 4)[: len(rows)] = rows
    return table


def _palette(b):
    table = [None] * (len(b.palette) * 2)
    sources = np.zeros(len(b.palette), "f4")
    for i, state in enumerate(b.palette):
        name, props = split(state)
        rgb, alpha, lit = tint(state, b.colors)
        kind = _surface(name, lit) if alpha else -1
        boxes = bounds(state)
        if kind == 7:
            boxes = [CUBE]
        if kind == 13:
            dy = 0.18 if props.get("hanging") == "true" else 0
            boxes = [
                (0.27, dy, 0.27, 0.73, dy + 0.55, 0.73),
                (0.34, dy + 0.55, 0.34, 0.66, dy + 0.67, 0.66),
                (0.44, dy + 0.67, 0.44, 0.56, dy + 0.82, 0.56),
            ]
        if kind == 14:
            boxes = [
                (0.30, 0, 0.30, 0.70, 0.35, 0.70),
                (0.26, 0.28, 0.26, 0.74, 0.41, 0.74),
                (0.25, 0.41, 0.42, 0.75, 0.78, 0.58),
                (0.42, 0.41, 0.25, 0.58, 0.78, 0.75),
            ]
        if kind == 17:
            boxes = [(0.46, 0, 0.46, 0.54, 0.5, 0.54), (0.26, 0.42, 0.26, 0.74, 0.63, 0.74)]
        if lit:
            sources[i] = -1 if rgb[2] > rgb[0] else 1
        # A length of zero means a full cell. State zero and invisible IDs are skipped.
        if boxes == [CUBE]:
            boxes = []
        axis = "xyz".index(props.get("axis", "y"))
        info = 1 if name in ("flowering_azalea_leaves", "flowering_azalea") else 0
        if kind == 9:
            info = 1 if "stained_glass" in name else 0
        if kind == 13:
            info = 1 if props.get("hanging") == "true" else 0
        table[2 * i] = (*[v / 255 for v in rgb], kind)
        table[2 * i + 1] = (len(table), len(boxes), axis, info)
        for box in boxes:
            table.append((*box[:3], 0))
            table.append((*box[3:], 0))
    return _pack(table), sources


def _lights(data, sources):
    """Eight nearby emitter cells per 4-cube, sharing one sample per dense 2-cube."""
    h, d, w = data.shape
    nx, ny, nz = (np.array([w, h, d]) + 3) // 4
    result = np.zeros((nz, ny, nx, 8, 4), "f4")
    if not np.any(sources):
        return _pack(result.reshape(-1, 4))
    # Occupied 2-cubes cap memory when a design has a large luminous wall.
    lights = []
    for start in range(0, h, 2):
        sy, sz, sx = np.nonzero(sources[data[start : start + 2]])
        key = (sz // 2) * ((w + 1) // 2) + sx // 2
        pick = np.unique(key, return_index=True)[1]
        for n in pick:
            x, y, z = int(sx[n]), int(sy[n] + start), int(sz[n])
            lights.append((x + 0.5, y + 0.5, z + 0.5, sources[data[y, z, x]]))
    if lights:
        # Only buckets near emitters need lists. Limit staging memory per batch.
        offsets = np.indices((7, 7, 7)).reshape(3, -1).T - 3
        lamps = np.asarray(lights, dtype="f4")
        dist = np.full(result.shape[:-1], np.inf, dtype="f4")
        for k in range(0, len(lamps), 384):
            part = lamps[k : k + 384]
            ix = (part[:, :3] // 4).astype(int)[:, None, :] + offsets
            i, j = np.nonzero(((ix >= 0) & (ix < (nx, ny, nz))).all(axis=2))
            coords = ix[i, j]
            distances = np.sum((coords * 4 + 2 - part[i, :3]) ** 2, axis=1)
            keys = (coords[:, 2] * ny + coords[:, 1]) * nx + coords[:, 0]
            unique, inv = np.unique(keys, return_inverse=True)
            # Include the previous batch's best lamps in the same stable ordering.
            old_d = dist.reshape(-1, 8)[unique].reshape(-1)
            old_l = result.reshape(-1, 8, 4)[unique].reshape(-1, 4)
            q = np.r_[np.repeat(np.arange(len(unique)), 8), inv]
            ds = np.r_[old_d, distances]
            values = np.vstack([old_l, part[i]])
            order = np.lexsort((ds, q))
            offsets_by_key = np.cumsum(np.bincount(q)) - np.bincount(q)
            sel = order[offsets_by_key[:, None] + np.arange(8)]
            dist.reshape(-1, 8)[unique] = ds[sel]
            result.reshape(-1, 8, 4)[unique] = values[sel]
    return _pack(result.reshape(-1, 4))


def _ortho(b, direction, width):
    # Reuse exactly the projection/crop of the fast geometry preview.
    basis = vectors(-np.asarray(direction, dtype=float))
    lo = np.full(2, np.inf)
    hi = -lo
    for faces, _ in geometry(b.data, materials(b), None, basis[2]):
        flat = faces.reshape(-1, 3) @ basis[:2].T
        lo = np.minimum(lo, flat.min(axis=0))
        hi = np.maximum(hi, flat.max(axis=0))
    if not np.isfinite(lo).all():
        raise ValueError("No visible geometry")
    size = np.maximum(hi - lo, 1e-4)
    h = round(width * 0.74)
    zoom = 0.93 * min(width / size[0], h / size[1])
    if size[1] * zoom < h * 0.72:
        h = max(round(h * 0.36), round(size[1] * zoom + 0.08 * h))
    center = ((lo + hi) * 0.5) @ basis[:2]
    return basis, center - np.linalg.norm(b.size) * 1.1 * basis[2], width / zoom, h


class Studio:
    """One standalone GL context per build, shared across the requested views."""

    def __init__(self, b, light, samples):
        try:
            import moderngl as gl
        except ImportError:
            raise RuntimeError(
                "Studio needs moderngl in a project venv. Omit --studio for CPU views."
            ) from None
        try:
            ctx = gl.create_standalone_context(require=330)
        except Exception as exc:
            raise RuntimeError(
                "No standalone OpenGL 3.3 context. Use CPU views without --studio."
            ) from exc
        self.ctx = ctx
        self.b = b
        self.samples = samples
        try:
            w, h, d = b.size
            if max(b.size) > ctx.info["GL_MAX_3D_TEXTURE_SIZE"]:
                raise ValueError("Scene exceeds GPU texture dimensions. Render a smaller module.")
            shape = np.array(b.size, dtype=np.int64)
            required = int(np.prod((shape + 3) // 4)) * 8
            if required > 256 * ctx.info["GL_MAX_TEXTURE_SIZE"]:
                raise ValueError(
                    "Studio light table too large. Render a smaller module or use CPU previews."
                )
            table, sources = _palette(b)
            lights = _lights(b.data, sources)
            if max(table.shape[0], lights.shape[0]) > ctx.info["GL_MAX_TEXTURE_SIZE"]:
                raise ValueError("Studio light table too large. Render a smaller module.")
            self.voxels = ctx.texture3d((w, d, h), 1, b.data.tobytes(), dtype="u2")
            self.atlas = ctx.texture((256, table.shape[0]), 4, table.tobytes(), dtype="f4")
            self.lights = ctx.texture((256, lights.shape[0]), 4, lights.tobytes(), dtype="f4")
            shader = Path(__file__).with_name("studio.frag").read_text(encoding="utf8")
            vertex = """#version 330
                void main() {
                    vec2 uv=vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
                    gl_Position=vec4(uv*2.0-1.0,0,1);
                }"""
            self.prog = ctx.program(vertex_shader=vertex, fragment_shader=shader)
            self.vao = ctx.vertex_array(self.prog, [])
            self.finish = ctx.program(
                vertex_shader=vertex,
                fragment_shader="""#version 330
                uniform sampler2D imageTex;
                uniform float count;
                out vec4 result;
                void main(){
                    vec2 size=vec2(textureSize(imageTex,0));
                    vec2 uv=gl_FragCoord.xy/size;
                    vec3 c=texelFetch(imageTex,ivec2(gl_FragCoord.xy),0).rgb/count;
                    // Highlight spread is sampled from the rendered radiance only.
                    float spread=log2(size.x/800.);
                    for(int i=1;i<6;i++){
                        vec3 bright=textureLod(imageTex,uv,spread+float(i)).rgb/count;
                        float v=max(max(bright.r,bright.g),bright.b);
                        c+=bright*smoothstep(.58,2.9,v)*.062;
                    }
                    c*=1.25*(1.03-.25*dot(uv-.5,uv-.5));
                    c=c*(1.+c*.24)/(1.+c);
                    result=vec4(pow(max(c,vec3(0.)),vec3(.48)),1.);
                }""",
            )
            self.finish["imageTex"].value = 3
            self.finish["count"].value = float(samples)
            self.post = ctx.vertex_array(self.finish, [])
            self.gl = gl
            for n, (name, tex) in enumerate(
                [("grid", self.voxels), ("atlas", self.atlas), ("lamps", self.lights)]
            ):
                tex.filter = (gl.NEAREST, gl.NEAREST)
                tex.use(location=n)
                self.prog[name].value = n
            self.prog["dusk"].value = 1.0 if light == "dusk" else 0.0
            self.prog["dims"].value = b.size
            ctx.blend_func = gl.ONE, gl.ONE
        except BaseException:
            ctx.release()
            raise

    def close(self):
        self.ctx.release()

    def render(self, path, *, width, eye=None, target=None, fov=66, direction=None, aspect=1.6):
        if eye is None:
            basis, eye, span, h = _ortho(self.b, direction, width)
        else:
            basis = vectors(np.subtract(target, eye))
            span = 0.0
            h = round(width / aspect)
        p = self.prog
        p["origin"].value = tuple(np.asarray(eye) + 0.5)
        p["span"].value = float(span)
        p["lens"].value = float(np.tan(np.radians(fov * 0.5)) * 2)
        for key, axis in zip(("rightDir", "downDir", "frontDir"), basis):
            p[key].value = tuple(axis)
        p["resolution"].value = (width, h)
        hdr = self.ctx.texture((width, h), 4, dtype="f4")
        hdr.repeat_x = hdr.repeat_y = False
        fbo = self.ctx.framebuffer(color_attachments=[hdr])
        final = self.ctx.simple_framebuffer((width, h))
        try:
            self.ctx.enable(self.gl.BLEND)
            fbo.use()
            fbo.clear()
            for sample in range(self.samples):
                p["seq"].value = sample
                self.vao.render(vertices=3)
                self.ctx.finish()
            self.ctx.disable(self.gl.BLEND)
            final.use()
            hdr.build_mipmaps(max_level=7)
            hdr.use(location=3)
            self.post.render(vertices=3)
            pixels = np.frombuffer(final.read(components=3), "u1").reshape(h, width, 3)
            Image.fromarray(pixels[::-1]).save(path, compress_level=5)
        finally:
            fbo.release()
            hdr.release()
            final.release()
