"""Perspective previews have a near plane but no render-distance fog or cutoff."""

import math
import os
import sys
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "minecraft-architect" / "scripts"


def lens(distance, width):
    """Keep the projected width of a front-facing plane constant."""
    return math.degrees(2 * math.atan(width / (2 * distance)))


class CameraAxes(unittest.TestCase):
    def test_nearly_vertical_view(self):
        with patch.object(sys, "path", [str(SCRIPTS), *sys.path]):
            from architect.render import vectors

        for y in (-5_000_000, 5_000_000):
            right, down, front = vectors((1, y, 2))
            self.assertGreater(right[0], 0.999)
            self.assertAlmostEqual(right @ front, 0, places=12)
            self.assertAlmostEqual(down @ front, 0, places=12)


@unittest.skipUnless(find_spec("numba") and os.getenv("CLIENT_JAR"), "Needs Numba and CLIENT_JAR")
class VanillaDistance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(sys, "path", [str(SCRIPTS), *sys.path]):
            from architect import Build
            from architect.preview import Assets, Scene

        cls.Build, cls.Scene = Build, Scene
        cls.assets = Assets(os.environ["CLIENT_JAR"])
        cls.addClassCleanup(cls.assets.jar.close)

    def test_scene_origin_and_last_cell_must_fit_mesh_coordinates(self):
        b = self.Build((2, 2, 2))
        b.put((1, 1, 1), "stone")
        for origin in ((2**31 - 1, 0, 0), (0, -(2**31) - 1, 0), (0, 0, 2**31)):
            with self.subTest(origin=origin), self.assertRaisesRegex(ValueError, "32-bit"):
                self.Scene.from_build(b, self.assets, origin=origin)
        limit = self.Scene.from_build(b, self.assets, origin=(2**31 - 2, -(2**31), 0))
        self.assertEqual(limit.faces[0, 0], 2**31 - 1)

    def test_opaque_and_translucent_faces(self):
        b = self.Build((4, 2, 1))
        states = ("red_concrete", "stone_bricks", "blue_stained_glass", "sea_lantern")
        for x, state in enumerate(states):
            b.box((x, 0, 0), (x, 1, 0), state)
        scene = self.Scene.from_build(b, self.assets, origin=(-1_000_000, 63, 1_000_000))

        def frame(d, **options):
            return scene.camera(
                (1.5, 0.5, d + 0.5), (1.5, 0.5, 0), lens(d, 4), size=(128, 64), **options
            )

        # At 64 blocks the sky behind the glass is already the horizon colour.
        reference = frame(64)
        self.assertGreater(len(reference.getcolors(128 * 64)), 4)
        for d in (239, 256, 513, 4096, 65536):
            with self.subTest(distance=d):
                self.assertEqual(reference, frame(d))
        for chunks in (2, 32, 128):
            self.assertEqual(reference, frame(4096, chunks=chunks))

    def test_ground_beyond_the_volume(self):
        scene = self.Scene.from_build(self.Build((1, 1, 1)), self.assets, ground=(1, "grass_block"))

        def frame(d):
            return scene.render((10, 1 + d, 10), (10, 1, 10), lens(d, 4), size=(128, 64))

        near = frame(16)
        _, green, blue = near.getpixel((64, 32))
        self.assertGreater(green, blue)
        self.assertEqual(near, frame(4096))

    def test_whole_tiled_wall(self):
        b = self.Build((4096, 1, 1))
        b.box((0, 0, 0), (4095, 0, 0), "white_concrete")
        b.box((0, 0, 0), (63, 0, 0), "red_concrete")
        b.box((4032, 0, 0), (4095, 0, 0), "blue_concrete")
        scene = self.Scene.from_build(b, self.assets, tile=256)
        frame = scene.render((2048, 0.5, 4097), (2048, 0.5, 0), lens(4096, 4112), size=(513, 129))
        row = [frame.getpixel((x, 64)) for x in range(513)]
        self.assertGreater(row[1][0], row[1][2])
        self.assertGreater(row[-2][2], row[-2][0])
        self.assertNotIn(row[0], row[1:-1])  # No sky gaps between tiles.

    def test_depth_and_near_plane(self):
        b = self.Build((1, 1, 3))
        b.put((0, 0, 0), "red_concrete")
        b.put((0, 0, 2), "blue_concrete")
        scene = self.Scene.from_build(b, self.assets)
        d = 65536
        for z, channel in ((-d, 0), (3 + d, 2)):
            frame = scene.render((0.5, 0.5, z), (0.5, 0.5, 1), lens(d, 1), size=(64, 64))
            rgb = frame.getpixel((32, 32))
            self.assertGreater(rgb[channel], rgb[2 - channel])
        # The red face is closer than the near plane, so blue must be visible.
        frame = scene.render((0.5, 0.5, -0.01), (0.5, 0.5, 1), size=(64, 64))
        red, _, blue = frame.getpixel((32, 32))
        self.assertGreater(blue, red)

    def test_subpixel_faces_covering_the_centre_ray(self):
        b = self.Build((1, 1, 3))
        b.put((0, 0, 0), "red_concrete")
        b.put((0, 0, 2), "blue_concrete")
        scene = self.Scene.from_build(b, self.assets)
        # A tiny projected triangle can cover the exact centre sample. These
        # rays also expose float32 rounding and a non-orthogonal camera basis.
        angle = math.radians(19)
        x, z = 30_000_000 * math.cos(angle), 30_000_000 * math.sin(angle)
        for eye in ((0.5, 0.5, -54_000_009), (0.5 + x, 0.5, 0.5 - z), (1.5, 5_000_000, 0.5)):
            frame = scene.render(eye, (0.5, 0.5, 0.5), size=(161, 99))
            red, _, blue = frame.getpixel((80, 49))
            self.assertGreater(red, blue)
