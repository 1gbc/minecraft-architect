"""雨后石阶 · 以奥扬泰坦博一类院落为起点的原创山村，Java 1.21.1。

从北向南依次看剖面。脚点在地坪上一格。每一档田、沟、阶各自从标高表取数。
运行 python -B <技能>/scripts/build.py <本文件> --views iso,top,cut,cameras,cover
"""

from random import Random

from architect import Build, block, split
from architect.access import distance, overhead
from architect.checks import full

# 坡段取北端较高、南端较低。三个连续石阶升高三格。
FLIGHTS = (17, 26, 34, 41)
SPAWN = (23, 3, 46)
STONE = "polished_andesite"
SILL = "polished_tuff"
BEAM = "stripped_spruce_log[axis=x]"
TIE = "stripped_spruce_log[axis=z]"
LAMP = "lantern[hanging=true]"
LEAF = "azalea_leaves[persistent=true]"
BLOOM = "flowering_azalea_leaves[persistent=true]"


def step_y(z):
    return 2 + sum(min(3, max(0, k + 3 - z)) for k in FLIGHTS)


def bench(x):
    """同一坡面逐段外鼓或后缩，保持与巷边桥面的接缝。"""
    if x <= 20:
        shift = -2 if x < 3 else -1 if x < 6 else 0 if x < 11 else 1 if x < 17 else 0
        return [(20, 14), (27 + shift, 11), (34 + shift, 8), (41 + shift, 5), (48, 2)]
    shift = 0 if x < 31 else 1 if x < 38 else 0 if x < 42 else -1 if x < 46 else -2
    return [(25, 11), (33 + shift, 8), (40 + shift, 5), (48, 2)]


def terrain(b):
    """墙体贯穿表土、垫层与岩芯。临沟一侧留出不踩田的地头。"""
    supports = []
    for x in (*range(21), *range(27, 49)):
        end = -1
        for i, (face, y) in enumerate(bench(x)):
            start = end + 1
            end = face
            for z in range(start, face + 1):
                b.box((x, 0, z), (x, y - 2, z), "stone")
                # 耕层下面是土，院坪下面是垫石。田坎的砌体一直延伸到转角。
                b.put((x, y - 1, z), "dirt" if i else "tuff")
                b.put((x, y, z), "grass_block" if i else "packed_mud")
                if z == face:
                    b.box((x, max(0, y - 3), z), (x, y - 1, z), "tuff_bricks")
                    b.put((x, y, z), SILL)
                    supports.append(((x, 0, z), (x, y, z)))
                    if i:
                        b.put((x, y + 1, z), "tuff_brick_wall")
                elif i and x in (0, 48):
                    b.put((x, y - 1, z), "tuff_bricks")
                    b.put((x, y, z), SILL)
                    b.put((x, y + 1, z), "tuff_brick_wall")
                elif i and x in (19, 20, 27, 28):
                    b.put((x, y, z), "packed_mud")
            # 每一折的侧面也砌实，转角墙在高台一侧。
            if i:
                for adj in (x - 1, x + 1):
                    if (0 <= adj <= 20 or 27 <= adj <= 48) and bench(adj)[i][0] < face:
                        for z in range(bench(adj)[i][0] + 1, face + 1):
                            b.box((x, y - 2, z), (x, y - 1, z), "tuff_bricks")
                            b.put((x, y, z), SILL)
                            b.put((x, y + 1, z), "tuff_brick_wall")
    b.footings("沿每道田坎，从岩芯到压顶", *supports)


