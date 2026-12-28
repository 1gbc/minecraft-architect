"""Tiny static liquid scenes. Tests never download a client or start a game."""

import os
import sys
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

import numpy as np

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "minecraft-architect" / "scripts"
if find_spec("numba") is None:
    raise unittest.SkipTest("The optional preview requires Numba")
with patch.object(sys, "path", [str(SCRIPTS), *sys.path]):
    from architect.preview import Assets, Scene
    from architect.preview.light import liquid_height, propagate, properties
    from architect.preview.palette import (
        BLEND,
        FACE,
        LAYER,
        OPAQUE,
        SPRITE,
        WATER,
        _mips,
        compile_palette,
    )
    from architect.preview.raster import _texel
    from architect.states import split


class LiquidStates(unittest.TestCase):
    def test_fluid_amount(self):
        for kind, sign in (("water", 1), ("lava", -1)):
            h = [liquid_height(*split(f"{kind}[level={i}]")) for i in range(16)]
            np.testing.assert_allclose(np.array(h) * (9 * sign), [*range(8, 0, -1), *[8] * 8])
        for name in ("seagrass", "kelp", "bubble_column", "light[level=3,waterlogged=true]"):
            self.assertEqual(liquid_height(*split(name)), 8 / 9)
        for name in ("water_cauldron", "lava_cauldron", "light"):
            self.assertEqual(liquid_height(*split(name)), 0)

    def test_enclosed_lava(self):
        props = properties(["air", "stone", "lava[level=7]"])
        self.assertEqual(props.opacity[2], 1)
        a = np.zeros((7, 7, 7), "u2")
        a[2:5, 2:5, 2:5] = 1
        a[3, 3, 3] = 2
        _, block = propagate(a, props)
        self.assertEqual(block[3, 3, 3], 15)
        self.assertEqual(block.sum(), 15)
        a[3, 3, 4] = 0
        _, block = propagate(a, props)
        np.testing.assert_array_equal(block[3, 3, 3:], [15, 14, 13, 12])

    def test_stripes_match_whole_light_volume(self):
        from architect.preview.light import _solve

        props = properties(["air", "stone", "lava", "water", "torch", "stone_slab[type=top]"])
        a = np.zeros((64, 93, 137), "u1")
        a[-2] = 1
        a[-2, 27, 5::21] = 0
        a[19, 13:87, 20:108] = 5
        a[30:32, 22:61, 12:130] = 3
        a[3, 17::21, 12::20] = 2
        a[17, 19::17, 18::20] = 4
        for grid in (a, a.swapaxes(1, 2)):
            expected = _solve(grid.ravel(), *grid.shape[1:], props.emission, props.opacity, props.mask)
            sky, block = propagate(grid, props)
            np.testing.assert_array_equal(sky.ravel(), expected[0])
            np.testing.assert_array_equal(block.ravel(), expected[1])

    def test_rectangular_sprite(self):
        # The packed mip offsets require exact halvings on both axes.
        image = np.full((6, 10, 4), 255, dtype="u1")
        levels = _mips(image)
        self.assertEqual(list(map(len, levels)), [60, 15])
        self.assertEqual(_texel(0, 10, 6, 1, 1.0, 1.0), 74)


