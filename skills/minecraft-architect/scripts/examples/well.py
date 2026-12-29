"""莲照阶井 · Java 1.21.1。以技能 scripts/build.py 加载。南入口，向北下降。"""

from math import cos, sin

from architect import Build, block, split
from architect.access import distance, first_blocker, overhead
from architect.checks import full
from architect.sections import portal

C = 19
W, H, D = 39, 31, 49
LIME = "smooth_sandstone"
ASH = "cut_sandstone"
RED = "smooth_red_sandstone"
RED_CUT = "cut_red_sandstone"
RUST = "terracotta"
TEAL = "dark_prismarine"
JADE = "prismarine_bricks"
BRASS = "waxed_cut_copper"
GOLD = "ochre_froglight"
RELIEF = "chiseled_sandstone"
LAMP = "lantern[hanging=true]"
RAIL = "sandstone_wall"
PILLAR = "bone_block"
FLIGHTS = ((20, 4), (30, 9), (39, 14))  # 每跑首级的 Z 和支撑这一阶的方块 Y
AXES = (5, 10, 15, 19, 24, 28, 34, 38)


def stair(direction, upper=False, stone="smooth_sandstone"):
    return block(stone + "_stairs", facing=direction, half="top" if upper else "bottom")


def cut_ground(b):
    # 地坪 Y=18。导入地形时，以这一层对齐当地路面，保留地下的空气。
    for low, high, stone in (
        (0, 2, "tuff"),
        (3, 4, "packed_mud"),
        (5, 7, "mud_bricks"),
        (8, 11, RUST),
        (12, 12, "packed_mud"),
        (13, 16, "terracotta"),
        (17, 17, "packed_mud"),
        (18, 18, "grass_block"),
    ):
        b.box((0, low, 0), (38, high, 48), stone)
    # 外露剖面的沉积层保持连续，在转角处按同一函数取高。
    for x in range(W):
        for z in range(D):
            if min(x, z, 38 - x, 48 - z) > 2:
                continue
            r = round(1.2 * sin(x * 0.25 + z * 0.17) + 0.9 * cos(z * 0.32 - x * 0.19))
            s = round(0.9 * sin(x * 0.16 - z * 0.19))
            b.box((x, 1, z), (x, 3 + s, z), "tuff")
            b.box((x, 4 + s, z), (x, 6 + r, z), "packed_mud")
            b.box((x, 7 + r, z), (x, 10 + r, z), "mud_bricks")
            b.box((x, 11 + r, z), (x, 13 + s, z), RUST)
            b.box((x, 14 + s, z), (x, 15 + s, z), "granite")
            b.box((x, 16 + s, z), (x, 17, z), "packed_mud")
    # 围岩内梯形开挖。三道横缝保留独立的可站平台。
    for z1, z2, feet in ((2, 19, 4), (20, 29, 9), (30, 38, 14)):
        b.cut((6, feet, z1), (32, 18, z2))
        b.box((6, feet - 1, z1), (32, feet - 1, z2), LIME)
        b.box((5, feet, z1), (5, 18, z2), ASH)
        b.box((33, feet, z1), (33, 18, z2), ASH)
    b.box((6, 4, 1), (32, 18, 1), ASH)
    b.box((6, 4, 20), (32, 8, 20), ASH)
    b.box((6, 9, 30), (32, 13, 30), ASH)
    b.box((6, 14, 39), (32, 18, 39), ASH)
    b.box((5, 18, 0), (33, 18, 48), LIME)
    b.cut((6, 18, 2), (32, 18, 38))
    b.box((10, 14, 39), (28, 18, 43), ASH)
    for z, y in FLIGHTS:
        for x in (10, 28):
            b.box((x, y, z), (x, y + 3, z + 4), ASH)
            b.put((x, y + 2, z + 1), RELIEF)
        for i in range(5):
            if y + i < 18:
                b.cut((11, y + i + 1, z + i), (27, 18, z + i))
            surface = "sandstone" if i in (0, 4) else "smooth_sandstone"
            b.box((11, y + i, z + i), (27, y + i, z + i), stair("south", stone=surface))
            for x in (11, 27):
                b.put((x, y + i, z + i), stair("south", stone="sandstone"))
            # 三道可走的梯带。凸起的边石沿坡收在平台，回程可换到侧梯。
            for x in (14, 24):
                b.put((x, y + i, z + i), RED_CUT)
                b.put((x, y + i + 1, z + i), stair("south", stone="smooth_red_sandstone"))
    for z, y in ((18, 3), (28, 8), (36, 13), (45, 18)):
        b.box((11, y, z), (27, y, z), ASH)
        for x in (12, 14, 24, 26):
            b.put((x, y, z), RED_CUT)
        for x in (17, 21):
            b.put((x, y, z), BRASS)
        for dz in (-1, 1):
            b.put((19, y, z + dz), RED_CUT)
        b.put((19, y, z), JADE)


