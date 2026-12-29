"""靛井驿。Java 1.21.1。以院心铺地为局部原点，四面均向 +Z 深入。"""

from architect import Build, block
from architect.access import distance, first_blocker, overhead
from architect.sections import portal

SOIL = "packed_mud"
RAW = "mud_bricks"
KILN = "bricks"
OCHRE = "terracotta"
STONE = "polished_granite"
LIME = "smooth_sandstone"
CUT = "cut_sandstone"
PALE = "white_terracotta"
BLUE = "lapis_block"
TILE = "cyan_glazed_terracotta"
JADE = "prismarine_bricks"
NIGHT = "dark_prismarine"
TEAL = "cyan_concrete"
CAP = "mud_brick_slab"
TRIM = "smooth_sandstone_slab"
RED = "brick_slab"
DARK = "dark_oak_planks"
LAMP = "lantern[hanging=true]"
GOLD = "ochre_froglight"
SIGNS = (-1, 1)
SIDES = ("南", "西", "北", "东")


def stair(kind, side, half="bottom"):
    return block(kind + "_stairs", facing=side, half=half)


def pier(p, x, z, h, material):
    p.put((x, 1, z), STONE)
    p.box((x, 2, z), (x, h, z), material)


def bend(p, z, y, radius, jamb, rise, depth, material, shape="pointed", step=None):
    """从两心尖拱的净宽反推倒梯的落点，缩口前半格开始转弯。"""
    rows = portal(p, (0, y, z), radius, jamb, rise, material, kind=shape, depth=depth)
    if step:
        for i, (u, v) in enumerate(zip(rows, (*rows[1:], -1))):
            if u <= v or not u:
                continue
            for s, side in [(-1, "west"), (1, "east")]:
                p.box((s * u, y + i, z), (s * u, y + i, z + depth - 1), stair(step, side, "top"))
    return y + len(rows)


def groundwork(p):
    p.box((-24, -1, -24), (24, -1, 24), "sandstone")
    p.box((-24, 0, -24), (24, 0, 24), SOIL)
    p.box((-22, 1, -22), (22, 6, 22), RAW)
    p.cut((-10, 1, -10), (10, 6, 10))
    # 石脚不伸到院心。院边每隔一间用半格台阶接入抬高的前室。
    for t in range(4):
        a = p.frame((0, 0, 0), t)
        a.box((-22, 1, 22), (22, 1, 22), STONE)
        a.box((-21, 0, 18), (21, 0, 21), RAW)
        a.box((-21, 0, 19), (21, 0, 20), SOIL)
        a.box((-10, 1, 11), (10, 1, 16), LIME)
        a.box((-10, 0, 10), (10, 0, 10), CUT)
        a.box((-9, 0, 9), (9, 0, 9), STONE)
        a.box((-8, 0, 8), (8, 0, 8), LIME)
        a.box((-7, 0, 7), (7, 0, 7), PALE)
        a.box((-6, 0, 6), (6, 0, 6), CUT)
        a.box((-5, 0, 5), (5, 0, 5), LIME)
        for x in (-8, -4, 4, 8):
            a.put((x, 0, 8), RAW)
    p.box((-4, 0, 17), (4, 0, 24), STONE)
    p.box((-2, 0, 9), (2, 0, 24), CUT)
    for x in (-2, 2):
        p.box((x, 0, 9), (x, 0, 24), PALE)


