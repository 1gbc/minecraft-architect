"""Approximate, original flat colors and model bounds for diagnostic drawings."""

from __future__ import annotations

from .states import DIRS, VECTORS, split

DYES = {
    "white": "e5e6e6",
    "orange": "e57b23",
    "magenta": "bd51bd",
    "light_blue": "54b7de",
    "yellow": "f3c135",
    "lime": "84bc30",
    "pink": "efa2bd",
    "gray": "525859",
    "light_gray": "a6aba5",
    "cyan": "268b94",
    "purple": "8048b3",
    "blue": "4358ac",
    "brown": "865638",
    "green": "5f7c26",
    "red": "b4423c",
    "black": "252633",
}
WOOD = {
    "oak": "b58d55",
    "spruce": "805c39",
    "birch": "dfc888",
    "jungle": "af7955",
    "acacia": "c6653c",
    "dark_oak": "4d3221",
    "crimson": "75374d",
    "warped": "277d7b",
    "bamboo": "dfbc52",
    "cherry": "efbdb1",
    "mangrove": "853830",
}
MATERIALS = [
    ("dark_prismarine", "2c5854"),
    ("prismarine_brick", "649f91"),
    ("prismarine", "67ad9f"),
    ("oxidized", "50a492"),
    ("weathered", "6a956d"),
    ("exposed", "ac7657"),
    ("copper", "bf7045"),
    ("quartz", "eee9da"),
    ("calcite", "e1ded8"),
    ("diorite", "cac8c4"),
    ("granite", "a97968"),
    ("deepslate_tile", "36363d"),
    ("deepslate", "505258"),
    ("blackstone", "3b343f"),
    ("basalt", "56535d"),
    ("red_nether_brick", "652727"),
    ("nether_brick", "43252c"),
    ("brick", "a95b49"),
    ("red_sand", "bf6a30"),
    ("sand", "e6d6a4"),
    ("andesite", "999b9b"),
    ("stone", "929494"),
    ("snow", "f7fcfe"),
    ("glass", "b4dce4"),
    ("sea_lantern", "b1efe2"),
    ("gold", "f3bf36"),
    ("iron", "d5d7d9"),
    ("diamond", "52dad2"),
    ("emerald", "2dba67"),
    ("lapis", "2c5d9e"),
    ("amethyst", "8861bd"),
    ("purpur", "b67ab2"),
    ("water", "3a88bd"),
    ("ice", "91c6e7"),
    ("obsidian", "252232"),
    ("coal", "2b2c2d"),
    ("terracotta", "a56049"),
    ("grass", "86ab55"),
    ("dirt", "826047"),
    ("mud", "66554d"),
    ("clay", "a7b6c4"),
    ("moss", "60793e"),
    ("tuff", "777f75"),
    ("concrete", "808389"),
    ("chain", "494a50"),
    ("barrel", "8d633a"),
    ("bookshelf", "a7793a"),
    ("bone_block", "e6dfc9"),
    ("redstone", "ac2020"),
    ("candle", "fff0c6"),
    ("honey", "eca13a"),
    ("sculk", "19404a"),
]
LIGHTS = {
    "sea_lantern",
    "shroomlight",
    "glowstone",
    "end_rod",
    "lantern",
    "soul_lantern",
    "torch",
    "soul_torch",
    "wall_torch",
    "soul_wall_torch",
    "ochre_froglight",
    "verdant_froglight",
    "pearlescent_froglight",
    "lava",
    "jack_o_lantern",
}