def pool(b):
    # 全部源水用整块围合。池沿一格深，向心再沉两层，最深处仍有一格厚实底。
    b.box((10, 0, 5), (28, 2, 17), TEAL)
    b.box((11, 3, 5), (27, 3, 17), ASH)
    wet = set()
    for dz in range(-5, 6):
        z = 11 + dz
        radius = min(7, 9 - abs(dz))
        for dx in range(-radius, radius + 1):
            x = C + dx
            deep = 1 + int(abs(dx) <= 5 and abs(dz) <= 3 and abs(dx) + abs(dz) <= 6)
            deep += int(dx * dx + dz * dz <= 8)
            b.put((x, 3 - deep, z), TEAL)
            if (abs(dx) == 4 and abs(dz) == 2) or (dx == 0 and dz == 0):
                b.put((x, 3 - deep, z), "sea_lantern")
            for y in range(4 - deep, 4):
                b.put((x, y, z), "water")
                wet.add((x, y, z))
    for x, y, z in wet:
        if y != 3:
            continue
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if (x + dx, y, z + dz) not in wet:
                b.put((x + dx, y, z + dz), "polished_granite")
    for x, z in ((14, 9), (15, 8), (25, 12), (24, 14)):
        b.put((x, 4, z), "lily_pad")
    return wet


def check_pool(b, wet):
    for x, y, z in wet:
        assert split(b.get((x, y, z)))[0] == "water"
        for dx, dy, dz in ((-1, 0, 0), (1, 0, 0), (0, 0, -1), (0, 0, 1), (0, -1, 0)):
            p = (x + dx, y + dy, z + dz)
            if p not in wet:
                assert full(*split(b.get(p))), ("池壁或池底缺口", p)


def post(p, x, y, z):
    """层高 5 的石柱。横向挑托从柱头下伸，留出三格净空。"""
    for i, mat in enumerate((RED_CUT, PILLAR, PILLAR, RELIEF, RED_CUT)):
        p.put((x, y + i, z), mat)
    for dx, face in ((-1, "east"), (1, "west")):
        p.put((x + dx, y + 3, z), stair(face, True))
    for dz, face in ((-1, "south"), (1, "north")):
        p.put((x, y + 3, z + dz), stair(face, True))


