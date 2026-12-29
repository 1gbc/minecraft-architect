"""Physical plausibility checks on the finished voxel field, in design coordinates."""

from __future__ import annotations

import itertools
from collections import deque

import numpy as np

from .states import DIRS, SHAPES, VECTORS, pack, split


def family(name):
    if name.endswith("_pane") or name == "iron_bars":
        return "pane"
    if name.endswith("_wall"):
        return "wall"
    if name.endswith("_fence"):
        return "nether_fence" if name == "nether_brick_fence" else "fence"
    return ""


def passable(name, p):
    if name.endswith("_door"):
        return p["open"] == "true" or name != "iron_door"
    if name.endswith("_fence_gate"):
        return True
    if name.endswith("_trapdoor"):
        return p["open"] == "true"
    if (
        name
        in {
            "water",
            "lava",
            "sweet_berry_bush",
            "powder_snow",
            "wither_rose",
            "fire",
            "soul_fire",
            "nether_portal",
            "end_portal",
            "end_gateway",
            "bubble_column",
            "cobweb",
            "moving_piston",
        }
        or p.get("waterlogged") == "true"
    ):
        return False
    return SHAPES[name] == "empty" or name.endswith(("_carpet", "_pressure_plate"))


def full(name, p):
    return (
        SHAPES[name] == "solid"
        or (name.endswith("_slab") and p["type"] == "double")
        or (name in {"piston", "sticky_piston"} and p["extended"] == "false")
    )


def cells(a, lut):
    """Visit only requested palette ids, by layer, keeping memory bounded."""
    if not any(lut):
        return
    mask = np.asarray(lut, dtype=bool)
    for y, layer in enumerate(a):
        for z, x in zip(*np.nonzero(mask[layer])):
            yield int(x), y, int(z)


def connections(b):
    """Compute static neighbor properties. Do not rely on paste-time world updates."""
    a = b.data
    original = [split(s) for s in b.palette]
    kinds = [family(k) for k, p in original]
    solid = [full(k, p) and not k.endswith(("_glass", "_leaves")) and k != "glass" for k, p in original]
    w, h, d = b.size

    def at(x, y, z):
        return int(a[y, z, x]) if 0 <= x < w and 0 <= z < d and 0 <= y < h else 0

    edits = []
    for x, y, z in cells(a, [f or k.endswith("_stairs") for f, (k, _) in zip(kinds, original)]):
        i = int(a[y, z, x])
        kind = kinds[i]
        name, old = original[i]
        props = old.copy()

        def neighbour(side, x=x, y=y, z=z):
            dx, dz = VECTORS[side]
            return at(x + dx, y, z + dz)

        if kind:
            connected = []
            for side in DIRS:
                j = neighbour(side)
                k, q = original[j]
                gate = k.endswith("_fence_gate") and (DIRS.index(side) - DIRS.index(q["facing"])) % 2
                yes = (
                    kinds[j] == kind
                    or solid[j]
                    or (kind == "pane" and (k == "glass" or k.endswith("_stained_glass")))
                    or (kind != "pane" and gate)
                )
                if yes:
                    connected.append(side)
                props[side] = (
                    ("low" if yes else "none") if kind == "wall" else ("true" if yes else "false")
                )
            if kind == "wall":
                above = at(x, y + 1, z)
                props["up"] = (
                    "false"
                    if len(connected) == 2
                    and abs(DIRS.index(connected[1]) - DIRS.index(connected[0])) == 2
                    and not above
                    else "true"
                )
        else:
            facing = DIRS.index(old["facing"])

            def stairs(side, half=old["half"], neighbour=neighbour):
                k, q = original[neighbour(DIRS[side % 4])]
                return DIRS.index(q["facing"]) if k.endswith("_stairs") and q["half"] == half else None

            props["shape"] = "straight"
            for offset, kind_name in ((0, "outer"), (2, "inner")):
                f = stairs(facing + offset)
                if f is None or (f - facing) % 2 == 0:
                    continue
                if stairs(f + 2 - offset) == facing:
                    continue
                props["shape"] = kind_name + ("_left" if (f - facing) % 4 == 3 else "_right")
                break
        if old != props:
            edits.append((y, z, x, b.index(pack(name, props))))
    for y, z, x, k in edits:
        a[y, z, x] = k
    b.compact()
    return len(edits)