class LiquidModels(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        jar = Path(os.getenv("CLIENT_JAR", ""))
        if not jar.is_file():
            raise unittest.SkipTest("Set CLIENT_JAR to a local Java 1.21.1 client")
        cls.assets = Assets(jar)
        cls.addClassCleanup(cls.assets.jar.close)

    def row(self, *names):
        return Scene(np.arange(1, len(names) + 1, dtype="u2")[None, None], ["air", *names], self.assets)

    def test_materials_and_animation(self):
        s = self.row("water", "lava")
        t = s.table
        meta = t.info[s.faces[:, 3]]
        np.testing.assert_array_equal(meta[s.opaque, WATER], -1)
        np.testing.assert_array_equal(meta[s.blend, WATER], 1)
        self.assertTrue(np.all(meta[s.opaque, LAYER] == OPAQUE))
        self.assertTrue(np.all(meta[s.blend, LAYER] == BLEND))
        self.assertTrue(np.all(t.tint[s.faces[s.opaque, 3]] == 255))
        self.assertTrue(np.all(s.levels[s.opaque, :, 1] == 240))
        # Two different liquids in a snapshot must not erase each other's boundary.
        self.assertIn(0, meta[s.blend, FACE])
        self.assertIn(1, meta[s.opaque, FACE])
        still, flow = (self.assets.animations["block/lava_" + name] for name in ("still", "flow"))
        self.assertEqual((still.period, flow.period), (76, 48))
        np.testing.assert_array_equal(still.at(0), still.at(1))
        self.assertFalse(np.array_equal(still.at(0), still.at(2)))
        np.testing.assert_array_equal(flow.at(0), flow.at(2))
        self.assertFalse(np.array_equal(flow.at(0), flow.at(3)))

    def test_sloping_top_and_reverse(self):
        s = self.row("lava", "lava[level=5]")
        t = s.table
        q = s.faces[:, 3]
        meta = t.info[q]
        self.assertFalse(np.any((s.faces[:, 0] == 0) & (meta[:, FACE] == 0)))
        top = np.flatnonzero(t.normal[q, 1] > 0)
        self.assertEqual(len(top), 2)
        self.assertEqual(np.count_nonzero(meta[:, FACE] == 2), 4)
        np.testing.assert_allclose(s.water[top[0], [2, 3]], s.water[top[1], [1, 0]])
        self.assertGreater(s.water[top[0], 0], s.water[top[1], 2])
        # Flow is eastward. Increasing texture V must follow +X.
        xyzuv = t.vertices[q[top[0]]]
        self.assertEqual(t.sprites[meta[top[0], SPRITE], 0], 32)
        self.assertTrue(np.all(xyzuv[2:, 4] > xyzuv[:2, 4]))
        self.assertTrue(np.all(xyzuv[[0, 3], 3] > xyzuv[[1, 2], 3]))

    def test_columns_and_drop(self):
        data = np.zeros((3, 1, 4), "u2")
        data[:, 0, 0] = 1
        data[:, 0, 3] = 2
        data[1, 0, 1] = 1
        s = Scene(data, ["air", "lava", "water"], self.assets)
        q = s.faces[:, 3]
        meta = s.table.info[q]
        columns = (s.faces[:, 0] != 1) & (s.faces[:, 1] < 2)
        self.assertTrue(np.all(s.water[columns] == 1))
        # A spill into a lower cell rotates the upper surface even without a peer.
        top = (s.faces[:, 0] == 0) & (meta[:, FACE] == 2)
        self.assertEqual(top.sum(), 2)
        self.assertTrue(np.all(s.table.sprites[meta[top, SPRITE], 0] == 32))

    def test_stacked_tiles_and_frames(self):
        a = np.zeros((4, 5, 8), "u2")
        a[0] = 1
        a[1, 1:4, 1:4] = 2
        a[1, 1:4, 5:7] = 4
        a[2, 2, 2:4] = (2, 3)
        palette = ["air", "stone", "lava", "lava[level=6]", "water"]
        a0, a1 = (Scene(a, palette, self.assets, tile=n) for n in (0, 3))
        pose = (4, 4, 7), (4, 1, 2)

        def view(s, tick):
            return np.asarray(s.render(*pose, size=(181, 107), tick=tick, time=18000))

        shot = view(a0, 0)
        np.testing.assert_array_equal(shot, view(a1, 0))
        self.assertFalse(np.array_equal(shot, view(a0, 6)))
        np.testing.assert_array_equal(shot, view(a0, 0))

    def test_static_sprites(self):
        t = compile_palette(self.assets, ["water_cauldron", "lava_cauldron", "oak_sign"])
        self.assertFalse(t.info[:, WATER].any())
        self.assertIn([64, 32], t.sprites[:, :2].tolist())
        self.assertIn([63, 118, 228], t.tint.tolist())
