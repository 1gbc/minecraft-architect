"""Static poses for blocks whose geometry usually comes from a block entity.

Dimensions and texture offsets below are in model pixels. Textures are read
from the user's own Java client. No block entity data or skin service is used.
"""

import math
import re

import numpy as np

from ..states import split
from .models import _CORNERS, _NAMES, _NORMAL, _UV, Quad, _rotate

_YAW = {"south": 0, "west": 90, "north": 180, "east": 270}
# Texture diffuse RGB differs from both map and sign text colors.
_DYES = {
    "white": 0xF9FFFE,
    "orange": 0xF9801D,
    "magenta": 0xC74EBD,
    "light_blue": 0x3AB3DA,
    "yellow": 0xFED83D,
    "lime": 0x80C71F,
    "pink": 0xF38BAA,
    "gray": 0x474F52,
    "light_gray": 0x9D9D97,
    "cyan": 0x169C9C,
    "purple": 0x8932B8,
    "blue": 0x3C44AA,
    "brown": 0x835432,
    "green": 0x5E7C16,
    "red": 0xB02E26,
    "black": 0x1D1D21,
}
_HEADS = {
    "player_head": "player/slim/steve",
    "zombie_head": "zombie/zombie",
    "skeleton_skull": "skeleton/skeleton",
    "wither_skeleton_skull": "skeleton/wither_skeleton",
    "creeper_head": "creeper/creeper",
    "dragon_head": "enderdragon/dragon",
    "piglin_head": "piglin/piglin",
}
_REASONS = {
    "sign": "Blank board. Text, wax and glowing ink require block entity data.",
    "hanging_sign": "Blank board. Text, wax and glowing ink require block entity data.",
    "banner": "Base dye and fixed cloth pose. Pattern layers require block entity data.",
    "head": "Default skin and rest pose. Profiles and animation phase are unavailable.",
    "conduit": "Inactive shell. Activation needs a surrounding structure and world state.",
    "decorated_pot": "Plain sides. Pottery patterns require block entity data.",
    "end_portal": "Static portal projection without camera-relative parallax.",
    "end_gateway": "Static portal projection without parallax or cooldown beam.",
    "moving_piston": "Extended head proxy. Moving payload and progress require block entity data.",
    "enchanting_table": "Open book in a fixed pose. In-game motion follows nearby players.",
    "beacon": "The base is shown without the world-dependent beam.",
    "campfire": "Cooked items and smoke depend on block entity data and particles.",
    "spawner": "The miniature entity needs spawner data.",
    "vault": "The rotating item needs vault data.",
    "brushable": "The partially revealed item requires archaeology data.",
}
_EXTRAS = {"bell", "enchanting_table", "lectern"}
_JSON_ONLY = {"campfire", "spawner", "vault", "beacon", "brushable"}


def _family(name, props):
    if name.endswith("_sign"):
        return "hanging_sign" if name.endswith("_hanging_sign") else "sign"
    if name.endswith("_banner"):
        return "banner"
    if name.endswith("_bed"):
        return "bed"
    if name.endswith("shulker_box"):
        return "shulker_box"
    if name in ("chest", "trapped_chest", "ender_chest"):
        return "chest"
    if name.replace("_wall_", "_") in _HEADS:
        return "head"
    if name in ("bell", "lectern"):
        return name if name == "bell" or props["has_book"] == "true" else None
    if name in ("campfire", "soul_campfire"):
        return "campfire"
    if name == "trial_spawner":
        return "spawner"
    if name in ("suspicious_sand", "suspicious_gravel") and props["dusted"] != "0":
        return "brushable"
    return name if name in _REASONS else None


def classify(spec):
    """Return (family, visual limitation), or None for ordinary JSON geometry."""
    family = _family(*split(spec))
    return (family, _REASONS.get(family, "")) if family else None


