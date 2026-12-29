"""麦渡关 · grain cart, guardroom and two climbable towers. Original vanilla exercise."""

from architect import Build, canonical
from architect.sections import dogleg_stair, pitched_roof, portal

S = "stone_bricks"
P = "polished_andesite"
B = "tuff_bricks"
L = "stripped_spruce_log"
LX = L + "[axis=x]"
LZ = L + "[axis=z]"
D = "stripped_dark_oak_log"
DX = D + "[axis=x]"
DZ = D + "[axis=z]"
SL = "deepslate_tile_slab"
T = "deepslate_tiles"
C = "waxed_weathered_cut_copper"
CS = C + "_slab"
G = "yellow_stained_glass_pane"
H = "lantern[hanging=true]"


def bole(b, x, z, h=6):
    b.box((x, 2, z), (x, 1 + h, z), "oak_log")
    for a, c, y in [(-1, 0, h + 1), (1, 1, h), (0, -1, h + 1), (0, 0, h + 3)]:
        b.line((x, h - 2, z), (x + a, y, z + c), "oak_log")
        for i in range(-2, 3):
            for j in range(-2, 3):
                for k in range(-2, 3):
                    pt = x + a + i, y + j, z + c + k
                    if (
                        i * i + j * j * 2 + k * k <= 6 + (i * 3 + j * 7 + x + k) % 3
                        and 0 <= pt[0] < 47
                        and 0 <= pt[2] < 51
                        and b.get(pt) == canonical("air")
                    ):
                        b.put(pt, "oak_leaves[persistent=true]")


def landscape(b):
    b.box((0, 0, 0), (46, 0, 50), "stone")
    b.box((0, 1, 0), (46, 1, 50), "grass_block")
    b.box((7, 1, 3), (39, 1, 35), "packed_mud")
    b.box((18, 1, 46), (28, 1, 50), "coarse_dirt")
    b.box((9, 1, 20), (37, 1, 22), "andesite")
    b.box((10, 1, 21), (36, 1, 21), P)
    b.box((0, 1, 38), (46, 1, 45), B)
    b.box((1, 0, 39), (45, 0, 44), "dark_prismarine")
    b.box((1, 1, 39), (45, 1, 44), "water")
    b.box((20, 1, 37), (26, 1, 46), "spruce_planks")
    b.box((21, 1, 0), (25, 1, 37), "andesite")
    b.box((22, 1, 0), (24, 1, 50), P)
    b.box((22, 1, 38), (24, 1, 45), "stripped_spruce_log[axis=x]")
    for x in (20, 26):
        b.box((x, 2, 38), (x, 2, 45), "dark_oak_fence")
        for z in (38, 45):
            b.box((x, 1, z), (x, 3, z), D)
            b.put((x, 4, z), "lantern")
    for x, z in ((2, 9), (43, 7), (2, 22), (44, 27), (7, 48), (41, 47)):
        bole(b, x, z, 5 + x % 3)
    for i in range(46):
        for z in (37, 46):
            if 16 <= i <= 30:
                continue
            if i % 7 == 1:
                b.put((i, 2, z), "flowering_azalea")
            elif i % 5 == 0:
                b.put((i, 2, z), "azalea")
    for x in (6, 9, 14, 29, 37, 40):
        b.put((x, 2, 44 if x % 2 else 39), "lily_pad")


def walls(b):
    # One protected path, lifted five blocks. Corners share a full landing.
    for x, z, w, d in ((6, 3, 35, 3), (6, 5, 3, 27), (38, 5, 3, 21)):
        b.box((x, 2, z), (x + w - 1, 5, z + d - 1), S)
        b.box((x, 6, z), (x + w - 1, 6, z + d - 1), P)
        b.box((x, 2, z), (x + w - 1, 2, z + d - 1), B)
    b.box((6, 7, 3), (40, 7, 3), S)
    b.box((8, 7, 5), (38, 7, 5), "stone_brick_wall")
    for x in range(6, 41, 2):
        b.put((x, 8, 3), S)
    for x, inner, end in ((6, 8, 27), (40, 38, 24)):
        b.box((x, 7, 4), (x, 7, end), S)
        b.box((inner, 7, 5), (inner, 7, end), "stone_brick_wall")
        for z in range(5, end + 1, 2):
            b.put((x, 8, z), S)
        for z in range(6, end, 6):
            q = 5 if x == 6 else 41
            b.box((q, 1, z), (q, 5, z), B)
            b.put((q, 6, z), "polished_tuff_slab")
    for x in (6, 40):
        for z in (3,):
            b.box((x - 1, 1, z - 1), (x + 1, 6, z + 1), B)
            b.box((x, 7, z), (x, 8, z), P)
            b.put((x, 9, z), "lantern")
    b.cut((22, 2, 3), (24, 4, 5))
    for x in (21, 25):
        b.put((x, 4, 3), "stone_brick_stairs[facing=south,half=top]")
    b.walk("北墙过门顶", *((x, 7, 4) for x in range(7, 40)))
    b.walk("田边回廊", *((x, 2, 21) for x in range(11, 34)))