def yard(p):
    # 八角浅池。池底与池缘均封实，磨光的浅色石板只在岸上。
    for x in range(-5, 6):
        for z in range(-5, 6):
            a, b = sorted((abs(x), abs(z)))
            if a + b > 7:
                continue
            p.put((x, 0, z), JADE if a == 2 or a == 0 else TEAL)
            if b <= 4 and a + b <= 6:
                p.put((x, 0, z), NIGHT)
                p.put((x, 1, z), TRIM)
            if b <= 3 and a + b <= 4:
                p.put((x, -1, z), "sea_lantern" if a == 0 and b == 2 else JADE)
                p.put((x, 0, z), "water")
                p.cut((x, 1, z), (x, 1, z))
    for t in range(4):
        a = p.frame((0, 0, 0), t)
        a.put((3, 1, 3), CUT)
        a.put((3, 2, 3), "lantern")
        a.put((0, 1, 4), "prismarine_brick_slab")
        a.box((-1, 0, 6), (1, 0, 6), RAW)
        a.put((0, 0, 6), BLUE)
        a.box((4, 0, 5), (6, 0, 6), "rooted_dirt")
        a.box((5, 0, 4), (6, 0, 4), "rooted_dirt")
        a.put((4, 1, 5), "flowering_azalea")
        a.put((5, 1, 6), "azalea")
        a.put((6, 1, 4), "poppy")
        a.put((6, 1, 6), "azalea")
        if t in (0, 2):
            # 在一条斜向上种树，另外两角只留贴地花叶。
            a.box((6, 1, 5), (6, 4, 5), "stripped_spruce_log")
            a.box((6, 4, 4), (6, 4, 5), "stripped_spruce_log[axis=z]")
            for y, r in ((4, 1), (5, 2), (6, 1), (7, 0)):
                for dx in range(-r, r + 1):
                    for dz in range(-r, r + 1):
                        if abs(dx) + abs(dz) > r + 1 or y == 4 and not dx and dz in (-1, 0):
                            continue
                        leaves = "flowering_azalea" if y >= 5 and dz < 0 else "azalea"
                        a.put((6 + dx, y, 5 + dz), leaves + "_leaves[persistent=true]")
            a.put((7, 3, 5), "flowering_azalea_leaves[persistent=true]")
            a.put((5, 3, 4), "azalea_leaves[persistent=true]")
            a.put((6, 4, 3), "flowering_azalea_leaves[persistent=true]")
            a.put((5, 5, 3), "azalea_leaves[persistent=true]")
            a.put((6, 6, 3), "azalea_leaves[persistent=true]")
        else:
            a.put((6, 1, 5), "flowering_azalea")


def back_lane(p, t):
    # 外圈净宽四格。中央两格贯通，边格容纳草料、货架、靠墙的饮槽。
    p.cut((-21, 1, 18), (21, 4, 21))
    p.cut((-20, 5, 19), (20, 5, 20))
    p.box((-17, 6, 19), (17, 6, 20), OCHRE)
    p.box((-17, 6, 18), (17, 6, 18), CAP)
    p.box((-17, 6, 21), (17, 6, 21), CAP)
    p.box((-17, 4, 18), (17, 4, 18), "stripped_spruce_log[axis=x]")
    p.box((-17, 4, 21), (17, 4, 21), "stripped_spruce_log[axis=x]")
    for x in (-17, -10, -4, 4, 10, 17):
        for z, face in [(18, "north"), (21, "south")]:
            pier(p, x, z, 3, KILN)
            p.put((x, 4, z), KILN)
            p.put((x, 4, 19 if z == 18 else 20), stair("brick", face, "top"))
        p.box((x, 5, 18), (x, 5, 21), KILN)
        p.box((x, 6, 18), (x, 6, 21), RED)
    for x in (-14, -7, 7, 14):
        p.box((x, 6, 19), (x, 6, 20), "glass")
        p.box((x - 1, 7, 19), (x - 1, 7, 20), CAP)
        p.box((x + 1, 7, 19), (x + 1, 7, 20), CAP)
        p.put((x - 2, 5, 20), LAMP)
    for s in SIGNS:
        p.box((s * 5, 1, 21), (s * 8, 1, 21), "spruce_slab")
        p.box((s * 7, 1, 21), (s * 8, 1, 21), "hay_block[axis=x]")
        p.put((s * 8, 2, 21), "hay_block")
        p.put((s * 6, 1, 21), "water_cauldron[level=3]")
        p.put((s * 5, 1, 21), "oak_fence")
        p.box((s * 5, 2, 21), (s * 5, 3, 21), "oak_fence")
        p.box((s * 9, 1, 21), (s * 9, 3, 21), "spruce_fence")
        p.put((s * 7, 3, 21), "spruce_trapdoor[half=top]")
        p.put((s * 8, 3, 21), "spruce_trapdoor[half=top]")
        p.box((s * 11, 1, 21), (s * 13, 1, 21), "stripped_spruce_log[axis=x]")
        p.put((s * 12, 2, 21), "lantern")
        p.put((s * 14, 1, 21), "oak_fence")
        p.box((15 * s, 1, 21), (16 * s, 1, 21), "hay_block" if s < 0 else "bamboo_mosaic")
        p.box((s * 6, 1, 18), (s * 8, 1, 18), "spruce_planks")
        p.put((s * 8, 2, 18), "white_carpet")
        p.put((s * 7, 2, 18), "red_carpet" if s > 0 else "cyan_carpet")
        p.put((s * 6, 2, 18), "orange_carpet" if s > 0 else "blue_carpet")
        p.box((s * 6, 3, 18), (s * 8, 3, 18), "spruce_trapdoor[half=top]")
    if t:
        p.box((-3, 1, 21), (3, 1, 21), "stripped_spruce_wood")
        for x in (-2, -1, 1, 2):
            p.put((x, 2, 21), "hay_block[axis=x]" if x < 0 else "orange_wool")
        p.put((0, 2, 21), "lantern")


