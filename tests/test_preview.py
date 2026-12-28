"""Public preview contracts. No network access or game installation is required."""

import json
import os
import subprocess
import sys
import unittest
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "minecraft-architect" / "scripts"
SHOP = SCRIPTS / "examples" / "river_bookshop.py"
JAR = os.getenv("CLIENT_JAR")
ENHANCED = JAR and find_spec("numba")

# Keep every CLI trial offline, including machines with an existing download opt-in.
RUN = """
import runpy, sys
base = sys.argv[1] == 'base'
def check(event, args):
    if event in ("socket.connect", "socket.getaddrinfo"):
        raise AssertionError(event)
    if event == "open" and base and str(args[0]).endswith(".jar"):
        raise AssertionError("Unexpected JAR read")
sys.argv = sys.argv[1:]
sys.addaudithook(check)
if sys.argv[0] == "base":
    for name in ("numba", "llvmlite", "moderngl", "glcontext", "architect.studio", "architect.client"):
        sys.modules[name] = None
elif sys.argv[0] == "missing":
    sys.modules["numba"] = None
elif sys.argv[0] == "nojar":
    sys.modules["architect.preview"] = None
sys.argv = sys.argv[1:]
sys.path.insert(0, str(__import__("pathlib").Path(sys.argv[0]).parent))
runpy.run_path(sys.argv[0], run_name="__main__")
"""


class PreviewCLI(unittest.TestCase):
    def build(self, *args, policy="base", expected=0, source=None):
        out = TemporaryDirectory()
        self.addCleanup(out.cleanup)
        design = SHOP
        if source:
            design = Path(out.name) / "design.py"
            design.write_text(source, encoding="utf8")
        cmd = [
            sys.executable,
            "-B",
            "-c",
            RUN,
            policy,
            str(SCRIPTS / "build.py"),
            str(design),
            "--out",
            out.name,
            *args,
        ]
        result = subprocess.run(
            cmd, cwd=out.name, check=False, capture_output=True, encoding="utf-8", errors="replace"
        )
        self.assertEqual(result.returncode, expected, result.stderr)
        report = Path(out.name) / "build-check.json"
        if report.exists():
            return json.loads(report.read_text(encoding="utf8"))
        self.assertNotEqual(expected, 0)
        return None

    def test_basic_export_only_and_section(self):
        for args in (("--views", "none"), ("--views", "cut", "--layers", "1", "--studio", "day")):
            report = self.build("--strict", "--width", "320", *args)
            self.assertEqual(len(report["verified_files"]), 2)
            self.assertTrue(all(r["renderer"] == "cpu" for r in report["views"]))

    def test_dependency_failure_keeps_exports_and_obeys_strict(self):
        args = ("--width", "320", "--vanilla", "--views", "cover")
        report = self.build(*args, policy="missing")
        self.assertEqual(len(report["verified_files"]), 2)
        self.assertEqual(report["views"][0]["renderer"], "cpu")
        self.assertTrue(any("preview_fallback" in msg for msg in report["warnings"]))
        strict = self.build(*args, "--strict", policy="missing", expected=2)
        self.assertFalse(strict["verified_files"])

    def test_missing_client_skips_renderer_import(self):
        report = self.build(
            "--vanilla", "--offline", "--views", "cover", "--client-jar", __file__, policy="nojar"
        )
        self.assertEqual(report["views"][0]["renderer"], "cpu")
        self.assertEqual(len(report["verified_files"]), 2)
        self.assertTrue(any("preview_fallback" in msg for msg in report["warnings"]))

    def test_invisible_marker_still_exports(self):
        source = """
from architect import Build
def design():
    b = Build((3, 3, 3))
    b.put((1, 0, 1), "light")
    return b
"""
        report = self.build("--views", "iso", source=source)
        self.assertIn("empty_preview: iso", report["warnings"])
        self.assertEqual(report["views"], [])
        self.assertEqual(len(report["verified_files"]), 2)

    def test_cannot_opt_in_by_abbreviation_or_mix_modes(self):
        for args in (
            ("--allow",),
            ("--vanilla", "--studio", "solid"),
            ("--offline", "--allow-client-download"),
        ):
            self.assertIsNone(self.build(*args, expected=2))

    def test_invalid_view_format_or_layer_is_a_usage_error(self):
        for option, value in (("--views", "day"), ("--formats", "zip"), ("--layers", "iso")):
            with self.subTest(option=option):
                self.assertIsNone(self.build(option, value, expected=2))

    @unittest.skipUnless(ENHANCED, "Set CLIENT_JAR and install Numba to test enhanced views")
    def test_special_case_is_local_to_the_preview(self):
        source = """
from architect import Build
def design():
    b = Build((10, 4, 10), spawn=(5, 1, 6))
    b.box((0, 0, 0), (9, 0, 9), "stone")
    b.put((3, 1, 3), "ender_chest[facing=south]")
    b.put((5, 1, 3), "oak_sign")
    b.camera("bench", (5, 2, 8), (5, 1, 3))
    return b
"""
        report = self.build(
            "--vanilla",
            "--offline",
            "--views",
            "cameras",
            "--width",
            "320",
            "--formats",
            "schem,litematic,world",
            source=source,
            policy="local",
        )
        self.assertEqual(report["views"][0]["renderer"], "vanilla")
        self.assertEqual(len(report["verified_files"]), 3)
        self.assertTrue(any("oak_sign" in s for s in report["preview_approximations"]))
        self.assertFalse(any("preview_fallback" in s for s in report["warnings"]))

    @unittest.skipUnless(ENHANCED, "Set CLIENT_JAR and install Numba to test enhanced views")
    def test_vanilla_camera_and_cpu_sections(self):
        report = self.build(
            "--vanilla",
            "--offline",
            "--draft",
            "--views",
            "cover,cut,cameras",
            "--layers",
            "1",
            "--strict",
            policy="local",
        )
        views = report["views"]
        self.assertEqual([r["renderer"] for r in views], ["vanilla", "cpu"] + ["vanilla"] * 5 + ["cpu"])
        self.assertEqual(views[0]["aspect"], "16:9")
        self.assertEqual(views[0]["width"], 800)
        self.assertFalse(views[0]["custom_colors"])
        self.assertTrue(views[1]["custom_colors"])
        self.assertEqual(views[2]["file"], "build-cam01.png")
        self.assertFalse(report["verified_files"])