def unsupported(a):
    """Union runs across X, adjacent rows, and layers without allocating a full label grid."""
    parents = [0]
    weights = [0]
    starts = [None]

    def head(k):
        while parents[k] != k:
            parents[k] = parents[parents[k]]
            k = parents[k]
        return k

    def join(i, j):
        i, j = head(i), head(j)
        if i == j:
            return
        if i > j:
            i, j = j, i
        parents[j] = i
        weights[i] += weights[j]

    def merge(runs, prev):
        j = 0
        for lo, hi, k in runs:
            while j < len(prev) and prev[j][1] <= lo:
                j += 1
            u = j
            while u < len(prev) and prev[u][0] < hi:
                join(k, prev[u][2])
                u += 1

    last = [[] for _ in range(a.shape[1])]
    for y, layer in enumerate(a):
        spans = np.pad(layer != 0, ((0, 0), (1, 1)))
        edges = spans[:, :-1] ^ spans[:, 1:]
        new = []
        for z, row in enumerate(edges):
            runs = []
            for lo, hi in np.flatnonzero(row).reshape(-1, 2).tolist():
                key = len(parents)
                parents.append(key)
                starts.append([lo, y, z])
                weights.append(hi - lo)
                runs.append((lo, hi, key))
                if y == 0:
                    join(0, key)
            if new:
                merge(runs, new[-1])
            merge(runs, last[z])
            new.append(runs)
        last = new
    parts = [(weights[k], starts[k]) for k in range(1, len(parents)) if k == parents[k]]
    return len(parts), sum(n for n, _ in parts), sorted(parts, reverse=True)[:10]


class Paths:
    def __init__(self, build):
        self.b = build
        self.w, self.h, self.d = build.size
        self.s = [split(m) for m in build.palette]
        self.open = [passable(n, p) for n, p in self.s]
        self.floor = [
            (
                full(n, p)
                or n.endswith(("_stairs", "_slab"))
                or n in {"dirt_path", "farmland", "mud", "soul_sand", "moss_block"}
            )
            and n not in {"magma_block", "cactus", "powder_snow", "campfire", "soul_campfire"}
            for n, p in self.s
        ]

    def idx(self, point):
        x, y, z = point
        if y >= self.h:
            return 0
        return int(self.b.data[y, z, x])

    def ok(self, p):
        x, y, z = p
        return (
            0 <= x < self.w
            and 0 <= z < self.d
            and 1 <= y <= self.h
            and self.floor[self.idx((x, y - 1, z))]
            and self.open[self.idx(p)]
            and self.open[self.idx((x, y + 1, z))]
        )

    def safe_spawn(self, p):
        if not self.ok(p):
            return False
        x, y, z = p
        name, props = self.s[self.idx((x, y - 1, z))]
        return (
            full(name, props)
            and name not in {"magma_block", "cactus", "powder_snow", "campfire"}
            and not np.any(self.b.data[y:, z, x])
        )

    def spawn_point(self):
        if self.b.spawn is not None:
            return tuple(self.b.inside(self.b.spawn)) if self.safe_spawn(self.b.spawn) else None
        # Prefer the front apron and a level starting point.
        mids = sorted(range(self.w), key=lambda x: abs(x - (self.w - 1) / 2))
        for z in range(self.d - 1, -1, -1):
            for x in mids:
                top = np.flatnonzero(self.b.data[:, z, x])
                if top.size:
                    y = int(top[-1]) + 1
                    if y <= 3 and self.safe_spawn((x, y, z)):
                        return (x, y, z)
        return None

    def can_step(self, low, high, side, jumps):
        x, y, z = low
        if not self.open[self.idx((x, y + 2, z))]:
            return False
        if jumps:
            return True
        upper = self.s[self.idx((high[0], high[1] - 1, high[2]))]
        lower = self.s[self.idx((x, y - 1, z))]

        def stair(t):
            n, p = t
            return n.endswith("_stairs") and p["half"] == "bottom" and p["facing"] == side

        def slab(t):
            return t[0].endswith("_slab") and t[1]["type"] == "bottom"

        if slab(lower):
            return False
        return stair(upper) or slab(upper)

    def segment(self, start, goal, jumps):
        if not self.ok(start) or not self.ok(goal):
            return None, "blocked endpoint or missing floor"
        q = deque([(start, 0)])
        visited = {start}
        while q:
            p, n = q.popleft()
            if p == goal:
                return n, "ok"
            x, y, z = p
            for side, (dx, dz) in VECTORS.items():
                for dy in (0, 1, -1):
                    t = (x + dx, y + dy, z + dz)
                    if t in visited or not self.ok(t):
                        continue
                    if dy == 1 and not self.can_step(p, t, side, jumps):
                        continue
                    if dy == -1 and not self.can_step(t, p, DIRS[(DIRS.index(side) + 2) % 4], jumps):
                        continue
                    visited.add(t)
                    q.append((t, n + 1))
        return None, "no walkable route"


