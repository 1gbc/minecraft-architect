"""Original architectural study: radial motifs and a traversable, weather-tight gallery."""

from math import atan2, cos, hypot, pi, sin, sqrt, tau

from architect import Build

STONE = "smooth_quartz"
IVORY = "smooth_sandstone"
FLUTE = "quartz_pillar"
BAND = "chiseled_sandstone"
DARK = "dark_prismarine"
TEAL = "waxed_oxidized_copper"
GOLD = "gold_block"
LIT = "ochre_froglight"
TRIM = "cut_sandstone"
LEAD = "polished_deepslate"
GLASS = [
    "light_blue_stained_glass",
    "cyan_stained_glass",
    "yellow_stained_glass",
    "orange_stained_glass",
    "pink_stained_glass",
    "white_stained_glass",
]
C = 70


def polar(radius, a):
    return round(radius * cos(a)), round(radius * sin(a))


def axis(p, x, z, low, high, mat):
    if low <= high:
        p.box((x, low, z), (x, high, z), mat)


def pier(p, top, width=2):
    for y, r, h, mat in [
        (1, width + 1, 2, DARK),
        (3, width + 1, 1, TRIM),
        (4, width, 1, GOLD),
        (5, width, top - 9, IVORY),
        (top - 4, width, 1, TEAL),
        (top - 3, width, 1, GOLD),
        (top - 2, width + 1, 2, BAND),
        (top, width + 1, 1, STONE),
    ]:
        p.drum((0, y, 0), r, h, mat)
    for k in range(4):
        q = p.frame((0, 0, 0), k)
        axis(q, 0, width, 5, top - 5, FLUTE)
        q.put((0, 6, width + 1), LIT)
        q.put((0, top - 3, width + 1), DARK)
        q.put((0, top, width + 1), "quartz_stairs[half=top,facing=north]")


def porch(p):
    p.box((-14, 0, 48), (14, 0, 65), STONE)
    for x in (-13, -10, -6, 6, 10, 13):
        p.box((x, 0, 50), (x, 0, 65), TEAL if abs(x) == 10 else TRIM)
    for x in (-11, -6, 6, 11):
        pier(p.frame((x, 0, 60)), 17, 1)
    for y, r, z, mat in [
        (17, 13, 62, DARK),
        (18, 13, 63, TRIM),
        (19, 14, 63, STONE),
        (20, 13, 62, GOLD),
        (21, 14, 64, TEAL),
    ]:
        p.box((-r, y, 51), (r, y, z), mat)
    for x in range(-14, 15):
        gable = 21 + (14 - abs(x)) // 2
        axis(p, x, 62, 22, gable, IVORY)
        if abs(x) < 10 and gable > 23:
            axis(p, x, 62, 23, gable - 1, TRIM if x % 3 else BAND)
        p.box((x, gable + 1, 50), (x, gable + 1, 64), DARK)
        p.put((x, gable + 1, 64), GOLD)
        p.box((x, gable + 2, 50), (x, gable + 2, 64), "prismarine_brick_slab")
    for x in (-1, 0, 1):
        axis(p, x, 63, 24, 26, LIT if x == 0 else GOLD)
    for x in (-13, 13):
        for z in (54, 64):
            axis(p, x, z, 1, 3, TRIM)
            axis(p, x, z, 4, 4, GOLD)
            axis(p, x, z, 5, 5, LIT)


def window(x, z, r, a):
    """Return local distance to a bay axis, plus an entrance flag."""
    t = (a + pi / 16) % (pi / 8) - pi / 16
    return round(abs(r * sin(t))), min(abs(x), abs(z)) <= 5


