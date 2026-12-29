"""Four reading rooms, one 43 x 47 site. Original vanilla studies, no copied game assets."""

from itertools import pairwise

from architect import Build, canonical
from architect.sections import bay_axes, pitched_roof, portal

D = "stripped_dark_oak_log"
X = D + "[axis=x]"
Z = D + "[axis=z]"
T = "deepslate_tiles"
TS = "deepslate_tile_slab"
W = "white_terracotta"
P = "polished_andesite"
V = "waxed_weathered_cut_copper"
VS = V + "_slab"
LEAF = "azalea_leaves[persistent=true]"
MOSS = "moss_block"


def base(name, ground="grass_block", edge="stone_bricks"):
    b = Build((43, 24, 47), name, spawn=(21, 2, 44))
    b.colors.update(
        {
            "white_terracotta": "d6b6a3",
            "packed_mud": "927059",
            "mud_bricks": "87604d",
            "mud_brick_slab": "87604d",
            "polished_andesite": "8c8e90",
            "andesite": "888988",
            "bricks": "9e5845",
            "smooth_stone": "a6a3a0",
            "tuff_bricks": "646a65",
            "polished_tuff": "717870",
            "red_sandstone": "b35b23",
            "spruce_leaves": "42654c",
            "oak_leaves": "567c36",
            "azalea_leaves": "557a44",
            "coarse_dirt": "825939",
            "polished_diorite": "dedbd7",
            "light_gray_concrete": "939390",
            "light_gray_terracotta": "887067",
            "light_blue_terracotta": "706d8a",
            "pink_petals": "eea3bd",
            "grass_block": "829956",
            "moss_block": "718345",
            "dark_oak_planks": "49301d",
            "stripped_dark_oak_log": "573927",
            "stripped_spruce_log": "73533b",
            "stripped_oak_log": "b08a5c",
            "waxed_weathered_cut_copper": "659776",
            "waxed_weathered_cut_copper_slab": "659776",
        }
    )
    b.box((0, 0, 0), (42, 0, 46), edge)
    b.box((0, 1, 0), (42, 1, 46), ground)
    # A continuous stone walk between two kerbs, cut only at each entrance.
    b.box((0, 1, 43), (42, 1, 45), P)
    for z in (42, 46):
        b.box((0, 1, z), (42, 1, z), edge)
    return b


def pond(b, x, z, x1, z1, border="smooth_stone", y=1):
    b.box((x - 1, y, z - 1), (x1 + 1, y, z1 + 1), border)
    b.box((x, y, z), (x1, y, z1), "water")
    b.box((x, y - 1, z), (x1, y - 1, z1), "dark_prismarine")


def tree(b, x, z, h=6, wood="oak", leaf="oak", r=3, y=1):
    """Asymmetrical clumps share a branch core. Plant before roofs, clear of paths."""

    def clump(cx, cy, cz, rad):
        for i in range(-rad, rad + 1):
            for j in range(-rad, rad + 1):
                for k in range(-rad, rad + 1):
                    if i * i + k * k + 2 * j * j > rad * rad + (i * 17 + j * 7 + k * 83) % 4 - 1:
                        continue
                    pt = cx + i, cy + j, cz + k
                    if 0 <= pt[0] <= 42 and 0 <= pt[2] <= 46 and b.get(pt) == canonical("air"):
                        b.put(pt, leaf + "_leaves[persistent=true]")

    stem = wood + "_log"
    b.box((x, y + 1, z), (x, y + h, z), stem)
    for a, c, dh in [(1, 0, 1), (-1, -1, 0), (0, 1, 2)]:
        b.line((x, y + h - 3, z), (x + a * (r - 1), y + h - dh, z + c * (r - 1)), stem)
        clump(x + a * (r - 1), y + h - dh + 1, z + c * (r - 1), r - 1)
    clump(x, y + h + 2, z, r)


def lamp(b, x, y, z):
    b.put((x, y, z), "lantern[hanging=true]")


def bollard(b, x, z, mat="stone_brick_wall"):
    b.put((x, 2, z), mat)
    b.put((x, 3, z), "lantern")


