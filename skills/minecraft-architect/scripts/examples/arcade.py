"""双券天街。南北贯穿的下穿街道，独立临街铺面和拱肋天窗。"""

from itertools import pairwise

from architect import Build
from architect.sections import bay_axes, portal

O = "waxed_oxidized_cut_copper"
O_SLAB = "waxed_oxidized_cut_copper_slab"
P = "smooth_sandstone"
C = "cut_sandstone"
W = "stone_bricks"
D = "polished_deepslate"
B = "bricks"
G = "glass"
T = "tuff_bricks"
A = "waxed_cut_copper"
AX = bay_axes(19, [1, 1, 1], start=3, min_clear=5)
TALL = (10, 12, 13, 14, 15, 15, 16)
assert AX == (3, 9, 15, 21)


def street(b):
    b.box((0, 0, 0), (30, 0, 24), "stone_bricks")
    for x in range(31):
        k = abs(x - 15)
        for z in range(25):
            if k <= 2:
                b.put((x, 0, z), "smooth_stone")
            elif k == 3:
                b.put((x, 0, z), D if z not in AX else A)
            elif k <= 7:
                b.put((x, 0, z), "smooth_sandstone" if z in AX else "polished_diorite")
            elif 3 < z < 21 and k < 14:
                b.put((x, 0, z), "spruce_planks")
    for x in range(13, 18):
        b.walk(f"关店·南北街 x={x}", *((x, 1, z) for z in range(24, -1, -1)))
    b.route("街口经双券至北口", (15, 1, 24), (15, 1, 21), (15, 1, 12), (15, 1, 3), (15, 1, 0))