def gallery(p):
    # 西、东两廊共用一张纵剖面，端头与三跑宽梯分别平接。
    spans = []
    for y, far in ((4, 19), (9, 29), (14, 38)):
        p.box((6, y + 4, 2), (10, y + 4, far), LIME)
        p.box((10, y + 4, 2), (10, y + 4, far), RED)
        p.box((5, y + 4, 2), (5, y + 4, far), RED_CUT)
        p.box((7, y - 1, 2), (7, y - 1, far), ASH)
        for z in AXES:
            if z > far:
                break
            p.box((5, y, z), (5, y + 3, z), RED_CUT)
            p.box((6, y + 4, z), (9, y + 4, z), ASH)
            post(p, 10, y, z)
            spans.append(((10, 0, z), (10, y + 4, z)))
        # 小灯龛与内侧座石，留出正中两格连续通路。
        for z in (7, 13, 17, 22, 26, 32, 36):
            if z >= far:
                break
            p.put((5, y + 1, z), RUST)
            p.put((5, y + 2, z), RED_CUT)
            p.put((6, y + 2, z), LAMP)
            p.put((6, y + 3, z), ASH)
            p.put((6, y, z), stair("west", stone="smooth_red_sandstone"))
        if y > 4:
            for z in range(2, far + 1):
                if z in AXES or (y == 9 and z >= 25) or (y == 14 and (24 <= z <= 28 or z >= 35)):
                    continue
                p.put((10, y, z), RAIL)
    p.footings("侧廊分层柱脚", *spans)
    for y, far in ((4, 18), (9, 27), (14, 37)):
        p.walk(f"侧廊 Y={y}", *((8, y, z) for z in range(3, far + 1)))
    # 井口护缘通至入口最上一级，入口两侧用石灯辨方向。
    for z in range(5, 44):
        p.put((10, 19, z), RAIL if z not in AXES else RED_CUT)
        if z in (10, 19, 28, 38):
            p.put((10, 20, z), "lantern")
    for z in (5, 43):
        p.put((10, 19, z), RED_CUT)
        p.put((10, 20, z), RELIEF)
        p.put((10, 21, z), "lantern")


def bridge(b):
    # 北、南两端梁在 z=24、28。柱间保持九格中跨，视线贯穿桥底。
    b.box((10, 13, 24), (28, 13, 28), LIME)
    for z in (24, 28):
        b.box((10, 13, z), (28, 13, z), RED)
        b.box((11, 14, z), (27, 14, z), RAIL)
        b.box((15, 14, z), (23, 14, z), "acacia_fence")
        b.box((16, 13, z), (22, 13, z), RED_CUT)
        for x in (16, 22):
            b.put((x, 12, z), "smooth_sandstone_slab[type=top]")
        for x in (14, 24):
            post(b, x, 9, z)
            b.put((x, 10, z), RELIEF)
            b.put((x, 14, z), RED_CUT)
            b.put((x, 15, z), "lantern")
        for x in (12, 26):
            b.put((x, 12, z), LAMP)
    for x in (14, 24):
        b.box((x, 13, 25), (x, 13, 27), ASH)
    b.footings("横廊四柱", *(((x, 0, z), (x, 13, z)) for x in (14, 24) for z in (24, 28)))
    for y in (9, 14):
        b.walk(f"横廊上下层 Y={y}", *((x, y, 26) for x in range(8, 31)))


def lotus(b):
    # 后壁留一座通高叠涩龛。深色底、铜叶和浅石分别退进，倒映到池内。
    b.box((11, 4, 2), (27, 18, 5), ASH)
    b.box((15, 4, 2), (23, 16, 2), TEAL)
    b.cut((15, 4, 3), (23, 16, 3))
    portal(b, (19, 4, 5), 4, 8, 4, RED_CUT, kind="corbel", band=1)
    portal(b, (19, 4, 4), 4, 7, 4, LIME, kind="corbel", band=1)
    pattern = (
        "    *    ",
        "         ",
        "  o   o  ",
        "    +    ",
        "  + + +  ",
        "+ ++*++ +",
        "++ o*o ++",
        " o+++++o ",
        "  ooooo  ",
        "=== + ===",
        "  ==+==  ",
    )
    mats = {"o": BRASS, "+": "smooth_quartz", "*": GOLD, "=": JADE}
    for j, row in enumerate(pattern):
        for i, tile in enumerate(row):
            if tile != " ":
                b.put((15 + i, 14 - j, 3), mats[tile])
    for x in (15, 23):
        b.put((x, 15, 5), RELIEF)
    for x in (12, 26):
        for y in (4, 9, 14):
            b.box((x, y, 5), (x, y + 3, 5), RED_CUT)
            b.put((x, y + 1, 5), RELIEF)
            b.put((x, y + 2, 5), GOLD)
            b.put((x, y + 3, 6), stair("north", True))
        for y in (8, 13, 18):
            b.box((x - 1, y, 5), (x + 1, y, 5), LIME)
            b.box((x - 1, y, 6), (x + 1, y, 6), "smooth_red_sandstone_slab[type=top]")
    b.box((11, 18, 5), (27, 18, 5), RED)
    b.box((11, 19, 5), (27, 19, 5), RAIL)


