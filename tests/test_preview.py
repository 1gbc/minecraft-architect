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

    def test_only_studio_photographs_accept_sun_controls(self):
        for args in (
            ("--time", "day"),
            ("--vanilla", "--sun-elevation", "3"),
            ("--studio", "solid", "--sun-azimuth", "10"),
            ("--studio", "--time", "nan"),
            ("--studio", "--sun-elevation", "91"),
            ("--studio", "--exposure", "inf"),
            ("--studio", "solid", "--exposure", "0"),
            ("--vanilla", "--exposure", "0"),
            ("--exposure", "-0.5"),
        ):
            with self.subTest(args=args):
                self.assertIsNone(self.build(*args, expected=2))

    @unittest.skipUnless(ENHANCED and find_spec("moderngl"), "Needs Studio and CLIENT_JAR")
    def test_studio_reports_resolved_light(self):
        for controls, ticks, ev in (
            ((), 4400, 0),
            (("day", "--exposure", "-0.75"), 4400, -0.75),
            (("--exposure", "-1e-3"), 4400, -0.001),
            (("--time", "day", "--exposure", "+1.25"), 1000, 1.25),
            (("dusk", "--time", "noon", "--sun-azimuth", "-30"), 6000, 0),
        ):
            report = self.build(
                "--studio",
                *controls,
                "--offline",
                "--draft",
                "--width",
                "320",
                "--views",
                "cover",
                policy="local",
            )
            if any("standalone OpenGL 3.3 context" in w for w in report["warnings"]):
                self.skipTest("No OpenGL 3.3 context")
            view = report["views"][0]
            self.assertEqual((view["renderer"], view["light"]), ("studio", "studio"))
            self.assertEqual(view["time"], ticks)
            self.assertEqual(view["exposure"], ev)
            self.assertTrue(0 <= view["lift"] <= 0.57)
            if not controls:
                default_lift = view["lift"]
            if ticks == 4400:
                self.assertEqual(view["lift"], default_lift)
            if "--sun-azimuth" in controls:
                self.assertEqual(view["sun_azimuth"], 330)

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
    def test_distant_wall_has_no_self_occlusion(self):
        import numpy as np

        # Look along -Z at 30 degrees. Keep the eye inside the bounds, otherwise
        # Studio moves the near plane up to the wall and masks precision loss.
        b = self.b = self.Build((368, 8, 612))
        b.box((0, 0, 0), (31, 7, 0), "white_concrete")
        b.put((367, 4, 611), "stone")
        view = dict(width=192, aspect=3, eye=(365.5, 3.5, 606.72), target=(15.5, 3.5, 0.5), fov=1.4)
        with self.studio(self.prepare()) as gpu:
            gpu.set_light("solid")
            wall = np.asarray(gpu.render(**view), float)
            self.assertEqual(gpu.near, 0.05)
            camera = gpu._camera

            def close_clip(*args):
                far = camera(*args)
                gpu.near = gpu.main["nearZ"].value = 690.0
                return far

            # Same geometry, shading and projection, with precise depth at the wall.
            with patch.object(gpu, "_camera", close_clip):
                reference = np.asarray(gpu.render(**view), float)
        diff = (wall - reference).mean(axis=2)
        self.assertLessEqual(abs(diff.mean()), 0.3)
        self.assertLessEqual(diff.std(), 0.3)

    @unittest.skipUnless(find_spec("moderngl"), "Studio needs ModernGL")
    def test_distant_wall_hides_earlier_quads(self):
        import numpy as np

        # Back (blue) is submitted before front (red). Every sample hits both.
        b = self.b = self.Build((6, 6, 3806))
        b.box((0, 0, 0), (5, 5, 0), "blue_concrete")
        b.box((0, 0, 2), (5, 5, 2), "red_concrete")
        b.put((3, 3, 3805), "stone")
        with self.studio(self.prepare(), samples=1) as gpu:
            gpu.set_light("solid")
            for d in (2452, 3800):
                with self.subTest(distance=d):
                    frame = gpu.render(width=64, eye=(2.5, 2.5, d + 2.5), target=(2.5, 2.5, 2), fov=0.06)
                    self.assertEqual(gpu.near, 0.05)
                    red, _, blue = np.asarray(frame).T
                    self.assertEqual(np.count_nonzero(blue >= red), 0)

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

    @unittest.skipUnless(find_spec("moderngl"), "Studio needs ModernGL")
    def test_solar_history_and_vertical_directions(self):
        scene = self.prepare()
        original = scene.levels.tobytes()
        with self.studio(scene) as gpu:

            def frame(**sun):
                gpu.set_light(**sun)
                return gpu.render(width=320, **self.camera).tobytes()

            day = frame()
            shadow = gpu.shadow
            self.assertNotEqual(day, frame(time="midnight"))
            self.assertEqual(frame(time=0), frame(time=24000))
            self.assertEqual(
                frame(time=0, sun_elevation=0, sun_azimuth=180),
                frame(time=0, sun_elevation=0, sun_azimuth=-180),
            )
            self.assertNotEqual(frame(sun_elevation=90), frame(sun_elevation=-90))
            self.assertIs(gpu.shadow, shadow)
            gpu.set_light(time=5467.5, sun_azimuth=-20)
            shot = gpu.render(width=323, **self.camera).tobytes()
            gpu.set_scene(self.b, scene)
            self.assertEqual(gpu.sun.azimuth, 340)
            self.assertEqual(gpu.render(width=323, **self.camera).tobytes(), shot)
            self.assertEqual(day, frame())
        self.assertEqual(scene.levels.tobytes(), original)

    @unittest.skipUnless(find_spec("moderngl"), "Studio needs ModernGL")
    def test_meter_weights_the_whole_frame(self):
        import numpy as np

        with self.studio(self.prepare()) as gpu, gpu._active():
            # A bright patch covers exactly 1/8 of a non-power-of-two meter.
            for w, h in ((120, 68), (480, 272)):
                frame = np.zeros((h, w, 4), dtype="f2")
                frame[:, :, 3] = 0.125
                frame[h // 4 : 3 * h // 4, 3 * w // 8 : 5 * w // 8, 3] = 0.625
                gpu.pyramid = gpu.ctx.texture((w, h), 4, frame.tobytes(), dtype="f2")
                gpu.pyramid.build_mipmaps()
                x = (0.1875 - 0.09) / 0.32
                self.assertAlmostEqual(gpu._read_lift(), 0.57 * (1 - x * x * (3 - 2 * x)), delta=0.001)

    @unittest.skipUnless(find_spec("moderngl"), "Studio needs ModernGL")
    def test_exposure_uses_the_neutral_view(self):
        import numpy as np

        scene = self.prepare()
        with self.assertRaisesRegex(TypeError, "exposure"):
            scene.camera(**self.camera, exposure=0)
        with self.studio(scene) as gpu:

            def shot(ev=None, width=321):
                gpu.set_light(time="dusk", exposure=ev)
                frame = np.asarray(gpu.render(width=width, **self.camera))
                with gpu._active():
                    self.assertEqual(gpu.lift, gpu.post["lift"].value)
                return frame

            bright = shot(1.25)
            lift = gpu.lift
            normal = shot()
            self.assertEqual(lift, gpu.lift)
            self.assertGreater(bright.mean(), normal.mean())
            self.assertLess(shot(-1.25).mean(), normal.mean())
            self.assertEqual(lift, gpu.lift)
            self.assertTrue(np.array_equal(normal, shot(0)))
            for small in (-0.001, 0.001):
                self.assertLess(np.abs(shot(small).astype(float) - normal).mean(), 0.5)
            shot(-2, 257)
            self.assertTrue(np.array_equal(bright, shot(1.25)))
            self.b.box((0, 2, 9), (13, 7, 9), "black_concrete")
            gpu.set_scene(self.b, self.prepare())
            shot(1.25)
            new_lift = gpu.lift
            self.assertNotEqual(lift, new_lift)
            shot()
            self.assertEqual(new_lift, gpu.lift)
            with self.assertRaisesRegex(ValueError, "exposure"):
                gpu.set_light("solid", exposure=0)
            gpu.set_light("solid")
            gpu.render(width=321, **self.camera)
            self.assertIsNone(gpu.lift)

    @unittest.skipUnless(find_spec("moderngl"), "Studio needs ModernGL")
    def test_water_reflects_the_exposed_sky(self):
        import numpy as np

        b = self.b = self.Build((40, 24, 48))
        b.box((0, 0, 0), (39, 0, 47), "black_concrete")
        b.box((0, 1, 0), (39, 2, 47), "water")
        red = []
        with self.studio(self.prepare()) as gpu:
            for ev in (0, 2):
                gpu.set_light(time="dusk", sun_elevation=10, sun_azimuth=0, exposure=ev)
                image = gpu.render(width=320, aspect=2, eye=(19, 6, 42), target=(19, 2, 23), fov=74)
                self.assertIn("water", gpu.planes)
                # Include the sun, its clipped highlights and the surrounding water.
                red.append(np.asarray(image)[60:116, 80:240, 0].mean())
        self.assertGreater(red[1], red[0] * 1.75)

    @unittest.skipUnless(find_spec("moderngl"), "Studio needs ModernGL")
    def test_glass_preserves_bright_reflections_at_low_opacity(self):
        import numpy as np

        b = self.b = self.Build((22, 18, 28))
        b.box((0, 0, 0), (21, 17, 0), "black_concrete")
        b.box((0, 0, 4), (21, 17, 4), "glass")
        b.box((0, 0, 26), (21, 17, 26), "sea_lantern")
        red = []
        with self.studio(self.prepare()) as gpu:
            for ev in (-2, 0, 2):
                gpu.set_light(time="midnight", exposure=ev)
                image = gpu.render(width=320, aspect=2, eye=(11, 8, 13), target=(11, 8, 4), fov=20)
                self.assertIn("glass", gpu.planes)
                # The lamp is behind the camera. Read through the clear centre of a pane.
                red.append(np.asarray(image)[52:108, 132:188, 0].mean())
        self.assertAlmostEqual(red[1] / red[0], 2, delta=0.2)
        self.assertAlmostEqual(red[2] / red[1], 2, delta=0.2)

    @unittest.skipUnless(find_spec("moderngl"), "Studio needs ModernGL")
    def test_enclosed_chamber_and_skylight(self):
        import numpy as np

        b = self.b = self.Build((17, 18, 17))
        b.shell((0, 0, 0), (16, 17, 16), "smooth_stone")
        camera = dict(eye=(8, 5, 14), target=(8, 0, 8), fov=82, width=320)
        with self.studio(self.prepare()) as gpu:
            dark = gpu.render(**camera)
            gpu.set_light(time="midnight")
            self.assertEqual(dark, gpu.render(**camera))
            gpu.set_light("solid")
            fill = gpu.render(**camera)
            self.assertLess(np.asarray(dark).mean(), 0.15 * np.asarray(fill).mean())
            b.put((8, 17, 8), "air")
            gpu.set_scene(b, self.prepare())
            self.assertEqual(fill, gpu.render(**camera))
            gpu.set_light(sun_elevation=90)
            beam = np.asarray(gpu.render(**camera))
            gpu.set_light(sun_elevation=10)
            indirect = np.asarray(gpu.render(**camera))
            self.assertGreater(indirect.mean(), np.asarray(dark).mean())
            self.assertGreater(int(beam.max()), int(indirect.max()) + 20)

    @unittest.skipUnless(find_spec("moderngl"), "Studio needs ModernGL")
    def test_glass_keeps_lamp_codes_but_not_the_wall_contact_mask(self):
        b = self.b = self.Build((17, 11, 23))
        b.box((0, 0, 2), (16, 10, 2), "black_concrete")
        b.put((8, 5, 2), "sea_lantern")
        b.box((6, 3, 7), (10, 7, 7), "glass")
        with self.studio(self.prepare()) as gpu:
            gpu.set_light(time="midnight")
            gpu.render(width=320, aspect=16 / 9, eye=(8, 5, 19), target=(8, 5, 2))
            self.assertIn("glass", gpu.planes)
            with gpu._active():
                w, h = gpu.frame
                row = gpu.target.read(viewport=(w // 2, h // 2, 45, 1), components=4)
            self.assertGreater(row[3], 224)
            self.assertEqual(row[-1], 224)

    @unittest.skipUnless(find_spec("moderngl"), "Studio needs ModernGL")
    def test_cutout_holes_do_not_cast_the_reverse_pattern(self):
        import numpy as np

        for name, side, eye, target in [
            ("glow_lichen", "down", (30, 5.5, 30), (30, 0.5, 30)),
            ("sculk_vein", "west", (34.5, 3, 30), (29.5, 3, 30)),
        ]:
            with self.subTest(side=side):
                b = self.b = self.Build((60, 8, 60))
                b.box((0, 0, 0), (59, 0, 59), "white_concrete")
                if side == "west":
                    b.box((29, 1, 0), (29, 7, 59), "white_concrete")
                    b.box((30, 2, 29), (30, 4, 31), f"{name}[west=true]")
                else:
                    b.box((29, 1, 29), (31, 1, 31), f"{name}[down=true]")
                with self.studio(self.prepare()) as gpu:
                    gpu.set_light(time=3000)
                    image = gpu.render(width=256, aspect=1, eye=eye, target=target, fov=11.421)
                # One block fills the frame. At this angle the real shadow moves less
                # than half a texel, so the centres of all holes should be sunlit.
                holes = self.assets.texture("block/" + name)[:, :, 3] == 0
                centres = np.asarray(image)[8::16, 8::16].mean(axis=2)
                self.assertGreater(centres[holes].max() - centres[~holes].mean(), 30)
                self.assertGreater(centres[holes].min(), 0.9 * centres[holes].max())

    @unittest.skipUnless(find_spec("moderngl"), "Studio needs ModernGL")
    def test_cutout_left_after_culling_casts_both_ways(self):
        import numpy as np

        b = self.b = self.Build((300, 8, 12))
        b.box((0, 0, 0), (299, 0, 11), "white_concrete")
        b.put((150, 1, 6), "ladder[facing=east]")
        scene = self.Scene.from_build(b, self.assets)
        # Simulate neighbour culling. The model still has two sides, the mesh only one.
        drop, _ = np.flatnonzero(scene.faces[:, 1] == 1)
        scene.faces = np.delete(scene.faces, drop, axis=0)
        scene.levels = np.delete(scene.levels, drop, axis=0)
        scene.opaque = np.arange(len(scene.faces), dtype="i4")

        # Centre one block on the ladder plane. At 45 degrees, half a texel
        # either side of its foot sees the bottom row of the cutout.
        rails = self.assets.texture("block/ladder")[-1, :, 3] >= 128
        camera = dict(width=256, aspect=1, eye=(149.55, 5.5, 6), target=(149.55, 0.5, 6), fov=11.421)
        with self.studio(scene, samples=1) as gpu:
            for azimuth, column in ((90, 120), (270, 136)):
                with self.subTest(azimuth=azimuth):
                    gpu.set_light(sun_elevation=45, sun_azimuth=azimuth)
                    line = np.asarray(gpu.render(**camera))[8::16, column].mean(axis=1)
                    self.assertGreater(line[~rails].min() - line[rails].max(), 30)

    @unittest.skipUnless(find_spec("moderngl"), "Studio needs ModernGL")
    def test_coarse_shadow_map_does_not_shade_its_own_plane(self):
        import numpy as np

        # Extend only the empty bounds. The same lit floor then spans far
        # fewer shadow texels per block along the projected long axis.
        def floor(width):
            b = self.b = self.Build((width, 1, 16))
            b.box((0, 0, 0), (63, 0, 15), "white_concrete")
            with self.studio(self.prepare()) as gpu:
                gpu.set_light("day", sun_elevation=45, sun_azimuth=90)
                image = gpu.render(
                    width=192, aspect=2, eye=(31.5, 8.5, 7.5), target=(31.5, 0.5, 7.5), fov=70
                )
                return np.asarray(image, float)

        reference = floor(64)
        coarse = floor(16384)
        self.assertLessEqual(np.abs(coarse - reference).mean(), 0.3)

    @unittest.skipUnless(find_spec("moderngl"), "Studio needs ModernGL")
    def test_coarse_shadow_map_keeps_blockers_beyond_contact_range(self):
        import numpy as np

        b = self.b = self.Build((8192, 9, 16))
        b.box((0, 0, 0), (63, 0, 15), "white_concrete")
        b.box((35, 1, 0), (35, 8, 15), "white_concrete")
        with self.studio(self.prepare()) as gpu:
            gpu.set_light("day", sun_elevation=45, sun_azimuth=90)
            image = gpu.render(
                width=192, aspect=2, eye=(26.5, 10.5, 7.5), target=(26.5, 0.5, 7.5), fov=70
            )
        # The wall casts to x=27. Both strips are out of reach of the short rays.
        red = np.asarray(image)[:, :, 0]
        self.assertGreater(red[:, 58:72].mean(), red[:, 120:134].mean() + 20)

    @unittest.skipUnless(find_spec("moderngl"), "Studio needs ModernGL")
    def test_contact_shadows_follow_straight_edges(self):
        import numpy as np

        for block, size, x, fov, sun in [
            ("white_carpet", (160, 8, 60), 79.3, 3.818, {"time": 3000}),
            ("stone_slab", (60, 8, 4096), 30.9, 7.628, {"sun_elevation": 60, "sun_azimuth": 240}),
        ]:
            with self.subTest(block=block):
                b = self.b = self.Build(size)
                w, _, d = size
                b.box((0, 0, 0), (w - 1, 0, d - 1), "white_concrete")
                b.box((w // 2, 1, 0), (w // 2, 1, d - 1), block)
                z = (d - 1) / 2
                with self.studio(self.prepare()) as gpu:
                    gpu.set_light(**sun)
                    image = gpu.render(width=320, aspect=2, eye=(x, 6.5, z), target=(x, 0.5, z), fov=fov)
                # A sharp edge across X is fine. Along Z it should not jump between texels.
                tiles = np.asarray(image).reshape(20, 8, 40, 8, 3).mean(axis=(1, 3, 4))
                contrast = np.ptp(tiles.mean(axis=0))
                self.assertGreater(contrast, 30)
                self.assertLess(np.ptp(tiles, axis=0).max(), contrast / 4)

    @unittest.skipUnless(find_spec("moderngl"), "Studio needs ModernGL")
    def test_contact_shadows_cross_mesh_tiles(self):
        b = self.b = self.Build((24, 8, 24))
        b.box((0, 0, 0), (23, 0, 23), "white_concrete")
        b.box((10, 1, 0), (10, 1, 23), "white_carpet")
        camera = dict(width=320, eye=(9.3, 6.5, 10.2), target=(9.3, 0.5, 10.2), aspect=2, fov=3.818)
        with self.studio(self.prepare()) as gpu:
            gpu.set_light(time=3000)
            reference = gpu.render(**camera)
            tiled = self.Scene.from_build(b, self.assets, origin=(-25, 63, 18), tile=11)
            gpu.set_scene(b, tiled)
            self.assertEqual(reference.tobytes(), gpu.render(**camera).tobytes())

    @unittest.skipUnless(find_spec("moderngl"), "Studio needs ModernGL")
    def test_bar_cutout_shadow_tracks_the_light_direction(self):
        import numpy as np

        b = self.b = self.Build((100, 8, 60))
        b.box((0, 0, 0), (99, 0, 59), "white_concrete")
        b.box((50, 1, 0), (50, 1, 59), "iron_bars[north=true,south=true]")
        x = 50 - 1 / 16 - 0.3
        with self.studio(self.prepare()) as gpu:
            gpu.set_light(time=3000)
            sx, _, sz = gpu.sun.direction
            image = gpu.render(width=320, aspect=2, eye=(x, 6.5, 29.5), target=(x, 0.5, 29.5), fov=5.725)
        # Follow one diagonal of the opening, excluding the junction with the next bar.
        strip = np.asarray(image)[:, 230:310].mean(axis=2)
        light, dark = strip[:12].mean(), strip[-12:].mean()
        self.assertGreater(light - dark, 30)
        edge = np.argmax(strip < (light + dark) / 2, axis=0)
        self.assertLess(np.ptp(edge - np.arange(len(edge)) * sz / sx), 6)

    @unittest.skipUnless(find_spec("moderngl"), "Studio needs ModernGL")
    def test_slab_shadow_has_no_bright_inner_rim(self):
        import numpy as np

        b = self.b = self.Build((300, 8, 60))
        b.box((0, 0, 0), (299, 0, 59), "white_concrete")
        b.box((150, 1, 0), (150, 1, 59), "stone_slab")
        with self.studio(self.prepare()) as gpu:
            gpu.set_light(time=3000)
            image = gpu.render(
                width=320, aspect=2, eye=(148.74, 10.5, 29.5), target=(148.74, 0.5, 29.5), fov=11.42
            )
        # Compare the strip just inside the shadow with the darker interior on the same floor.
        red = np.asarray(image)[:, :, 0]
        self.assertLess(red[:, 200:212].mean(), red[:, 224:236].mean() + 7)

    @unittest.skipUnless(find_spec("moderngl"), "Studio needs ModernGL")
    def test_thin_shutter_casts_a_shadow_to_its_foot(self):
        import numpy as np

        b = self.b = self.Build((300, 8, 40))
        b.box((0, 0, 0), (299, 0, 39), "white_concrete")
        b.box((16, 1, 0), (16, 3, 39), "spruce_trapdoor[facing=west,half=bottom,open=true]")
        with self.studio(self.prepare()) as gpu:
            gpu.set_light(time="dusk")
            image = gpu.render(
                width=320, aspect=2, eye=(17.5, 6.5, 19.5), target=(17.5, 0, 19.5), fov=18
            )
        # Both strips are in full shadow behind the 3/16-block panel.
        red = np.asarray(image)[:, :, 0]
        self.assertLess(red[:, :40].mean(), red[:, 160:].mean() + 4)

    @unittest.skipUnless(find_spec("moderngl"), "Studio needs ModernGL")
    def test_grazing_shadow_spreads_along_the_ground(self):
        import math

        import numpy as np

        b = self.b = self.Build((96, 12, 48))
        b.box((0, 0, 0), (95, 0, 47), "white_concrete")
        b.box((16, 1, 0), (16, 4, 47), "stone")
        # Look straight down at a 12-block strip centred on the point-source edge.
        x = 16.5 + 4 / math.tan(math.radians(10))
        with self.studio(self.prepare()) as gpu:
            gpu.set_light(sun_elevation=10, sun_azimuth=270)
            image = gpu.render(width=480, aspect=2, eye=(x, 6.5, 23.5), target=(x, 0, 23.5), fov=90)
        bands = np.asarray(image).mean(axis=(0, 2)).reshape(24, 20).mean(1)
        self.assertGreater(bands[-1] - bands[0], 20)
        self.assertLess(np.abs(np.diff(bands)).max(), 0.2 * np.ptp(bands))

    @unittest.skipUnless(find_spec("moderngl"), "Studio needs ModernGL")
    def test_far_shadow_has_no_step_inside_the_penumbra(self):
        import numpy as np

        b = self.b = self.Build((32, 31, 18))
        b.box((0, 0, 0), (31, 0, 17), "white_concrete")
        b.box((0, 28, 0), (15, 28, 17), "stone")
        with self.studio(self.prepare(), samples=1) as gpu:
            gpu.set_light(sun_elevation=90)
            image = gpu.render(width=720, aspect=2, eye=(15.5, 4.5, 8.5), target=(15.5, 0, 8.5), fov=55)
        # Average along the straight edge to suppress texture grain.
        columns = np.asarray(image).mean(axis=(0, 2))
        self.assertGreater(np.ptp(columns), 50)
        self.assertLess(np.abs(np.diff(columns)).max(), 0.055 * np.ptp(columns))

    @unittest.skipUnless(find_spec("moderngl"), "Studio needs ModernGL")
    def test_translucent_emitter_keeps_its_own_glow(self):
        b = self.b = self.Build((9, 9, 9))
        b.box((0, 0, 1), (8, 8, 1), "black_concrete")
        b.box((2, 2, 3), (6, 6, 3), "nether_portal[axis=x]")
        with self.studio(self.prepare()) as gpu:
            gpu.render(width=320, eye=(4, 4, 12), target=(4, 4, 3))
            with gpu._active():
                w, h = gpu.frame
                pixel = gpu.target.read(viewport=(w // 2, h // 2, 1, 1), components=4)
            self.assertGreater(pixel[3], 224)

    @unittest.skipUnless(find_spec("moderngl"), "Studio needs ModernGL")
    def test_shadow_uses_the_current_cutout_frame(self):
        self.b.put((6, 2, 11), "campfire")
        scene = self.prepare()
        camera = dict(width=400, **self.camera)
        with self.studio(scene) as gpu:
            original = gpu.render(**camera)
            with gpu._active():
                shadow = gpu.shadow.read()
            gpu.render(tick=5, **camera)
            with gpu._active():
                self.assertTrue(shadow != gpu.shadow.read(), "Campfire shadow stayed on the first frame")
            gpu.set_light("dusk")
            gpu.render(tick=1, **camera)
            gpu.set_light("day")
            self.assertEqual(original, gpu.render(tick=0, **camera))

    def test_diffuse_light_follows_two_turns_on_either_axis(self):
        import numpy as np

        from architect.preview.irradiance import fields
        from architect.preview.palette import FACE

        def passage(swap):
            b = self.Build((36, 6, 36))
            b.box((0, 0, 0), (35, 5, 35), "stone")
            b.box((2, 4, 2), (4, 5, 4), "air")
            b.box(swap((2, 1, 2)), swap((20, 3, 4)), "air")
            b.box(swap((18, 1, 2)), swap((20, 3, 16)), "air")
            b.box(swap((18, 1, 14)), swap((32, 3, 16)), "air")
            sc = self.Scene.from_build(b, self.assets)
            floor = np.all(sc.faces[:, :3] == swap((29, 0, 15)), axis=1)
            floor &= sc.table.info[sc.faces[:, 3], FACE] == 2
            return sorted(fields(b, sc)[floor, :, 0].ravel())

        light = passage(lambda p: p)
        self.assertGreater(min(light), 0)
        self.assertEqual(light, passage(lambda p: p[::-1]))

    def test_oblique_sky_through_a_high_window(self):
        import numpy as np

        from architect.preview.irradiance import fields
        from architect.preview.palette import FACE

        b = self.Build((57, 25, 37))
        b.box((0, 0, 0), (56, 0, 36), "stone")
        b.shell((16, 0, 0), (56, 24, 36), "stone")

        def floor(window):
            b.box((16, 5, 12), (16, 17, 24), window)
            sc = self.Scene.from_build(b, self.assets)
            mask = np.all(sc.faces[:, :3] == (31, 0, 18), axis=1)
            mask &= sc.table.info[sc.faces[:, 3], FACE] == 2
            self.assertFalse(sc.levels[mask, :, 0].any())
            return fields(b, sc)[mask, :, 0]

        open_sky = floor("air")
        self.assertTrue(open_sky.any())
        np.testing.assert_array_equal(open_sky, floor("glass"))
        self.assertFalse(floor("tinted_glass").any())
        self.assertFalse(floor("stone").any())

    def test_studio_light_does_not_cross_sealed_corners_or_change_colour_at_the_boundary(self):
        import numpy as np

        from architect.preview.irradiance import fields
        from architect.preview.palette import FACE

        def face(b, pos, side):
            sc = self.Scene.from_build(b, self.assets)
            mask = np.all(sc.faces[:, :3] == pos, axis=1)
            mask &= sc.table.info[sc.faces[:, 3], FACE] == side
            return fields(b, sc)[mask][0]

        b = self.Build((8, 10, 8))
        b.box((0, 0, 0), (7, 9, 7), "stone")
        b.box((1, 1, 1), (3, 4, 3), "air")
        b.box((4, 1, 4), (4, 9, 4), "air")
        self.assertFalse(face(b, (3, 0, 3), 2)[:, 0].any())

        for z in (0, 1):
            b = self.Build((8, 6, 6))
            b.box((0, 0, z), (7, 5, z), "stone")
            b.put((2, 2, z), "sea_lantern")
            np.testing.assert_array_equal(face(b, (3, 2, z), 5)[:, 1] >> 6, 3)

        b.put((2, 2, z), "stone")
        with patch("architect.preview.irradiance._block_light") as extra:
            self.assertFalse(face(b, (3, 2, z), 5)[:, 1].any())
            extra.assert_not_called()

    def test_cool_light_uses_bounded_windows_across_tile_corners(self):
        import numpy as np

        from architect.preview import irradiance

        # The same lamp reaches four tiles, even after extending the unlit end.
        for width in (144, 304):
            with self.subTest(width=width):
                b = self.Build((width, 6, 144))
                b.box((0, 0, 0), (width - 1, 0, 143), "stone")
                b.put((64, 1, 64), "sea_lantern")
                sc = self.Scene.from_build(b, self.assets, origin=(-35, -4, -97), tile=37)
                with patch.object(irradiance, "_COLD_TILE", width):
                    expected = irradiance.fields(b, sc)
                with (
                    patch.object(irradiance, "_COLD_TILE", 32),
                    patch.object(irradiance, "_block_light", wraps=irradiance._block_light) as solve,
                ):
                    actual = irradiance.fields(b, sc)
                self.assertEqual([c.args[0].shape for c in solve.call_args_list], [(8, 64, 64)] * 4)
                self.assertTrue((actual[:, :, 1] >> 6).any())
                np.testing.assert_array_equal(actual, expected)

    def test_cool_lamps_reach_recessed_faces(self):
        import numpy as np

        from architect.preview.irradiance import fields
        from architect.preview.palette import FACE

        b = self.Build((9, 8, 9))
        b.put((4, 4, 4), "sea_lantern")
        for shape in ("stone", "stone_slab[type=bottom]", "stone_stairs"):
            with self.subTest(shape=shape):
                b.box((1, 1, 1), (7, 1, 7), shape)
                sc = self.Scene.from_build(b, self.assets)
                at = np.all(sc.faces[:, :3] == (4, 1, 4), axis=1)
                at &= sc.table.info[sc.faces[:, 3], FACE] == 2
                self.assertTrue(at.any())
                np.testing.assert_array_equal(fields(b, sc)[at, :, 1] >> 6, 3)

    def test_special_block_keeps_image_and_reports_approximation(self):
        self.b.put((6, 2, 11), "ender_chest[facing=south]")
        self.b.put((8, 2, 11), "oak_sign")
        s = self.prepare()
        self.assertTrue(any("oak_sign" in state for state in s.approximations))
        with s.camera(**self.camera, size=(480, 300)) as im:
            self.assertIsInstance(im, Image.Image)
            self.assertEqual(im.size, (480, 300))