def exterior(p, t):
    # 盲券只在外墙上加一道浅影。高处的细窗才穿到厩廊里。
    p.box((-17, 6, 22), (17, 6, 22), KILN)
    p.box((-17, 7, 22), (17, 7, 22), CAP)
    for x in (-15, -11, -7, 7, 11, 15) if not t else range(-16, 17, 4):
        a = p.frame((x, 0, 0))
        a.box((-1, 1, 23), (1, 1, 23), STONE)
        a.box((-1, 2, 22), (1, 5, 22), OCHRE)
        a.box((-2, 2, 23), (2, 6, 23), RAW)
        bend(a, 23, 2, 1, 2, 2, 1, RAW, step="mud_brick")
        a.box((-2, 6, 23), (2, 6, 23), CAP)
        for s in SIGNS:
            a.put((2 * s, 1, 23), STONE)
            a.put((2 * s, 5, 23), KILN)
            a.put((s, 2, 23), CAP)
        a.put((0, 4, 22), "dark_oak_fence")
        a.put((0, 1, 23), "polished_granite_slab")
        if not t and abs(x) in (11, 15):
            a.put((0, 1, 23), "polished_granite")
            a.put((0, 2, 23), "hay_block" if abs(x) == 15 else "lantern")
    p.footings(SIDES[t] + "墙脚", *[((x, -1, 22), (x, 3, 22)) for x in (-16, -12, -8, 8, 12, 16)])


def turret(p):
    """外角塔的下半截同时是货路的宽转角。"""
    a = p.frame((20, 0, 20))
    a.drum((0, 1, 0), 3, 1, STONE)
    a.drum((0, 2, 0), 3, 4, RAW)
    a.drum((0, 6, 0), 3, 1, KILN)
    a.drum((0, 7, 0), 3, 1, OCHRE)
    a.drum((0, 8, 0), 3, 1, RAW)
    a.drum((0, 9, 0), 3, 1, RAW, wall=1)
    a.drum((0, 10, 0), 3, 1, CAP, wall=1)
    a.cut((-2, 1, -2), (1, 6, 1))
    a.cut((-3, 1, -2), (-3, 4, 1))
    a.cut((-2, 1, -3), (1, 4, -3))
    a.cut((-1, 5, -1), (1, 7, 1))
    a.box((-1, 8, -1), (0, 8, 0), "glass")
    for t in range(4):
        k = a.frame((0, 0, 0), t)
        k.put((0, 7, 3), "dark_oak_fence")
        k.put((0, 7, 2), "air")
        k.put((0, 9, 3), RAW)
        k.put((0, 10, 3), CAP)
        k.put((1, 7, 1), RAW)
        k.put((1, 6, 1), stair("mud_brick", "south", "top"))
        k.put((2, 9, 2), KILN)
        k.put((2, 10, 2), "air")
        k.put((0, 5, 3), STONE)
    a.box((1, 1, 1), (1, 2, 1), "spruce_planks")
    a.put((1, 3, 1), "lantern")