def pavilion(b):
    # 后侧地面乘凉亭。四角挑檐，中央小顶收窄，避免把井口遮住。
    for z in (1, 5):
        for x in (12, 16, 22, 26):
            post(b, x, 19, z)
        b.box((12, 23, z), (26, 23, z), RED_CUT)
        for x in (14, 24):
            b.put((x, 22, z), LAMP)
    b.box((12, 23, 2), (26, 23, 4), LIME)
    b.box((11, 24, 0), (27, 24, 6), "smooth_sandstone_slab")
    for x in (14, 19, 24):
        for h, r in enumerate((2, 1, 0)):
            b.box((x - r, 24 + h, 3 - r), (x + r, 24 + h, 3 + r), RED if h == 0 else LIME)
        b.put((x, 27, 3), "sandstone_wall")
    b.box((17, 25, 1), (21, 25, 5), RED_CUT)
    b.box((18, 26, 2), (20, 26, 4), LIME)
    b.put((19, 27, 3), RED)
    b.put((19, 28, 3), BRASS)
    b.put((19, 29, 3), "lightning_rod")
    b.footings("地面亭柱", *(((x, 17, z), (x, 23, z)) for x in (12, 16, 22, 26) for z in (1, 5)))


def garden(p):
    p.box((3, 18, 0), (5, 18, 48), "packed_mud")
    p.box((5, 18, 1), (9, 18, 47), LIME)
    p.box((6, 18, 1), (6, 18, 47), ASH)
    p.box((9, 18, 5), (9, 18, 43), ASH)
    for z in (7, 17, 26, 36, 45):
        p.box((3, 18, z - 1), (5, 18, z + 1), "moss_block")
        p.put((3, 19, z), "flowering_azalea")
        p.put((4, 19, z - 1), "azalea")
        p.put((4, 19, z + 1), "azalea")
    for z in (10, 19, 28, 38, 43):
        p.box((5, 18, z), (9, 18, z), ASH)
    p.box((1, 18, 46), (5, 18, 48), LIME)
    p.put((4, 18, 46), "moss_block")


def tree(b, x, z, mirror=False):
    p = b.frame((x, 19, z), mirror=mirror)
    p.put((0, -1, 0), "grass_block")
    p.box((0, 0, 0), (0, 3, 0), "acacia_log")
    p.box((0, 3, 0), (2, 3, 0), "acacia_log[axis=x]")
    p.box((2, 4, 0), (2, 5, 0), "acacia_log")
    p.box((0, 2, -1), (0, 2, -2), "acacia_log[axis=z]")
    p.put((0, 3, -2), "acacia_log")
    for a, h, c, r in ((0, 4, -2, 2), (2, 5, 0, 3), (0, 4, 2, 2), (2, 6, 0, 2)):
        for dx in range(-r, r + 1):
            for dz in range(-r, r + 1):
                if dx * dx + dz * dz <= r * r + 1 and split(p.get((a + dx, h, c + dz)))[0] == "air":
                    p.put((a + dx, h, c + dz), "acacia_leaves[persistent=true]")


def check_edges(b):
    # 连续的临空边只允许护栏或实心柱脚。平接平台的通道另作逐格步行验证。
    edges = []
    for x in (10, 28):
        for y, lo, hi in ((19, 5, 43), (14, 5, 24), (14, 28, 34), (9, 5, 24)):
            edges.extend((x, y, z) for z in range(lo, hi + 1))
    for y, z in ((19, 5), (14, 24), (14, 28)):
        edges.extend((x, y, z) for x in range(11, 28))
    for pt in edges:
        name, props = split(b.get(pt))
        assert name in (RAIL, "acacia_fence") or full(name, props), ("临空缺栏", pt)


