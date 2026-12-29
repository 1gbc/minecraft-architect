"""Bake vanilla block models from a caller-supplied Java 1.21.1 client."""

import json
import math
from dataclasses import dataclass
from io import BytesIO

import numpy as np
from PIL import Image

from ..client import open_client
from ..states import canonical, split


@dataclass(frozen=True, slots=True, eq=False)
class Quad:
    xyz: np.ndarray  # block-local, Java FaceInfo or entity ModelPart vertex order
    uv: np.ndarray  # normalized per sprite, top-left origin, no atlas padding
    texture: str
    face: int
    cull: int
    shade: bool
    ao: bool
    tint: int | tuple[int, int, int] = -1  # block tint index or an entity's dye


class Animation:
    """Retain just the sprites used by the scene. Animation time is independent of sun time."""

    def __init__(self, sheet, meta):
        w, h = sheet.size
        if "width" in meta or "height" in meta:
            fw, fh = meta.get("width", w), meta.get("height", h)
        else:
            fw = fh = min(w, h)
        data = np.asarray(sheet.convert("RGBA"))
        self.frames = (
            data.reshape(h // fh, fh, w // fw, fw, 4).transpose(0, 2, 1, 3, 4).reshape(-1, fh, fw, 4)
        )
        self.interpolate = meta.get("interpolate", False)
        duration = meta.get("frametime", 1)
        self.steps = [
            (f["index"], f.get("time", duration)) if isinstance(f, dict) else (f, duration)
            for f in (meta.get("frames") or range(len(self.frames)))
        ]
        self.period = sum(t for _, t in self.steps)

    def at(self, tick):
        tick %= self.period
        for i, (frame, duration) in enumerate(self.steps):
            if tick < duration:
                a = self.frames[frame]
                if not tick or not self.interpolate:
                    return a
                b = self.frames[self.steps[(i + 1) % len(self.steps)][0]]
                result = a.copy()
                result[:, :, :3] = a[:, :, :3] * (1 - tick / duration) + b[:, :, :3] * (tick / duration)
                return result
            tick -= duration
        raise ValueError("Invalid sprite animation")


_NAMES = ("east", "west", "up", "down", "south", "north")
_JAVA_ORDER = (3, 2, 5, 4, 1, 0)  # Direction.values() breaks ties for 45° faces
_NORMAL = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], "f4")
_AXES = _NORMAL[list(_JAVA_ORDER)]
# Per face, U increases to the right and V down when viewed from outside.
_U = np.array([[0, 0, -1], [0, 0, 1], [1, 0, 0], [1, 0, 0], [1, 0, 0], [-1, 0, 0]], "f4")
_FRAME = np.stack((_U, np.cross(_U, _NORMAL)), axis=1)
_UV = np.array([[0, 0], [0, 1], [1, 1], [1, 0]], "f4")
_CORNERS = 0.5 + 0.5 * _NORMAL[:, None] + (_UV - 0.5) @ _FRAME
_ROOT = "assets/minecraft/"
_EMPTY = {"air", "light", "barrier", "structure_void", "water", "bubble_column", "lava"}


def _rotate(axis, degrees):
    # Float32 half angles matter for the dominant normal on 45° elements.
    half = np.float32(degrees) * np.float32(math.pi / 360)
    b = np.float32(math.sin(half))
    a = np.float32(math.copysign(math.sqrt(1 - b * b), math.cos(half)))
    c, s = a * a - b * b, 2 * a * b
    r = np.array([[a * a + b * b, 0, 0], [0, c, -s], [0, s, c]], "f4")
    return np.roll(r, (axis, axis), (0, 1))


def _uv(face, xyz, src, dst, rotation, locked):
    if "uv" in face:
        rect = np.array(face["uv"], "f4").reshape(2, 2) / 16
    else:
        rect = (xyz[::2] - 0.5) @ _FRAME[src].T + 0.5
    turns = face.get("rotation", 0) // 90
    if locked:
        # Transform the two opposite corners in face coordinates, preserving
        # mirrored UV extents. A model turn also changes the starting corner.
        m = _FRAME[dst] @ rotation @ _FRAME[src].T
        bounds = (rect - 0.5) @ m.T + 0.5
        flip = np.sign(rect[1] - rect[0]) != np.sign(bounds[1] - bounds[0])
        rect = np.where(flip, bounds[::-1], bounds)
        turns = -turns - round(math.atan2(m[1, 0], m[0, 0]) / (math.pi / 2))
    corners = np.roll(_UV, -turns, axis=0) if turns else _UV
    return rect[0] + corners * (rect[1] - rect[0])