def depot(p, t):
    # 四隅留一间五格见方的库房。转角托起小穹，顶心嵌一格天窗。
    a = p.frame((14, 0, 14))
    a.cut((-2, 1, -2), (2, 6, 2))
    bend(a, 3, 1, 1, 2, 2, 1, KILN, step="brick")
    a.box((-3, 6, -3), (3, 6, 3), OCHRE)
    a.cut((-2, 6, -2), (2, 6, 2))
    for x in SIGNS:
        for z in SIGNS:
            a.box((2 * x, 5, 2 * z), (2 * x, 6, 2 * z), RAW)
    a.dome((0, 6, 0), 3, 3, RAW)
    a.drum((0, 9, 0), 2, 1, CAP, wall=1)
    a.drum((0, 9, 0), 1, 1, OCHRE)
    a.put((0, 9, 0), "glass")
    a.cut((0, 6, 0), (0, 8, 0))
    for side in SIGNS:
        a.box((side * 2, 1, -2), (side * 2, 1, 1), "spruce_planks")
        a.box((side * 2, 2, -2), (side * 2, 2, -1), "hay_block[axis=x]")
        a.put((side * 2, 2, 1), "lantern" if side > 0 else "bamboo_mosaic")
        a.put((side * 2, 3, -2), "white_wool")
        a.put((side, 1, -2), ("hay_block", "red_wool", "bamboo_mosaic", "brown_wool")[t])
    a.box((-1, 3, -3), (1, 3, -3), "bookshelf" if t == 1 else "stripped_dark_oak_log[axis=x]")
    a.route(SIDES[t] + "侧转角仓", (0, 1, 5), (0, 1, 3), (0, 1, 0))


def guest(p, t, s):
    """外间净深 2 格，内室净深 3 格。门在二者之间。"""
    a = p.frame((7 * s, 0, 0))
    a.box((-3, 2, 11), (3, 7, 16), RAW)
    a.box((-3, 7, 11), (3, 7, 11), KILN)
    a.box((-3, 8, 11), (3, 8, 11), CAP)
    a.box((-2, 2, 11), (2, 6, 11), OCHRE)
    bend(a, 11, 2, 2, 2, 3, 2, KILN, step="brick")
    bend(a, 14, 2, 2, 2, 3, 3, LIME, step="smooth_sandstone")
    a.box((-2, 7, 12), (2, 7, 16), CAP)
    a.box((-1, 7, 12), (1, 7, 16), RAW)
    a.box((-1, 8, 12), (1, 8, 16), CAP)
    a.box((-1, 1, 10), (1, 1, 10), stair("sandstone", "south"))
    for u in SIGNS:
        pier(a, u * 3, 11, 5, LIME)
        a.put((u * 3, 4, 11), CUT)
        a.put((u * 3, 5, 11), STONE)
        a.put((u * 3, 7, 11), JADE)
        a.put((u * 3, 8, 11), RAW)
        a.box((u, 2, 13), (u, 4, 13), DARK)
        a.put((u * 2, 2, 12), "spruce_slab")
        a.put((u * 2, 4, 13), "spruce_trapdoor[open=true,facing=north]")
    a.put((0, 4, 13), "dark_oak_fence")
    leaf = block("spruce_door", open=t == 3 and s == 1)
    a.door((0, 2, 13), leaf, facing="south", hinge="left" if s < 0 else "right")
    a.put((0, 5, 12), LAMP)
    a.put((0, 6, 12), "chain")
    a.put((0, 7, 15), "glass")
    a.put((0, 8, 15), "air")
    # 顶光只照进房内，壁龛后嵌茶色玻璃，厩廊不能从这里进房。
    a.box((-1, 3, 17), (1, 4, 17), "brown_stained_glass")
    a.box((-1, 2, 16), (1, 2, 16), "spruce_slab")
    hue = ("red", "cyan", "blue", "orange")[(t + s) % 4]
    a.box((-1, 1, 14), (1, 1, 15), hue + "_wool")
    a.put((0, 1, 15), "yellow_wool")
    a.box((2 * s, 2, 14), (2 * s, 2, 16), "stripped_spruce_wood")
    a.put((2 * s, 3, 16), "white_carpet")
    a.box((2 * s, 3, 14), (2 * s, 3, 15), hue + "_carpet")
    # 木寝榻上方是嵌墙的织物和小搁板，后面仍隔着库房实墙。
    a.box((3 * s, 3, 14), (3 * s, 4, 16), OCHRE)
    for j in range(14, 17):
        a.put((3 * s, 4, j), BLUE if j == 15 else JADE)
        a.put((2 * s, 5, j), "spruce_slab[type=top]")
    a.put((3 * s, 3, 15), TILE)
    a.put((3 * s, 3, 16), GOLD)
    a.put((-2 * s, 2, 16), "stripped_spruce_wood")
    a.put((-2 * s, 3, 16), "lantern")
    a.put((-2 * s, 2, 14), "bookshelf" if (t + s) % 2 else "spruce_slab")
    a.walk(SIDES[t] + "翼客房" + str(s), (0, 1, 9), *((0, 2, z) for z in range(10, 16)))