def walks(b):
    feet = {z: 4 for z in range(17, 20)}
    for start, low in FLIGHTS:
        for z in range(start, 49):
            feet[z] = min(low + 5, low + 1 + z - start)
    for x in (12, 16, 19, 22, 26):
        run = [(x, feet[z], z) for z in range(17, 48)]
        b.walk(f"从南口下井 x={x}", *reversed(run))
        b.walk(f"由池畔返回 x={x}", *run)
    b.route("南口到水边", (19, 19, 47), (19, 14, 36), (19, 9, 26), (19, 4, 17))
    b.route(
        "经西廊到横桥再从东廊回梯",
        (19, 14, 36),
        (8, 14, 36),
        (8, 14, 26),
        (19, 14, 26),
        (30, 14, 26),
        (30, 14, 36),
        (19, 14, 36),
    )
    b.route("东下廊看水", (19, 9, 26), (30, 9, 26), (30, 9, 12), (29, 9, 12))
    b.route(
        "西廊回程",
        (8, 4, 12),
        (8, 4, 18),
        (12, 4, 18),
        (12, 9, 26),
        (12, 14, 36),
        (12, 19, 45),
        (19, 19, 47),
    )
    b.route("地面绕井至亭", (19, 19, 47), (8, 19, 47), (8, 19, 3), (19, 19, 3))
    assert overhead(b, (19, 9, 26)) == 13
    assert overhead(b, (19, 14, 36)) is None
    assert overhead(b, (19, 4, 17)) is None


def views(b):
    shots = (
        ("柱厅临池", (17, 9, 25), (20, 8.3, 11), 94),
        ("南口入井", (19, 19, 44), (19, 14.6, 20), 79),
        ("横桥俯池", (21, 14, 25), (18, 11, 8), 94),
        ("池畔回望", (11, 4, 11), (19, 9.1, 27), 82),
    )
    for name, feet, target, fov in shots:
        x, y, z = feet
        assert distance(b, b.spawn, feet) is not None, name
        # 桥面朝前站近栏边，身体仍在 Z=25 的踏面上。
        eye = (x - 0.46, y + 1.12, z - 0.39) if name == "横桥俯池" else (x, y + 1.12, z)
        b.camera(name, eye, target, fov)
    # 三段高差和最低停驻点均能看见同一个水面格，梁、灯、栏均参与遮挡测试。
    view = (19, 3.38, 11)
    assert split(b.get((19, 3, 11)))[0] == "water"
    for x, y, z in ((19, 19, 44), (19, 14, 36), (17, 9, 25), (19, 4, 17)):
        blocked = first_blocker(b, (x, y + 1.12, z), view)
        assert blocked is None, ("水面被挡", (x, y, z), blocked)
    b.shot("cover", (36, 43, 50), (19, 18, 18), 69, left_right=((10, 18, 15), (28, 18, 15)))


def design():
    b = Build((W, H, D), "莲照阶井", spawn=(19, 19, 47), yaw=180)
    # 诊断渲染中区分红砂岩、陶瓦与砂岩砌面。蓝图写入的仍是原版方块。
    b.colors.update(
        {
            LIME: "eed8a8",
            ASH: "ddbd8c",
            RELIEF: "dbb883",
            PILLAR: "e4d8b7",
            RUST: "a76045",
            RED: "be6934",
            RED_CUT: "b96132",
            "smooth_red_sandstone_stairs": "be6934",
            "smooth_red_sandstone_slab": "be6934",
            "sandstone_stairs": "ddbd8c",
            "smooth_sandstone_stairs": "edd3a4",
            "smooth_sandstone_slab": "edd3a4",
            "sandstone_wall": "e7cb97",
            "acacia_leaves": "768b3a",
            "acacia_log": "615343",
        }
    )
    cut_ground(b)
    wet = pool(b)
    for p in (b, b.frame((38, 0, 0), mirror=True)):
        gallery(p)
        garden(p)
    bridge(b)
    lotus(b)
    pavilion(b)
    for x, z, flip in ((3, 11, False), (4, 35, False), (35, 17, True), (34, 40, True)):
        tree(b, x, z, flip)
    check_pool(b, wet)
    check_edges(b)
    walks(b)
    views(b)
    return b