def gate(b):
    # Local +z leads in from the bridge. The two flights through the rectangular tower
    # are separate from the short stair that serves the gate.
    p = b.frame((30, 1, 36), turn=2)
    p.box((0, 1, 0), (14, 9, 8), S)
    p.cut((6, 1, 0), (8, 4, 8))
    for x in (1, 10):
        p.cut((x, 1, 1), (x + 3, 4, 7))
    p.cut((1, 6, 1), (13, 8, 7))
    p.box((0, 5, 0), (14, 5, 8), P)
    p.box((0, 9, 0), (14, 9, 8), LX)
    for z in (0, 8):
        portal(p, (7, 1, z), 1, 2, 2, B, kind="pointed", carve=False)
        p.put((7, 5, z), P)
        for x in (2, 12):
            p.box((x, 2, z), (x, 3, z), "iron_bars")
        for x in (2, 4, 6, 8, 10, 12):
            p.box((x, 6, z), (x, 7, z), G)
            p.put((x, 8, z), DX)
    for x in (5, 9):
        p.cut((x, 1, 4), (x, 3, 5))
        p.box((x, 1, 0), (x, 4, 0), B)
    p.cut((12, 1, 8), (13, 3, 8))
    for x in (0, 14):
        p.cut((x, 6, 1), (x, 8, 2))
    # Exposed timber gallery with corbels over the road.
    for x in (0, 1, 5, 9, 13, 14):
        p.box((x, 6, -1), (x, 8, -1), D)
        p.put((x, 4, -1), "dark_oak_stairs[facing=south,half=top]")
    for y in (5, 8):
        p.box((0, y, -1), (14, y, -1), DX)
    for x in (3, 7, 11):
        p.put((x, 7, -1), H)
    p.box((1, 1, 3), (1, 1, 6), "spruce_stairs[facing=west]")
    p.box((12, 1, 1), (13, 1, 2), "hay_block")
    p.box((2, 6, 5), (7, 6, 5), "spruce_planks")
    p.box((2, 6, 6), (7, 6, 6), "dark_oak_stairs[facing=south]")
    p.put((4, 7, 5), "lantern")
    p.put((11, 8, 5), H)
    p.put((2, 4, 4), H)
    p.put((12, 4, 2), H)
    for x in (12, 13):
        p.cut((x, 5, 3), (x, 5, 7))
        for i in range(5):
            p.put((x, i + 1, 7 - i), "stone_brick_stairs[facing=north]")
        pts = [(x, 1, 8)] + [(x, i + 2, 7 - i) for i in range(5)] + [(x, 6, 2)]
        p.walk("门房直梯上" + str(x), *pts)
        p.walk("门房直梯下" + str(x), *reversed(pts))
    p.box((11, 6, 3), (11, 6, 7), "spruce_fence")
    p.walk("门道上的东西横廊", *((x, 6, 2) for x in range(15)))
    pitched_roof(p, (-1, 9, -2), 17, [0, 1, 3, 5, 7, 9, 11], T, SL, hip=3, gable="white_terracotta")
    p.box((2, 14, 4), (12, 14, 4), "deepslate_bricks")
    for x in (2, 12):
        p.put((x, 15, 4), "deepslate_brick_wall")
    p.footings("四角门墩", *(((x, 0, z), (x, 4, z)) for x in (0, 14) for z in (0, 8)))


