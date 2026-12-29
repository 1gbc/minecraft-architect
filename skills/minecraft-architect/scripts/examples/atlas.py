"""十座建筑漫游场。独立的 Java 1.21.1 创造存档，从同目录模块装配。

The shared street is at foot Y=19. The well gets its full eighteen blocks
below grade. Keep the local plots intact except the documented two-cell gate.
"""

from pathlib import Path
from runpy import run_path

import numpy as np
from architect import Build, audit, rotate, split

SITE = (
    # Source, NW corner, turn, entry (local X,Y,Z), lane material
    ("reading_rooms", 113, 24, 0, (54, 2, 56), "polished_andesite"),
    ("andes", 21, 22, 0, (23, 3, 46), "tuff_bricks"),
    ("inn", 21, 90, 2, (24, 2, 48), "blue_terracotta"),
    ("arcade", 76, 46, 0, (15, 1, 24), "bricks"),
    ("shop", 84, 90, 2, (11, 1, 32), "spruce_planks"),
    ("keep", 230, 20, 0, (23, 2, 49), "waxed_weathered_cut_copper"),
    ("well", 234, 90, 2, (19, 19, 47), "smooth_red_sandstone"),
)
W, D, Y = 300, 160, 18


def grade(b):
    # Four sloping banks meet in mitres. All permanent entrances align to one street.
    for i in range(Y + 1):
        b.box((i, i, i), (W - 1 - i, i, D - 1 - i), "stone" if i < Y - 3 else "dirt")
        if i != Y:
            for x in (i, W - i - 1):
                b.box((x, i, i), (x, i, D - 1 - i), "grass_block")
            for z in (i, D - i - 1):
                b.box((i, i, z), (W - 1 - i, i, z), "grass_block")
        else:
            b.box((i, i, i), (W - 1 - i, i, D - 1 - i), "grass_block")
    for i in range(1, Y + 1):
        for x, face in ((i, "east"), (W - 1 - i, "west")):
            b.box((x, i, 77), (x, i, 83), f"stone_brick_stairs[facing={face}]")
            for z in (76, 84):
                b.put((x, i, z), "stone_bricks")
                if i % 6 == 0:
                    b.put((x, i + 1, z), "lantern")
        for z, face in ((i, "south"), (D - 1 - i, "north")):
            b.box((164, i, z), (170, i, z), f"stone_brick_stairs[facing={face}]")
            for x in (163, 171):
                b.put((x, i, z), "stone_bricks")
                if i % 6 == 0:
                    b.put((x, i + 1, z), "lantern")
    for i in (4, 10, 16):
        for x in range(24, 278, 9):
            if 158 <= x <= 176:
                continue
            for z in (i, D - i - 1):
                b.box((x, i + 1, z), (x + 3, i + 1, z), "oak_leaves[persistent=true]")
                b.put((x + 1, i + 2, z), "azalea_leaves[persistent=true]")
        for z in range(26, 138, 8):
            if 70 <= z <= 85:
                continue
            for x in (i, W - i - 1):
                b.box((x, i + 1, z), (x, i + 1, z + 2), "spruce_leaves[persistent=true]")
    b.box((19, Y, 73), (280, Y, 88), "andesite")
    b.box((19, Y, 77), (280, Y, 84), "polished_andesite")
    b.box((164, Y, 19), (170, Y, 140), "polished_andesite")
    for z in (75, 86):
        b.box((19, Y, z), (280, Y, z), "stone_bricks")
    for x in (46, 91, 253):
        b.box((x - 4, Y, 71), (x + 4, Y, 89), "smooth_stone")
    for x in (28, 37, 52, 63, 76, 99, 108, 225, 234, 244, 262, 272):
        for z in (74, 87):
            b.put((x, Y + 1, z), "polished_tuff_wall")
            b.put((x, Y + 2, z), "lantern")
    for x in (70, 111, 225):
        b.box((x, Y, 19), (x + 2, Y, 72), "andesite")
        b.box((x, Y, 89), (x + 2, Y, 140), "andesite")
    for x in (72, 109, 226):
        for z in (29, 40, 53, 65, 96, 109, 122, 133):
            # Trim the crown to keep the outline away from the independent lots.
            b.box((x, 19, z), (x, 24, z), "spruce_log")
            for h, r in ((22, 2), (23, 2), (24, 1), (25, 1), (26, 0)):
                for dx in range(-r, r + 1):
                    for dz in range(-r, r + 1):
                        if (dx or dz or h > 24) and abs(dx) + abs(dz) <= r + 1:
                            b.put((x + dx, h, z + dz), "spruce_leaves[persistent=true]")