def _bake(elements, textures, ao, x, y, locked):
    raw = _rotate(1, -y) @ _rotate(0, -x)
    rotation = np.rint(raw)
    faces = np.argmax(_NORMAL @ rotation.T @ _NORMAL.T, axis=1)
    for element in elements:
        lo, hi = np.array([element["from"], element["to"]], "f4") / 16
        local = element.get("rotation")
        if local:
            pivot = np.array(local["origin"], "f4") / 16
            axis = "xyz".index(local["axis"])
            sub = _rotate(axis, local["angle"])
            scale = np.ones(3, "f4")
            if local.get("rescale"):
                scale[:] = 1 / np.float32(math.cos(math.radians(local["angle"])))
                scale[axis] = 1
        for name, face in element["faces"].items():
            src = _NAMES.index(name)
            xyz = np.where(_CORNERS[src], hi, lo)
            uv = _uv(face, xyz, src, faces[src], rotation, locked)
            if local:
                xyz = np.einsum("ij,kj->ki", sub, xyz - pivot) * scale + pivot
            xyz = (xyz - 0.5) @ (raw if local else rotation).T + 0.5
            normal = np.cross(xyz[2] - xyz[1], xyz[0] - xyz[1])
            if local and normal.any():
                normal *= 1 / np.sqrt(normal @ normal)
            dst = _JAVA_ORDER[(_AXES @ normal).argmax()] if normal.any() else 2
            if not local:
                # Restore top-left as vertex 0 after the blockstate rotation.
                first = int((xyz @ _FRAME[dst].sum(0)).argmin())
                if first:
                    xyz, uv = np.roll(xyz, -first, 0), np.roll(uv, -first, 0)
            # Direction.byName also returns null for the literal "bottom" on scaffolding.
            cull_name = face.get("cullface")
            cull = int(faces[_NAMES.index(cull_name)]) if cull_name in _NAMES else -1
            ref = face["texture"].removeprefix("#")
            for _ in range(len(textures) + 1):
                ref = textures[ref]
                if not ref.startswith("#"):
                    break
                ref = ref[1:]
            else:
                raise ValueError(f"Cyclic texture reference at {ref}")
            yield Quad(
                xyz,
                uv,
                ref.removeprefix("minecraft:"),
                dst,
                cull,
                element.get("shade", True),
                ao,
                face.get("tintindex", -1),
            )


def _matches(props, conditions):
    for key, value in conditions.items():
        if key in {"OR", "AND"}:
            if not (any if key == "OR" else all)(_matches(props, term) for term in value):
                return False
        elif (props[key] in value.removeprefix("!").split("|")) == value.startswith("!"):
            return False
    return True


class Assets:
    """Resource caches are local to this client. Nothing is extracted to disk."""

    def __init__(self, path):
        self.jar = open_client(path)
        self._docs, self._sprites, self._parts, self._models = {}, {}, {}, {}
        self._entities = {}
        self._geometry, self._levels = {}, {}
        self.animations = {}
        self._compiled = None  # One ordered palette, local to this client and its textures.

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.jar.close()

    def _json(self, key):
        if key not in self._docs:
            self._docs[key] = json.loads(self.jar.read(_ROOT + key + ".json"))
        return self._docs[key]

    def texture(self, texture, tick=0):
        """RGBA8 sprite at a texture tick, including explicit frame order and durations."""
        name = texture.removeprefix("minecraft:")
        if name not in self._sprites:
            key = _ROOT + "textures/" + name + ".png"
            with Image.open(BytesIO(self.jar.read(key))) as image:
                meta = key + ".mcmeta"
                anim = (
                    json.loads(self.jar.read(meta)).get("animation")
                    if meta in self.jar.NameToInfo
                    else None
                )
                if anim is None:
                    self._sprites[name] = np.asarray(image.convert("RGBA"))
                else:
                    self.animations[name] = Animation(image, anim)
                    self._sprites[name] = self.animations[name].at(0)
        if tick and name in self.animations:
            return self.animations[name].at(tick)
        return self._sprites[name]

    def _part(self, part):
        name = part["model"].removeprefix("minecraft:")
        key = (name, part.get("x", 0), part.get("y", 0), part.get("uvlock", False))
        if key not in self._parts:
            elements, textures, ao = [], {}, None
            parents = set()
            while name:
                if name in parents:
                    raise ValueError(f"Cyclic parent model at {name}")
                parents.add(name)
                doc = self._json("models/" + name)
                elements = elements or doc.get("elements", [])
                textures = doc.get("textures", {}) | textures
                if ao is None:
                    ao = doc.get("ambientocclusion")
                name = doc.get("parent", "").removeprefix("minecraft:")
            if not elements and not key[0].startswith("block/pitcher_crop_top_stage_"):
                raise NotImplementedError(f"{key[0]} has no static block geometry in the Java client")
            self._parts[key] = list(_bake(elements, textures, ao is not False, *key[1:]))
        return self._parts[key]

    def model(self, spec):
        """Weighted alternatives, each containing all quads of that state."""
        spec = canonical(spec)
        if spec not in self._models:
            self._models[spec] = self._select(*split(spec))
        return self._models[spec]

    def _select(self, name, props):
        if name in _EMPTY:
            return [(1, [])]
        from .special import entity_model

        quads = entity_model(self, name, props)
        if quads is not None:
            return [(1, quads)]
        return self._json_model(name, props)

    def _json_model(self, name, props):
        state = self._json("blockstates/" + name)
        if "variants" in state:
            for condition, apply in state["variants"].items():
                if not condition or _matches(props, dict(k.split("=") for k in condition.split(","))):
                    parts = apply if isinstance(apply, list) else [apply]
                    return [(part.get("weight", 1), self._part(part)) for part in parts]
            raise ValueError(f"No model for {name} {props}")

        # The client replays the same random draw for every matching part.
        # A common period avoids a Cartesian product, even on chorus plants.
        groups = []
        for component in state["multipart"]:
            if _matches(props, component.get("when", {})):
                apply = component["apply"]
                parts = apply if isinstance(apply, list) else [apply]
                groups.append([self._part(p) for p in parts for _ in range(p.get("weight", 1))])
        return [
            (1, [q for group in groups for q in group[i % len(group)]])
            for i in range(math.lcm(*map(len, groups)))
        ]