def floors(b, x, z, a, c, roof, well_x, well_z, w, d):
    """Keep the vertical circulation open; rim each floor before stacking the flights."""
    for y in range(6, roof + 1, 5):
        b.box((x, y, z), (a, y, c), "spruce_planks")
        b.cut((well_x, y, well_z), (well_x + w - 1, y, well_z + d - 1))
    for y in range(1, roof, 5):
        dogleg_stair(
            b,
            (well_x, y, well_z),
            5,
            "spruce_stairs",
            "spruce_planks",
            width=w // 2,
            landing=(d - 3) // 2,
            name=("东" if w == 5 else "西") + str(y),
        )
    for i in (well_x - 1, well_x + w):
        b.box((i, 2, well_z + (d - 3) // 2), (i, roof + 1, well_z + d - 1), LZ)
    b.box((well_x, 2, well_z + d), (well_x + w - 1, roof + 1, well_z + d), LX)
    b.box(
        (well_x, roof + 1, well_z + (d - 3) // 2),
        (well_x + w // 2, roof + 1, well_z + (d - 3) // 2),
        "spruce_fence",
    )


def high_tower(b):
    b.box((31, 2, 25), (41, 20, 36), S)
    b.cut((32, 2, 26), (40, 19, 35))
    for y in (2, 6, 11, 16, 20):
        for z in (25, 36):
            b.box((31, y, z), (41, y, z), B)
        for x in (31, 41):
            b.box((x, y, 25), (x, y, 36), B)
    for x in (31, 41):
        for z in (25, 36):
            b.box((x, 2, z), (x, 19, z), P)
        for y in (3, 8, 13):
            for z in (27, 31, 34):
                b.box((x, y, z), (x, y + 1, z), "iron_bars")
        for z in (27, 30, 33):
            b.cut((x, 18, z), (x, 19, z + 1))
    for z in (25, 36):
        for y in (3, 8, 13):
            for x in (33, 36, 39):
                b.box((x, y, z), (x, y + 1, z), G)
        for x in (33, 36, 39):
            b.cut((x, 18, z), (x + 1, 19, z))
    floors(b, 32, 26, 40, 35, 16, 34, 27, 5, 7)
    b.cut((34, 2, 25), (35, 4, 25))
    b.cut((31, 7, 34), (31, 9, 35))
    b.cut((39, 7, 25), (39, 9, 25))
    for y in (5, 10, 15, 19):
        for x in (32, 40):
            b.put((x, y, 28), H)
            b.put((x, y, 34), H)
    for z in (24, 37):
        for x in (31, 33, 36, 39, 41):
            b.put((x, 20, z), B)
    for x in (30, 42):
        for z in (26, 30, 34, 36):
            b.put((x, 20, z), B)
    pitched_roof(b, (30, 21, 24), 13, [0, 1, 3, 5, 7, 9, 11], C, CS, hip=6)
    b.box((36, 26, 30), (36, 26, 31), C)
    b.box((36, 27, 30), (36, 30, 30), "dark_oak_fence")
    b.box((37, 29, 30), (39, 30, 30), "red_wool")
    b.put((40, 30, 30), "red_wool")
    b.put((39, 29, 30), "orange_wool")
    b.footings("东塔角石", *(((x, 1, z), (x, 16, z)) for x in (31, 41) for z in (25, 36)))
    b.route(
        "登东塔看桥",
        (34, 2, 24),
        (34, 2, 27),
        (37, 7, 27),
        (37, 12, 27),
        (37, 17, 27),
        (36, 17, 35),
    )
    b.route(
        "东塔接墙道", (30, 7, 34), (32, 7, 34), (32, 7, 26), (39, 7, 26), (39, 7, 24), (39, 7, 4)
    )


def turret(b):
    # The hollow central chamber is square below a round upper rim.
    b.drum((10, 2, 32), 5, 14, S)
    for y in (2, 6, 11, 15):
        b.drum((10, y, 32), 5, 1, B)
    b.cut((7, 2, 29), (13, 14, 35))
    for y in (3, 8, 13):
        b.box((5, y, 32), (6, y + 1, 32), "iron_bars")
        b.box((10, y, 36), (10, y + 1, 37), G)
    b.cut((9, 2, 27), (10, 4, 28))
    b.cut((7, 7, 27), (7, 9, 28))
    b.box((14, 2, 34), (15, 6, 35), S)
    b.box((14, 10, 34), (15, 12, 35), S)
    b.cut((14, 7, 34), (15, 9, 35))
    floors(b, 7, 29, 13, 35, 11, 9, 30, 3, 5)
    b.cut((9, 13, 27), (11, 14, 28))
    b.cut((9, 13, 36), (11, 14, 37))
    for y in (5, 10, 14):
        b.put((7, y, 30), H)
        b.put((13, y, 30), H)
    for i, r in enumerate([6, 5, 5, 4, 3, 2, 2, 1]):
        b.drum((10, 16 + i, 32), r, 1, C if i else T, wall=2 if r > 1 else None)
    b.put((10, 24, 32), "dark_oak_fence")
    b.put((10, 25, 32), "dark_oak_fence")
    b.route("西楼至北墙", (9, 2, 26), (9, 2, 30), (11, 7, 30), (7, 7, 29), (7, 7, 26), (7, 7, 4))
    b.route(
        "西塔听钟", (15, 7, 34), (13, 7, 34), (13, 7, 29), (9, 7, 30), (11, 12, 30), (10, 12, 29)
    )


def barn(b):
    p = b.frame((16, 1, 6))
    p.box((0, 0, 0), (14, 3, 10), "oak_planks")
    p.cut((1, 1, 1), (13, 3, 9))
    for z in (0, 10):
        for x in (0, 3, 5, 9, 11, 14):
            p.box((x, 1, z), (x, 3, z), L)
        p.cut((6, 1, z), (8, 3, z))
        for x in (1, 12):
            p.box((x, 2, z), (x + 1, 2, z), "spruce_fence")
    for x in (0, 14):
        for z in (3, 7):
            p.box((x, 1, z), (x, 3, z), L)
        p.cut((x, 1, 5), (x, 2, 5))
    # The thatch study uses pale wood, with a thin layer under each higher ring.
    for x in range(15):
        for z in range(11):
            e = min(x, 14 - x, z, 10 - z)
            p.box((x, max(4, 3 + e), z), (x, 4 + e, z), "stripped_birch_log[axis=x]")
    p.cut((6, 4, 10), (8, 4, 10))
    p.box((5, 5, 10), (9, 5, 10), LX)
    for x in (5, 9):
        p.put((x, 4, 10), L)
        for z in (3, 7):
            p.box((x, 1, z), (x, 5, z), L)
        p.box((x, 6, 3), (x, 6, 7), LZ)
    for z in (3, 7):
        p.box((5, 6, z), (9, 6, z), LX)
        p.put((7, 5, z), H)
    p.footings("谷仓架柱", *(((x, 0, z), (x, 6, z)) for x in (5, 9) for z in (3, 7)))
    for x, z, v in (
        (4, 6, "composter"),
        (4, 4, "hay_block"),
        (10, 4, "crafting_table"),
        (10, 6, L),
    ):
        p.put((x, 1, z), v)
    for x in (2, 12):
        for z in (2, 3, 7, 8):
            p.put((x, 1, z), "hay_block")
        p.put((x, 2, 8), "hay_block")
    ring = [(x, 1, 9) for x in range(7, 14)] + [(13, 1, z) for z in range(8, 0, -1)]
    ring += [(x, 1, 1) for x in range(12, 0, -1)] + [(1, 1, z) for z in range(2, 10)]
    ring += [(x, 1, 9) for x in range(2, 8)]
    p.walk("打谷间环道", *ring)
    p.route("交工具再取麦", (7, 1, 10), (9, 1, 6), (5, 1, 6), (5, 1, 4), (9, 1, 4), (7, 1, 0))
    for x in (9, 31):
        b.box((x, 1, 6), (x + 6, 1, 16), "spruce_planks")
        b.box((x + 1, 1, 7), (x + 5, 1, 15), "farmland[moisture=7]")
        b.box((x + 1, 2, 7), (x + 5, 2, 15), "wheat[age=7]")
        for z in (9, 13):
            b.put((x + 3, 1, z), "water")
            b.put((x + 3, 2, z), "lily_pad")
        for i in range(7):
            b.put((x + i, 1, 11), "spruce_planks")
            b.cut((x + i, 2, 11), (x + i, 2, 11))
    b.walk("田埂进仓", *((x, 2, 11) for x in range(9, 38)))


def court(b):
    # Shaded dip well just off the cart track.
    b.box((12, 2, 23), (16, 2, 26), B)
    b.box((13, 2, 24), (15, 2, 25), "water")
    for x in (12, 16):
        b.box((x, 3, 24), (x, 5, 24), L)
    b.box((12, 6, 24), (16, 6, 24), LX)
    b.put((14, 5, 24), "chain")
    b.put((14, 4, 24), "chain")
    pitched_roof(b, (11, 6, 22), 7, [0, 1, 3], T, SL, hip=1)
    for x in (28, 31):
        for z in (17, 19):
            b.put((x, 2, z), "dark_oak_log[axis=x]")
    b.box((28, 3, 17), (31, 3, 19), "spruce_planks")
    b.box((29, 4, 17), (31, 4, 19), "hay_block")
    b.box((30, 5, 18), (31, 5, 18), "hay_block")
    b.box((26, 2, 18), (28, 2, 18), "spruce_fence")
    for x in (10, 36):
        b.box((x, 2, 17), (x, 3, 17), D)
        b.put((x, 4, 17), "lantern")
    bole(b, 35, 19, 5)
    b.walk("过桥穿两门", *((23, 2, z) for z in range(50, -1, -1)))
    b.route("粮车沿北墙交货", (23, 2, 48), (23, 2, 28), (23, 2, 16), (23, 2, 10), (23, 2, 1))
    b.route("取水回到谷仓", (23, 2, 21), (14, 2, 22), (23, 2, 16), (25, 2, 10))
    b.route(
        "从桥到上一层再接东西两塔",
        (23, 2, 46),
        (23, 2, 26),
        (18, 2, 27),
        (18, 7, 34),
        (14, 7, 34),
        (32, 7, 34),
    )
    b.route("巡守回路", (23, 7, 34), (15, 7, 34), (7, 7, 4), (39, 7, 4), (32, 7, 34), (23, 7, 34))


def masonry(b):
    b.cut((32, 18, 25), (35, 19, 25))
    b.cut((33, 17, 25), (34, 17, 25))
    b.box((31, 16, 22), (37, 16, 24), B)
    b.box((31, 17, 22), (36, 17, 22), "dark_oak_fence")
    b.put((37, 17, 22), "stone_brick_wall")
    for x in (31, 37):
        b.box((x, 17, 23), (x, 17, 24), "dark_oak_fence")
        if x == 37:
            b.put((x, 18, 22), "lantern")
    for x in (32, 34, 36):
        b.box((x, 15, 23), (x, 15, 24), DZ)
        b.put((x, 14, 24), "dark_oak_stairs[facing=south,half=top]")
    b.route("北向挑台看田地", (34, 17, 26), (34, 17, 24), (33, 17, 23))
    # Shallow rebates and deep sills keep the towers readable at ground level.
    for x in (31, 41):
        q = 30 if x == 31 else 42
        for z in (25, 36):
            for y in (3, 5, 8, 10, 13, 15):
                b.put((x, y, z), "chiseled_stone_bricks")
            if q == 42:
                b.box((q, 1, z), (q, 5, z), B)
                b.put((q, 6, z), "tuff_brick_stairs[facing=west]")
            if z == 36:
                b.box((x, 2, 37), (x, 6, 37), B)
                b.put((x, 7, 37), "tuff_brick_stairs[facing=north]")
                b.box((x, 8, 37), (x, 16, 37), "stone_brick_wall")
    for z in (24, 37):
        for x in (33, 36, 39):
            for h in (7, 12):
                if x == 39 and z == 24 and h == 7:
                    continue
                b.put((x, h, z), "polished_andesite_slab[type=top]")
                b.put(
                    (x, h + 3, z),
                    "tuff_brick_stairs[facing=" + ("north" if z == 37 else "south") + ",half=top]",
                )
    for z in (27, 31, 34):
        for h in (2, 7, 12):
            b.put((42, h, z), "polished_andesite_slab[type=top]")
            b.put((42, h + 3, z), "tuff_brick_stairs[facing=west,half=top]")
    for x in (34, 38):
        b.box((x, 16, 37), (x, 16, 37), DX)
        b.box((x, 11, 37), (x, 15, 37), "red_wool")
        b.put((x, 12, 37), "yellow_terracotta")
    for z in (31, 32, 33):
        b.put((42, 17, z), DX)
    for x in (7, 13):
        for y in (3, 8):
            b.box((x, y, 35), (x, y + 1, 36), "iron_bars")
            b.put((x, y - 1, 37), "polished_andesite_slab[type=top]")
        b.box((x, 1, 37), (x, 2, 37), B)
    for x in (9, 10, 11):
        b.put((x, 12, 38), "polished_andesite_slab[type=top]")
    for x in (16, 20, 26, 30):
        b.box((x, 2, 37), (x, 4, 37), B)
        b.put((x, 5, 37), "spruce_stairs[facing=north,half=top]")
        b.put((x, 6, 37), DX)
        b.put((x, 10, 37), DX)
    for x in (18, 28):
        b.put((x, 2, 36), B)
        b.put((x, 3, 37), "polished_andesite_slab[type=top]")
    for x in (20, 26):
        b.put((x, 1, 37), B)
        b.put((x, 4, 37), "chiseled_stone_bricks")
    for x, z in ((3, 16), (42, 18), (5, 11), (45, 10), (11, 46), (36, 48)):
        for i in range(3):
            if b.get((x, 2, z + i)) == canonical("air"):
                b.put((x, 2, z + i), "flowering_azalea" if i == 0 else "azalea")
    for x in (9, 13):
        for y in (7, 12):
            b.put((x, y, 37), B)
    for x in (8, 12):
        b.put((x, 15, 37), DZ)
    for x in (4, 42):
        for z in (12, 14, 15, 21):
            b.put((x, 2, z), "moss_block")
    for z in (14, 15):
        b.put((43, 2, z), "azalea")
    for x, z, h in (
        (12, 48, 2),
        (13, 48, 1),
        (12, 49, 1),
        (15, 46, 1),
        (30, 49, 1),
        (31, 49, 2),
        (32, 49, 1),
        (31, 48, 1),
    ):
        b.box((x, 2, z), (x, 1 + h, z), "hay_block")
    # A woven runner between the two stairs leaves the walkway under the cross-beam free.
    b.box((21, 7, 33), (28, 7, 33), "red_carpet")
    for x in (21, 25):
        b.put((x, 7, 33), "yellow_carpet")
    for x in (22, 26):
        b.put((x, 9, 31), H)


def design():
    b = Build((47, 32, 51), "麦渡关", spawn=(23, 2, 49), yaw=180)
    b.colors.update(
        {
            "stone_bricks": "989899",
            "polished_andesite": "878c8d",
            "tuff_bricks": "5b635f",
            "andesite": "888888",
            "chiseled_stone_bricks": "929290",
            "waxed_weathered_cut_copper": "538d81",
            "waxed_weathered_cut_copper_slab": "538d81",
            "deepslate_tiles": "313039",
            "deepslate_tile_slab": "313039",
            "deepslate_bricks": "393a43",
            "stripped_spruce_log": "805d39",
            "stripped_dark_oak_log": "563a25",
            "stripped_birch_log": "c8af77",
            "packed_mud": "a28567",
            "oak_leaves": "5b7d38",
            "grass_block": "879b52",
            "wheat": "d2b65e",
            "hay_block": "caa335",
            "oak_planks": "ad8756",
        }
    )
    landscape(b)
    walls(b)
    barn(b)
    gate(b)
    high_tower(b)
    turret(b)
    court(b)
    masonry(b)
    b.camera("踏上木桥", (23, 3.12, 49), (23, 8.5, 32), 92)
    b.camera("院中望谷仓", (21, 3.12, 27), (23, 4.6, 13), 93)
    b.camera("东塔回望场院", (31.52, 18.12, 23.45), (14, 9.5, 20), 102)
    b.camera("门楼里的横廊", (29, 8.12, 34), (16, 8.0, 32), 88)
    b.shot("cover", (56, 34, 101), (22, 8.3, 25), 64, left_right=((5, 8, 32), (41, 14, 36)))
    return b