def court(b):
    """A pond beyond the market and pocket gardens around the bookshop."""
    b.box((77, 18, 23), (105, 18, 45), "stone_bricks")
    b.box((78, 18, 24), (104, 18, 44), "smooth_stone")
    b.box((80, 18, 26), (102, 18, 40), "dark_prismarine")
    b.box((81, 18, 27), (101, 18, 39), "water")
    b.box((89, 18, 27), (93, 18, 45), "spruce_planks")
    for x in (89, 93):
        b.box((x, 19, 27), (x, 19, 39), "spruce_fence")
        for z in (27, 33, 39):
            b.put((x, 19, z), "spruce_log")
            b.put((x, 20, z), "lantern")
    for x in (82, 86, 96, 100):
        for z in (28, 32, 38):
            b.put((x, 19, z + (x % 3 - 1)), "lily_pad")
    for x in (79, 103):
        for z in (25, 41):
            b.box((x, 19, z), (x, 20, z), "polished_andesite")
            b.put((x, 21, z), "lantern")
    for x in (80, 102):
        for z in (96, 106, 116, 126):
            b.box((x - 2, 18, z - 3), (x + 2, 18, z + 3), "moss_block")
            b.box((x, 19, z), (x, 24, z), "oak_log")
            for i in range(-2, 3):
                for j in range(-2, 3):
                    if abs(i) + abs(j) > 3:
                        continue
                    b.box(
                        (x + i, 24 - int(abs(i) + abs(j) > 1), z + j),
                        (x + i, 26 - abs(i) // 2 - abs(j) // 2, z + j),
                        "cherry_leaves[persistent=true]",
                    )
            for j in ((3,) if z == 96 else (-3, 3)):
                b.put((x, 19, z + j), "flowering_azalea")
    for x in (76, 99):
        b.box((x, 18, 90), (x + 7, 18, 93), "stone_bricks")
        b.box((x, 18, 121), (x + 7, 18, 122), "stone_bricks")
    b.box((84, 18, 123), (98, 18, 126), "smooth_stone")
    for x in (83, 99):
        b.box((x, 18, 94), (x, 18, 125), "andesite")
    for z in (101, 111, 121):
        for x in (80, 102):
            b.put((x, 19, z), "polished_tuff_wall")
            b.put((x, 20, z), "lantern")
    for x in (85, 94):
        b.box((x, 19, 125), (x + 3, 19, 125), "spruce_stairs[facing=south]")
        for i in (x - 1, x + 4):
            b.put((i, 19, 125), "polished_tuff")
            b.put((i, 20, 125), "potted_azalea_bush")
    # End the side paths in a small, open-sided timber shelter.
    b.box((84, 18, 127), (98, 18, 137), "smooth_stone")
    for x in (86, 91, 96):
        for z in (129, 135):
            b.box((x, 19, z), (x, 23, z), "stripped_dark_oak_log")
        b.box((x, 23, 129), (x, 23, 135), "stripped_dark_oak_log[axis=z]")
    for z in (129, 135):
        b.box((85, 23, z), (97, 23, z), "stripped_dark_oak_log[axis=x]")
    for z in range(128, 137):
        b.box(
            (85, 24, z),
            (97, 24, z),
            "spruce_slab" if z % 2 == 0 else "flowering_azalea_leaves[persistent=true]",
        )
    for x in (88, 94):
        b.put((x, 23, 132), "lantern[hanging=true]")
        b.box((x - 1, 19, 134), (x + 1, 19, 134), "spruce_stairs[facing=south]")
    b.walk(
        "樱树边走到花架",
        *((83, 19, z) for z in range(91, 133)),
        *((x, 19, 132) for x in range(84, 100)),
    )
    for z in (92, 93):
        b.walk(f"穿书铺前廊·{z}", *((x, 19, z) for x in range(76, 107)))
    b.walk("市集到池边", *((91, 19, z) for z in range(70, 23, -1)))


def compose(b, entry):
    key, x, z, turn, door, accent = entry
    # Only load these fixed, reviewed sibling files.
    m = run_path(str(Path(__file__).with_name(key + ".py")))["design"]()
    r = audit(m)
    if r["errors"] or r["warnings"]:
        raise ValueError((m.name, r["errors"], r["warnings"]))
    w, h, d = m.size
    dy = 19 - door[1]
    f = b.frame((x + (w - 1 if turn else 0), dy, z + (d - 1 if turn else 0)), turn)
    table = np.array([b.index(rotate(s, turn)) for s in m.palette], dtype=np.uint16)
    b.data[dy : dy + h, z : z + d, x : x + w] = table[np.rot90(m.data, k=turn, axes=(1, 2))]
    b.colors.update(m.colors)
    if key == "andes":
        # Only the joined world opens the two plot-edge railings. The
        # standalone hillside keeps its outer guard until properly sited.
        for i in (22, 23):
            if split(f.get((i, 3, 48)))[0] != "tuff_brick_wall":
                raise ValueError("Hillside edge changed")
        f.cut((22, 3, 48), (23, 3, 48))
    for label, points, jumps in m.routes:
        f.route(m.name + "·" + label, *points, jumps=jumps)
    for label, points in m.walks:
        f.walk(m.name + "·" + label, *points)
    for label, pairs in m.supports:
        f.footings(m.name + "·" + label, *pairs)
    if key == "reading_rooms":
        return
    tx, ty, tz = f.point(door)
    sign = 1 if turn else -1
    for i in range(2, 10):
        at = 80 + i * sign
        for dx in (-2, 2):
            b.put((tx + dx, Y, at), accent)
    b.put((tx, Y, 80 + sign * 3), accent)
    b.walk("支路·" + m.name, *((tx, ty, k) for k in range(80, tz + sign, sign)))
    stops = [(tx, 19, 80), (tx, ty, tz)]
    if door != m.spawn:
        stops.append(f.point(m.spawn))
    b.route("街道至院内·" + m.name, *stops)


def design():
    b = Build((W, 50, D), "十座建筑漫游场", spawn=(167, 19, 80), yaw=180)
    grade(b)
    court(b)
    for entry in SITE:
        compose(b, entry)
    b.walk("东西长街", *((x, min(x, W - 1 - x, Y) + 1, 80) for x in range(W)))
    b.walk("南北长街", *((167, min(z, D - 1 - z, Y) + 1, z) for z in range(D)))
    b.shot("cover", (251, 212, 399), (149, 10, 81), 53)
    b.camera("书馆十字口", (167, 20.12, 80), (167, 26, 49), 97)
    b.camera("山村与市集", (68, 20.12, 82), (52, 25, 60), 103)
    b.camera("阶井到城堡", (253, 20.12, 93), (253, 26, 54), 90)
    return b