def partner(name, props):
    """Direction toward the other bed or double chest block for shared lighting."""
    if name.endswith("_bed"):
        turn = 180 if props["part"] == "head" else 0
    elif name in ("chest", "trapped_chest") and props["type"] != "single":
        turn = 90 if props["type"] == "left" else -90
    else:
        return -1
    angle = _YAW[props["facing"]] + turn
    return (4, 1, 5, 0)[angle // 90 % 4]  # south, west, north, east


def entity_light(xyz):
    """Overworld entity diffuse lighting in world space before lightmap sampling."""
    n = np.cross(xyz[1] - xyz[0], xyz[2] - xyz[0])
    x, y, z = n / np.linalg.norm(n)
    side = x * 0.2 - z * 0.7
    return min(1.0, 0.4 + 0.6 * (max(0, y + side) + max(0, y - side)) / math.sqrt(1.53))


def _pose(offset=(0, 0, 0), *, x=0, y=0, z=0, scale=1):
    m = np.eye(4, dtype="f4")
    m[:3, 3] = offset
    for axis, angle in enumerate((x, y, z)):
        if angle:
            r = _rotate(axis, angle)
            m[:3, :3] = (r if angle % 90 else np.rint(r)) @ m[:3, :3]
    m[:3, :3] *= scale
    return m


# Entity texture nets start at the opposite corner from block-model UVs.
_BOX = np.roll(_CORNERS, -1, axis=1)
_BOX[2:4] = np.roll(_CORNERS[2:4], 1, axis=1)
_NET = np.roll(_UV, 1, axis=0)


class _Mesh:
    def __init__(self, assets):
        self.assets = assets
        self.quads = []

    def box(
        self, image, offset, origin, size, pose, *, inflate=0, mirror=False, tint=-1, sides=range(6)
    ):
        """Unfold one ModelPart cuboid, including flat chain planes and mirrored details."""
        key = "entity/" + image
        height, width = self.assets.texture(key).shape[:2]
        u, v = offset
        w, h, d = size
        rects = (
            (u + d + w, v + d, d, h),
            (u, v + d, d, h),
            (u + d + w, v + d, w, -d),
            (u + d, v, w, d),
            (u + 2 * d + w, v + d, w, h),
            (u + d, v + d, w, h),
        )
        lo = np.array(origin, "f4") - inflate
        span = np.array(size, "f4") + 2 * inflate
        if mirror:
            lo[0] += span[0]
            span[0] *= -1
        points = ((_BOX * span + lo) @ pose[:3, :3].T + pose[:3, 3]) / 16
        rect = np.asarray(rects, "f4")[:, None]
        uv = rect[:, :, :2] + rect[:, :, 2:] * _NET
        uv /= (width, height)
        # Rotations and uniform scales preserve cuboid normals. Mirroring also
        # swaps the two X normals and reverses winding.
        normals = _NORMAL @ pose[:3, :3].T
        if mirror:
            points, uv = points[:, ::-1], uv[:, ::-1]
            normals[[0, 1]] = normals[[1, 0]]
        faces = np.argmax(normals @ _NORMAL.T, axis=1)
        for i in sides:
            if rects[i][2] and rects[i][3]:
                self.quads.append(Quad(points[i], uv[i], key, int(faces[i]), -1, False, False, tint))


def _chest(m, name, p, yaw):
    part = p.get("type", "single")
    image = {"chest": "normal", "trapped_chest": "trapped", "ender_chest": "ender"}[name]
    image = "chest/" + image + ("" if part == "single" else "_" + part)
    pose = _pose((8, 0, 8), y=-yaw) @ _pose((-8, 0, -8))
    # Every double half reaches the seam. The two one-pixel latches meet there.
    x, w, lock, lw = {"single": (1, 14, 7, 2), "left": (0, 15, 0, 1), "right": (1, 15, 15, 1)}[part]
    m.box(image, (0, 0), (x, 9, 1), (w, 5, 14), pose)
    m.box(image, (0, 0), (lock, 7, 15), (lw, 4, 1), pose)
    m.box(image, (0, 19), (x, 0, 1), (w, 10, 14), pose)


def _bed(m, name, p, yaw):
    image = "bed/" + name.removesuffix("_bed")
    head = p["part"] == "head"
    pose = _pose((0, 9, 0), x=90) @ _pose((8, 8, 8), z=180 + yaw) @ _pose((-8, -8, -8))
    m.box(image, (0, 0 if head else 22), (0, 0, 0), (16, 16, 6), pose)
    for i, roll in enumerate((90, 180) if head else (0, 270)):
        leg = pose @ _pose(x=90, z=roll)
        patch = (50, 12 * i + (6 if head else 0))
        m.box(image, patch, (-16 * i, 6, 0 if head else -16), (3, 3, 3), leg)


def _shulker(m, name, facing):
    image = "shulker/shulker"
    if name != "shulker_box":
        image += "_" + name.removesuffix("_shulker_box")
    if facing in _YAW:
        turn = _pose(x=90) @ _pose(z=_YAW[facing])
    else:
        turn = _pose(x=0 if facing == "up" else 180)
    pose = _pose((8, 8, 8), scale=0.9995) @ turn @ _pose((0, -8, 0), scale=(1, -1, -1))
    m.box(image, (0, 28), (-8, -8, -8), (16, 8, 16), pose)
    m.box(image, (0, 0), (-8, -16, -8), (16, 12, 16), pose)


def _sign(m, name, wall, yaw):
    wood = name.removesuffix("_sign").removesuffix("_wall")
    image = "signs/" + wood
    pose = _pose((8, 8, 8), y=-yaw) @ _pose(
        (0, -5, -7) if wall else (0, 0, 0), scale=(2 / 3, -2 / 3, -2 / 3)
    )
    m.box(image, (0, 0), (-12, -14, -1), (24, 12, 2), pose)
    if not wall:
        m.box(image, (0, 14), (-1, -2, -1), (2, 14, 2), pose)


def _hanging(m, name, p, yaw):
    image = "signs/hanging/" + name.removesuffix("_hanging_sign").removesuffix("_wall")
    pose = _pose((8, 10, 8), y=-yaw, scale=(1, -1, -1))
    m.box(image, (0, 12), (-7, 0, -1), (14, 10, 2), pose)
    if "facing" in p:
        m.box(image, (0, 0), (-8, -6, -2), (16, 2, 4), pose)
    if p.get("attached") == "true":
        m.box(image, (14, 6), (-6, -6, 0), (12, 6, 0), pose)
    else:
        for x in (-5, 5):
            for u, angle in ((0, -45), (6, 45)):
                chain = pose @ _pose((x, -6, 0), y=angle)
                m.box(image, (u, 6), (-1.5, 0, 0), (3, 6, 0), chain)


def _banner(m, name, wall, yaw):
    color = _DYES[name.removesuffix("_banner").removesuffix("_wall")]
    rgb = tuple((color >> shift) & 255 for shift in (16, 8, 0))
    pose = _pose((8, -16 / 6 if wall else 8, 8), y=-yaw)
    pose = pose @ _pose((0, -5, -7) if wall else (0, 0, 0), scale=(2 / 3, -2 / 3, -2 / 3))
    if not wall:
        m.box("banner_base", (44, 0), (-1, -30, -1), (2, 42, 2), pose)
    m.box("banner_base", (0, 42), (-10, -32, -1), (20, 2, 2), pose)
    cloth = pose @ _pose((0, -32, 0), x=-0.45)
    m.box("banner/base", (0, 0), (-10, 0, -2), (20, 40, 1), cloth, tint=rgb)


def _head(m, name, p, yaw):
    kind = name.replace("_wall_", "_")
    image = _HEADS[kind]
    offset = (8, 0, 8)
    if "facing" in p:
        offset = (8, 4, 8) - 4 * _NORMAL[_NAMES.index(p["facing"])]
        yaw += 180
    base = _pose(offset, scale=(-1, -1, 1))
    pose = base @ _pose(y=yaw)
    if kind == "dragon_head":
        pose = base @ _pose((0, -5.99, 0), y=yaw, scale=0.75)
        m.box(image, (112, 30), (-8, -8, -10), (16, 16, 16), pose)
        m.box(image, (176, 44), (-6, -1, -24), (12, 5, 16), pose)
        for x in (-5, 3):
            m.box(image, (0, 0), (x, -12, -4), (2, 4, 6), pose, mirror=x < 0)
            m.box(image, (112, 0), (x, -3, -22), (2, 2, 4), pose, mirror=x < 0)
        jaw = pose @ _pose((0, 4, -8), x=math.degrees(0.2))
        m.box(image, (176, 65), (-6, 0, -16), (12, 4, 16), jaw)
    elif kind == "piglin_head":
        m.box(image, (0, 0), (-5, -8, -4), (10, 8, 8), pose)
        m.box(image, (31, 1), (-2, -4, -5), (4, 4, 1), pose)
        for sign in (-1, 1):
            left = sign < 0
            m.box(image, (2, 0 if left else 4), (-3 if left else 2, -2, -5), (1, 2, 1), pose)
            ear = pose @ _pose((4.5 * sign, -6, 0), z=math.degrees(-0.7 * sign))
            m.box(image, (45 + 6 * sign, 6), (-int(left), 0, -2), (1, 5, 4), ear)
    else:
        m.box(image, (0, 0), (-4, -8, -4), (8, 8, 8), pose)
        if kind in {"player_head", "zombie_head"}:
            m.box(image, (32, 0), (-4, -8, -4), (8, 8, 8), pose, inflate=0.25)


def _pot(m, yaw):
    pose = _pose((8, 0, 8), y=180 - yaw) @ _pose((-8, 0, -8))
    base = "decorated_pot/decorated_pot_base"
    neck = pose @ _pose((0, 37, 16), x=180)
    m.box(base, (0, 0), (4, 17, 4), (8, 3, 8), neck, inflate=-0.1)
    m.box(base, (0, 5), (5, 20, 5), (6, 1, 6), neck, inflate=0.2)
    for y in (0, 16):
        m.box(base, (-14, 13), (1, y, 1), (14, 0, 14), pose)
    for side in (
        _pose((15, 16, 1), z=180),
        _pose((1, 16, 15), x=180),
        _pose((1, 16, 1), y=-90, z=180),
        _pose((15, 16, 15), y=90, z=180),
    ):
        m.box(
            "decorated_pot/decorated_pot_side",
            (1, 0),
            (0, 0, 0),
            (14, 16, 0),
            pose @ side,
            sides=(5,),
        )


def _book(m, lectern, yaw):
    if lectern:
        pose = _pose((8, 17, 8), y=-yaw - 90) @ _pose(z=67.5) @ _pose((0, -2, 0))
    else:
        pose = _pose((8, 13.6, 8), z=80)
    spread = 1.5 if lectern else 1.25
    angle, offset = math.degrees(spread), math.sin(spread)
    image = "enchanting_table_book"
    m.box(image, (12, 0), (-1, -5, 0), (2, 10, 0.005), pose @ _pose(y=90))
    for i in range(2):
        lid = pose @ _pose((0, 0, 2 * i - 1), y=-angle if i else 180 + angle)
        m.box(image, (16 * i, 0), (6 * i - 6, -5, -0.005), (6, 10, 0.005), lid)
        pages = pose @ _pose((offset, 0, 0), y=angle * (1 - 2 * i))
        m.box(image, (12 * i, 10), (0, -4, -0.01 if i else -0.99), (5, 8, 1), pages)
        page = pose @ _pose((offset, 0, 0), y=angle * (1 - 2 * i) * 0.8)
        m.box(image, (24, 10), (0, -4, 0), (5, 8, 0.005), page)


def _portal(m, name):
    """Freeze the client shader's layers on one patch of the sky at game time zero."""
    shader = "assets/minecraft/shaders/core/rendertype_end_portal.fsh"
    text = m.assets.jar.read(shader).decode().split("COLORS", 1)[1].split(");", 1)[0]
    colors = [np.fromstring(row, sep=",", dtype="f4") for row in re.findall(r"vec3\(([^)]+)\)", text)]
    cfg = m.assets._json("shaders/core/rendertype_" + name)
    layers = next(u["values"][0] for u in cfg["uniforms"] if u["name"] == "EndPortalLayers")
    sky = m.assets.texture("environment/end_sky")
    stars = m.assets.texture("entity/end_portal")
    w = 256
    pos = (np.arange(w, dtype="f4") + 0.5 - w / 2) / (w * 4) + 0.5
    x, y = pos[None, :], pos[::-1, None]
    rgb = sky[(y * len(sky)).astype(int), (x * len(sky)).astype(int), :3] * colors[0]
    for n in range(1, layers + 1):
        angle = math.radians((n * n * 4321 + n * 9) * 2)
        scale = 4.5 - n / 4
        c, s = scale * math.cos(angle), scale * math.sin(angle)
        u = (x * c - y * s + 8.5 / n + 0.25) % 1
        v = (x * s + y * c + 0.25) % 1
        rgb += stars[(v * len(stars)).astype(int), (u * len(stars)).astype(int), :3] * colors[n - 1]
    pixels = np.full((w, w, 4), 255, "u1")
    pixels[..., :3] = np.clip(rgb + 0.5, 0, 255)
    key = "entity/" + name + "_static"
    m.assets._sprites[key] = pixels
    gateway = name == "end_gateway"
    for face in range(6) if gateway else (2, 3):
        xyz = _CORNERS[face].copy()
        if not gateway:
            xyz[:, 1] = 0.75 if face == 2 else 0.375
        m.quads.append(Quad(xyz, _UV, key, face, face if gateway else -1, False, False))


def entity_model(assets, name, props):
    """Return entity faces, any supporting block model included. Cache by static pose."""
    family = _family(name, props)
    if not family or family in _JSON_ONLY:
        return None
    visible = ("facing", "rotation", "type", "part", "attached", "attachment")
    key = (name, *(props.get(k) for k in visible))
    if key in assets._entities:
        return assets._entities[key]
    m = _Mesh(assets)
    facing = props.get("facing")
    yaw = _YAW.get(facing, int(props.get("rotation", 0)) * 22.5)
    if family in _EXTRAS:
        m.quads.extend(assets._json_model(name, props)[0][1])
    if family == "chest":
        _chest(m, name, props, yaw)
    elif family == "bed":
        _bed(m, name, props, yaw)
    elif family == "sign":
        _sign(m, name, facing is not None, yaw)
    elif family == "hanging_sign":
        _hanging(m, name, props, yaw)
    elif family == "banner":
        _banner(m, name, facing is not None, yaw)
    elif family == "head":
        _head(m, name, props, yaw)
    elif family == "shulker_box":
        _shulker(m, name, facing)
    elif family == "bell":
        m.box("bell/bell_body", (0, 0), (5, 6, 5), (6, 7, 6), _pose())
        m.box("bell/bell_body", (0, 13), (4, 4, 4), (8, 2, 8), _pose())
    elif family == "conduit":
        m.box("conduit/base", (0, 0), (5, 5, 5), (6, 6, 6), _pose())
    elif family == "decorated_pot":
        _pot(m, yaw)
    elif family in ("end_portal", "end_gateway"):
        _portal(m, name)
    elif family in ("lectern", "enchanting_table"):
        _book(m, family == "lectern", yaw)
    elif family == "moving_piston":
        m.quads.extend(assets.model(f"piston_head[facing={facing},type={props['type']}]")[0][1])
    else:
        raise NotImplementedError(f"Missing entity geometry for {name}")
    assets._entities[key] = m.quads
    return m.quads