def embroidery(p, wide):
    """在拱厅坐席和地屏上织一张整幅菱花毯，保留停步的中线。"""
    w = 3 if wide else 2
    for x in range(-w, w + 1):
        for z in range(11, 17):
            m = abs(x) + abs(z - 13)
            if abs(x) == w or z in (11, 16):
                color = "brown" if (x + z) % 2 else "red"
            else:
                color = {0: "yellow", 1: "blue", 2: "orange"}.get(m, "red")
            p.put((x, 1, z), color + "_wool")
    for s in SIGNS:
        p.box((w * s, 2, 12), (w * s, 2, 16), "spruce_slab")
        p.put((w * s, 2, 15), "stripped_dark_oak_wood")
        p.put((w * s, 3, 15), "lantern")
        p.put(((w - 1) * s, 2, 16), "orange_wool")
    p.box((-1, 2, 16), (1, 2, 16), "red_wool")
    p.put((0, 3, 16), "yellow_carpet")


def lapis_band(a, z, h, w):
    """蓝釉收在额枋与两隅。边缘交错一排半砖，留下阴线。"""
    a.box((-w, h, z), (w, h, z), TEAL)
    a.box((-w, h + 1, z), (w, h + 1, z), TRIM)
    for x in range(-w, w + 1):
        if abs(x) % 3 == 0:
            a.put((x, h, z), TILE)
        elif x % 2:
            a.put((x, h, z), BLUE)
    for s in SIGNS:
        a.put((w * s, h, z), CUT)
        a.put((w * s, h + 1, z), LIME)
        a.box((w * s, h - 3, z), (w * s, h - 1, z), LIME)
        a.put(((w - 1) * s, h - 1, z), JADE)


def iwan(p, t):
    through, wide = t == 0, t == 2
    r = 3 if t % 2 == 0 else 2
    jamb = 4 if wide else 3
    y = 1 if through else 2
    h = y + jamb + r + 2
    p.box((-4, y, 11), (4, h - 1, 17), OCHRE)
    p.box((-4, y, 11), (4, h + 1, 11), KILN)
    p.box((-3, h, 12), (3, h, 17), CAP)
    p.box((-1, h, 12), (1, h, 17), RAW)
    p.box((-1, h + 1, 12), (1, h + 1, 17), CAP)
    # 从院里先见亮砂岩唇，再进到红砖拱腹，背后另起一层小券。
    bend(p, 10, y, r, jamb, r + 2, 1, LIME, step="smooth_sandstone")
    bend(p, 11, y, r, jamb, r + 2, 6, KILN, step="brick")
    for z in (12, 15):
        bend(p, z, y, r, jamb, r + 2, 1, RAW, step="mud_brick")
    for s in SIGNS:
        u = (r + 1) * s
        pier(p, u, 10, y + jamb, LIME)
        p.put((u, y + jamb, 10), CUT)
        p.put((u, y + jamb + 1, 10), JADE)
        p.box((u, 1, 11), (u, y + jamb, 11), KILN)
        p.put((u, 1, 11), STONE)
        p.box((u, y + jamb + 3, 10), (u, h + 1, 10), OCHRE)
        p.put((u, h - 2, 10), BLUE)
        p.put((s * r, h - 1, 10), OCHRE)
        p.put((s * r, h, 10), KILN)
        if r == 2:
            p.box((4 * s, 1, 10), (4 * s, h, 10), RAW)
            p.box((4 * s, 1, 10), (4 * s, 2, 10), STONE)
    lapis_band(p, 10, h + 1, 4)
    p.box((-4, h + 2, 11), (4, h + 2, 11), CAP)
    if through:
        p.box((-3, 0, 10), (3, 0, 16), CUT)
        p.box((-2, 0, 10), (2, 0, 16), PALE)
        p.box((-2, 1, 17), (2, 6, 17), RAW)
        bend(p, 17, 1, 2, 2, 4, 1, LIME, step="smooth_sandstone")
        for s in SIGNS:
            p.box((s * 3, 1, 13), (s * 3, 1, 16), "spruce_planks")
            p.put((s * 3, 2, 14), "lantern")
            p.box((s * 3, 2, 15), (s * 3, 3, 16), "bookshelf" if s < 0 else "bamboo_mosaic")
    else:
        p.box((-r, 1, 10), (r, 1, 10), stair("smooth_sandstone", "south"))
        embroidery(p, wide)
        # 顶光与立面小窗的后方均保持通透，灯链不穿过窗心。
        p.box((-1, 4, 17), (1, 7, 17), "dark_oak_fence")
        p.box((-1, 4, 18), (1, 7, 18), "light_blue_stained_glass")
        p.box((-1, 8, 17), (1, 8, 17), NIGHT)
        p.put((0, 8, 17), JADE)
        p.put((0, 7, 17), GOLD)
        for s in SIGNS:
            p.box((s * 2, 4, 17), (s * 2, 7, 17), RAW)
            p.put((s * 2, 3, 17), STONE)
            p.put((s * 2, 7, 17), BLUE)
            p.put((s * 2, 8, 17), KILN)
        p.box((-1, 3, 17), (1, 3, 17), DARK)
        p.box((-1, h, 13), (1, h, 13), "glass")
        p.cut((-1, h + 1, 13), (1, h + 1, 13))
    p.box((0, h - 3, 15), (0, h - 1, 15), "chain")
    p.put((0, h - 4, 15), LAMP)
    p.footings(
        SIDES[t] + "侧伊旺券脚", *[((s * (r + 1), -1, 10), (s * (r + 1), 5, 10)) for s in SIGNS]
    )