@unittest.skipUnless(ENHANCED, "Set CLIENT_JAR and install Numba to test enhanced views")
class SceneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(sys, "path", [str(SCRIPTS), *sys.path]):
            from architect import Build
            from architect.preview import Assets, Scene

        cls.Build, cls.Scene = Build, Scene
        cls.assets = Assets(JAR)
        cls.addClassCleanup(cls.assets.__exit__, None, None, None)

    def setUp(self):
        b = self.b = self.Build((14, 8, 18))
        b.box((0, 0, 0), (13, 1, 17), "stone")
        b.box((1, 1, 2), (12, 1, 8), "water")
        b.box((0, 2, 9), (13, 7, 9), "stone_bricks")
        self.camera = {"eye": (6, 3, 15), "target": (6, 2, 4), "fov": 75}

    def prepare(self):
        return self.Scene.from_build(self.b, self.assets, origin=(-25, 63, 18))

    def test_edits_and_palette_invalidation(self):
        first = self.prepare()
        self.b.data[2, 9, 3] = 0
        with self.assertRaisesRegex(ValueError, "changed"):
            first.camera(**self.camera, size=(288, 180))
        second = self.prepare()
        self.assertIs(first.table, second.table)
        self.b.palette[-1] = "minecraft:bricks"
        with self.assertRaisesRegex(ValueError, "changed"):
            second.check_build()
        self.assertIsNot(second.table, self.prepare().table)

    def test_snapshot_does_not_truncate_invalid_indices(self):
        scene = self.prepare()
        self.assertEqual(scene._blocks.itemsize, 1)
        self.b.data[0, 0, 0] += 256
        with self.assertRaisesRegex(ValueError, "changed"):
            scene.check_build()
        with self.assertRaisesRegex(ValueError, "palette IDs"):
            self.prepare()

    def test_large_build_snapshot_and_tile_edges(self):
        self.b = self.Build((147, 48, 115))
        self.b.put((146, 47, 114), "sea_lantern")
        for tile in (0, 64):
            scene = self.Scene.from_build(self.b, self.assets, tile=tile)
            before = int(self.b.data[-1, -1, -1])
            for delta in (1, 256):
                self.b.data[-1, -1, -1] = before + delta
                with self.assertRaisesRegex(ValueError, "changed"):
                    scene.check_build()
            self.b.data[-1, -1, -1] = before
            scene.check_build()

    def studio(self, scene, samples=4):
        from architect.render import PreviewError
        from architect.studio import Studio

        try:
            return Studio(self.b, "day", samples, scene=scene)
        except PreviewError as exc:
            if "standalone OpenGL 3.3 context" in str(exc):
                self.skipTest(str(exc))
            raise

    @unittest.skipUnless(find_spec("moderngl"), "Studio needs ModernGL")
    def test_small_visible_water_and_gl_failure(self):
        from architect.render import PreviewError

        b = self.b = self.Build((36, 24, 56))
        b.box((0, 0, 0), (35, 3, 55), "smooth_stone")
        b.put((12, 3, 9), "water")
        args = {"eye": (16, 8, 39), "target": (16, 4, 22), "fov": 75, "width": 640}
        with self.studio(self.prepare()) as gpu:
            gpu.render(**{**args, "eye": (16, 6, 39)})
            self.assertIsNone(gpu.bed)
            gpu.render(**args)
            self.assertNotIn("water", gpu.planes)
            self.assertIsNotNone(gpu.bed)
            with (
                patch.object(gpu, "_snapshot_water", side_effect=gpu.gl.Error("injected")),
                self.assertRaisesRegex(PreviewError, "Studio render failed"),
            ):
                gpu.render(**args)
            self.assertIsNone(gpu.ctx)

    @unittest.skipUnless(find_spec("moderngl"), "Studio needs ModernGL")
    def test_water_targets_follow_visibility_and_lighting(self):
        pool = {"width": 480, "eye": (6, 6, 8), "target": (6, 1, 4)}
        with self.studio(self.prepare()) as gpu:
            first = gpu.render(**pool).tobytes()
            self.assertIsNotNone(gpu.bed)
            self.assertIsNotNone(gpu.mirror)
            for _ in range(4):
                gpu.render(width=480, **self.camera)
            self.assertIsNone(gpu.bed)
            self.assertEqual(first, gpu.render(**pool).tobytes())
            gpu.set_light("solid")
            self.assertIsNone(gpu.bed)
            self.assertIsNone(gpu.mirror)
            gpu.render(**pool)
            self.assertIsNone(gpu.bed)
            gpu.set_light("day")
            self.assertEqual(first, gpu.render(**pool).tobytes())

    @unittest.skipUnless(find_spec("moderngl"), "Studio needs ModernGL")
    def test_water_view_is_independent_of_previous_glass_view(self):
        b = self.b = self.Build((32, 14, 40))
        b.box((0, 0, 0), (31, 3, 39), "stone")
        b.box((1, 1, 1), (30, 3, 36), "water")
        b.box((0, 4, 38), (31, 13, 38), "glass")
        for x in range(1, 31, 2):
            b.box((x, 1, 3), (x, 7 + x % 5, 4), "quartz_block" if x % 4 == 1 else "black_concrete")
        args = {"width": 703, "fov": 69, "tick": 37}
        pool = {"eye": (15.3, 9.1, 34.5), "target": (15.4, 2, 15.3)}
        with self.studio(self.prepare(), samples=1) as gpu:
            before = gpu.render(**args, **pool).tobytes()
            self.assertEqual(set(gpu.planes), {"water"})
            height = gpu.mirror.size[1]
            gpu.render(**args, eye=(15, 8, 30), target=(15, 8, 38))
            self.assertIn("glass", gpu.planes)
            self.assertEqual(gpu.mirror.size[1], 2 * height)
            self.assertEqual(gpu.render(**args, **pool).tobytes(), before)

    @unittest.skipUnless(find_spec("moderngl"), "Studio needs ModernGL")
    def test_depth_culling_resize_and_reuse(self):
        from architect.render import PreviewError
        from architect.studio import Studio

        scene = self.prepare()
        with self.studio(scene) as gpu:
            first = gpu.render(width=480, **self.camera)
            self.assertIsNone(gpu.bed)
            for light in ("solid", "dusk", "day"):
                gpu.set_light(light)
                gpu.render(width=480, aspect=16 / 9, **self.camera)
            self.assertEqual(first.tobytes(), gpu.render(width=480, **self.camera).tobytes())
            with self.assertRaises(PreviewError):
                gpu.render(width=100_000, **self.camera)
            self.assertEqual(gpu.ctx.error, "GL_NO_ERROR")
        gpu.close()
        with self.assertRaises(RuntimeError):
            gpu.render(width=480, **self.camera)
        self.b.put((7, 2, 9), "air")
        with self.assertRaisesRegex(ValueError, "changed"):
            Studio(self.b, scene=scene)

    @unittest.skipUnless(find_spec("moderngl"), "Studio needs ModernGL")
    def test_edit_rebind_matches_fresh_context(self):
        scene = self.prepare()
        pool = {"width": 613, "eye": (6, 6, 8), "target": (6, 1, 4), "tick": 11}
        with self.studio(scene) as gpu:
            water = gpu.render(**pool).tobytes()
            self.assertLess(gpu.bed.size[1], gpu.frame[1])
            with patch("architect.studio.REFRACTION_ROWS", 1024):
                self.assertEqual(water, gpu.render(**pool).tobytes())
            self.b.box((1, 1, 2), (12, 1, 8), "sea_lantern")
            with self.assertRaisesRegex(ValueError, "changed"):
                gpu.set_scene(self.b, scene)
            dry = self.prepare()
            gpu.set_scene(self.b, dry)
            self.assertIsNone(gpu.bed)
            self.assertIsNone(gpu.mirror)
            with self.studio(dry) as fresh:
                lit = fresh.render(**pool).tobytes()
            self.assertNotEqual(lit, water)
            self.assertEqual(lit, gpu.render(**pool).tobytes())
            self.b.box((1, 1, 2), (12, 1, 8), "water")
            gpu.set_scene(self.b, self.prepare())
            self.assertEqual(water, gpu.render(**pool).tobytes())
        with self.assertRaisesRegex(RuntimeError, "closed"):
            gpu.set_scene(self.b, dry)

    @unittest.skipUnless(find_spec("moderngl"), "Studio needs ModernGL")
    def test_two_open_studios_bind_their_own_resources(self):
        from concurrent.futures import ThreadPoolExecutor

        def frame(gpu):
            return gpu.render(width=320, **self.camera).tobytes()

        with self.studio(self.prepare()) as first:
            day = frame(first)
            first.set_light("dusk")
            self.b = self.Build((14, 8, 18))
            self.b.box((0, 0, 9), (13, 7, 9), "red_concrete")
            with self.studio(self.prepare()) as second:
                red = frame(second)
                self.assertNotEqual(day, red)
                first.set_light("day")
                self.assertEqual(frame(first), day)
                self.assertEqual(frame(second), red)
                with ThreadPoolExecutor(max_workers=1) as pool:
                    for fn in (lambda: frame(first), first.close):
                        with self.assertRaisesRegex(RuntimeError, "thread"):
                            pool.submit(fn).result()
            self.assertEqual(frame(first), day)

    @unittest.skipUnless(find_spec("moderngl"), "Studio needs ModernGL")
    def test_failed_light_change_releases_scene(self):
        import gc
        import weakref

        from architect.render import PreviewError

        gpu = self.studio(self.prepare())
        scene = weakref.ref(gpu.scene)
        with (
            patch.object(gpu, "_set_light", side_effect=gpu.gl.Error("shadow target")),
            self.assertRaisesRegex(PreviewError, "shadow target"),
        ):
            gpu.set_light("dusk")
        self.assertIsNone(gpu.ctx)
        gc.collect()
        self.assertIsNone(scene())
        gpu.close()

    def test_special_block_keeps_image_and_reports_approximation(self):
        self.b.put((6, 2, 11), "ender_chest[facing=south]")
        self.b.put((8, 2, 11), "oak_sign")
        s = self.prepare()
        self.assertTrue(any("oak_sign" in state for state in s.approximations))
        with s.camera(**self.camera, size=(480, 300)) as im:
            self.assertIsInstance(im, Image.Image)
            self.assertEqual(im.size, (480, 300))
