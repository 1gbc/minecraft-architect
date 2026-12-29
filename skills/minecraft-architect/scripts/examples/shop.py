"""Rainleaf Books. 15 x 33 plot. No template import. Local axes +z = south, street."""

from architect import Build
from architect.sections import bay_axes, pitched_roof

POST = "stripped_dark_oak_log"
BEAM = POST + "[axis=x]"
TIE = POST + "[axis=z]"
LIME = "smooth_sandstone"
PAPER = "white_stained_glass_pane"
DARK = "spruce_planks"
PAVING = "polished_andesite"
LAMP = "lantern[hanging=true]"


def roof(b, at, width, heights):
    pitched_roof(b, at, width, heights, "deepslate_tiles", "deepslate_tile_slab", gable=LIME)


def doors(b, x, z):
    for u, hinge in [(x, "right"), (x + 1, "left")]:
        b.door((u, 1, z), "spruce_door", facing="south", hinge=hinge)


def pavement(b):
    b.box((0, 0, 0), (14, 0, 32), "mud_bricks")
    b.box((0, 0, 16), (9, 0, 28), "oak_planks")
    b.box((0, 0, 29), (14, 0, 31), PAVING)
    b.box((0, 0, 32), (14, 0, 32), "stone_bricks")
    for x in (0, 5, 10, 14):
        b.box((x, 0, 29), (x, 0, 31), "polished_diorite")
    b.box((11, 0, 1), (12, 0, 28), "packed_mud")
    for z in (4, 10, 16, 22, 28):
        b.box((10, 0, z), (13, 0, z), PAVING)
    for x in (0, 14):
        b.box((x, 1, 0), (x, 2, 16), LIME)
        b.box((x, 3, 0), (x, 3, 16), "deepslate_tile_slab")
    b.box((0, 1, 0), (14, 2, 0), LIME)
    b.box((0, 3, 0), (14, 3, 0), "deepslate_tile_slab")
    b.box((1, 0, 1), (7, 0, 3), "moss_block")
    b.box((1, 0, 11), (9, 0, 15), "moss_block")
    b.box((6, 0, 12), (8, 0, 15), PAVING)
    b.box((9, 0, 13), (10, 0, 13), PAVING)


def arcade(b):
    # Public passage continues through both property edges, even with the shop shut.
    axes = bay_axes(15, [5, 5, 4], min_clear=3)
    for x in axes:
        b.put((x, 1, 31), "polished_tuff")
        b.box((x, 2, 31), (x, 4, 31), POST)
        b.box((x, 4, 28), (x, 4, 31), TIE)
        b.box((x, 1, 28), (x, 4, 28), POST)
    b.box((0, 4, 31), (14, 4, 31), BEAM)
    b.footings("临街柱", *[((x, 0, 31), (x, 4, 31)) for x in axes])
    b.box((0, 1, 28), (14, 3, 28), DARK)
    b.box((0, 4, 28), (14, 4, 28), BEAM)
    for a, c in ((1, 4), (8, 9)):
        b.box((a, 2, 28), (c, 3, 28), "glass_pane")
        b.box((a, 1, 27), (c, 2, 27), "bookshelf")
    for x in (0, 7, 10, 13, 14):
        b.box((x, 1, 28), (x, 4, 28), POST)
    doors(b, 5, 28)
    doors(b, 11, 28)
    for x in (5, 6, 11, 12):
        b.put((x, 3, 28), "cyan_wool" if x < 10 else "red_terracotta")
    for x in (2, 8, 12):
        b.put((x, 3, 31), LAMP)
    for z in (29, 30):
        b.walk(f"沿街雨廊 z={z}", *((x, 1, z) for x in range(15)))