def market(s, z0, z1):
    mid = (z0 + z1) // 2
    s.shell((1, 1, z0), (7, 5, z1), B, floor=False, ceiling=True)
    for z in (z0, z1):
        s.box((1, 1, z), (1, 5, z), W)
        s.box((7, 1, z), (7, 5, z), C)
    s.cut((7, 1, mid - 2), (7, 2, mid - 2))
    s.door((7, 1, mid - 2), "spruce_door", facing="east", hinge="left")
    s.box((7, 1, mid - 1), (7, 1, mid + 1), "stripped_spruce_log[axis=z]")
    s.box((7, 2, mid - 1), (7, 3, mid + 1), "glass_pane")
    s.box((7, 4, z0 + 1), (7, 4, z1 - 1), "stripped_dark_oak_log[axis=z]")
    s.box((1, 2, mid - 1), (1, 4, mid + 1), "light_blue_stained_glass_pane")
    for x in range(10):
        y = 6 + x // 2
        if x < 9:
            s.box((x, y - 1, z0), (x, y - 1, z1), D)
        s.box((x, y, z0), (x, y, z1), O_SLAB if x % 2 == 0 else O)
    s.box((7, 5, z0), (7, 8, z1), B)
    s.box((9, 5, z0), (9, 9, z1), B)
    for z in (z0, z1):
        for x in range(2, 8):
            s.box((x, 5, z), (x, 5 + x // 2, z), B)
    s.box((8, 5, z0 + 1), (8, 5, z1 - 1), "spruce_slab")
    s.box((8, 6, mid), (8, 8, mid), "chain")
    s.put((8, 5, mid), "lantern[hanging=true]")
    a = s.frame((9, 0, mid), turn=1)
    portal(a, (0, 1, 0), 2, 3, 5, P, kind="pointed")
    for z in (z0, z1):
        s.box((0, 1, z), (0, 4, z), T)
        s.put((0, 5, z), "polished_tuff_stairs[facing=east]")
        s.box((8, 1, z), (8, 9, z), C)
        s.box((9, 1, z), (9, 10, z), C)
        s.put((9, 1, z), T)
        s.put((9, 5, z), "chiseled_sandstone")
        s.box((10, 1, z), (10, 2, z), T)
        s.box((10, 3, z), (10, 7, z), P)
        s.put((10, 8, z), "chiseled_sandstone")
        s.put((10, 9, z), O)
        if z in (9, 15):
            s.put((11, 1, z), "dark_oak_stairs[facing=west]")
            s.box((11, 5, z), (11, 9, z), "chain")
            s.put((11, 4, z), "lantern[hanging=true]")
            s.box((10, 10, z), (20, 10, z), "chain[axis=x]")
    s.footings(
        f"侧券 {s.point((9, 0, mid))}",
        *(((x, 0, z), (x, h, z)) for x, h in ((0, 4), (8, 9), (9, 10)) for z in (z0, z1)),
    )
    s.route(
        f"侧店 {s.point((7, 1, mid))}",
        (15, 1, 24),
        (15, 1, mid),
        (9, 1, mid),
        (8, 1, mid),
        (8, 1, mid - 2),
        (7, 1, mid - 2),
        (6, 1, mid - 2),
        (5, 1, mid),
    )
    # Each stall has an open aisle at x=5 and no public access through the exterior wall.
    i = AX.index(z0) + 3 * int(s.point((0, 0, 0))[0] > 15)
    shelf, stock, worktop, color = (
        ("bookshelf", "bookshelf", "cartography_table", "blue"),
        ("stripped_spruce_log", "hay_block", "composter", "yellow"),
        ("melon", "pumpkin", "crafting_table", "orange"),
        ("bookshelf", "red_wool", "loom", "red"),
        ("flowering_azalea_leaves[persistent=true]", "moss_block", "crafting_table", "green"),
        ("stripped_dark_oak_log", "waxed_cut_copper", "smithing_table", "cyan"),
    )[i]
    s.box((2, 1, mid - 2), (2, 2, mid - 1), shelf)
    s.box((2, 1, mid + 1), (2, 1, mid + 2), stock)
    s.put((3, 1, mid + 2), worktop)
    s.box((6, 1, mid - 1), (6, 1, mid + 1), "spruce_planks")
    s.put((6, 2, mid + 1), stock)
    s.box((7, 3, mid - 1), (7, 3, mid + 1), color + "_stained_glass_pane")
    for dz in (-2, -1, 0, 1, 2):
        s.put((8, 4, mid + dz), (color if dz % 2 == 0 else "white") + "_wool")
    s.put((4, 4, mid), "lantern[hanging=true]")


def roof(b, z0, z1):
    for z in range(z0, z1 + 1):
        for x in range(9, 22):
            k = 6 - abs(15 - x)
            a, c = TALL[max(0, k - 1)], TALL[k]
            b.box((x, a, z), (x, c, z), D if z in AX else G if k >= 2 else O)


def end(b, z):
    outer = z - 1 if z == 3 else z + 1
    for x in range(9, 22):
        k = 6 - abs(15 - x)
        b.box((x, 1, z), (x, TALL[k] - 1, z), "light_blue_stained_glass")
    portal(b, (15, 1, z), 5, 3, 9, P, kind="pointed")
    portal(b, (15, 1, outer), 6, 3, 10, C, kind="pointed")
    for s in (b, b.frame((30, 0, 0), mirror=True)):
        for x in range(1, 9):
            s.box((x, 1, z), (x, 5 + x // 2, z), B)
        portal(s, (4, 2, z), 2, 1, 4, P, kind="pointed")
        s.box((2, 1, z), (6, 1, z), T)
        for y, r in enumerate((2, 2, 2, 1, 0), 2):
            s.box((4 - r, y, z), (4 + r, y, z), "cyan_stained_glass")
        s.box((8, 1, z), (8, 10, z), C)
        s.box((8, 1, outer), (8, 11, outer), C)
        for x in (1, 7):
            s.box((x, 1, outer), (x, 4, outer), W)
            s.put((x, 5, outer), P)
            s.put((x, 6, outer), O_SLAB)
        s.box((4, 2, z), (4, 4, z), "polished_tuff")
        s.box((2, 1, outer), (6, 1, outer), "polished_tuff_slab")
        s.put((4, 7, outer), A)
        s.box((8, 1, outer), (8, 2, outer), T)
        s.put((8, 6, outer), "chiseled_sandstone")
        s.put((8, 11, outer), O)
        s.put((8, 12, outer), "polished_tuff_wall")
        s.put((8, 13, outer), "lantern")
        s.put((15, 14, outer), A)
        s.put((15, 15, outer), O_SLAB)
        s.footings(f"入口塔 {s.point((8, 0, outer))}", ((8, 0, outer), (8, 11, outer)))


def build(count=3):
    b = Build((31, 17, 25), "双券天街", spawn=(15, 1, 24))
    street(b)
    for u, v in list(pairwise(AX))[-count:]:
        for s in (b, b.frame((30, 0, 0), mirror=True)):
            market(s, u, v)
        roof(b, u, v)
    end(b, 21)
    if count == 3:
        end(b, 3)
    b.camera("南口行人", (15, 2.12, 24), (15, 4.5, 10), 92)
    b.camera("西廊店面", (19, 2.12, 20), (8, 4.35, 15), 81)
    b.camera("铁拱下仰视", (15, 2.12, 20), (15, 12, 10), 90)
    b.camera("侧铺内", (5, 2.12, 16), (3, 1.8, 19), 87)
    b.shot("cover", (34, 12, 51), (14.5, 4.95, 13), 63, left_right=((8, 6, 22), (22, 6, 22)))
    b.shot("detail", (15, 2.12, 21), (15, 6.2, 9), 96)
    return b


def design():
    return build()