def gate(p):
    # 门楼比盲券高出七格，内外两道拱之间留出横向分货的十字路。
    p.cut((-3, 4, 18), (3, 4, 18))
    p.box((-5, 6, 18), (5, 11, 23), OCHRE)
    p.box((-6, 1, 22), (6, 12, 23), RAW)
    p.box((-6, 1, 23), (6, 12, 23), KILN)
    bend(p, 19, 1, 3, 4, 5, 4, KILN, step="brick")
    bend(p, 23, 1, 4, 4, 6, 1, LIME, step="smooth_sandstone")
    lapis_band(p, 23, 12, 6)
    p.box((-6, 13, 22), (6, 13, 22), CAP)
    p.box((-4, 12, 18), (4, 12, 21), CAP)
    p.box((-1, 12, 18), (1, 12, 21), RAW)
    p.box((-1, 11, 19), (1, 11, 19), "glass")
    p.cut((-1, 10, 19), (1, 10, 19))
    p.cut((-1, 12, 19), (1, 12, 19))
    # 收在门洞两侧的木扇，挂链避开中轴。
    for s in SIGNS:
        p.box((4 * s, 1, 18), (4 * s, 4, 21), "air")
        p.box((4 * s, 5, 18), (4 * s, 5, 21), KILN)
        p.box((3 * s, 1, 20), (3 * s, 5, 22), DARK)
        p.box((3 * s, 2, 20), (3 * s, 4, 22), "spruce_planks")
        p.put((3 * s, 3, 22), "chiseled_polished_blackstone")
        p.box((6 * s, 1, 23), (6 * s, 8, 23), RAW)
        p.box((5 * s, 1, 23), (6 * s, 1, 23), STONE)
        p.put((5 * s, 6, 23), JADE)
        p.put((5 * s, 9, 23), TILE)
        p.put((4 * s, 10, 23), TEAL)
        p.put((4 * s, 9, 23), BLUE)
        p.box((2 * s, 5, 21), (2 * s, 8, 21), "chain")
        p.put((2 * s, 4, 21), LAMP)
        p.box((6 * s, 1, 24), (6 * s, 2, 24), STONE)
        p.box((6 * s, 3, 24), (6 * s, 9, 24), RAW)
        p.put((6 * s, 10, 24), CAP)
        p.put((6 * s, 7, 24), KILN)
        p.put((5 * s, 1, 24), STONE)
        p.put((5 * s, 2, 24), "lantern")
    p.footings("南门外券", *[((5 * s, -1, 23), (5 * s, 5, 23)) for s in SIGNS])