def bookshop(b):
    for x in (0, 14):
        b.box((x, 1, 16), (x, 4, 28), LIME)
        b.box((x, 5, 16), (x, 8, 30), LIME)
        for z in (16, 20, 24, 28):
            b.box((x, 1, z), (x, 8, z), POST)
        b.box((x, 5, 16), (x, 5, 30), TIE)
        b.box((x, 8, 16), (x, 8, 30), TIE)
    b.box((0, 1, 16), (14, 8, 16), LIME)
    b.box((1, 2, 16), (9, 3, 16), "glass_pane")
    b.box((1, 6, 16), (13, 7, 16), PAPER)
    for x in (0, 4, 9, 10, 13, 14):
        b.box((x, 1, 16), (x, 8, 16), POST)
    b.cut((11, 1, 16), (12, 3, 16))
    # Floor only above the rooms, empty above the stove and adjoining dirt passage.
    b.box((0, 5, 16), (9, 5, 31), DARK)
    b.box((10, 5, 22), (14, 5, 31), DARK)
    for z in (16, 30, 31):
        b.box((0, 5, z), (14, 5, z), BEAM if z != 16 else DARK)
    b.box((10, 1, 16), (10, 8, 16), POST)
    b.box((11, 5, 16), (14, 5, 16), BEAM)
    for z in (16, 20, 24, 28, 30):
        b.box((0, 8, z), (14, 8, z), BEAM)
    b.box((0, 6, 30), (14, 7, 30), PAPER)
    for x in (0, 5, 10, 14):
        b.box((x, 6, 30), (x, 7, 30), POST)
    for x in (1, 3, 6, 8, 11, 13):
        b.box((x, 6, 31), (x, 7, 31), "spruce_fence")
    # A short eyebrow above the shopfront projects over the public posts.
    b.box((0, 5, 32), (14, 5, 32), "deepslate_tile_slab")
    roof(b, (0, 9, 15), 15, [0, 0, 1, 2, 3, 4, 5, 6, 7])
    b.box((0, 13, 23), (14, 13, 23), "polished_blackstone_brick_slab")
    b.box((0, 9, 23), (14, 9, 23), BEAM)
    for x in (0, 14):
        b.box((x, 9, 23), (x, 11, 23), POST)
    # Stair runs south from the side of the garden window.
    b.cut((1, 5, 18), (2, 5, 22))
    for i in range(5):
        if i:
            b.box((1, 1, 18 + i), (2, i, 18 + i), DARK)
        b.box((1, 1 + i, 18 + i), (2, 1 + i, 18 + i), "spruce_stairs[facing=south]")
    b.box((3, 6, 17), (3, 6, 22), "spruce_fence")
    b.box((1, 6, 17), (2, 6, 17), "spruce_fence")
    b.box((9, 6, 17), (9, 6, 21), "spruce_fence")
    b.box((9, 6, 22), (13, 6, 22), "spruce_fence")
    for x in (1, 2):
        b.walk(f"楼梯 x={x}", (x, 1, 17), *((x, 2 + i, 18 + i) for i in range(5)), (x, 6, 23))
    # Store shelving and reading desks, no encroachment into the cross route.
    b.box((1, 1, 23), (1, 3, 26), "bookshelf")
    b.box((4, 1, 19), (4, 2, 22), "bookshelf")
    b.box((9, 1, 17), (9, 3, 21), "bookshelf")
    b.box((9, 1, 24), (9, 1, 26), "stripped_spruce_wood")
    b.put((9, 2, 24), "lantern")
    b.put((8, 1, 25), "dark_oak_stairs[facing=east,half=top]")
    b.box((1, 6, 24), (1, 7, 28), "bookshelf")
    b.box((13, 6, 23), (13, 7, 28), "bookshelf")
    b.box((5, 6, 18), (5, 7, 21), "bookshelf")
    for x in (4, 8, 11):
        b.put((x, 6, 28), "dark_oak_stairs[facing=south,half=top]")
        b.put((x, 6, 26), "spruce_stairs[facing=north]")
    for x in (4, 8, 12):
        b.put((x, 8, 23), LAMP)
        b.put((x, 8, 28), "ochre_froglight")
    for x, z in ((6, 20), (6, 25), (12, 24)):
        b.put((x, 4, z), LAMP)
    for z in (16, 21, 27):
        b.box((10, 1, z), (10, 4, z), POST)
    b.box((10, 4, 16), (10, 4, 27), TIE)
    b.box((13, 1, 17), (13, 1, 20), "bricks")
    b.put((13, 1, 19), "chiseled_polished_blackstone")
    b.put((13, 2, 19), "cauldron")
    b.put((13, 2, 17), "lantern")
    b.put((13, 1, 20), "polished_blackstone_bricks")
    b.route("从街到柜台", (6, 1, 32), (6, 1, 28), (6, 1, 25), (7, 1, 25))
    b.route(
        "从街到二层阅览席", (6, 1, 32), (6, 1, 28), (6, 1, 17), (2, 1, 17), (2, 6, 23), (8, 6, 27)
    )