def tint(spec, colors):
    name, p = split(spec)
    custom = colors.get(spec, colors.get(name))
    glass = "glass" in name or name in ("ice", "water")
    bright = name in LIGHTS or p.get("lit") == "true"
    if custom:
        color = str(custom).lstrip("#")
    elif name in ("sea_lantern", "verdant_froglight"):
        color = "c6fff4"
    elif "soul" in name and bright:
        color = "62f0fa"
    elif bright:
        color = "ffe195" if name not in ("end_rod", "pearlescent_froglight") else "fff6e1"
    elif name.startswith(("mossy_stone_brick", "mossy_cobblestone")):
        color = "747f65"
    elif name in ("azalea", "flowering_azalea", "azalea_leaves", "flowering_azalea_leaves"):
        color = "598a3f"
    elif name.endswith("_leaves") or name == "lily_pad":
        color = "e99db0" if "cherry" in name else "45733c"
    elif name == "bookshelf":
        color = "b28758"
    elif name in ("grass_block", "short_grass", "tall_grass", "fern"):
        color = "7da646"
    elif name in ("poppy", "red_tulip", "rose_bush"):
        color = "c03a3f"
    elif name in ("dandelion", "sunflower"):
        color = "efbf42"
    elif name in ("oxeye_daisy", "lily_of_the_valley", "azure_bluet"):
        color = "fff9dd"
    elif name in ("cornflower", "blue_orchid"):
        color = "6097df"
    elif name == "allium":
        color = "bf82d9"
    elif name.startswith("potted_") or name == "flower_pot":
        color = "9c5442"
    elif name in (
        "stone_bricks",
        "stone_brick_stairs",
        "stone_brick_slab",
        "stone_brick_wall",
        "cracked_stone_bricks",
    ):
        color = "898a8a"
    elif "mud_brick" in name:
        color = "997051"
    elif "end_stone" in name:
        color = "d5d99e"
    elif "tuff" in name:
        color = "767d77"
    else:
        color = next((v for k, v in DYES.items() if name.startswith(k + "_")), None)
        if not color:
            wood = name.removeprefix("stripped_")
            color = next((v for k, v in WOOD.items() if wood.startswith(k + "_")), None)
            if color and not name.startswith("stripped_") and name.endswith(("_wood", "_log")):
                color = "{:02x}{:02x}{:02x}".format(*tuple(int(x * 0.68) for x in bytes.fromhex(color)))
        if not color:
            color = next((v for k, v in MATERIALS if k in name), "9b9390")
    rgb = tuple(bytes.fromhex(color))
    if len(rgb) != 3:
        raise ValueError("Expected a six-digit hexadecimal color")
    opacity = 150 if glass else 255
    if name == "water":
        opacity = 205
    if name in ("air", "light", "barrier", "structure_void"):
        opacity = 0
    return rgb, opacity, bright


CUBE = (0, 0, 0, 1, 1, 1)


