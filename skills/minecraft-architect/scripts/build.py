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
    from architect.render import EmptyView, PreviewError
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
    from numpy import bincount

    counts = bincount(b.data.ravel(), minlength=len(b.palette))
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
    perspective = any(v in ("cover", "detail") or (v == "cameras" and b.cameras) for v in views)
    ortho = any(v in VIEWS and v != "cut" for v in views)

    def warn(message):
        warning = f"preview_fallback: {message}"
        if warning not in report["warnings"]:
            report["warnings"].append(warning)
            print(f"{message} Using the basic CPU preview.", file=sys.stderr)

    with ExitStack() as cleanup:
        studio = scene = None
        if (p.studio and (ortho or perspective)) or (p.vanilla and perspective):
            from importlib.util import find_spec

            from architect.client import DOWNLOAD_NOTICE, ClientError, find_client

            try:
                # Don't download for an unavailable renderer or start Numba without assets.
                if find_spec("numba") is None:
                    raise PreviewError("Enhanced previews need Numba.")
                if p.studio and find_spec("moderngl") is None:
                    raise PreviewError("Studio needs ModernGL 5.x and OpenGL 3.3.")
                if p.allow_client_download:
                    print(DOWNLOAD_NOTICE, file=sys.stderr, flush=True)
                jar = find_client(
                    p.client_jar, allow_download=p.allow_client_download, offline=p.offline
                )
                # The CLI owns this process. Don't change thread settings for Python API callers.
                if "numba" not in sys.modules:
                    os.environ.setdefault("NUMBA_NUM_THREADS", str(min(16, os.cpu_count() or 1)))
                from architect.preview import Assets, Scene

                with Assets(jar) as assets:
                    if p.studio:
                        from architect.studio import Studio

                        studio = cleanup.enter_context(
                            Studio(b, p.studio, p.samples, jar=assets, **p.sun)
                        )
                        scene = studio.scene
                    else:
                        scene = Scene.from_build(b, assets)
                if scene.approximations:
                    report["preview_approximations"] = scene.approximations
            except ImportError as exc:
                if exc.name and exc.name.startswith("architect"):
                    raise
                warn(f"Enhanced previews need compatible NumPy and Numba packages ({exc}).")
            except (ClientError, PreviewError) as exc:
                warn(str(exc))
        elif p.vanilla and ortho:
            print("Vanilla uses perspective cameras. Orthographic views use CPU.", file=sys.stderr)

        # PNG encoding releases the GIL. Limit in-flight full-size images and
        # propagate worker errors before any staged output can be published.
        writers = None
        pending = collections.deque()

        def save(image, path):
            nonlocal writers
            if len(views) == 1 and (views[0] != "cameras" or len(b.cameras) == 1):
                image.save(path, compress_level=2)
                return
            if writers is None:
                from concurrent.futures import ThreadPoolExecutor

                writers = cleanup.enter_context(ThreadPoolExecutor(max_workers=3))
            if len(pending) == 3:
                pending.popleft().result()
            pending.append(writers.submit(image.save, path, compress_level=2))

        def draw(label, info, **kwargs):
            try:
                draw_view(label, info, **kwargs)
            except EmptyView as exc:
                report["warnings"].append(f"empty_preview: {label}")
                print(f"Skipping {label}: {exc}", file=sys.stderr)

        def draw_view(label, info, **kwargs):
            dest = stage / f"{key}-{label}.png"
            if studio is not None and studio.ctx is not None and label != "cut":
                try:
                    save(studio.render(width=p.width, **kwargs), dest)
                    info.update(renderer="studio", light=studio.light, samples=p.samples)
                    if studio.sun is not None:
                        info.update(
                            time=studio.sun.time,
                            sun_elevation=studio.sun.elevation,
                            sun_azimuth=studio.sun.azimuth,
                            exposure=studio.sun.exposure,
                            lift=studio.lift,
                        )
                except PreviewError as exc:
                    warn(str(exc))
            elif p.vanilla and scene is not None and "eye" in kwargs:
                aspect = kwargs.pop("aspect", 1.6)
                image = scene.camera(**kwargs, size=(p.width, round(p.width / aspect)))
                save(image, dest)
                info.update(renderer="vanilla", samples=1)
            if "renderer" not in info:
                render(b, dest, width=p.width, **kwargs)
                info.update(renderer="cpu")
            if b.colors and (p.studio or p.vanilla):
                info["custom_colors"] = info["renderer"] == "cpu"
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
                if not b.data[:, : cut_z + 1].any():
                    report["warnings"].append("empty_cutaway")
                    continue
                draw(mode, {"cut_z": cut_z}, direction=VIEWS[mode], cut=(w, h, cut_z + 1))
            else:
                draw(mode, {"cut_z": None}, direction=VIEWS[mode])
        for job in pending:
            job.result()
        for y in layers:
            dest = stage / f"{key}-y{y}.png"
            floorplan(b, dest, y)
            report["views"].append({"file": dest.name, "level": y, "renderer": "cpu"})


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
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
        "--width", type=int, help="PNG width 240..3200 (CPU 980, enhanced draft 800 / final 2560)"
    )
    preview = parser.add_mutually_exclusive_group()
    preview.add_argument(
        "--studio",
        nargs="?",
        const="studio",
        choices=("studio", "solid", "day", "dusk"),
        metavar="solid|day|dusk",
        help="Photograph at 4400 ticks by default. Use solid for structural fill. Legacy day "
        "and dusk select 4400 and 11100 ticks. Needs Numba, ModernGL 5, OpenGL 3.3 and the "
        "Java 1.21.1 client. Cuts and layers use the basic CPU preview.",
    )
    preview.add_argument(
        "--vanilla",
        action="store_true",
        help="CPU perspective views (cover, detail, cameras) using Numba and the Java 1.21.1 client",
    )
    parser.add_argument(
        "--time",
        help="Override Studio time with ticks (wrap at 24000) or day (1000), noon, dusk, night, "
        "midnight. Time, sun angles and exposure apply to photographs only.",
    )
    parser.add_argument("--sun-elevation", type=float, help="Solar altitude in degrees (-90 to 90)")
    parser.add_argument("--sun-azimuth", type=float, help="Degrees clockwise from north towards east")
    parser.add_argument(
        "--exposure", type=float, help="Studio exposure in EV, -24 to +24 (default 0, +1 doubles light)"
    )
    parser.add_argument(
        "--samples", type=int, help="Studio samples per pixel, 1..256 (draft 4, final 9)"
    )
    parser.add_argument("--client-jar", type=Path, help="Local Java 1.21.1 client (or CLIENT_JAR)")
    network = parser.add_mutually_exclusive_group()
    network.add_argument(
        "--allow-client-download",
        action="store_true",
        help="If needed, save permission to download this version from Mojang. Requires use "
        "rights and agreement to https://www.minecraft.net/en-us/eula. Revoke with client.py --clear.",
    )
    network.add_argument(
        "--offline", action="store_true", help="Block downloads even with saved permission"
    )
    parser.add_argument("--draft", action="store_true", help="QA and previews only")
    parser.add_argument("--strict", action="store_true", help="Refuse delivery if there are warnings")
    parser.add_argument(
        "--keep-states", action="store_true", help="Keep explicit pane, fence, wall and stair states"
    )
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Replace only the files generated in this run. Other files are kept.",
    )
    args = sys.argv[1:]
    for i in range(len(args) - 2, -1, -1):
        value = args[i + 1]
        if args[i] == "--studio" and value.lower().endswith(".py"):
            args[i] = "--studio=studio"
        elif args[i] == "--exposure" and re.match(r"-[.\d]", value):
            # Older argparse versions read negative numbers such as -1e-3 as options.
            args[i : i + 2] = ["--exposure=" + value]
    p = parser.parse_args(args)
    p.sun = dict(
        time=p.time, sun_elevation=p.sun_elevation, sun_azimuth=p.sun_azimuth, exposure=p.exposure
    )
    if any(v is not None for v in p.sun.values()):
        if not p.studio:
            parser.error("Use --studio for time, sun controls and --exposure")
        from architect.daylight import lighting

        try:
            lighting(p.studio, **p.sun)
        except ValueError as exc:
            parser.error(str(exc))
    if p.width is None:
        p.width = (800 if p.draft else 2560) if p.studio or p.vanilla else 980
    if p.samples is not None and (not p.studio or not 1 <= p.samples <= 256):
        parser.error("Set --studio and use 1..256 samples")
    if p.samples is None:
        p.samples = 4 if p.draft else 9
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
    try:
        formats = choices(p.formats, ["schem", "litematic", "world"])
        views = choices(p.views, [*VIEWS, "cameras", "cover", "detail"])
        layers = list(dict.fromkeys(int(x) for x in p.layers.split(",") if x.strip()))
    except ValueError as exc:
        parser.error(str(exc))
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
        print("Diagnostic output only. Prior exports, if any, do not reflect this run.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