def house(b):
    # North room raised one level and entered only from the garden.
    b.box((0, 1, 4), (10, 1, 10), "bamboo_mosaic")
    b.shell((0, 2, 4), (10, 5, 10), LIME, floor=False, ceiling=False)
    for z in (4, 10):
        b.box((1, 3, z), (9, 4, z), PAPER)
        b.box((0, 5, z), (10, 5, z), BEAM)
        for x in (0, 5, 9, 10):
            b.box((x, 1, z), (x, 5, z), POST)
    b.box((10, 2, 4), (10, 4, 10), LIME)
    b.box((6, 1, 11), (8, 1, 11), "spruce_stairs[facing=north]")
    b.door((7, 2, 10), "spruce_door", facing="north")
    b.box((1, 2, 5), (1, 3, 7), "bookshelf")
    b.box((3, 2, 6), (5, 2, 7), "spruce_slab")
    b.box((8, 2, 5), (9, 2, 7), "green_carpet")
    b.box((0, 5, 7), (10, 5, 7), BEAM)
    b.put((6, 4, 7), LAMP)
    roof(b, (0, 6, 3), 11, [0, 1, 2, 3, 4])
    # Side corridor has a roof even where the little court is open to the sky.
    b.box((10, 5, 3), (14, 5, 15), DARK)
    for x in (10, 14):
        for z in (4, 10, 14):
            b.box((x, 1, z), (x, 5, z), POST)
        b.box((x, 5, 3), (x, 5, 15), TIE)
    b.box((14, 1, 4), (14, 4, 15), LIME)
    for z in (4, 10, 14):
        b.box((10, 4, z), (14, 4, z), BEAM)
        b.box((14, 1, z), (14, 4, z), POST)
        b.put((13, 3, z), LAMP)
    b.footings("侧廊柱", *[((x, 0, z), (x, 5, z)) for x in (10, 14) for z in (4, 10, 14)])
    b.box((10, 6, 12), (14, 6, 15), "deepslate_tile_slab")
    b.box((11, 6, 3), (14, 6, 11), "deepslate_tile_slab")
    # Clipped garden canopy under the sky opening and stone lantern.
    b.box((2, 1, 13), (2, 3, 13), "stripped_spruce_log")
    b.box((1, 4, 12), (3, 4, 14), "azalea_leaves[persistent=true]")
    b.box((2, 5, 13), (3, 5, 13), "flowering_azalea_leaves[persistent=true]")
    b.put((3, 4, 12), "air")
    b.put((1, 4, 14), "air")
    b.put((3, 3, 13), "flowering_azalea_leaves[persistent=true]")
    b.put((3, 4, 13), "flowering_azalea_leaves[persistent=true]")
    b.put((4, 1, 12), "andesite_wall")
    b.put((4, 2, 12), "lantern")
    b.put((4, 1, 14), "azalea")
    b.put((6, 1, 2), "flowering_azalea")
    b.put((7, 1, 1), "azalea")
    b.put((2, 1, 1), "polished_tuff")
    b.put((2, 2, 1), "lantern")
    b.route(
        "住户从土间转入庭院",
        (11, 1, 32),
        (11, 1, 28),
        (11, 1, 13),
        (7, 1, 13),
        (7, 2, 11),
        (7, 2, 10),
        (7, 2, 8),
    )
    b.walk("起居室门前", (7, 1, 13), (7, 1, 12), (7, 2, 11), (7, 2, 10), (7, 2, 9))


def design():
    b = Build((15, 14, 33), "雨叶书铺", spawn=(11, 1, 2), yaw=0)
    pavement(b)
    arcade(b)
    bookshop(b)
    house(b)
    for x in (11, 12):
        b.walk(f"穿店到后院 x={x}", *((x, 1, z) for z in range(32, 1, -1)))
    b.route(
        "从铺面侧门到后院",
        (11, 1, 32),
        (11, 1, 28),
        (11, 1, 23),
        (11, 1, 16),
        (11, 1, 4),
        (11, 1, 2),
    )
    b.walk(
        "从正门横过书铺到后院",
        *((6, 1, z) for z in range(32, 22, -1)),
        *((x, 1, 23) for x in range(7, 12)),
        *((11, 1, z) for z in range(22, 1, -1)),
    )
    b.camera("横穿雨廊", (0, 2.12, 29.5), (11, 2.2, 29.5), 90)
    b.camera("书铺看通道", (3, 2.12, 25), (11, 2.0, 21), 94)
    b.camera("侧通道看后院", (11.5, 2.12, 23), (11.5, 2.2, 7), 88)
    b.camera("从土间望庭院", (11, 2.12, 13), (4, 2.8, 12.5), 96)
    b.camera("灶上火袋", (11, 2.12, 17), (12.2, 8.6, 20), 90)
    b.camera("阁楼看书桌", (4, 7.12, 23.5), (9, 6.8, 28), 91)
    b.camera("居室回望坪庭", (6, 3.12, 5.5), (4, 3.0, 13), 89)
    b.shot("cover", (18, 7.4, 54), (7, 5.3, 25), 60, left_right=((0, 2, 31), (14, 2, 31)))
    return b
