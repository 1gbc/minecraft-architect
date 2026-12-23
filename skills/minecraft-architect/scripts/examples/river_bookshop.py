"""Example of floor openings, repeatable bays and a verified multi-level route."""

from architect import Build, block, weather

TIMBER = "stripped_dark_oak_log"
WALL = "smooth_sandstone"
PANE = "glass_pane"
FLOOR = "oak_planks"


def design():
    b = Build((43, 25, 39), "观澜书屋 · 河岸店", spawn=(20, 3, 37))
    b.colors.update(
        smooth_sandstone="f7dfb0", bookshelf="b87e43", glass_pane="9fd5d8", polished_andesite="a5a5a7"
    )
    b.box((0, 0, 0), (42, 1, 38), "stone_bricks")
    b.box((1, 1, 1), (41, 1, 9), "water")
    b.box((0, 2, 10), (42, 2, 38), "grass_block")
    b.box((0, 2, 31), (42, 2, 38), "polished_andesite")
    b.box((0, 2, 10), (42, 2, 12), "stone_bricks")
    b.box((8, 2, 13), (33, 2, 29), FLOOR)
    b.shell((8, 3, 13), (33, 13, 29), WALL, floor=False, ceiling=False)
    b.box((8, 8, 13), (33, 8, 29), FLOOR)
    b.box((8, 14, 13), (33, 14, 29), "spruce_planks")
    for z in (13, 29):
        for y in (8, 14):
            b.box((8, y, z), (33, y, z), block(TIMBER, axis="x"))
        for x in (8, 13, 18, 23, 28, 33):
            b.box((x, 3, z), (x, 14, z), TIMBER)
        for x in (9, 14, 24, 29):
            b.box((x, 4, z), (x + 3, 6, z), PANE)
            b.box((x, 10, z), (x + 3, 12, z), PANE)
        for x in (19, 22):
            b.box((x, 3, z), (x, 7, z), "spruce_planks")
            b.box((x, 9, z), (x, 13, z), "spruce_planks")
        b.box((20, 3, z), (21, 6, z), PANE)
        b.box((20, 9, z), (21, 12, z), PANE)
    for x in (8, 33):
        for y in (8, 14):
            b.box((x, y, 13), (x, y, 29), block(TIMBER, axis="z"))
        for z in (17, 21, 25):
            b.box((x, 3, z), (x, 14, z), TIMBER)
        for z in (14, 18, 22, 26):
            for y in (4, 10):
                b.box((x, y, z), (x, y + 2, z + 2), PANE)
        for i in range(8):
            b.box((x, 15 + i, 13 + i), (x, 15 + i, 29 - i), WALL)
        b.box((x, 15, 20), (x, 18, 22), PANE)
    for i in range(10):
        for z, face in ((11 + i, "south"), (31 - i, "north")):
            y = 14 + i
            b.box((6, y, z), (35, y, z), block("deepslate_tile_stairs", facing=face))
            b.box((6, y - 1, z), (35, y - 1, z), "deepslate_tiles")
    b.box((6, 23, 21), (35, 23, 21), "deepslate_tiles")
    b.box((6, 24, 21), (35, 24, 21), "deepslate_tile_slab")
    for z, y, face in ((29, 3, "north"), (13, 9, "south")):
        for x, hinge in ((20, "left"), (21, "right")):
            b.door(
                (x, y, z),
                "birch_door",
                facing=face,
                hinge=hinge if face == "north" else ("right" if hinge == "left" else "left"),
            )
    b.box((12, 8, 8), (29, 8, 12), "spruce_planks")
    b.box((12, 9, 8), (29, 9, 8), "dark_oak_fence")
    for x in (12, 29):
        b.box((x, 9, 8), (x, 9, 12), "dark_oak_fence")
        b.box((x, 1, 8), (x, 8, 8), "spruce_log")
    b.cut((28, 8, 19), (30, 8, 24))
    for i in range(6):
        b.box((28, 3 + i, 24 - i), (30, 3 + i, 24 - i), "spruce_stairs[facing=north]")
        if i:
            b.box((28, 3, 24 - i), (30, 2 + i, 24 - i), "spruce_planks")
    for x in (11, 15):
        for z in (15, 22):
            b.box((x, 3, z), (x, 5, z + 3), "bookshelf")
    details(b)
    finishes(b)
    b.route("街道到书架", (20, 3, 37), (20, 3, 29), (20, 3, 26), (16, 3, 24))
    b.route(
        "大门到临河露台",
        (20, 3, 29),
        (29, 3, 25),
        (29, 4, 24),
        (29, 7, 21),
        (29, 9, 19),
        (29, 9, 18),
        (20, 9, 13),
        (20, 9, 10),
    )
    b.camera("一层书厅", (20, 4.12, 27), (15, 4.5, 19), 94)
    b.camera("二层往露台", (21, 10.12, 22), (20, 10.4, 12), 85)
    # Preserve the street approach and the three specific stair lanes even
    # when the route search can go around a bad step on a neighboring lane.
    b.walk("正门门槛", *((20, 3, z) for z in range(37, 25, -1)))
    for x in (28, 29, 30):
        b.walk(f"楼梯 x={x}", *((x, 3 + i, 25 - i) for i in range(7)), (x, 9, 18))
    b.footings("临河露台", *[((x, 0, 8), (x, 8, 8)) for x in (12, 17, 24, 29)])
    b.footings(
        "门廊与墙柱",
        *[
            ((x, 0, z), (x, 5, z))
            for x, z in [(18, 32), (23, 32)]
            + [(x, z) for x in (8, 13, 18, 23, 28, 33) for z in (13, 29)]
        ],
    )
    b.camera("隔水望向露台", (6, 6.5, -22), (20, 10.8, 16), 64)
    b.camera("从街角看书形招牌", (32, 5, 48), (21, 7.45, 28), 62)
    b.shot("cover", (36, 7.9, 65), (20.5, 12.35, 22), 61, left_right=((19, 10, 32), (32, 11, 31)))
    b.shot("detail", (20.5, 4.15, 28), (20.1, 4.6, 16), 91)
    return b