def desk(b, x, y, z, w=5, wood="spruce"):
    # Long table. A low lamp in the centre and paired seats clear of the main aisle.
    for k in range(-(w // 2), w // 2 + 1):
        b.put(
            (x + k, y, z),
            wood + "_planks" if k in (-(w // 2), 0, w // 2) else wood + "_slab[type=top]",
        )
        if abs(k) % 2 == 1:
            for dz, face in ((-1, "north"), (1, "south")):
                b.put((x + k, y, z + dz), wood + "_stairs[facing=" + face + "]")
    b.put((x, y + 1, z), "lantern")


def book_wall(b, x1, x2, y, z, wood="spruce", height=3):
    b.box((x1, y, z), (x2, y + height - 1, z), "bookshelf")
    b.box((x1, y + height, z), (x2, y + height, z), wood + "_slab")
    for x in range(x1, x2 + 1, 5):
        b.box((x, y, z), (x, y + height - 1, z), "stripped_" + wood + "_log")


def hall():
    b = base("听雨 · 廊院书堂")
    b.box((18, 1, 16), (24, 1, 43), "smooth_stone")
    for north, south in ((18, 21), (31, 36)):
        b.box((7, 1, north), (35, 1, south), "smooth_stone")
    b.box((18, 1, 16), (18, 1, 18), "andesite")  # West bearing beneath the porch.
    for x in (17, 25):
        b.box((x, 1, 21), (x, 1, 41), "stone_bricks")
    # Joint rooms across a garden. The screen delays sight of the central door.
    pond(b, 12, 23, 17, 29, "stone_bricks")
    for x, z in [(12, 23), (12, 24), (13, 23), (17, 29), (12, 29)]:
        b.put((x, 1, z), "mossy_stone_bricks")
        b.put((x, 2, z), "mossy_cobblestone_slab")
    for x, z in [(13, 25), (16, 28), (15, 24), (13, 28)]:
        b.put((x, 2, z), "lily_pad")
    for x, z, h in [(12, 27, 2), (12, 28, 1), (13, 29, 1), (11, 27, 1)]:
        if b.get((x, 1, z)) == canonical("water"):
            b.put((x, 1, z), "stone")
        b.box((x, 2, z), (x, 1 + h, z), "tuff")
        b.put((x, h + 2, z), "mossy_cobblestone_slab")
    tree(b, 29, 26, 6, "cherry", "cherry", 4)
    for x, z in [(26, 24), (27, 23), (26, 23), (30, 28), (29, 29), (31, 29), (30, 24), (30, 23)]:
        b.put((x, 2, z), LEAF)
    for x in (25, 31):
        b.box((x, 1, 22), (x, 1, 30), "polished_andesite")
    for x, z in [(11, 30), (25, 22), (11, 21), (31, 31)]:
        bollard(b, x, z, "polished_blackstone_brick_wall")
    # Side galleries with paired columns, real shade and benches.
    for lo in (4, 32):
        b.box((lo, 1, 16), (lo + 6, 1, 38), "spruce_planks")
        outer = lo if lo == 4 else lo + 6
        b.box((outer, 2, 16), (outer, 5, 38), "calcite")
        p = b.frame((lo + 7, 0, 16), turn=1)
        pitched_roof(p, (0, 6, 0), 23, (0, 1, 2, 3, 5), T, TS, gable="calcite")
        p.box((0, 9, 4), (22, 9, 4), "polished_blackstone_brick_slab")
        for a in (lo, lo + 6):
            b.box((a, 5, 16), (a, 5, 38), Z)
            for z in range(17, 38, 4):
                b.box((a, 2, z), (a, 5, z), D)
        out = lo if lo == 4 else lo + 6
        for z in (19, 23, 27, 31):
            b.box((out, 3, z - 1), (out, 4, z + 1), "spruce_fence")
            b.box((lo, 5, z + 2), (lo + 6, 5, z + 2), X)
        for z in (21, 29, 37):
            b.box((lo, 5, z), (lo + 6, 5, z), X)
            lamp(b, lo + 3, 4, z)
        for z in (23, 27):
            b.box(
                (lo + 1 if lo == 4 else lo + 5, 2, z - 1),
                (lo + 1 if lo == 4 else lo + 5, 2, z + 1),
                "spruce_stairs[facing=" + ("west" if lo == 4 else "east") + "]",
            )
        b.walk("抄手游廊" + str(lo), *((lo + 3, 2, z) for z in range(34, 18, -1)))
    # Raised north hall. Five bays. Lower four-slope rings, gable above.
    b.box((6, 2, 4), (36, 2, 18), "stone_bricks")
    b.box((7, 2, 5), (35, 2, 17), "spruce_planks")
    b.box((18, 2, 19), (24, 2, 19), "stone_brick_stairs[facing=north]")
    b.shell((7, 3, 5), (35, 8, 15), "calcite", floor=False, ceiling=False)
    pitched_roof(b, (4, 10, 2), 35, (0, 0, 1, 2, 3, 4, 5, 7, 9, 11), T, TS, hip=3, gable="calcite")
    axes = bay_axes(29, [6, 5, 6, 5, 6], start=7)
    for z in (5, 15, 17):
        b.box((6, 9, z), (36, 9, z), X)
        for x in axes:
            b.box((x, 3, z), (x, 8, z), D)
            b.put((x, 3, z), "polished_deepslate")
            for off in (-1, 1):
                b.put(
                    (x + off, 8, z),
                    "dark_oak_stairs[half=top,facing=" + ("west" if off == 1 else "east") + "]",
                )
            b.box((x, 9, z - 2), (x, 9, z + 2), Z)
        b.footings("北堂柱列" + str(z), *(((x, 0, z), (x, 8, z)) for x in axes))
    for x in axes:
        b.box((x, 9, 3), (x, 9, 19), Z)
        b.box((x, 10, 7), (x, 10, 15), Z)
        b.box((x, 11, 9), (x, 11, 13), Z)
        b.box((x, 12, 11), (x, 14, 11), D)
    for z, y in ((7, 11), (11, 14), (15, 11)):
        b.box((7, y - 1, z), (35, y - 1, z), X)
    for x in (7, 35):
        b.box((x, 9, 5), (x, 9, 17), Z)
        for z in (8, 12):
            b.box((x, 5, z - 1), (x, 7, z + 1), "spruce_fence")
    for z in (5, 15):
        for a, c in pairwise(axes):
            b.box((a + 1, 4, z), (c - 1, 4, z), X)
            for x in range(a + 1, c):
                b.box(
                    (x, 5, z),
                    (x, 7, z),
                    "spruce_fence" if (x - a) % 2 else "light_gray_stained_glass",
                )
            b.box((a + 1, 8, z), (c - 1, 8, z), X)
        b.box((19, 5, z), (23, 7, z), "spruce_fence")
    b.cut((19, 3, 15), (23, 7, 15))
    for x in (19, 23):
        b.box((x, 3, 15), (x, 7, 15), "stripped_mangrove_log")
    for z in (2, 20):
        for x in (4, 5, 37, 38):
            b.put((x, 10, z), T)
            b.put((x, 11, z), TS)
    b.box((6, 16, 11), (36, 16, 11), "polished_blackstone_brick_slab")
    for x in (6, 36):
        b.put((x, 16, 11), "polished_blackstone_bricks")
        b.put((x, 17, 11), "deepslate_tile_wall")
    for x in (10, 16, 26, 32):
        b.put((x, 8, 17), "chain")
        lamp(b, x, 7, 17)
    b.box((19, 8, 18), (23, 8, 18), "stripped_mangrove_log[axis=x]")
    for x in (8, 34):
        b.box((x, 3, 6), (x, 5, 14), "bookshelf")
        b.box((x, 6, 6), (x, 6, 14), "spruce_slab")
    for x in (9, 25):
        book_wall(b, x, x + 8, 3, 6, "dark_oak", 3)
    b.box((19, 2, 6), (23, 2, 15), "dark_oak_planks")
    for x in (13, 29):
        desk(b, x, 3, 10, 5)
        b.box((x, 7, 10), (x, 8, 10), "chain")
        lamp(b, x, 6, 10)
    b.box((19, 3, 7), (23, 3, 7), "dark_oak_slab[type=top]")
    b.put((21, 4, 7), "potted_azalea_bush")
    b.put((21, 8, 11), "chain")
    b.box((18, 9, 11), (24, 9, 11), X)
    lamp(b, 21, 7, 11)
    # Street gate and independent screen.
    for x0, x1 in ((4, 17), (25, 38)):
        b.box((x0, 2, 37), (x1, 5, 37), "calcite")
        b.box((x0, 2, 37), (x1, 2, 37), "stone_bricks")
        b.box((x0, 6, 36), (x1, 6, 38), T)
        b.box((x0, 7, 37), (x1, 7, 37), TS)
        for x in (x0, x1):
            b.box((x, 2, 37), (x, 5, 37), D)
        mid = (x0 + x1) // 2
        b.box((mid - 2, 3, 37), (mid + 2, 4, 37), "spruce_fence")
    pitched_roof(b, (13, 7, 33), 17, (0, 0, 1, 2, 4, 5), T, TS, hip=2, gable="calcite")
    b.box((15, 10, 38), (27, 10, 38), "polished_blackstone_brick_slab")
    for z in (36, 40):
        b.box((15, 6, z), (27, 6, z), X)
        for x in (16, 18, 24, 26):
            b.box((x, 2, z), (x, 5, z), D)
        for x in (17, 25):
            lamp(b, x, 5, z)
        b.box((19, 6, z + 1), (23, 6, z + 1), "stripped_mangrove_log[axis=x]")
    for x in (16, 26):
        b.box((x, 6, 33), (x, 6, 43), Z)
    b.box((18, 2, 32), (24, 4, 32), "calcite")
    b.box((18, 2, 32), (24, 2, 32), "stone_bricks")
    b.box((17, 5, 32), (25, 5, 32), T)
    b.box((17, 6, 32), (25, 6, 32), TS)
    for x in (18, 24):
        b.box((x, 2, 32), (x, 4, 32), D)
    for x in (20, 21, 22):
        b.put((x, 3, 33), "dark_oak_trapdoor[facing=south,open=true]")
    for x, z, leaf in ((6, 41, "oak"), (36, 41, "azalea"), (4, 6, "spruce"), (38, 6, "oak")):
        tree(b, x, z, 5, "oak", leaf, 3)
    for x in (11, 31):
        bollard(b, x, 40)
        b.box((x - 2, 2, 39), (x + 2, 2, 39), LEAF)
    # Hipped ridges, upturned corners and small verge tiles.
    for sx in (-1, 1):
        for sz in (-1, 1):
            for j in range(4):
                x, z = 21 + sx * (17 - j), 11 + sz * (9 - j)
                b.put((x, 10 + j // 3, z), "polished_blackstone_bricks")
                b.put((x, 11 + j // 3, z), "polished_blackstone_brick_slab")
            b.put((21 + sx * 17, 11, 11 + sz * 9), "polished_blackstone_bricks")
            b.put((21 + sx * 17, 12, 11 + sz * 9), "polished_blackstone_brick_slab")
    for a in (1, 39):
        b.box((a + 1, 1, 9), (a + 1, 1, 37), "andesite")
        for z in range(9, 38):
            if (z * 31 + a) % 12 < 6:
                b.put((a, 2, z), LEAF)
            if z % 7 == 0:
                b.put((a + 2, 2, z), "oxeye_daisy")
    for x in range(8, 35):
        b.put((x, 1, 2), "stone_bricks")
        if x % 7 in (0, 1, 2):
            b.put((x, 2, 3), LEAF)
    for x in (15, 30, 32):
        b.put((x, 2, 40), "poppy" if x % 3 else "allium")
    for x in (14, 16, 27, 29):
        b.put((x, 2, 38), LEAF)
    for z in (23, 28):
        b.put((27, 2, z), "allium")
    b.route(
        "入门绕屏到正堂",
        b.spawn,
        (21, 2, 40),
        (21, 2, 35),
        (15, 2, 33),
        (15, 2, 31),
        (21, 2, 28),
        (21, 2, 20),
        (21, 3, 19),
        (21, 3, 15),
        (21, 3, 10),
    )
    b.route("两排书架", (21, 3, 10), (9, 3, 12), (10, 3, 7), (21, 3, 8), (32, 3, 7), (33, 3, 12))
    b.route(
        "庭下两翼",
        (15, 2, 33),
        (7, 2, 33),
        (7, 2, 19),
        (21, 2, 20),
        (35, 2, 19),
        (35, 2, 34),
        (27, 2, 33),
        (21, 2, 35),
    )
    b.walk("北堂明间", *((21, 2 if z > 19 else 3, z) for z in range(28, 8, -1)))
    b.camera("门外看影壁", (21, 3.12, 44), (21, 4.4, 32), 90)
    b.camera("西侧案头", (10, 4.12, 13), (20, 5.4, 8), 87)
    b.shot("cover", (57, 33, 81), (21, 3, 26), 65)
    b.shot("detail", (15, 3.12, 32), (21, 6.1, 14), 94)
    return b


def breeze():
    b = base("风廊 · 双层屋盖阅览室", "granite", "mud_bricks")
    # A sheltered outdoor classroom, not a reconstruction of a specific school.
    warm = "terracotta"
    floor = "polished_granite"
    edge = "cut_sandstone"
    # The side lawns follow the plinth. The west bench bays retain their rammed-earth bed.
    for x in (0, 40):
        b.box((x, 1, 4), (x + 2, 1, 41), "grass_block")
    b.box((6, 1, 21), (16, 1, 24), "packed_mud")
    b.colors.update(
        {
            "granite": "b98263",
            "polished_granite": "b87862",
            "terracotta": "a85b3d",
            "cut_sandstone": "d6b876",
            "stripped_acacia_log": "ac532d",
            "yellow_terracotta": "b97f21",
            "mud_bricks": "86604d",
        }
    )
    b.box((17, 1, 23), (25, 1, 43), edge)
    b.box((6, 1, 25), (36, 1, 28), floor)
    for x in [16, 26]:
        b.box((x, 1, 27), (x, 1, 42), "bricks")
    b.box((3, 2, 4), (39, 2, 24), "mud_bricks")
    b.box((4, 2, 5), (38, 2, 23), floor)
    b.box((6, 2, 7), (36, 2, 19), "stripped_oak_wood")
    b.box((17, 2, 6), (25, 2, 24), edge)
    for x in range(17, 26):
        b.put((x, 2, 25), "mud_brick_stairs[facing=north]")
    # Deep earth-coloured piers alternating with recessed screened window bays.
    b.shell((5, 3, 6), (37, 7, 20), warm, floor=False, ceiling=False)
    posts = [5, 11, 17, 25, 31, 37]
    for z, dz in ((6, -1), (20, 1)):
        for x in posts:
            b.box((x - 1, 3, z), (x + 1, 7, z + dz), "mud_bricks")
            b.box((x, 3, z + dz), (x, 7, z + dz), "yellow_terracotta")
            b.box((x - 1, 3, z + dz), (x + 1, 3, z + dz), "red_sandstone")
        for x in (8, 14, 21, 28, 34):
            w = 2 if x == 21 else 1
            b.box((x - w, 4, z), (x + w, 6, z), "light_gray_stained_glass_pane")
            b.box((x - w, 3, z + dz), (x + w, 3, z + dz), "smooth_sandstone_slab[type=top]")
            if x != 21:
                b.box((x, 4, z + dz), (x, 6, z + dz), "acacia_fence")
            b.box((x - w, 7, z + dz), (x + w, 7, z + dz), "cut_sandstone")
    b.cut((19, 3, 20), (23, 6, 21))
    b.box((18, 7, 21), (24, 7, 21), X)
    for x in (5, 37):
        sgn = -1 if x == 5 else 1
        for z in range(8, 20, 2):
            b.box((x, 4, z), (x, 6, z), "glass")
            b.box((x + sgn, 3, z + 1), (x + sgn, 7, z + 1), "mud_bricks")
    # Separate perforated ceiling: rows of narrow holes above the reading aisles.
    b.box((4, 8, 5), (38, 8, 21), "mud_bricks")
    for z in (8, 10, 13, 16, 18):
        for x in range(7, 36, 2):
            if x not in posts:
                b.cut((x, 8, z), (x, 8, z))
    # Steel-coloured shelter above the ceiling. Thin, broad roof separated by air.
    pitched_roof(b, (1, 11, 1), 41, (0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6), V, VS)
    b.box((1, 14, 14), (41, 14, 14), V)
    for x in posts:
        b.box((x, 10, 3), (x, 10, 25), Z)
        for z in (4, 23):
            b.box((x, 3, z), (x, 10, z), D)
            b.put((x, 3, z), P)
            for dx in (-1, 1):
                b.put(
                    (x + dx, 10, z),
                    "dark_oak_stairs[half=top,facing=" + ("west" if dx == 1 else "east") + "]",
                )
        for z in (8, 13, 19):
            b.box((x, 9, z), (x, 11, z), D)
        for z in (9, 19):
            b.line((x, 10, z), (x, 13, z + (-5 if z == 19 else 5)), D)
        b.box((x, 10, 14), (x, 13, 14), D)
    for z, y in ((3, 10), (7, 11), (13, 13), (16, 12), (21, 11), (24, 10)):
        b.box((2, y, z), (40, y, z), "stripped_spruce_log[axis=x]")
    for z in (4, 23):
        b.footings("外檐独立支撑" + str(z), *(((x, 0, z), (x, 9, z)) for x in posts))
    for x in (3, 39):
        for z in (7, 19):
            b.box((x, 9, z), (x, 11, z), "dark_oak_fence")
    # Quiet shelves along each side, with an open route from the porch to the back table.
    for x in (6, 36):
        b.box((x, 3, 7), (x, 5, 19), "bookshelf")
        b.box((x, 6, 7), (x, 6, 19), "dark_oak_slab")
    for x in (7, 26):
        book_wall(b, x, x + 8, 3, 7, "acacia", 2)
        book_wall(b, x, x + 8, 3, 19, "acacia", 2)
    for x in (12, 30):
        for z in (10, 16):
            desk(b, x, 3, z, 5, "birch")
    for x in (17, 25):
        b.box((x, 3, 10), (x, 4, 16), "bookshelf")
        b.box((x, 5, 10), (x, 5, 16), "oak_slab")
    desk(b, 21, 3, 10, 5, "dark_oak")
    for x in (9, 15, 21, 27, 33):
        for z in (9, 17):
            b.put((x, 7, z), "chain")
            lamp(b, x, 6, z)
    for x in (8, 14, 21, 28, 34):
        b.box((x, 7, 24), (x, 9, 24), "chain")
        lamp(b, x, 6, 24)
    for x in (7, 13, 27, 33):
        b.box((x, 3, 23), (x + 2, 3, 23), "acacia_stairs[facing=north]")
    # Two different outdoor rooms under the tree canopies.
    for x, z, h, r in [(9, 34, 7, 4), (33, 33, 6, 4), (38, 39, 4, 3), (4, 40, 4, 3)]:
        tree(b, x, z, h, "acacia", "acacia", r)
    for x, z in [(9, 34), (33, 33)]:
        for u in range(-6, 7):
            for v in range(-6, 7):
                rr = u * u + v * v
                if rr <= 29:
                    b.put((x + u, 1, z + v), "packed_mud" if rr < 21 else "bricks")
                if 16 <= rr <= 24 and abs(v) > 1 and abs(u) > 1:
                    b.put((x + u, 2, z + v), "smooth_sandstone_slab")
                if 1 <= rr <= 3 and x == 9:
                    b.put((x + u, 2, z + v), "acacia_slab")
    for z in (32, 39):
        for x in (16, 26):
            bollard(b, x, z, "mud_brick_wall")
    for x, z in [(3, 28), (12, 39), (36, 29), (29, 39), (40, 29), (14, 32)]:
        b.box((x, 2, z), (x + 1, 2, z), LEAF)
    b.route(
        "从外庭到两翼书墙",
        b.spawn,
        (21, 2, 26),
        (21, 3, 25),
        (21, 3, 20),
        (21, 3, 14),
        (21, 3, 8),
        (7, 3, 8),
        (7, 3, 13),
        (21, 3, 13),
        (35, 3, 13),
    )
    b.route(
        "从教室出廊至两棵树",
        (21, 3, 14),
        (21, 3, 22),
        (8, 3, 22),
        (21, 3, 22),
        (34, 3, 22),
        (21, 3, 22),
        (21, 2, 28),
        (13, 2, 34),
        (21, 2, 34),
        (29, 2, 33),
    )
    b.walk("入口中心", *((21, 2 if z > 25 else 3, z) for z in range(44, 12, -1)))
    b.walk("檐下长凳", *((x, 3, 22) for x in range(5, 38)))
    b.camera("檐下接近", (13, 3.12, 28), (24, 6.1, 20), 84)
    b.camera("外廊下", (6, 4.12, 22), (30, 5, 22), 91)
    b.camera("长桌", (19, 4.12, 17), (22, 5, 9), 92)
    b.shot("cover", (84, 23, 66), (21, 3, 24), 57)
    b.shot("detail", (21, 3.12, 39), (21, 7.9, 19), 87)
    return b


def mill():
    b = base("北窗 · 织造厂图书馆", "stone_bricks", "polished_deepslate")
    iron = "polished_deepslate"
    coal = "deepslate_bricks"
    c = "waxed_oxidized_cut_copper"
    b.colors.update(
        {
            "brick_slab": "995041",
            "brick_wall": "8d493f",
            "polished_blackstone": "3a383d",
            "polished_deepslate": "4a4a4c",
            "deepslate_bricks": "36363b",
            "smooth_sandstone": "e3d2ad",
        }
    )
    b.box((4, 1, 34), (38, 1, 43), "stone_bricks")
    # Original mill floor and inset traces of the old track.
    b.box((4, 1, 5), (38, 1, 33), P)
    for x in (19, 23):
        b.box((x, 1, 6), (x, 1, 41), iron)
        for z in range(8, 42, 3):
            b.put((x, 1, z), c)
    b.box((5, 1, 6), (11, 1, 32), "spruce_planks")
    b.box((26, 1, 6), (36, 1, 12), "spruce_planks")
    b.shell((4, 2, 5), (38, 10, 33), "bricks", floor=False, ceiling=False)

    # Full-height industrial windows. Stand clear of the glazing plane when adding the raised arch.
    def window(p):
        portal(p, (0, 3, 0), 2, 4, 2, "polished_granite", kind="round", depth=2)
        for dx in range(-2, 3):
            p.box(
                (dx, 3, 1),
                (dx, 7 if abs(dx) == 2 else 8, 1),
                "iron_block" if dx == 0 else "light_gray_stained_glass",
            )
        p.box((-2, 3, 0), (2, 3, 0), "polished_andesite_slab")
        p.box((-2, 6, 1), (2, 6, 1), iron)
        p.box((0, 3, 1), (0, 8, 1), iron)
        p.put((0, 9, 0), "smooth_sandstone")

    for face in (0, 2):
        for x in (7, 14, 21, 28, 35):
            if x == 21 and face == 2:
                continue
            window(b.frame((x, 0, 4 if not face else 34), turn=face))
    for side in (1, 3):
        for z in (8, 15, 22, 29):
            # +Z maps to -X for the east frame.
            window(b.frame((39 if side == 1 else 3, 0, z), turn=side))
    for z in (4, 34):
        for x in (4, 10, 11, 17, 18, 24, 25, 31, 32, 38):
            b.box((x, 2, z), (x, 10, z), "bricks")
            b.put((x, 2, z), iron)
            b.put((x, 9, z), "smooth_sandstone")
    for x in (3, 39):
        for z in (5, 12, 19, 26, 33):
            b.box((x, 2, z), (x, 10, z), "bricks")
            b.put((x, 2, z), iron)
            b.put((x, 9, z), "smooth_sandstone")
    portal(b, (21, 2, 33), 2, 5, 3, iron, kind="round", depth=2)
    b.box((17, 8, 35), (25, 8, 37), "waxed_oxidized_cut_copper_slab")
    b.box((18, 8, 34), (24, 8, 34), c)
    for x in (17, 25):
        b.box((x, 2, 37), (x, 7, 37), "polished_blackstone_wall")
        b.box((x, 7, 34), (x, 7, 37), iron)
    for x in (19, 23):
        b.put((x, 8, 36), c)
        lamp(b, x, 7, 36)
    # Structural grid, north glazing and four equal shed sections.
    axes = (4, 11, 18, 24, 31, 38)
    for z in (5, 12, 19, 26, 33):
        b.box((3, 10, z), (39, 10, z), iron)
        for x in axes[1:-1]:
            if z not in (5, 33):
                b.box((x, 2, z), (x, 9, z), "polished_blackstone_wall")
                b.put((x, 2, z), iron)
                for j in (-1, 1):
                    b.put(
                        (x + j, 9, z),
                        "polished_blackstone_stairs[half=top,facing="
                        + ("west" if j == 1 else "east")
                        + "]",
                    )
    for x in axes:
        b.box((x, 10, 4), (x, 10, 34), iron)
    for z0 in (5, 12, 19, 26):
        b.box((4, 11, z0), (38, 13, z0), "light_blue_stained_glass")
        for x in range(5, 38, 3):
            b.box((x, 11, z0), (x, 13, z0), iron)
        for dz, h in enumerate((14, 14, 13, 13, 12, 11, 11)):
            z = z0 + dz
            if h > 11:
                for x in (4, 38):
                    b.box((x, 11, z), (x, h - 1, z), "bricks")
            b.box((3, h, z), (39, h, z), coal if dz else c)
            if dz in (1, 3, 4, 6):
                b.box((3, h - 1, z), (39, h - 1, z), coal)
            for x in axes:
                b.put((x, h, z), iron)
        for x in axes[1:-1]:
            b.line((x, 10, z0 + 5), (x, 13, z0), iron)
        for x in (7, 14, 21, 28, 35):
            lamp_y = 10 if x < 11 or z0 == 5 else 7
            b.box((x, lamp_y + 1, z0 + 3), (x, 12, z0 + 3), "chain")
            lamp(b, x, lamp_y, z0 + 3)
    # Free-standing steel and timber upper gallery and a single broad stair.
    b.box((5, 6, 6), (37, 6, 12), "spruce_planks")
    b.box((5, 6, 13), (11, 6, 30), "spruce_planks")
    b.box((5, 5, 12), (37, 5, 12), iron)
    b.box((11, 5, 12), (11, 5, 30), iron)
    b.box((11, 2, 30), (11, 5, 30), iron)
    b.box((11, 7, 12), (31, 7, 12), "iron_bars")
    b.box((35, 7, 12), (37, 7, 12), "iron_bars")
    b.box((11, 7, 13), (11, 7, 30), "iron_bars")
    b.box((5, 7, 30), (10, 7, 30), "iron_bars")
    for k in range(5):
        b.box((32, 2 + k, 17 - k), (34, 2 + k, 17 - k), "spruce_stairs[facing=north]")
        b.box((32, 1 + k, 17 - k), (34, 1 + k, 17 - k), "spruce_planks")
        for x in (31, 35):
            b.box((x, 2, 17 - k), (x, 2 + k, 17 - k), iron)
            b.put((x, 3 + k, 17 - k), "iron_bars")
    for x in (32, 33, 34):
        b.walk(
            "旧车间主梯" + str(x),
            (x, 2, 18),
            *((x, 3 + i, 17 - i) for i in range(5)),
            (x, 7, 12),
            (x, 7, 11),
        )
    for y in (2, 7):
        for x in (6, 18):
            book_wall(b, x, x + 10, y, 6, "dark_oak", 2)
        b.box((5, y, 9), (5, y + 1, 28), "bookshelf")
        b.box((5, y + 2, 9), (5, y + 2, 28), "spruce_slab")
    for z in (12, 19, 26):
        b.box((7, 2, z), (10, 3, z), "bookshelf")
        b.box((7, 4, z), (10, 4, z), "spruce_slab")
    for z in (16, 23, 28):
        b.box((7, 7, z), (9, 7, z), "dark_oak_slab[type=top]")
        b.put((8, 8, z), "lantern")
        b.put((8, 7, z - 1), "spruce_stairs[facing=north]")
    for x in (14, 28):
        for z in (22, 29):
            desk(b, x, 2, z, 5, "dark_oak")
    for x in (14, 27):
        b.box((x, 2, 14), (x, 4, 18), "bookshelf")
        b.box((x, 5, 14), (x, 5, 18), "dark_oak_slab")
    b.box((13, 2, 11), (29, 3, 11), "bookshelf")
    b.box((13, 4, 11), (29, 4, 11), "dark_oak_slab")
    for x in (18, 24):
        b.box((x, 2, 20), (x, 2, 24), "spruce_planks")
        b.put((x, 3, 22), "potted_fern")
    # Remnant stack, robust stone cap and brick rings.
    b.box((33, 2, 35), (37, 6, 39), "bricks")
    for y in (2, 6):
        b.box((33, y, 35), (37, y, 39), iron)
    b.shell((34, 7, 36), (36, 21, 38), "bricks", floor=False, ceiling=False)
    for y in (12, 18, 21):
        b.shell((34, y, 36), (36, y, 38), iron, floor=False, ceiling=False)
    b.shell((33, 22, 35), (37, 22, 39), "polished_blackstone_bricks", floor=False, ceiling=False)
    b.shell((34, 22, 36), (36, 22, 38), "polished_blackstone_bricks", floor=False, ceiling=False)
    b.shell((34, 23, 36), (36, 23, 38), "brick_slab", floor=False, ceiling=False)
    for x, z in ((5, 39), (12, 38), (38, 3)):
        b.box((x - 1, 1, z - 1), (x + 1, 1, z + 1), MOSS)
        tree(b, x, z, 5, "oak", "azalea", 3)
    b.box((5, 2, 41), (13, 2, 41), "spruce_stairs[facing=north]")
    for x in (15, 27, 31):
        bollard(b, x, 40, "polished_blackstone_wall")
        b.box((x, 2, 37), (x, 2, 38), LEAF)
    b.box((19, 9, 33), (23, 9, 33), "light_gray_stained_glass")
    # Collars pass through the new mezzanine. A guardrail must not replace a structural post.
    for z in (12, 19, 26):
        b.footings("车间柱脚" + str(z), *(((x, 0, z), (x, 2, z)) for x in axes[1:-1]))
        for x in axes[1:-1]:
            if z == 12 or x == 11:
                b.box((x, 5, z), (x, 7, z), iron)
    b.walk("夹层书架通道", *((x, 7, 9) for x in range(33, 6, -1)))
    b.walk("夹层阅览席背后", *((10, 7, z) for z in range(9, 30)))
    b.route("旧轨进馆", b.spawn, (21, 2, 36), (21, 2, 33), (21, 2, 23), (21, 2, 14))
    b.route(
        "上夹层",
        (21, 2, 23),
        (30, 2, 24),
        (33, 2, 18),
        (33, 7, 12),
        (33, 7, 9),
        (8, 7, 9),
        (7, 7, 25),
    )
    b.route("低架书墙", (21, 2, 23), (12, 2, 24), (6, 2, 24), (6, 2, 8), (22, 2, 8))
    b.walk("保留旧轨轴", *((21, 2, z) for z in range(44, 12, -1)))
    b.camera("旧厂街口", (20, 3.12, 44), (22, 7.2, 33), 91)
    b.camera("从高廊回望", (10, 8.12, 22), (23, 6.4, 26), 87)
    b.shot("cover", (75, 36, 81), (21, 4, 25), 60)
    b.shot("detail", (21, 3.12, 29), (18, 7.0, 16), 88)
    return b


def garden():
    b = base("折水 · 公共书廊", "grass_block", "polished_tuff")
    q = "smooth_quartz"
    qs = "smooth_quartz_slab"
    oak = "stripped_oak_log"
    U = "stripped_spruce_log"
    AX = "stripped_oak_log[axis=x]"
    AZ = "stripped_oak_log[axis=z]"
    shade = "dark_prismarine"
    sd = "dark_prismarine_slab"
    glass = "light_gray_stained_glass"
    # A through-arcade is a public path, not the library lobby.
    b.box((2, 1, 4), (40, 1, 41), "smooth_stone")
    b.box((4, 1, 5), (38, 1, 16), "oak_planks")
    b.box((3, 1, 38), (39, 1, 40), "birch_planks")
    b.box((2, 7, 35), (40, 7, 42), q)
    b.box((2, 8, 35), (40, 8, 42), sd)
    for z in (35, 42):
        b.box((2, 7, z), (40, 7, z), qs)
    for x in range(3, 40, 6):
        for z in (36, 41):
            b.box((x, 2, z), (x, 6, z), U)
            b.put((x, 2, z), "polished_tuff")
        b.box((x, 6, 35), (x, 6, 42), AZ)
    for x in range(6, 39, 6):
        lamp(b, x, 6, 39)
    # Lateral light slots and sheltered benches. Low wall excludes a view from the street.
    for a, cx in ((3, 9), (15, 39)):
        b.box((a, 2, 36), (cx, 5, 36), "calcite")
        b.box((a, 6, 36), (cx, 6, 36), AX)
        for x in range(a + 2, cx, 3):
            b.box((x, 3, 36), (x, 5, 36), "oak_fence")
    for x in (5, 18, 24, 30, 35):
        b.box((x - 1, 2, 37), (x + 1, 2, 37), "spruce_stairs[facing=north]")
    b.box((9, 6, 36), (15, 6, 36), D + "[axis=x]")
    b.box((10, 1, 30), (14, 1, 37), "oak_planks")
    b.box((10, 2, 32), (14, 5, 32), U)
    b.box((10, 6, 32), (14, 6, 32), "spruce_slab")
    b.box((11, 3, 33), (13, 4, 33), "oak_trapdoor[facing=south,open=true]")
    # Library wraps a court. A single pool and one off-centre tree hold the sight line.
    pond(b, 15, 18, 26, 31, "polished_tuff")
    for x in (13, 28):
        b.box((x, 1, 17), (x, 1, 32), "oak_planks")
    for z in (17, 32):
        b.box((15, 1, z), (26, 1, z), "smooth_quartz")
    for x in range(20, 26):
        for z in range(21, 27):
            if (x - 23) ** 2 + (z - 24) ** 2 < 7:
                b.put((x, 1, z), MOSS)
    tree(b, 23, 24, 7, "oak", "azalea", 4)
    for x, z in ((16, 20), (19, 30), (18, 29), (25, 27), (21, 19), (22, 20)):
        b.put((x, 2, z), "lily_pad")
    for x, z in ((21, 24), (24, 25), (22, 23)):
        b.put((x, 2, z), "mossy_cobblestone_slab")
    # Perimeter shelters. Roof over the threshold joins both paths without closing the lightwell.
    b.box((2, 7, 15), (12, 7, 36), q)
    b.box((2, 8, 18), (12, 8, 35), sd)
    b.box((29, 7, 15), (40, 7, 36), q)
    b.box((29, 8, 18), (40, 8, 35), sd)
    b.box((11, 7, 33), (30, 7, 35), q)
    b.box((11, 8, 33), (30, 8, 35), sd)
    for z in (17, 23, 29, 35):
        for x in (3, 11, 30, 39):
            b.box((x, 2, z), (x, 6, z), oak)
        for lo, hi in ((3, 11), (30, 39)):
            b.box((lo, 6, z), (hi, 6, z), AX)
    for x in (3, 39):
        b.box((x, 2, 17), (x, 5, 35), "calcite")
        for z in range(19, 35, 3):
            b.box((x, 3, z), (x, 5, z), glass)
    for x in (4, 38):
        for z in (18, 24, 30):
            b.box((x, 2, z), (x, 4, z + 3), "bookshelf")
            b.box((x, 5, z), (x, 5, z + 3), "spruce_slab")
    for z in (20, 26, 31):
        b.box((6, 2, z), (8, 2, z), "oak_slab[type=top]")
        b.put((7, 2, z + 1), "spruce_stairs[facing=south]")
        b.put((7, 3, z), "lantern")
        b.box((33, 2, z), (36, 2, z), "oak_slab[type=top]")
        b.put((34, 2, z - 1), "spruce_stairs[facing=north]")
        b.put((36, 3, z), "potted_fern")
        for x in (9, 32):
            b.box((x, 5, z), (x, 6, z), "chain")
            lamp(b, x, 4, z)
    # Rear hall, reading terrace, open stair over six risers.
    for x in (2, 12, 29, 40):
        b.box((x, 8, 18), (x, 8, 35), "dark_prismarine")
    for x in range(5, 39, 6):
        b.box((x, 8, 35), (x, 8, 42), "dark_prismarine")
    for z in (35, 42):
        b.box((2, 8, z), (40, 8, z), "dark_prismarine")
    b.box((3, 7, 4), (39, 7, 16), q)
    b.box((4, 7, 5), (38, 7, 15), "oak_planks")
    b.cut((6, 7, 7), (8, 7, 12))
    b.box((3, 7, 16), (39, 7, 16), AX)
    b.box((3, 8, 16), (39, 8, 16), "glass_pane")
    for x in (3, 39):
        b.box((x, 8, 4), (x, 8, 16), "glass_pane")
    b.box((4, 8, 4), (38, 8, 4), "glass_pane")
    for y in (2, 8):
        b.box((4, y, 5), (38, y + 4, 5), glass)
        b.box((4, y, 5), (4, y + 4, 14), "calcite")
        b.box((38, y, 5), (38, y + 4, 14), "calcite")
        for x in range(5, 38, 4):
            b.box((x, y, 5), (x, y + 4, 5), U)
        for x in (4, 38):
            for z in (7, 9, 11, 13):
                b.box((x, y + 1, z), (x, y + 3, z), glass)
        for x in (9, 15, 21, 27, 33):
            b.box((x, y, 14), (x, y + 4, 14), oak)
            b.box((x, y + 3, 15), (x, y + 4, 15), "oak_fence")
        b.box((4, y + 4, 14), (38, y + 4, 14), AX)
        for a, cx in ((5, 8), (10, 14), (22, 26), (28, 32), (34, 37)):
            b.box((a, y, 14), (cx, y + 3, 14), glass)
        for x in (12, 30):
            b.box((x - 1, y, 6), (x + 5, y + 2, 6), "bookshelf")
            b.box((x - 1, y + 3, 6), (x + 5, y + 3, 6), "dark_oak_slab")
        for x in (15, 26):
            desk(b, x, y, 10, 5, "spruce")
        for x in (12, 18, 24, 30):
            b.put((x, y + 4, 9), "chain")
            lamp(b, x, y + 3, 9)
        b.box((36, y, 8), (36, y + 2, 12), "bookshelf")
    for k in range(6):
        b.box((6, 2 + k, 12 - k), (8, 2 + k, 12 - k), "spruce_stairs[facing=north]")
        b.box((6, 1 + k, 12 - k), (8, 1 + k, 12 - k), "spruce_planks")
        for x in (5, 9):
            b.box((x, 2, 12 - k), (x, 2 + k, 12 - k), "stripped_spruce_log")
            b.put((x, 3 + k, 12 - k), "spruce_fence")
    b.box((5, 8, 7), (5, 8, 13), "spruce_fence")
    b.box((9, 8, 7), (9, 8, 13), "spruce_fence")
    b.box((6, 8, 13), (8, 8, 13), "spruce_fence")
    for x in (6, 7, 8):
        b.walk("楼梯" + str(x), (x, 2, 13), *((x, 3 + k, 12 - k) for k in range(6)), (x, 8, 6))
    # Upper perforated lid and a separate overhanging roof.
    b.box((3, 13, 4), (39, 13, 16), "birch_planks")
    for x in range(7, 37, 3):
        for z in (7, 11):
            b.cut((x, 13, z), (x, 13, z + 1))
    pitched_roof(b, (1, 16, 1), 41, [0, 0, 1, 1, 2, 2, 2, 3, 3, 4], shade, sd)
    for x in range(3, 40, 6):
        for z in (4, 10, 16):
            b.box((x, 14, z), (x, 15, z), U)
        b.box((x, 15, 2), (x, 15, 18), AZ)
        b.box((x, 16, 8), (x, 16, 12), AZ)
        b.put((x, 17, 10), AZ)
        for z in (4, 16):
            if x in (3, 39):
                b.box((x, 2, z), (x, 12, z), U)
    for z in (4, 16):
        b.box((3, 15, z), (39, 15, z), AX)
    for x in (3, 39):
        for z in range(6, 15, 2):
            b.box((x, 8, z), (x, 12, z), "spruce_fence")
    # Actual glass handrail at the front edge. Side roofs are screened from the reading deck.
    for x, z in ((13, 18), (28, 31), (13, 30), (28, 18)):
        bollard(b, x, z, "polished_tuff_wall")
    for x in (1, 41):
        for z in range(4, 40):
            if (z + 2 * x) % 10 not in (0, 1, 2):
                b.put((x, 2, z), LEAF)
    for x in (6, 36):
        b.box((x - 2, 1, 43), (x + 2, 1, 43), "moss_block")
        b.box((x - 2, 2, 43), (x + 2, 2, 43), LEAF)
    for z in (17, 23, 29, 35):
        b.footings("临池通廊" + str(z), *(((x, 0, z), (x, 6, z)) for x in (3, 11, 30, 39)))
    b.route(
        "雨廊折入水院",
        b.spawn,
        (18, 2, 44),
        (18, 2, 39),
        (12, 2, 39),
        (12, 2, 36),
        (12, 2, 34),
        (8, 2, 34),
        (9, 2, 31),
        (12, 2, 27),
        (12, 2, 16),
        (18, 2, 14),
        (19, 2, 10),
    )
    b.route(
        "东岸到临池坐席",
        (18, 2, 15),
        (29, 2, 15),
        (31, 2, 19),
        (32, 2, 27),
        (35, 2, 27),
        (32, 2, 34),
        (15, 2, 34),
    )
    b.route(
        "登楼回望",
        (18, 2, 14),
        (7, 2, 13),
        (7, 8, 6),
        (10, 8, 6),
        (10, 8, 12),
        (18, 8, 14),
        (18, 8, 15),
        (30, 8, 15),
    )
    b.walk("二层整条临水阳台", *((x, 8, 15) for x in range(5, 38)))
    b.walk("整条街的五脚基", *((x, 2, 39) for x in range(43)))
    b.walk("东侧连续雨廊", *((31, 2, z) for z in range(34, 15, -1)))
    b.camera("折入树庭", (13, 3.12, 29), (25, 6, 19), 86)
    b.camera("二楼望回街口", (16, 9.12, 15), (17, 4, 30), 84)
    b.camera("公共廊下", (4, 3.12, 39), (35, 4, 39), 83)
    b.shot("cover", (63, 41, 78), (21, 3.5, 25), 62)
    b.shot("detail", (16, 3.12, 33), (22, 7, 17), 87)
    return b


LAYOUT = (
    (hall, 3, 2, 0, "听雨", "deepslate_tiles"),
    (mill, 63, 2, 0, "北窗", "bricks"),
    (breeze, 3, 65, 2, "风廊", "orange_terracotta"),
    (garden, 63, 65, 2, "折水", "dark_prismarine"),
)


def campus():
    """A new creative world. Four modules are independently oriented and audited again as a whole."""
    import numpy as np
    from architect import audit, rotate

    b = Build((109, 24, 114), "四馆建筑研习场", spawn=(54, 2, 56), yaw=180.0)
    b.box((0, 0, 0), (108, 0, 113), "stone")
    b.box((0, 1, 0), (108, 1, 113), "grass_block")
    # A cross of public paths. Each shade is a guide to one local material.
    b.box((0, 1, 49), (108, 1, 64), "andesite")
    b.box((49, 1, 0), (59, 1, 113), "andesite")
    b.box((51, 1, 0), (57, 1, 113), P)
    b.box((0, 1, 53), (108, 1, 60), P)
    for z in (51, 62):
        b.box((0, 1, z), (108, 1, z), "stone_bricks")
    for x in (50, 58):
        b.box((x, 1, 0), (x, 1, 113), "stone_bricks")
    for x in range(109):
        for z in range(49, 65):
            # A light stone compass, with a longer north marker.
            d = abs(x - 54) + abs(z - 56)
            if d == 6:
                b.put((x, 1, z), "smooth_quartz")
            elif d < 6 and (x == 54 or z == 56):
                b.put((x, 1, z), "smooth_stone")
            elif d < 6 and min(abs(x - 54), abs(z - 56)) == 1:
                b.put((x, 1, z), "polished_diorite")
    for x, z in ((54, 49), (53, 50), (54, 50), (55, 50), (54, 51), (54, 52)):
        b.put((x, 1, z), "waxed_cut_copper")
    b.put((54, 1, 56), "sea_lantern")
    for x in (3, 15, 33, 45, 63, 75, 93, 105):
        for z in (50, 63):
            bollard(b, x, z, "polished_tuff_wall")
    for x in (8, 39, 69, 100):
        for z, side in ((50, "north"), (63, "south")):
            b.box((x - 3, 1, z - 1), (x + 3, 1, z + 1), "polished_tuff")
            b.box((x - 2, 2, z), (x + 2, 2, z), "spruce_stairs[facing=" + side + "]")
            for j in (-3, 3):
                b.put((x + j, 2, z), "polished_tuff")
                b.put((x + j, 3, z), "potted_fern")
    for i, z in enumerate((6, 17, 28, 39, 74, 85, 96, 107)):
        for x in (47, 61):
            b.box((x - 1, 1, z - 3), (x + 1, 1, z + 3), "moss_block")
            b.box((x, 2, z), (x, 7, z), "oak_log")
            for u in range(-1, 2):
                for v in range(-2, 3):
                    top = 11 - abs(u) - abs(v) + i % 2
                    b.box(
                        (x + u, 6 + (abs(v) == 2) + (abs(u) == 1 and abs(v) > 0), z + v),
                        (x + u, max(top, 8), z + v),
                        "oak_leaves[persistent=true]",
                    )
            for j in (-3, 3):
                b.box((x - 1, 2, z + j), (x + 1, 2, z + j), LEAF)
            b.put((x, 2, z + 2), "shroomlight")
            b.put((x, 2, z - 2), "shroomlight")
        for x in (50, 58):
            bollard(b, x, z, "polished_tuff_wall")
    for fn, ox, oz, turn, tag, guide in LAYOUT:
        unit = fn()
        r = audit(unit)
        assert not (r["errors"] or r["warnings"]), (tag, r["errors"], r["warnings"])
        assert unit.size == (43, 24, 47) and turn in (0, 2)
        f = b.frame((ox + (42 if turn else 0), 0, oz + (46 if turn else 0)), turn)
        lut = np.array([b.index(rotate(state, turn)) for state in unit.palette], dtype=np.uint16)
        b.data[:, oz : oz + 47, ox : ox + 43] = lut[np.rot90(unit.data, k=turn, axes=(1, 2))]
        b.colors.update(unit.colors)
        for label, points, jumps in unit.routes:
            f.route(tag + "·" + label, *points, jumps=jumps)
        for label, points in unit.walks:
            f.walk(tag + "·" + label, *points)
        for label, pairs in unit.supports:
            f.footings(tag + "·" + label, *pairs)
        tx, ty, tz = f.point(unit.spawn)
        lane = 58 if turn else 55
        b.box((tx - 3, 1, 58 if turn else 49), (tx + 3, 1, 64 if turn else 55), "smooth_stone")
        for dx in (-2, 2):
            b.box((tx + dx, 1, 58 if turn else 49), (tx + dx, 1, 64 if turn else 55), guide)
        b.put((tx, 1, lane), guide)
        b.route("入馆·" + tag, b.spawn, (tx, 2, 56), (tx, ty, tz))
        b.walk(
            "引道·" + tag,
            *((tx, 2, k) for k in range(56, tz + (1 if turn else -1), 1 if turn else -1)),
        )
    b.walk("东西街", *((x, 2, 56) for x in range(109)))
    b.walk("南北街", *((54, 2, z) for z in range(114)))
    b.shot("cover", (148, 126, 211), (54, -3, 65), 56)
    b.shot("detail", (54, 3.12, 56), (23, 7, 34), 84)
    b.camera("北向看厂房与院堂", (54, 3.12, 56), (54, 7, 22), 105)
    b.camera("南向看风廊与水院", (54, 3.12, 56), (54, 7, 90), 105)
    return b


def design():
    """Default for build.py. Call hall/breeze/mill/garden from a wrapper to export a single plot."""
    return campus()
