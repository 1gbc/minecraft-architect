"""Build only a locally authored, trusted Python design. No game installation needed."""

from __future__ import annotations

import argparse
import collections
import csv
import json
import os
import re
import runpy
import sys
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
try:
    import numpy as np
    from architect import (
        Build,
        audit,
        floorplan,
        litematic,
        render,
        split,
        sponge,
        world,
    )
except ModuleNotFoundError as exc:
    raise SystemExit(f"{exc}. Use Python 3.10+ with numpy and Pillow.") from None

VIEWS = {
    "iso": (0.60, 0.51, 1),
    "back": (-0.79, 0.51, -1),
    "front": (0, 0, 1),
    "north": (0, 0, -1),
    "east": (1, 0, 0),
    "west": (-1, 0, 0),
    "top": (0, 1, 0),
    "cut": (0.42, 0.68, 1),
}


def choices(value, allowed):
    if value == "none":
        return []
    parts = list(dict.fromkeys(p.strip() for p in value.split(",")))
    invalid = set(parts) - set(allowed)
    if invalid:
        raise ValueError(f"Unknown {sorted(invalid)}, choose from {sorted(allowed)} or none")
    return parts


def summary(out, key, b, report):
    counts = np.bincount(b.data.ravel(), minlength=len(b.palette))
    blocks = collections.Counter()
    for i, state in enumerate(b.palette[1:], 1):
        blocks[split(state)[0]] += int(counts[i])
    with (out / (key + "-blocks.csv")).open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["block_id", "occupied_cells"])
        for name, count in blocks.most_common():
            writer.writerow(["minecraft:" + name, count])
    report["materials"] = len(blocks)
    (out / (key + "-check.json")).write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8"
    )