def paths(p):
    # 两圈都走满一周，角部不能靠对角跳步通过。
    for r, label in ((8, "绕院看房"), (19, "运货一周")):
        pts = [(x, 1, r) for x in range(-r, r)]
        pts += [(r, 1, z) for z in range(r, -r, -1)]
        pts += [(x, 1, -r) for x in range(r, -r, -1)]
        pts += [(-r, 1, z) for z in range(-r, r + 1)]
        p.walk(label, *pts)
    for x in range(-2, 3):
        p.walk("正门贯通 " + str(x), *((x, 1, z) for z in range(24, 7, -1)))
    p.route(
        "进门分货到东北库",
        (0, 1, 24),
        (0, 1, 19),
        (19, 1, 19),
        (19, 1, -14),
        (17, 1, -14),
        (14, 1, -14),
    )
    p.route(
        "西岸客人进北厅",
        (0, 1, 24),
        (0, 1, 8),
        (-8, 1, 8),
        (-8, 1, -8),
        (0, 1, -8),
        (0, 2, -10),
        (0, 2, -14),
    )
    p.route(
        "东岸客人到东北房",
        (0, 1, 24),
        (0, 1, 8),
        (8, 1, 8),
        (8, 1, -7),
        (10, 2, -7),
        (13, 2, -7),
        (15, 2, -7),
    )


def verify(b, p, wings):
    """关客房、封院门的对照，另验每个镜头能站、能走、能看。"""
    screen = [p.point((x, 1, 17)) for x in range(-2, 3)]
    assert distance(b, b.spawn, p.point((14, 1, -14)), exclude=screen) is not None
    assert distance(b, b.spawn, p.point((0, 1, 8)), exclude=screen) is None
    for t, w in enumerate(wings):
        for s in SIGNS:
            start, end = w.point((7 * s, 1, 9)), w.point((7 * s, 2, 15))
            assert distance(b, start, end, respect_doors=False) == 6
            assert (distance(b, start, end) is not None) == (t == 3 and s == 1)
            assert overhead(b, end) == 8
    assert overhead(b, p.point((0, 1, 8))) is None
    for _, eye, target, _ in b.cameras:
        foot = (round(eye[0]), round(eye[1] - 1.12), round(eye[2]))
        assert distance(b, b.spawn, foot) is not None
        assert first_blocker(b, eye, target) is None


def design() -> Build:
    b = Build((49, 15, 49), "靛井驿", spawn=(24, 2, 48), yaw=180)
    p = b.frame((24, 1, 24))
    # 仅校正预览器未区分的陶瓦、土坯、草料等近似色。
    b.colors.update(
        {
            "white_terracotta": "d2b29e",
            "packed_mud": "907158",
            "hay_block": "cfad38",
            "cyan_glazed_terracotta": "347d8a",
            "terracotta": "a15d42",
            "water_cauldron": "464749",
            "flowering_azalea_leaves": "759453",
            "azalea_leaves": "55733e",
        }
    )
    groundwork(p)
    yard(p)
    wings = [p.frame((0, 0, 0), t) for t in range(4)]
    for t, w in enumerate(wings):
        back_lane(w, t)
        exterior(w, t)
    for t, w in enumerate(wings):
        for s in SIGNS:
            guest(w, t, s)
        depot(w, t)
        turret(w)
        iwan(w, t)
    gate(p)
    paths(p)
    b.camera("从门厅越过浅池看北厅", (24, 3.12, 40), (24, 5.35, 15), 72)
    b.camera("从北厅坐席望向院门", (22, 4.12, 9), (25.5, 4.1, 17), 100)
    b.camera("东厩草料与卧台", (43, 3.12, 13), (44, 3.63, 39), 97)
    b.camera("东翼客房的木榻", (38, 4.12, 18), (39.9, 3.7, 15.2), 100)
    b.shot("cover", (52, 39, 101), (24, 2.2, 27), 54, left_right=((5, 7, 47), (43, 7, 47)))
    verify(b, p, wings)
    return b