def _site_audit(b, errors, warnings):
    # Import here because the standalone probes also use Paths and full above.
    from .sitecheck import check_footings, check_walk

    def collect(groups, check):
        rows = []
        for name, points in groups:
            issues = check(b, points)
            for kind in sorted({i["kind"] for i in issues}):
                first = next(i for i in issues if i["kind"] == kind)
                dest = warnings if kind == "inspect_footing" else errors
                dest.append(f"{name}: {kind} at {first.get('at', first.get('from'))}")
            rows.append(
                {"name": name, "count": len(points), "issue_count": len(issues), "issues": issues[:12]}
            )
        return rows

    return collect(b.walks, check_walk), collect(b.supports, check_footings)


def _composition(b, errors):
    from .render import vectors

    result = {}
    for name, (eye, target, fov, anchors) in b.shots.items():
        row = result[name] = {"eye": eye, "target": target, "fov": fov, "aspect": "16:9"}
        if anchors is None:
            continue
        # Match render.vectors, including screen Y increasing downwards.
        coords = (np.array(anchors) - eye) @ vectors(np.subtract(target, eye)).T
        row["left_right"] = anchors
        depth = coords[:, 2]
        if any(b.data[y, z, x] == 0 for x, y, z in anchors):
            errors.append(f"{name}: empty landmark")
        if np.min(depth) <= 0:
            errors.append(f"{name}: landmark behind camera")
            continue
        uv = 0.5 + coords[:, :2] * [1, 16 / 9] / (2 * depth[:, None] * np.tan(np.radians(fov * 0.5)))
        row["screen_xy"] = uv.round(5).tolist()
        if not np.all((uv >= 0) & (uv <= 1)):
            errors.append(f"{name}: landmark outside frame")
        if uv[0, 0] >= uv[1, 0]:
            errors.append(f"{name}: reversed or overlapping landmarks")
    return result