def crops(b):
    # 地头用实地连到阶道，七道槽按等高线布置，水面与耕土等高。
    # 仅田边野花选种使用随机数。田埂、渠岸和槽底各自连续铺设。
    flowers = Random(782)
    species = (("potatoes", 7), ("wheat", 7), ("carrots", 7), ("beetroots", 3))
    channels = [
        (10, 15, 11, 24),
        (10, 16, 8, 31),
        (10, 15, 5, 38),
        (10, 15, 2, 45),
        (32, 43, 8, 29),
        (32, 43, 5, 36),
        (32, 43, 2, 43),
    ]
    wet = {(x, y, z) for a, c, y, z in channels for x in range(a, c + 1)}
    for x in (*range(7, 19), *range(29, 48)):
        steps = bench(x)
        for i, (end, y) in enumerate(steps[1:], 1):
            for z in range(steps[i - 1][0] + 2, end):
                if z == end - 1 and any(bench(t)[i][0] < end for t in (x - 1, x + 1)):
                    continue
                if (x, y, z) in wet:
                    b.put((x, y - 1, z), "tuff")
                    b.put((x, y, z), "water")
                    continue
                if any((x + u, y, z + v) in wet for u, v in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                    b.put((x, y, z), "mud_bricks")
                    if x % 5 == 1 and (x - 1, y, z) not in wet and (x + 1, y, z) not in wet:
                        b.put((x, y + 1, z), "hay_block[axis=x]")
                    continue
                if x in (7, 47) or (x + z * 3) % 31 == 0:
                    plant = flowers.choice(("short_grass", "dandelion", "fern", "azalea"))
                    b.put((x, y + 1, z), plant)
                    continue
                assert min(max(abs(x - u), abs(z - v)) for u, h, v in wet if h == y) <= 4
                k = (i + int(x > 13) + int(x > 27) + int(x > 36) + int(z % 7 == 3)) % 4
                crop, age = species[k]
                b.put((x, y, z), "farmland[moisture=7]")
                b.put((x, y + 1, z), block(crop, age=age))
    for a, c, y, z in channels:
        for x in (a - 1, c + 1):
            b.put((x, y, z), "andesite")
        b.put(((a + c) // 2, y + 1, z), "spruce_trapdoor[half=bottom]")


# 断面自北向南排列。高度只决定岩体轮廓，花草只按位置落在苔面上。
PLANTS = {"a": "azalea", "g": "short_grass", "d": "dandelion", "f": "fern", "l": LEAF}

# 西脊每行给出五个标高和七格植被。步道占中间三格，共用一个标高。
WEST_RIDGE = (
    (13, 13, 11, 11, 11, "ag....."),
    (12, 13, 11, 11, 11, "dg....."),
    (14, 12, 11, 11, 11, "l......"),
    (15, 14, 12, 11, 11, "f......"),
    (16, 14, 13, 11, 11, "......f"),
    (15, 15, 14, 12, 11, ".g...dg"),
    (18, 18, 15, 13, 11, "df...l."),
    (17, 17, 16, 12, 12, "lg...fl"),
    (18, 19, 16, 12, 10, ".d....f"),
    (17, 18, 16, 13, 12, ".....gl"),
    (17, 16, 16, 12, 12, ".f...gg"),
    (18, 17, 16, 12, 10, "fg...fd"),
    (17, 18, 16, 14, 12, ".d....f"),
    (18, 17, 16, 13, 10, "d......"),
    (17, 17, 16, 13, 12, "a....lf"),
    (17, 17, 16, 12, 12, ".....d."),
    (17, 17, 16, 13, 12, "a....dl"),
    (17, 17, 16, 13, 11, ".....g."),
    (17, 16, 16, 13, 12, "da...ad"),
    (18, 17, 16, 14, 10, "l.....l"),
    (15, 15, 14, 12, 8, "a..ff.d"),
    (13, 12, 12, 8, 6, "aa.l.d."),
    (11, 10, 10, 6, 5, "gl....f"),
    (8, 9, 8, 6, 2, "ld.d.df"),
    (8, 6, 6, 4, 2, "dd..lld"),
    (5, 5, 4, 2, 2, "d.ld.dg"),
    (2, 3, 2, 2, 2, "dfda.dl"),
    (4, 4, 2, 2, 2, "......."),
)

# 北崖每行从 x=27 排到 48。
NORTH_RIDGE = (
    (
        (14, 15, 15, 16, 16, 16, 17, 18, 18, 18, 17, 17, 16, 16, 15, 16, 16, 16, 17, 17, 17, 16),
        "..dfag...dgdaa....a...",
    ),
    (
        (13, 14, 14, 14, 15, 16, 17, 17, 17, 17, 16, 16, 15, 14, 14, 14, 15, 15, 16, 16, 15, 15),
        "dddag.a....a.......g.a",
    ),
    (
        (13, 13, 13, 13, 14, 14, 16, 16, 17, 16, 16, 14, 14, 14, 13, 13, 14, 14, 15, 16, 15, 15),
        "f....dg.....g.af.dd.a.",
    ),
    (
        (12, 11, 12, 12, 13, 13, 15, 15, 16, 15, 14, 14, 13, 13, 12, 13, 12, 13, 14, 14, 13, 13),
        "a...g.fgd.....g..gf..d",
    ),
    (
        (11, 11, 11, 12, 12, 13, 14, 14, 14, 14, 13, 14, 12, 11, 12, 12, 12, 13, 13, 13, 13, 13),
        "...dgg...a..d..ff.gd.a",
    ),
)


def spur(b):
    """沿西侧岩脊走到田前。阶道贴岩，山脊边缘有护墙。"""
    for z, (outer, crest, walk, shoulder, toe, plants) in enumerate(WEST_RIDGE, 21):
        heights = (outer, crest, walk, walk, walk, shoulder, toe)
        for x, (h, mark) in enumerate(zip(heights, plants, strict=True)):
            b.cut((x, 0, z), (x, 21, z))
            b.box((x, 0, z), (x, h - 1, z), "stone")
            b.put((x, h, z), "moss_block")
            if z == 48:
                b.put((x, h, z), SILL)
                b.put((x, h + 1, z), "tuff_brick_wall")
            elif x in (2, 3, 4) and z <= 40:
                if x == 3 and z in range(24, 29):
                    b.put((x, h, z), "andesite_stairs[facing=south]")
                elif x == 3 or (x == 4 and z <= 22):
                    b.put((x, h, z), "coarse_dirt")
                else:
                    b.put((x, h + 1, z), "spruce_fence" if x == 4 else "andesite_wall")
                if z == 40:
                    b.put((x, h + 1, z), "andesite_wall")
            elif mark != ".":
                b.put((x, h + 1, z), PLANTS[mark])
    for z in (22, 29, 35):
        step = 12 + min(5, max(0, z - 23))
        b.put((2, step, z), "tuff_bricks")
        b.put((2, step + 1, z), "lantern")
    b.walk(
        "从上田转上岩脊",
        *((x, 12, 21) for x in range(19, 2, -1)),
        *((3, 12 + min(5, max(0, z - 23)), z) for z in range(22, 40)),
    )


def street(b):
    """巷净宽两格。右沟分成五段静水，过院门、过田埂处以整石覆上。"""
    east_cross = {20, 21, 22, 29, 30, 37, 38, 44, 45}
    west_cross = {15, 16, 22, 23, 29, 30, 37, 38, 44, 45}
    for z in range(49):
        y = step_y(z)
        rising = any(k <= z <= k + 2 for k in FLIGHTS)
        for x in range(21, 27):
            b.box((x, 0, z), (x, y - 1, z), "tuff")
            b.put((x, y, z), SILL)
        for x in (22, 23):
            b.put((x, y, z), "andesite_stairs[facing=north]" if rising else STONE)
        for x, crossing in ((21, west_cross), (26, east_cross)):
            if z not in crossing:
                b.put((x, y + 1, z), "tuff_brick_wall")
                if z in (6, 14, 24, 32, 39, 47):
                    b.put((x, y + 1, z), "tuff_bricks")
                    b.put((x, y + 2, z), "lantern")
        if z not in east_cross:
            b.put((24, y + 1, z), "spruce_fence")
        else:
            b.box((24, y, z), (26, y, z), STONE)
        if z in (0, 48):
            b.box((21, y + 1, z), (26, y + 1, z), "tuff_brick_wall")
    for start, end in ((2, 15), (20, 24), (29, 32), (37, 39), (44, 46)):
        y = step_y(start)
        for z in range(start, end + 1):
            b.put((25, y - 1, z), "water")
            if z not in east_cross:
                b.put((25, y, z), "air")
    for x in (22, 23):
        b.walk(f"双列登阶 x={x}", *((x, step_y(z) + 1, z) for z in range(47, 1, -1)))
    for zs, first, last in ((west_cross - {15, 16}, 19, 23), (east_cross - {20, 21, 22}, 23, 28)):
        for z in sorted(zs):
            b.walk(
                f"通往田埂 {first}→{last} z={z}",
                *((x, step_y(z) + 1, z) for x in range(first, last + 1)),
            )


def tree(p, x, z, lean=1):
    """一枝偏冠挡住院角。脚下留出转入院门的两格通道。"""
    p.put((x, 0, z), "grass_block")
    p.box((x, 1, z), (x, 4, z), "spruce_log")
    p.box((x, 4, z), (x + lean, 4, z), "spruce_log[axis=x]")
    p.box((x + lean, 4, z), (x + lean, 6, z), "spruce_log")
    for h, r, d in ((4, 1, -lean), (5, 2, 0), (6, 2, lean), (7, 1, lean)):
        for u in range(-r, r + 1):
            for v in range(-r, r + 1):
                if u * u + v * v > r * r + 1 or (u == 0 and v == 0 and h < 6):
                    continue
                q = (x + d + u, h, z + v)
                if split(p.get(q))[0] == "air":
                    p.put(q, BLOOM if (2 * u + v + h) % 8 == 0 else LEAF)


def hut(p, r, height, role, fresh):
    """前墙沿局部 x 轴，门外向 +z。后墙在 -4。檐下留两格以上通路。"""
    p.box((-r, 0, -4), (r, 0, 0), "packed_mud")
    p.shell((-r, 1, -4), (r, height, 0), "andesite", floor=False, ceiling=False)
    p.shell((-r, 1, -4), (r, 1, 0), "tuff_bricks", floor=False, ceiling=False)
    for x in (-r, r):
        for z in (-4, 0):
            p.box((x, 1, z), (x, height, z), STONE)
    p.footings(role + "的四角", *[((x, -2, z), (x, height, z)) for x in (-r, r) for z in (-4, 0)])
    for x in (-r + 1, r - 1):
        p.put((x, 2, 0), "air")
        p.put((x, 3, 0), SILL)
    p.cut((0, 1, 0), (0, 2, 0))
    p.box((-1, 3, 0), (1, 3, 0), BEAM)
    for x in (-1, 1):
        p.box((x, 1, 0), (x, 2, 0), STONE)
    p.put((0, 0, 0), SILL)
    # 斜撑和穿梁封住陡屋面下面的对角缝，山墙退在檐下。
    wood = "bamboo_mosaic" if fresh else "oak"
    for x in (-r, r):
        for z in range(-4, 1):
            top = height + 2 - abs(z + 2)
            p.box((x, height, z), (x, top, z), "andesite")
        p.put((x, height + 1, -2), "spruce_fence")
    for x in (-r + 1, r - 1):
        p.box((x, height, -5), (x, height, 1), TIE)
    for z in range(-5, 2):
        rise = 3 - abs(z + 2)
        if rise:
            p.box((-r, height + rise - 1, z), (r, height + rise - 1, z), BEAM)
        if rise < 3:
            p.box(
                (-r, height + rise, z),
                (r, height + rise, z),
                block(wood + "_stairs", facing="north" if z > -2 else "south"),
            )
        else:
            p.box((-r, height + rise, z), (r, height + rise, z), "stripped_oak_log[axis=x]")
            p.box((-r, height + rise + 1, z), (r, height + rise + 1, z), "oak_slab")
    if height == 4:
        for x in (-r + 1, r - 1):
            p.put((x, height - 1, 1), "spruce_trapdoor[half=top]")
        p.put((0, 3, 1), LAMP)
    p.put((0, height + 1, -2), LAMP)
    # 全部陈设为普通状态。稻草、南瓜可直接采下，工具保留可操作面。
    if role == "仓房":
        p.box((-r + 1, 1, -3), (-1, 2, -2), "hay_block[axis=x]")
        p.box((1, 1, -3), (r - 1, 1, -3), "pumpkin")
        p.put((r - 1, 1, -2), "hay_block")
        p.put((r - 1, 2, -2), "lantern")
        p.put((1, 1, -1), "crafting_table")
        p.put((1, 2, -1), "lantern")
        p.put((-1, 1, -1), "spruce_slab")
        p.put((-1, 2, -2), "red_wool")
        p.put((2, 2, -3), "yellow_wool")
    elif role == "织屋":
        p.box((-r + 1, 1, -3), (-2, 1, -3), "red_wool")
        p.put((-2, 2, -3), "white_wool")
        p.put((-1, 1, -3), "loom[facing=south]")
        p.box((1, 1, -3), (r - 1, 1, -3), "stripped_spruce_log[axis=x]")
        p.put((r - 1, 2, -3), "lantern")
        p.put((1, 2, -3), "yellow_wool")
        p.box((1, 1, -2), (r - 1, 1, -2), "cyan_carpet")
    elif role == "灶屋":
        p.put((-2, 1, -3), "cauldron")
        p.put((-1, 1, -3), "polished_blackstone")
        p.put((-1, 2, -3), "lantern")
        p.box((1, 1, -3), (2, 1, -3), "spruce_slab")
        p.put((2, 1, -2), "pumpkin")
        p.put((2, 1, -1), "crafting_table")
    else:
        for x in (-r + 1, r - 1):
            p.box((x, 1, -3), (x, 1, -1), "spruce_slab")
        p.box((-1, 1, -3), (1, 1, -3), "orange_carpet")
        p.put((0, 1, -3), "yellow_carpet")
        p.put((1, 1, -2), "red_carpet")
        p.put((-1, 1, -2), "red_carpet")


def court(b, p, label, street_pt, east):
    """四屋只向共同的露天院子开门，院墙仅有一个带两层门框的出口。"""
    p.shell((0, 1, 0), (20, 2, 20), "tuff_bricks", floor=False, ceiling=False)
    p.shell((0, 3, 0), (20, 3, 20), "polished_tuff_slab", floor=False, ceiling=False)
    for x in (0, 20):
        for z in (0, 20):
            p.box((x, 1, z), (x, 3, z), SILL)
    for x in (19, 20):
        p.box((x, 1, 14), (x, 4, 18), STONE if x == 20 else SILL)
        p.box((x, 4, 14), (x, 4, 18), SILL if x == 20 else STONE)
    p.cut((20, 1, 15), (20, 3, 17))
    p.cut((19, 1, 16), (19, 2, 16))
    p.box((19, 3, 15), (19, 3, 17), TIE)
    p.box((19, 5, 14), (20, 5, 18), "andesite_slab")
    for x in (19, 20):
        for z in (14, 18):
            p.put((x, 1, z), "tuff_bricks")
    p.put((20, 4, 16), "chiseled_tuff_bricks")
    p.put((20, 3, 16), LAMP)
    for u in (5, 14):
        p.put((u, 3, 20), STONE)
        p.put((u, 4, 20), "lantern")
    p.box((14, 0, 16), (20, 0, 16), "mud_bricks")
    p.box((14, 0, 10), (14, 0, 16), "mud_bricks")
    p.box((6, 0, 9), (14, 0, 11), "mud_bricks")
    p.box((9, 0, 6), (11, 0, 14), "mud_bricks")
    # 十字砖路在院心合拢，磨制凝灰岩围住方形夯土坪。
    p.box((8, 0, 8), (12, 0, 12), SILL)
    p.box((9, 0, 9), (11, 0, 11), "packed_mud")
    court_center = p.point((10, 1, 10))
    gate = p.point((19, 1, 16))
    entries = [
        ((10, 0, 5), 0, 4, 4, "织屋" if east else "居屋"),
        ((15, 0, 10), 1, 3, 3, "灶屋"),
        ((10, 0, 15), 2, 3, 3, "仓房"),
        ((5, 0, 10), 3, 3, 4 if east else 3, "居屋" if east else "织屋"),
    ]
    for i, (at, turn, r, height, role) in enumerate(entries):
        local = p.frame(at, turn)
        hut(local, r, height, role, (i == 2 if east else i == 0))
        b.route(
            label + "·" + role,
            street_pt,
            gate,
            p.point((14, 1, 14)),
            court_center,
            local.point((0, 1, 0)),
            local.point((0, 1, -2)),
        )
    for x, z in ((3, 3), (16, 3), (3, 16)):
        p.box((x - 1, 0, z - 1), (x + 1, 0, z + 1), "grass_block")
        p.put((x + 1, 1, z), "azalea")
        p.put((x - 1, 1, z - 1), "dandelion")
    tree(p, 3, 16)
    tree(p, 16, 3, -1)
    p.box((6, 1, 15), (6, 1, 17), "hay_block[axis=z]")
    p.put((6, 2, 17), "hay_block")
    p.put((6, 1, 14), "pumpkin")
    # 晒毯与分拣台退到行走十字的两侧。
    for z, color in enumerate(("red", "yellow", "red", "cyan"), 6):
        p.box((6, 1, z), (8, 1, z), color + "_carpet")
    p.put((13, 1, 7), "crafting_table")
    p.put((13, 1, 6), "cauldron")
    p.put((12, 1, 6), "pumpkin")
    p.put((6, 1, 12), "stripped_spruce_log")
    p.put((6, 2, 12), "lantern")
    for x in (1, 19):
        p.put((x, 0, 19), "grass_block")
        p.put((x, 1, 19), "azalea")
    assert all(overhead(b, p.point((u, 1, v))) is None for u in range(7, 14) for v in range(7, 14))
    assert distance(b, street_pt, court_center) is not None
    assert distance(b, street_pt, court_center, exclude=[gate]) is None


def outcrop(b):
    # 北端岩脊从阶道往东升起，转角压入东院后墙。
    for z, (heights, plants) in enumerate(NORTH_RIDGE):
        for x, (h, mark) in enumerate(zip(heights, plants, strict=True), 27):
            b.box((x, 11, z), (x, h, z), "stone")
            b.put((x, h, z), "moss_block")
            if mark != ".":
                b.put((x, h + 1, z), PLANTS[mark])
    b.box((48, 11, 5), (48, 11, 25), "tuff_bricks")
    b.box((48, 12, 5), (48, 12, 25), "tuff_brick_wall")


def confirm_water(b):
    """每一格水单独复查底与四边，须紧邻完整实体或其他水格。"""
    import numpy as np

    wet = b.data == b.index("water")
    for y, z, x in np.argwhere(wet):
        for dx, dy, dz in ((0, -1, 0), (1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1)):
            pt = (x + dx, y + dy, z + dz)
            name, props = split(b.get(pt))
            assert name == "water" or full(name, props), (pt, name)
    for y, z, x in np.argwhere(b.data == b.index("farmland[moisture=7]")):
        assert wet[y, max(0, z - 4) : z + 5, max(0, x - 4) : x + 5].any(), (x, y, z)


def confirm_edges(b):
    """从出生点按路线检测器的模型扩展，排查地图边缘和两格以上落差。"""
    from collections import deque

    from architect.checks import Paths
    from architect.states import DIRS, VECTORS

    paths = Paths(b)
    seen = {SPAWN}
    todo = deque([SPAWN])
    while todo:
        p = x, y, z = todo.popleft()
        for side, (dx, dz) in VECTORS.items():
            u, v = x + dx, z + dz
            assert 0 <= u < b.size[0] and 0 <= v < b.size[2], ("无护栏的地块边界", p)
            assert not all(paths.open[paths.idx((u, h, v))] for h in (y + 1, y, y - 1, y - 2)), (
                "临空",
                p,
                side,
            )
            for dy in (0, 1, -1):
                t = (u, y + dy, v)
                if t in seen or not paths.ok(t):
                    continue
                if dy == 1 and not paths.can_step(p, t, side, False):
                    continue
                if dy == -1 and not paths.can_step(t, p, DIRS[(DIRS.index(side) + 2) % 4], False):
                    continue
                todo.append(t)
                seen.add(t)


def design() -> Build:
    b = Build((49, 23, 49), "雨后石阶 · 两座共院", spawn=SPAWN, yaw=180)
    # 诊断渲染器未替作物设置颜色，补上成熟块和石料的近似色。
    b.colors.update(
        wheat="d4b24f",
        carrots="73a139",
        potatoes="94ac4d",
        beetroots="6f973e",
        hay_block="d3a03e",
        farmland="705139",
        pumpkin="cb782d",
        cauldron="4a4d50",
        polished_tuff="666d64",
        tuff_bricks="71776d",
        polished_andesite="999997",
        stone="888988",
        andesite="939493",
        packed_mud="977254",
        loom="ad7755",
        crafting_table="956238",
        bamboo_mosaic_stairs="d9b852",
    )
    terrain(b)
    crops(b)
    spur(b)
    street(b)
    outcrop(b)
    court(b, b.frame((0, 14, 0)), "上院", (22, 15, 16), False)
    court(b, b.frame((47, 11, 5), mirror=True), "下院", (23, 12, 21), True)
    b.route(
        "最低田埂经石阶至上院仓房",
        (18, 3, 44),
        (22, 3, 44),
        (22, 6, 38),
        (22, 9, 30),
        (22, 12, 23),
        (22, 15, 16),
        (19, 15, 16),
        (14, 15, 14),
        (10, 15, 14),
        (10, 15, 15),
        (10, 15, 17),
    )
    # 抄近路不能代替验收。沿这条中心线一口气走到草捆旁。
    b.walk(
        "收获到入仓的四十九步",
        *((x, 3, 44) for x in range(18, 23)),
        *((22, step_y(z) + 1, z) for z in range(43, 15, -1)),
        *((x, 15, 16) for x in range(21, 13, -1)),
        (14, 15, 15),
        (14, 15, 14),
        *((x, 15, 14) for x in range(13, 9, -1)),
        (10, 15, 15),
        (10, 15, 16),
        (10, 15, 17),
    )
    b.route(
        "东田跨渠进下院",
        (29, 6, 37),
        (26, 6, 37),
        (23, 6, 37),
        (23, 12, 21),
        (27, 12, 21),
        (28, 12, 21),
        (33, 12, 19),
        (37, 12, 15),
        (37, 12, 10),
        (37, 12, 8),
    )
    cameras = [
        ("岩脊回望阶田与两院", (3, 17, 39), (26, 13.8, 18), 73),
        ("田埂看下院两重门框", (19, 12, 23), (27, 13.7, 20.5), 73),
        ("从仓门看四屋共院", (13, 15, 13), (8, 17.2, 6.7), 103),
        ("仓房里的分拣台", (10, 15, 18), (10.2, 15.8, 15), 106),
    ]
    for label, foot, target, fov in cameras:
        x, y, z = foot
        assert full(*split(b.get((x, y - 1, z))))
        assert all(split(b.get((x, t, z)))[0] == "air" for t in (y, y + 1))
        b.camera(label, (x, y + 1.12, z), target, fov)
        b.route("出生点到机位·" + label, SPAWN, foot)
        assert distance(b, SPAWN, foot) is not None
    b.shot("cover", (47, 49, 117), (24, 5.4, 24), 49, left_right=((10, 21, 3), (37, 17, 22)))
    confirm_water(b)
    confirm_edges(b)
    return b