def previews(b, p, stage, views, layers, cut_z, report):
    key = p.name
    w, h, _ = b.size
    with ExitStack() as cleanup:
        studio = None
        if p.studio and any(mode != "cut" for mode in views):
            from architect.studio import Studio

            studio = Studio(b, p.studio, p.samples)
            cleanup.callback(studio.close)

        def draw(label, info, **kwargs):
            dest = stage / f"{key}-{label}.png"
            if studio is not None and label != "cut":
                studio.render(dest, width=p.width, **kwargs)
                info.update(renderer="procedural-gl", light=p.studio, samples=p.samples)
            else:
                render(b, dest, width=p.width, **kwargs)
                info.update(renderer="cpu")
            report["views"].append(dict(file=dest.name, width=p.width, **info))

        for mode in views:
            if mode == "cameras":
                for i, (label, eye, target, fov) in enumerate(b.cameras, 1):
                    lens = {"eye": eye, "target": target, "fov": fov}
                    draw(f"cam{i:02d}", dict(label=label, **lens), **lens)
            elif mode in ("cover", "detail"):
                eye, target, fov, _ = b.shots[mode]
                lens = {"eye": eye, "target": target, "fov": fov}
                draw(mode, dict(aspect="16:9", **lens), aspect=16 / 9, **lens)
            elif mode == "cut":
                if not np.any(b.data[:, : cut_z + 1]):
                    report["warnings"].append("empty_cutaway")
                    continue
                draw(mode, {"cut_z": cut_z}, direction=VIEWS[mode], cut=(w, h, cut_z + 1))
            else:
                draw(mode, {"cut_z": None}, direction=VIEWS[mode])
        for y in layers:
            dest = stage / f"{key}-y{y}.png"
            floorplan(b, dest, y)
            report["views"].append({"file": dest.name, "level": y, "renderer": "cpu"})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("design", type=Path, help="Your Python file defining design() -> Build")
    parser.add_argument(
        "--out", required=True, type=Path, help="Output folder, preferably a fresh work directory"
    )
    parser.add_argument(
        "--name", default="build", help="ASCII file stem, independent of the world display name"
    )
    parser.add_argument(
        "--formats", default="schem,litematic", help="Comma separated: schem,litematic,world or none"
    )
    parser.add_argument(
        "--views",
        default="iso,back,cut,cameras",
        help="Views: iso,back,cut,front,north,east,west,top,cameras,cover,detail or none",
    )
    parser.add_argument("--layers", default="", help="Comma-separated horizontal cuts by Y level")
    parser.add_argument("--cut-z", type=int, help="Last visible Z for cutaway from south")
    parser.add_argument(
        "--width", type=int, help="PNG width 240..3200 (CPU 980, studio draft 800 / final 2560)"
    )
    parser.add_argument(
        "--studio",
        choices=("day", "dusk"),
        help="Optional OpenGL procedural lighting, excluding cuts and layers",
    )
    parser.add_argument("--samples", type=int, help="Studio samples per pixel (draft 4, final 24)")
    parser.add_argument("--draft", action="store_true", help="QA and previews only")
    parser.add_argument("--strict", action="store_true", help="Refuse delivery if there are warnings")
    parser.add_argument(
        "--keep-states", action="store_true", help="Keep explicit pane, fence, wall and stair states"
    )
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Replace same-name generated files in this output directory",
    )
    p = parser.parse_args()
    if p.width is None:
        p.width = (800 if p.draft else 2560) if p.studio else 980
    if p.samples is not None and (not p.studio or not 1 <= p.samples <= 256):
        parser.error("Set --studio and use 1..256 samples")
    if p.samples is None:
        p.samples = 4 if p.draft else 24
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", p.name) or p.name.upper() in {
        "AUX",
        "CON",
        "NUL",
        "PRN",
        *(f"{k}{i}" for k in ("COM", "LPT") for i in range(10)),
    }:
        parser.error("Use a file name of letters, digits, hyphens and underscores")
    if not (240 <= p.width <= 3200):
        parser.error("Width must be between 240 and 3200")
    formats = choices(p.formats, ["schem", "litematic", "world"])
    views = choices(p.views, [*VIEWS, "cameras", "cover", "detail"])
    layers = list(dict.fromkeys(int(x) for x in p.layers.split(",") if x.strip()))
    source = p.design.resolve(strict=True)
    sys.path.append(str(source.parent))
    fn = runpy.run_path(str(source), run_name="mc_design").get("design")
    if not callable(fn):
        parser.error("Define def design(): returning a Build")
    b = fn()
    if not isinstance(b, Build):
        parser.error("design() must return architect.Build")
    for mode in ("cover", "detail"):
        if mode in views and mode not in b.shots:
            parser.error(f"Requested view {mode!r} requires b.shot({mode!r}, eye, target, fov)")
    _w, h, d = b.size
    if any(y < 0 or y >= h for y in layers):
        parser.error("Layer Y outside build")
    cut_z = p.cut_z if p.cut_z is not None else d // 2
    if cut_z < 0 or cut_z >= d:
        parser.error("Cut Z outside build")
    r = audit(b, resolve=not p.keep_states, world="world" in formats)
    r.update({"verified_files": [], "views": [], "draft": p.draft})
    failed = bool(r["errors"] or p.strict and r["warnings"])
    p.out.mkdir(parents=True, exist_ok=True)
    key = p.name
    logical_files = []
    with TemporaryDirectory(dir=p.out, prefix=".architect-") as temp:
        stage = Path(temp)
        if r["blocks"] > 0:
            previews(b, p, stage, views, layers, cut_z, r)
        failed = bool(failed or p.strict and r["warnings"])
        if not failed and not p.draft:
            for fmt in formats:
                dest = stage / (key + ("-world.zip" if fmt == "world" else "." + fmt))
                if fmt == "world":
                    r["verified_chunks"] = world(b, dest, key, r["spawn"])
                    r["world_spawn"] = [r["spawn"][0], r["spawn"][1] - 60, r["spawn"][2]]
                else:
                    {"schem": sponge, "litematic": litematic}[fmt](b, dest)
                r["verified_files"].append(dest.name)
        summary(stage, key, b, r)
        report = p.out / f"{key}-check.json"
        files = sorted(stage.iterdir(), key=lambda f: f.name == report.name)
        conflict = []
        for f in files:
            dest = p.out / f.name
            if dest.is_symlink() or (dest.exists() and not dest.is_file()):
                parser.error(f"Expected a regular output file at {dest}")
            if not p.replace and dest.exists():
                conflict.append(f.name)
        if conflict:
            parser.error(
                f"Output exists: {conflict}. Choose a new --out or --name, or --replace own files."
            )
        try:
            # The report identifies a complete delivery. Retire it only after
            # preflight, before the first replacement, and publish its successor last.
            if p.replace:
                report.unlink(missing_ok=True)
            for f in files:
                os.replace(f, p.out / f.name)
                logical_files.append(f.name)
        except OSError as exc:
            parser.error(
                f"Incomplete output. Retry in a fresh directory. Published {logical_files}. {exc}"
            )
    print(
        json.dumps(
            {
                k: r[k]
                for k in ("name", "size", "blocks", "materials", "errors", "warnings", "verified_files")
            },
            ensure_ascii=False,
        )
    )
    print(str(p.out.resolve()), " | ", ", ".join(sorted(logical_files)))
    if failed:
        print(
            "Diagnostic output only. Prior exports, if any, do not reflect this run.", file=sys.stderr
        )
        return 2
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