def audit(b, resolve=True, world=False):
    b.compact()
    fixes = connections(b) if resolve else 0
    a = b.data
    w, h, d = b.size
    errors, warnings, defects = [], [], {}
    table = [split(k) for k in b.palette]
    counts = np.bincount(a.ravel(), minlength=len(table))
    if not np.any(a):
        errors.append("Empty design")

    def note(kind, p):
        group = defects.setdefault(kind, {"count": 0, "examples": []})
        group["count"] += 1
        if len(group["examples"]) < 8:
            group["examples"].append(p)

    def state(x, y, z):
        return table[int(a[y, z, x])] if 0 <= x < w and 0 <= y < h and 0 <= z < d else table[0]

    def fragile(n):
        return n in (
            "sand",
            "red_sand",
            "gravel",
            "dragon_egg",
            "anvil",
            "suspicious_sand",
            "suspicious_gravel",
        ) or n.endswith(("_concrete_powder", "_anvil"))

    # Only check planting surfaces known inside the selection. The floor under
    # Y=0 can be supplied later by the target site.
    azalea = {"azalea", "flowering_azalea"}
    crops = {"wheat", "beetroots", "potatoes", "carrots"}
    soil = {
        "dirt", "grass_block", "podzol", "coarse_dirt", "mycelium",
        "rooted_dirt", "moss_block", "mud", "muddy_mangrove_roots", "clay", "farmland",
    }
    for x, y, z in cells(
        a,
        [
            fragile(n)
            or n.endswith(("_door", "_bed"))
            or n in ("lantern", "soul_lantern", "water", "lava")
            or n in azalea
            or n in crops
            for n, p in table
        ],
    ):
        name, p = state(x, y, z)
        pos = (x, y, z)
        if name in azalea or name in crops:
            if y:
                under = state(x, y - 1, z)[0]
                if (name in crops and under != "farmland") or (name in azalea and under not in soil):
                    note("planting_surface", pos)
        elif name.endswith("_door"):
            dy = 1 if p["half"] == "lower" else -1
            adj, q = state(x, y + dy, z)
            if (
                adj != name
                or q["half"] == p["half"]
                or any(q[k] != v for k, v in p.items() if k != "half")
                or (dy == 1 and y and not full(*state(x, y - 1, z)))
            ):
                note("door_pair", pos)
        elif name.endswith("_bed"):
            dx, dz = VECTORS[p["facing"]]
            if p["part"] == "head":
                dx, dz = -dx, -dz
            adj, q = state(x + dx, y, z + dz)
            if adj != name or q["part"] == p["part"] or q["facing"] != p["facing"]:
                note("bed_pair", pos)
        elif name in ("lantern", "soul_lantern"):
            if state(x, y + (1 if p["hanging"] == "true" else -1), z)[0] == "air":
                note("lantern_support", pos)
        elif name in ("water", "lava"):
            if any(
                state(x + dx, y + dy, z + dz)[0] == "air"
                for dx, dy, dz in ((0, -1, 0), (1, 0, 0), (-1, 0, 0), (0, 0, -1), (0, 0, 1))
            ):
                note("exposed_fluid", pos)
        elif y > 0 and state(x, y - 1, z)[0] in ("water", "lava", "air"):
            note("falling_block", pos)
    entity_materials = set()
    for state_id, (name, props) in enumerate(table):
        if not counts[state_id]:
            continue
        if (
            name.endswith("_leaves")
            and props["persistent"] == "false"
            and "leaves_may_decay" not in warnings
        ):
            warnings.append("leaves_may_decay")
        needs_entity = name.endswith(
            ("_sign", "_banner", "_bed", "_head", "_skull", "_shulker_box")
        ) or name in (
            "chest",
            "trapped_chest",
            "barrel",
            "beacon",
            "lectern",
            "furnace",
            "spawner",
            "decorated_pot",
            "chiseled_bookshelf",
            "jukebox",
            "hopper",
            "crafter",
            "dispenser",
            "dropper",
        )
        if needs_entity or name in (
            "smoker", "blast_furnace", "brewing_stand", "enchanting_table",
            "campfire", "soul_campfire", "beehive", "bee_nest", "bell",
            "ender_chest", "shulker_box", "conduit", "daylight_detector", "comparator",
            "suspicious_sand", "suspicious_gravel", "sculk_sensor", "calibrated_sculk_sensor",
            "sculk_shrieker", "sculk_catalyst", "trial_spawner", "vault", "moving_piston",
            "command_block", "repeating_command_block", "chain_command_block",
            "jigsaw", "structure_block", "end_portal", "end_gateway",
        ):
            entity_materials.add(name)
    if entity_materials:
        warnings.append("block_entity_data_not_written")
    islands, loose, examples = unsupported(a)
    if islands:
        warnings.append("disconnected_from_base")
    errors.extend(k for k in defects if k in ("door_pair", "bed_pair"))
    warnings.extend(k for k in defects if k not in errors)
    paths = Paths(b)
    routes = []
    for name, points, jumps in b.routes:
        for p, q in itertools.pairwise(points):
            length, reason = paths.segment(p, q, jumps)
            routes.append(
                {
                    "name": name,
                    "from": p,
                    "to": q,
                    "steps": length,
                    "allow_jump": bool(jumps),
                    "result": reason,
                }
            )
            if length is None:
                errors.append(f"Route {name} {p} to {q}: {reason}")
    spawn = paths.spawn_point()
    if world and spawn is None:
        errors.append("No safe outdoor spawn. Set feet over a full block with open sky.")
    if world and h > 380:
        errors.append("Java world is limited to 380 building layers")
    walks, footings = _site_audit(b, errors, warnings)
    return {
        "name": b.name,
        "version": "Java 1.21.1",
        "size": b.size,
        "blocks": int(counts[1:].sum()),
        "states": len(table) - 1,
        "spawn": spawn,
        "neighbor_edits": fixes,
        "routes": routes,
        "walks": walks,
        "footings": footings,
        "shots": _composition(b, errors),
        "weathering": b.weathering,
        "block_entity_materials": sorted(entity_materials),
        "disconnected": {"parts": islands, "cells": loose, "samples": examples},
        "defects": defects,
        "errors": errors,
        "warnings": warnings,
    }