def bounds(spec):
    """List of visible cuboids in the unit cell. Diagnostic geometry is approximate."""
    name, p = split(spec)

    def strip(side, thickness, y0, y1):
        return {
            "east": (1 - thickness, y0, 0, 1, y1, 1),
            "west": (0, y0, 0, thickness, y1, 1),
            "north": (0, y0, 0, 1, y1, thickness),
            "south": (0, y0, 1 - thickness, 1, y1, 1),
        }[side]

    if name == "lily_pad":
        return [(0.046, 0, 0.046, 0.954, 0.036, 0.954)]
    if name in ("azalea", "flowering_azalea"):
        return [(0.39, 0, 0.39, 0.61, 0.5, 0.61), (0, 0.32, 0, 1, 0.93, 1)]
    if name in (
        "poppy",
        "dandelion",
        "blue_orchid",
        "allium",
        "azure_bluet",
        "oxeye_daisy",
        "cornflower",
        "short_grass",
        "fern",
        "lily_of_the_valley",
    ) or name.endswith("_tulip"):
        return [(0.15, 0, 0.46, 0.85, 0.7, 0.54), (0.46, 0, 0.15, 0.54, 0.7, 0.85)]
    if name.startswith("potted_") or name == "flower_pot":
        return [(0.31, 0, 0.31, 0.69, 0.375, 0.69)] + (
            [] if name == "flower_pot" else [(0.36, 0.375, 0.36, 0.64, 0.77, 0.64)]
        )
    if name == "bookshelf":
        # Two rows of recessed spines. Colors are assigned per sub-part in render.py.
        parts = [(0, y, 0, 1, y + 0.08, 1) for y in (0, 0.46, 0.92)]
        for y in (0.08, 0.54):
            for k in range(5):
                left = 0.035 + k * 0.19
                parts.append((left, y, 0.035, left + 0.175, y + 0.33 + 0.04 * (k % 2), 0.965))
        return parts
    if name.endswith("_slab"):
        return [
            {"top": (0, 0.5, 0, 1, 1, 1), "bottom": (0, 0, 0, 1, 0.5, 1), "double": CUBE}[p["type"]]
        ]
    if name.endswith("_stairs"):
        y = 0.5 if p["half"] == "top" else 0
        base = (0, y, 0, 1, y + 0.5, 1)
        facing = p["facing"]
        step = strip(facing, 0.5, 0.5 - y, 1 - y)
        sh = p["shape"]
        if sh == "straight":
            return [base, step]
        side = DIRS[(DIRS.index(facing) + (1 if sh.endswith("right") else -1)) % 4]
        other = strip(side, 0.5, 0.5 - y, 1 - y)
        if sh.startswith("outer"):
            return [
                base,
                tuple((max if j < 3 else min)(a, b) for j, (a, b) in enumerate(zip(step, other))),
            ]
        return [base, step, other]
    if name.endswith(("_pane", "_wall", "_fence")) or name == "iron_bars":
        wall, fence = name.endswith("_wall"), name.endswith("_fence")
        r = 0.25 if wall else (0.13 if fence else 0.066)
        out = [(0.5 - r, 0, 0.5 - r, 0.5 + r, 1, 0.5 + r)] if p.get("up") != "false" else []
        for side, (dx, dz) in VECTORS.items():
            if p[side] in ("none", "false"):
                continue
            s = 0.18 if wall else (0.07 if fence else r)
            bands = (
                [(0, 0.82 if p[side] == "low" else 1)] if not fence else [(0.37, 0.52), (0.73, 0.88)]
            )
            for y, Y in bands:
                out.append(
                    (
                        0 if dx < 0 else 0.5 - s,
                        y,
                        0 if dz < 0 else 0.5 - s,
                        1 if dx > 0 else 0.5 + s,
                        Y,
                        1 if dz > 0 else 0.5 + s,
                    )
                )
        return out
    if name.endswith("_door"):
        i = DIRS.index(p["facing"])
        if p["open"] == "true":
            i += 1 if p["hinge"] == "left" else -1
        return [strip(DIRS[(i + 2) % 4], 0.1875, 0, 1)]
    if name.endswith("_trapdoor"):
        if p["open"] == "true":
            return [strip(DIRS[(DIRS.index(p["facing"]) + 2) % 4], 0.1875, 0, 1)]
        y = 0.8125 if p["half"] == "top" else 0
        return [(0, y, 0, 1, y + 0.1875, 1)]
    if name in ("lantern", "soul_lantern"):
        y = 0.15 if p.get("hanging") == "true" else 0
        return [(0.29, y, 0.29, 0.71, 0.52 + y, 0.71), (0.44, 0.52 + y, 0.44, 0.56, 0.8 + y, 0.56)]
    if name in ("chain", "end_rod", "lightning_rod"):
        axis = p.get("axis", "y")
        if "facing" in p:
            axis = (
                "y"
                if p["facing"] in ("up", "down")
                else "x"
                if p["facing"] in ("east", "west")
                else "z"
            )
        return [
            tuple(0 if k == axis else 0.417 for k in "xyz")
            + tuple(1 if k == axis else 0.583 for k in "xyz")
        ]
    if name.endswith(("_carpet", "_pressure_plate")):
        return [(0, 0, 0, 1, 0.08, 1)]
    if name.endswith("_bed"):
        return [(0, 0, 0, 1, 0.56, 1)]
    if name.endswith(("_torch", "_candle")) or name in ("torch", "candle"):
        return [(0.43, 0, 0.43, 0.57, 0.7, 0.57)]
    if name == "snow":
        return [(0, 0, 0, 1, int(p["layers"]) / 8, 1)]
    return [CUBE]