def details(b):
    def lamp(x, y, z, drop=1):
        if drop:
            b.box((x, y - drop, z), (x, y - 1, z), "chain")
        b.put((x, y - drop - 1, z), "lantern[hanging=true]")

    def tree(x, z, h, cherry=False):
        leaves = "cherry_leaves[persistent=true]" if cherry else "oak_leaves[persistent=true]"
        for j, r in ((-2, 2), (-1, 3), (0, 2), (1, 1)):
            b.drum((x, h + j, z), r, 1, leaves)
        b.box((x, 3, z), (x, h - 1, z), "oak_log")
        if cherry:
            for dx, dz, dy in ((-1, 2, -2), (1, -2, 0), (2, 1, -1)):
                b.line((x, h - 5, z), (x + dx, h + dy - 1, z + dz), "oak_log")
                for j in (-1, 0, 1):
                    b.drum((x + dx, h + dy + j, z + dz), 1 if j else 2, 1, leaves)
            for dx, dz in ((-2, 2), (2, 2), (1, 3)):
                b.box((x + dx, h - 4, z + dz), (x + dx, h - 2, z + dz), leaves)

    def bench(x, y, z):
        for i in (-1, 1):
            b.box(
                (x - 1, y, z + i),
                (x + 1, y, z + i),
                "spruce_stairs[facing=" + ("north" if i < 0 else "south") + "]",
            )
        b.box((x - 1, y, z), (x + 1, y, z), "dark_oak_slab[type=top]")

    # Eaves, roof glazing, chimney and half-timbered gable ends.
    for x in (6, 35):
        for i in range(10):
            for z, face in ((11 + i, "south"), (31 - i, "north")):
                b.put((x, 13 + i, z), block("spruce_stairs", half="top", facing=face))
    for x in (8, 33):
        b.box((x, 19, 18), (x, 19, 24), block(TIMBER, axis="z"))
        b.box((x, 19, 21), (x, 22, 21), TIMBER)
        for z in (19, 23):
            b.box((x, 15, z), (x, 19, z), TIMBER)
    for z in (11, 31):
        b.box((6, 13, z), (35, 13, z), block(TIMBER, axis="x"))
        for x in (8, 13, 18, 23, 28, 33):
            b.put(
                (x, 12, 12 if z == 11 else 30),
                "spruce_stairs[half=top,facing=" + ("south" if z == 11 else "north") + "]",
            )
    for x in (11, 19, 27):
        b.box((x, 14, 16), (x + 3, 14, 26), "glass")
        for i in range(3, 6):
            for z in (11 + i, 31 - i):
                b.box((x, 13 + i, z), (x + 3, 14 + i, z), "light_blue_stained_glass")
    b.box((30, 15, 18), (31, 23, 19), "bricks")
    b.box((30, 23, 18), (31, 23, 19), "polished_blackstone_bricks")
    b.box((30, 24, 18), (31, 24, 19), "brick_slab")
    for x in (8, 13, 18, 23, 28, 33):
        for z in (12, 30):
            b.box((x, 3, z), (x, 7, z), TIMBER)
            b.put((x, 3, z), "polished_tuff")
    for x in (7, 34):
        for z in (13, 17, 21, 25, 29):
            b.box((x, 3, z), (x, 13, z), TIMBER)
            b.put((x, 3, z), "polished_tuff")
        for z in (14, 18, 22, 26):
            for y in (3, 9):
                b.box((x, y, z), (x, y, z + 2), "spruce_slab[type=top]")
    for z in (12, 30):
        b.box((7, 8, z), (34, 8, z), block(TIMBER, axis="x"))
    # Striped canopies, a book-shaped shop emblem and sheltered street entrance.
    for x in (*range(8, 18), *range(24, 34)):
        awning = "warped" if (x // 2) % 2 == 0 else "quartz"
        b.put((x, 7, 30), awning + ("_planks" if awning == "warped" else "_block"))
        b.put((x, 7, 31), awning + "_stairs[facing=north]")
        b.put((x, 6, 32), awning + "_slab[type=top]")
    for x in (9, 14, 24, 29):
        b.box((x, 3, 30), (x + 3, 3, 30), "spruce_slab[type=top]")
        b.box((x, 9, 30), (x + 3, 9, 30), "spruce_slab[type=top]")
        b.box((x, 3, 28), (x + 3, 3, 28), "bookshelf")
    b.box((18, 7, 30), (23, 7, 32), "dark_prismarine")
    for x in (18, 23):
        b.box((x, 3, 32), (x, 6, 32), "spruce_log")
        b.put((x, 3, 32), "polished_tuff")
        lamp(x, 7, 31)
    b.box((17, 8, 30), (24, 12, 30), "dark_prismarine")
    for i, row in enumerate((" ,.,  ,., ", "....,,....", "....==....", "....==....", "####++####")):
        for k, ch in enumerate(row):
            if ch == " ":
                continue
            b.put(
                (16 + k, 12 - i, 31),
                {
                    "#": "waxed_exposed_copper",
                    ".": "smooth_quartz",
                    ",": "quartz_slab",
                    "=": "smooth_sandstone",
                    "+": "gold_block",
                }[ch],
            )
    for x in (17, 18, 19, 22, 23, 24):
        b.put((x, 10, 32), "spruce_trapdoor[half=top]")
        if x not in (19, 22):
            b.put((x, 9, 32), "spruce_trapdoor[half=top]")
    b.box((16, 8, 32), (25, 8, 32), "waxed_exposed_cut_copper_slab")
    b.box((21, 7, 32), (21, 8, 32), "red_wool")
    for x in (12, 17, 24, 29):
        b.box((x, 1, 8), (x, 9, 8), "spruce_log")
        b.put((x, 10, 8), "lantern")
        b.box((x, 8, 8), (x, 8, 12), block(TIMBER, axis="z"))
    for x in (15, 26):
        bench(x, 9, 10)
    for x in (14, 20, 27):
        lamp(x, 8, 9, 1)
    for x in (10, 31):
        lamp(x, 13, 11, 2)
    for x in (12, 17, 24, 29):
        b.box((x, 2, 8), (x, 3, 8), "tuff_bricks")
        b.put((x, 7, 7), "spruce_stairs[facing=south,half=top]")
        b.put((x, 7, 9), "spruce_stairs[facing=north,half=top]")
    for x in (11, 30):
        b.put((x, 9, 12), "potted_fern")
    # Upper and lower floor furnishing, circulation and stair railings.
    for x in (27, 31):
        b.box((x, 9, 19), (x, 9, 24), "dark_oak_fence")
    b.box((27, 9, 25), (31, 9, 25), "dark_oak_fence")
    for y in (3, 9):
        for z in (16, 21, 26):
            b.box((9, y + 4, z), (27 if y == 3 and z == 21 else 32, y + 4, z), block(TIMBER, axis="x"))
            for x in (13, 20, 25):
                lamp(x, y + 4, z, 0 if x == 20 else 1)
        b.box((19, y, 15), (22, y, 27), "cyan_carpet")
        for x in (19, 22):
            b.box((x, y, 15), (x, y, 27), "orange_carpet")
        b.box((18, y, 18), (18, y + 3, 18), TIMBER)
        b.box((23, y, 18), (23, y + 3, 18), TIMBER)
        b.box((18, y + 4, 18), (23, y + 4, 18), block(TIMBER, axis="x"))
    for x in (11, 15):
        for z in (15, 22):
            b.box((x, 6, z), (x, 6, z + 3), "spruce_slab")
            for k in (z, z + 3):
                b.put((x, 5, k), TIMBER)
    b.box((23, 3, 20), (24, 3, 24), "spruce_planks")
    b.box((23, 4, 20), (24, 4, 24), "dark_oak_slab")
    b.put((23, 4, 24), "lantern")
    b.box((27, 3, 19), (27, 5, 22), "bookshelf")
    bench(27, 3, 15)
    for x in (12, 16, 24):
        for z in (20, 25):
            b.box((x, 9, z), (x, 11, z + 2), "bookshelf")
            b.box((x, 12, z), (x, 12, z + 2), "spruce_slab")
    for x in (13, 25):
        bench(x, 9, 16)
    # Street, lamps, riverside oak trees and a mooring jetty.
    for x in (2, 5, 36, 39):
        b.box((x, 2, 11), (x + 1, 2, 32), "stone_bricks")
    for z in (33, 37):
        b.box((0, 2, z), (42, 2, z), "stone_bricks")
    b.box((18, 2, 30), (23, 2, 35), "polished_granite")
    for x in (6, 35):
        for z in (12, 32):
            b.put((x, 3, z), "polished_tuff")
            b.box((x, 4, z), (x, 6, z), "dark_oak_fence")
            b.put((x, 7, z), "ochre_froglight")
            b.put((x, 8, z), "deepslate_tile_slab")
    for x, z, h in ((3, 16, 10), (38, 17, 11), (3, 27, 13), (38, 26, 11)):
        tree(x, z, h, cherry=(z > 20))
    b.box((2, 2, 5), (5, 2, 10), "spruce_planks")
    for x in (2, 5):
        for z in (5, 9):
            b.box((x, 1, z), (x, 3, z), "oak_log")
    for x, z in ((7, 4), (20, 6), (22, 6), (25, 3), (38, 8), (37, 7), (16, 4)):
        b.put((x, 2, z), "lily_pad")
    b.colors["lily_pad"] = "507452"
    b.camera("阅览区往楼梯", (26, 4.12, 27), (29, 6.25, 21), 83)


def finishes(b):
    """Treat the roof, rain outlets, waterline and readers' furnishings separately."""
    # Slate follows the pitch. Preserve the direction and half of every stair.
    for z0, z1 in [(11, 20), (22, 31)]:
        weather(
            b,
            (6, 14, z0),
            (35, 23, z1),
            "deepslate_tile_stairs",
            "deepslate_brick_stairs",
            strength=0.34,
            fade=6,
            seed=18,
        )
    weather(
        b,
        (0, 1, 0),
        (42, 2, 12),
        "stone_bricks",
        "mossy_stone_bricks",
        strength=0.44,
        drips=[(11, 10), (31, 10)],
        seed=7,
    )
    weather(b, (0, 2, 13), (42, 2, 38), "stone_bricks", "tuff_bricks", strength=0.28, seed=11)
    weather(
        b,
        (8, 3, 13),
        (33, 7, 29),
        WALL,
        "cut_sandstone",
        strength=0.44,
        drips=[(8, 18), (33, 18), (24, 29), (10, 13)],
        seed=4,
    )
    b.colors.update(
        deepslate_brick_stairs="454550",
        cut_sandstone="debf8e",
        oak_leaves="54804a",
        cherry_leaves="ec9fa7",
    )
    # Copper caps and a pair of chimney pots.
    for x in (6, 7, 12, 20, 21, 29, 34, 35):
        b.put((x, 24, 21), "waxed_weathered_cut_copper_slab")
    for x in (11, 19, 27):
        for i in range(2, 7):
            for z, face in ((11 + i, "south"), (31 - i, "north")):
                for u in range(x - 1, x + 5):
                    if 2 < i < 6 and x <= u < x + 4:
                        continue
                    b.put((u, 14 + i, z), block("waxed_oxidized_cut_copper_stairs", facing=face))
    for x in (30, 31):
        b.put((x, 24, 19), "brick_wall")
    for x in (10, 14, 27, 31):
        b.put((x, 9, 31), "grass_block")
        b.put((x, 10, 31), "red_tulip" if x in (10, 31) else "oxeye_daisy")
        b.put((x, 9, 32), "spruce_trapdoor[open=true,facing=south]")
        for d, face in [(-1, "west"), (1, "east")]:
            b.put((x + d, 9, 31), f"spruce_trapdoor[open=true,facing={face}]")
        b.put((x, 8, 31), "spruce_stairs[half=top,facing=north]")
    # Projecting sills and a paired pendant either side of the street door.
    for x in (16, 25):
        b.put((x, 6, 31), "chain")
        b.put((x, 5, 31), "lantern[hanging=true]")
    for x in (9, 14, 24, 29):
        b.box((x, 8, 12), (x + 3, 8, 12), "spruce_planks")
        b.box((x, 7, 12), (x + 3, 7, 12), "spruce_stairs[half=top,facing=south]")
    for x in (3, 38):
        for z in (16, 27):
            for i, k in ((-2, 0), (-1, 1), (1, -1), (2, -1), (2, 0), (0, 2)):
                b.put(
                    (x + i, 3, z + k),
                    "azalea_leaves[persistent=true]"
                    if i != 2
                    else "flowering_azalea_leaves[persistent=true]",
                )
    # Tables stand on continuous flooring. Do not close the walk to the balcony.
    for x, z in ((12, 20), (13, 20), (12, 27), (13, 27)):
        b.put((x, 3, z), "dark_oak_planks")
        b.put((x, 4, z), "lantern" if x == 12 else "green_carpet")
    for x, z, face in ((11, 20, "west"), (14, 20, "east"), (11, 27, "west"), (14, 27, "east")):
        b.put((x, 3, z), f"spruce_stairs[facing={face}]")
    for x, z in ((10, 20), (10, 26), (16, 19), (26, 22)):
        b.put((x, 3, z), "spruce_planks")
        b.put((x, 4, z), "potted_fern")
    for x in (10, 16, 25, 31):
        b.put((x, 3, 31), "oak_leaves[persistent=true]")
        b.put((x, 4, 31), "flowering_azalea_leaves[persistent=true]")
    for x in (9, 14, 27, 32):
        b.put((x, 12, 31), "chain")
        b.put((x, 11, 31), "lantern[hanging=true]")
    for x in (9, 14, 24, 29):
        b.box((x, 3, 12), (x + 3, 3, 12), "spruce_stairs[half=top,facing=south]")
        for dx in (0, 2):
            b.put((x + dx, 4, 12), "potted_fern" if dx == 0 else "potted_poppy")
    for x in (10, 28):
        for dx in range(4):
            b.put((x + dx, 3, 34), "spruce_stairs[facing=north]")
        for dx in (-1, 4):
            b.put(
                (x + dx, 3, 34),
                "spruce_trapdoor[open=true,facing=" + ("west" if dx < 0 else "east") + "]",
            )
    for x, z in ((7, 8), (8, 8), (9, 9), (31, 8), (32, 9), (33, 8), (34, 9), (35, 8)):
        b.put((x, 1, z), "mossy_stone_bricks")
        b.put((x, 2, z), "moss_block")
        b.put((x, 3, z), "fern" if x % 2 else "oxeye_daisy")