def skin(p):
    for z in range(-54, 55):
        for x in range(-54, 55):
            r = hypot(x, z)
            a = atan2(z, x)
            u, entry = window(x, z, r, a)
            if 50 <= r < 52:
                for y in range(1, 40):
                    # An ellipse plus a rose window set into a recessed arch.
                    if entry and y < 11 + round(sqrt(max(0, 25 - u * u))):
                        continue
                    arch = hypot(u, max(0, y - 23) * 0.8)
                    flower = hypot(u, y - 26)
                    if 7 <= y and arch < 6.5:
                        if 4.2 <= flower < 5.4:
                            mat = GOLD
                        elif flower < 4.2:
                            segment = round(8 * atan2(y - 26, u + 0.01) / pi)
                            mat = LEAD if segment % 2 == 0 and flower > 1 else GLASS[2 + int(flower) % 4]
                        elif (u + y) % 6 == 0 or (u - y) % 6 == 0:
                            mat = LEAD
                        else:
                            mat = GLASS[(u // 3 + y // 5) % 2]
                    elif 6 <= y and arch <= 7.5:
                        mat = GOLD
                    elif 5 <= y and arch <= 8.5:
                        mat = DARK
                    elif y in (2, 4, 35, 37):
                        mat = BAND
                    else:
                        mat = IVORY
                    p.put((x, y, z), mat)
            if 34.2 <= r < 37:
                q = round(35.5 * abs(sin((a + pi / 16) % (pi / 8) - pi / 16)))
                height = 28 + round(7 * sqrt(max(0, 1 - (q / 7) ** 2)))
                for y in range(height, 42):
                    p.put((x, y, z), [DARK, GOLD, TEAL, TRIM][y - height] if y < height + 4 else IVORY)
            if 40 <= r < 54:
                y = 46 - round((r - 40) * 0.50)
                axis(p, x, z, 39 if r < 42 else y - 1, y - 1, IVORY if r < 42 else DARK)
                p.put((x, y, z), GOLD if u >= round(r * pi / 16) - 1 else TEAL)
    for y, rad, h, mat in [
        (1, 53, 2, TRIM),
        (3, 53, 1, GOLD),
        (4, 52, 1, DARK),
        (35, 52, 1, TEAL),
        (36, 53, 1, IVORY),
        (37, 53, 1, GOLD),
        (38, 54, 2, DARK),
        (39, 38, 1, TEAL),
        (40, 39, 1, GOLD),
        (41, 40, 1, BAND),
        (42, 41, 2, FLUTE),
        (44, 42, 1, TEAL),
        (45, 42, 1, GOLD),
        (46, 41, 1, DARK),
    ]:
        p.drum((0, y, 0), rad, h, mat, wall=4 if rad >= 50 else 6)
    for k in range(4):
        q = p.frame((0, 0, 0), k)
        q.cut((-5, 1, 47), (5, 10, 55))
        q.arch((0, 1, 49), 5, 10, STONE, band=2, depth=5)
        porch(q)
    for i in range(16):
        t = (i + 0.5) * tau / 16
        x, z = polar(36, t)
        pier(p.frame((x, 0, z)), 29)
        x, z = polar(52, t)
        q = p.frame((x, 0, z))
        pier(q, 37)
        for y, r, h, material in [
            (38, 3, 3, BAND),
            (41, 3, 1, DARK),
            (42, 2, 2, IVORY),
            (44, 2, 1, GOLD),
            (45, 1, 2, TEAL),
            (47, 0, 1, LIT),
        ]:
            q.drum((0, y, 0), r, h, material)


def roof_y(r):
    return 46 + round(26 * sqrt(max(0, 1 - (r / 41) ** 2)))


def rose(p):
    for z in range(-41, 42):
        for x in range(-41, 42):
            r = hypot(x, z)
            if r > 41:
                continue
            a = atan2(z, x)
            t = (a + pi / 16) % (pi / 8) - pi / 16
            edge = abs(t) * r
            petal = abs(sin(8 * a))
            arc = abs(r - 19 - 11 * petal)
            if r < 2:
                mat = LIT
            elif abs(r - 4) < 0.85 or abs(r - 10) < 0.7 or abs(r - 35) < 0.8:
                mat = GOLD
            elif r > 39:
                mat = TEAL if petal > 0.3 else DARK
            elif edge < 0.7 or arc < 0.8 or abs(r - 14 - 5 * petal) < 0.64:
                mat = LEAD
            elif abs(r - 32) < 0.65 or abs(r - 38) < 0.78:
                mat = TEAL
            elif r < 10:
                mat = GLASS[2 + int(petal * 2)]
            elif r > 34:
                mat = GLASS[4 if petal > 0.55 else 2]
            elif r - 19 < 11 * petal:
                mat = GLASS[5 if arc < 2.1 else (4 if petal > 0.8 else 0)]
            else:
                mat = GLASS[3 if arc < 3 else 1]
            y = roof_y(r)
            axis(p, x, z, roof_y(r + 1), y, mat)
            if r > 39:
                p.put((x, y, z), GOLD)
            if edge < 0.7 and r > 4:
                p.put((x, y + 1, z), GOLD if round(r) % 5 == 0 else DARK)
    for y, r, h, mat in [
        (72, 5, 1, TEAL),
        (73, 4, 1, GOLD),
        (74, 3, 2, BAND),
        (76, 2, 2, DARK),
        (78, 1, 2, GOLD),
        (80, 0, 2, LIT),
    ]:
        p.drum((0, y, 0), r, h, mat)
    p.drum((0, 72, 0), 3, 1, GLASS[2])
    p.drum((0, 72, 0), 1, 1, LIT)


def chandelier(p, y):
    p.box((0, 24, 0), (0, y, 0), "chain")
    for level, r, mat in [
        (26, 1, GOLD),
        (25, 1, LIT),
        (24, 2, GOLD),
        (23, 2, LIT),
        (22, 1, GOLD),
        (21, 0, LIT),
    ]:
        p.drum((0, level, 0), r, 1, mat, wall=1 if level in (23, 24) else None)
    p.put((0, 23, 0), LIT)
    for k in range(4):
        q = p.frame((0, 0, 0), k)
        q.box((0, 24, 0), (0, 24, 3), GOLD)
        q.put((0, 25, 3), "lantern")
        q.put((0, 23, 3), "lantern[hanging=true]")


def design():
    b = Build((141, 84, 141), "星潮礼堂", spawn=(C, 1, C + 65))
    p = b.frame((C, 0, C))
    p.drum((0, 0, 0), 56, 1, STONE)
    for radius, mat in (
        (55, DARK),
        (49, TRIM),
        (46, TEAL),
        (44, GOLD),
        (42, BAND),
        (35, DARK),
        (32, TEAL),
        (29, GOLD),
        (25, TRIM),
        (23, DARK),
        (21, GOLD),
    ):
        p.drum((0, 0, 0), radius, 1, mat, wall=1)
    for z in range(-45, 46):
        for x in range(-45, 46):
            r = hypot(x, z)
            if 25 < r < 44 and abs(sin(16 * atan2(z, x))) < 0.18:
                p.put((x, 0, z), IVORY)
            if r <= 20.5:
                p.put((x, 0, z), LIT if abs(r - 17) < 0.5 or abs(r - 6) < 0.5 else TEAL)
                p.put((x, 1, z), "water")
    p.drum((0, 1, 0), 22, 1, DARK, wall=2)
    for k in range(12):
        x, z = polar(15, k * tau / 12)
        p.put((x, 1, z), DARK)
        p.put((x, 2, z), "pearlescent_froglight")
        for dx, dz in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
            p.put((x + dx, 2, z + dz), "purpur_slab")
    skin(p)
    rose(p)
    for k in range(8):
        x, z = polar(28, tau * (k + 0.5) / 8)
        chandelier(p.frame((x, 0, z)), roof_y(hypot(x, z)) - 1)
    p.route("四门环廊", (0, 1, 65), (0, 1, 28), (28, 1, 0), (64, 1, 0))
    p.route("对侧入口", (0, 1, 28), (-64, 1, 0), (0, 1, -64))
    b.camera("池畔仰视", (C, 2.2, C + 31), (C, 19, C - 10), 100)
    b.camera("彩色穹顶", (C, 3, C), (C, 60, C - 1), 108)
    return b
