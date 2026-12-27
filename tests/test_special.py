"""Static block entities. Optional geometry checks only open a local CLIENT_JAR."""

import itertools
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
    from architect.preview.models import _CORNERS, _NAMES, _NORMAL
    from architect.preview.palette import SHADE
    from architect.preview.special import classify, entity_light, partner
    from architect.states import SCHEMAS, pack, split


class EntityStates(unittest.TestCase):
    def test_approximation_reasons(self):
        for name in ("stone", "lectern", "piston_head", "suspicious_gravel"):
            self.assertIsNone(classify(name))
        for name in ("red_bed", "bell", "lectern[has_book=true]", "trapped_chest", "shulker_box"):
            self.assertEqual(classify(name)[1], "")
        for name in (
            "oak_sign",
            "oak_wall_hanging_sign",
            "blue_banner",
            "dragon_head",
            "player_wall_head",
            "decorated_pot",
            "end_gateway",
            "moving_piston",
            "conduit",
            "spawner",
            "enchanting_table",
            "suspicious_gravel[dusted=2]",
        ):
            self.assertTrue(classify(name)[1], name)

    def test_partner_directions(self):
        self.assertEqual(partner(*split("chest")), -1)
        self.assertEqual(partner(*split("ender_chest")), -1)
        for i, face in enumerate(("south", "west", "north", "east")):
            for state, delta in (
                ("red_bed[part=foot", 0),
                ("red_bed[part=head", 2),
                ("chest[type=left", 1),
                ("trapped_chest[type=right", -1),
            ):
                side = partner(*split(f"{state},facing={face}]"))
                self.assertEqual(side, (4, 1, 5, 0)[(i + delta) % 4])

    def test_overworld_diffuse_lighting(self):
        f = 0.6 / np.sqrt(1.53)
        x, z = 0.4 + 0.2 * f, 0.4 + 0.7 * f
        np.testing.assert_allclose([entity_light(xyz) for xyz in _CORNERS], (x, x, 1, 0.4, z, z))


class EntityModels(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        jar = Path(os.getenv("CLIENT_JAR", ""))
        if not jar.is_file():
            raise unittest.SkipTest("Set CLIENT_JAR to a local Java 1.21.1 client")
        cls.assets = Assets(jar)
        cls.addClassCleanup(cls.assets.jar.close)

    def quads(self, spec):
        [(weight, quads)] = self.assets.model(spec)
        self.assertEqual(weight, 1)
        return quads

    def test_all_states_without_a_static_json_model(self):
        families = {
            "banner",
            "bed",
            "chest",
            "conduit",
            "decorated_pot",
            "end_gateway",
            "end_portal",
            "hanging_sign",
            "head",
            "moving_piston",
            "shulker_box",
            "sign",
        }
        names, states, visited = 0, 0, set()
        for name, (fields, _) in SCHEMAS.items():
            kind = classify(name)
            if not kind or kind[0] not in families:
                continue
            names += 1
            for values in itertools.product(*fields.values()):
                spec = pack(name, dict(zip(fields, values, strict=True)))
                states += 1
                quads = self.quads(spec)
                self.assertTrue(quads, spec)
                if id(quads) in visited:
                    continue
                visited.add(id(quads))
                xyz = np.stack([q.xyz for q in quads])
                uv = np.stack([q.uv for q in quads])
                n = np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0])
                self.assertTrue(np.all(np.sum(n * _NORMAL[[q.face for q in quads]], axis=1) > 0), spec)
                self.assertTrue(np.all((uv >= 0) & (uv <= 1)), spec)
                for key in {q.texture for q in quads}:
                    self.assertEqual(self.assets.texture(key).shape[-1], 4)
        self.assertEqual((names, states), (131, 2278))

    def test_chest_seam_and_lid(self):
        a = self.quads("chest[facing=south,type=right]")
        b = self.quads("chest[facing=south,type=left]")
        self.assertIs(b, self.quads("chest[facing=south,type=left,waterlogged=true]"))
        for quads, part, seam in ((a, "right", 1), (b, "left", 0)):
            self.assertEqual({q.texture for q in quads}, {"entity/chest/normal_" + part})
            latch = next(q for q in quads if q.face == 4 and q.xyz[:, 2].min() == 1)
            widths = np.abs(latch.xyz[:, 0] - seam) * 16
            np.testing.assert_array_equal(np.sort(widths), [0, 0, 1, 1])
        lid = next(q for q in self.quads("ender_chest[facing=south]") if q.face == 2)
        np.testing.assert_array_equal(lid.xyz[:, 1] * 16, 14)
        np.testing.assert_array_equal(lid.uv * 64, [[42, 14], [28, 14], [28, 0], [42, 0]])

    def test_bed_pillows_and_feet(self):
        for face in ("north", "east", "south", "west"):
            toward_head = _NORMAL[_NAMES.index(face)]
            for part, v, sign in (("head", 6, 1), ("foot", 28, -1)):
                q = self.quads(f"red_bed[facing={face},part={part}]")
                top = next(f for f in q if f.face == 2 and f.xyz[0, 1] == 9 / 16)
                np.testing.assert_array_equal(top.uv[:, 1] * 64, [v, v, v + 16, v + 16])
                np.testing.assert_array_equal(top.xyz[0] - top.xyz[-1], toward_head)
                feet = np.concatenate([f.xyz for f in q if f.face == 3 and f.xyz[0, 1] == 0])
                self.assertEqual(len(feet), 8)
                self.assertTrue(np.all(((feet - 0.5) @ toward_head) * sign >= 5 / 16))

    def test_shulker_lid_and_base_in_six_directions(self):
        for face, name in enumerate(_NAMES):
            q = self.quads(f"green_shulker_box[facing={name}]")
            for side, texel in ((face, (16, 0)), (face ^ 1, (32, 28))):
                outer = max((f for f in q if f.face == side), key=lambda f: f.xyz[0] @ _NORMAL[side])
                self.assertAlmostEqual((outer.xyz[0] - 0.5) @ _NORMAL[side], 0.9995 / 2, places=6)
                np.testing.assert_array_equal(outer.uv.min(0) * 64, texel)

    def test_sign_modes_and_cloth(self):
        self.assertEqual(self.assets.texture("entity/signs/oak").shape, (32, 64, 4))
        for spec, count in (
            ("oak_sign", 12),
            ("oak_wall_sign", 6),
            ("oak_wall_hanging_sign", 20),
            ("oak_hanging_sign", 14),
            ("oak_hanging_sign[attached=true]", 8),
        ):
            self.assertEqual(len(self.quads(spec)), count)
        cloth = [q for q in self.quads("red_wall_banner") if q.tint != -1]
        self.assertEqual(len(cloth), 6)
        self.assertEqual({q.tint for q in cloth}, {(176, 46, 38)})

    def test_supplementary_and_animated_geometry(self):
        for name in ("bell", "lectern[has_book=true]", "enchanting_table"):
            self.assertEqual({q.texture.split("/")[0] for q in self.quads(name)}, {"block", "entity"})
        self.assertEqual({q.texture.split("/")[0] for q in self.quads("lectern")}, {"block"})
        self.assertEqual({q.xyz[0, 1] for q in self.quads("end_portal")}, {0.375, 0.75})
        self.assertEqual(len(self.quads("end_gateway")), 6)
        self.assertEqual(len(self.quads("piglin_head")), 36)
        self.assertEqual(len(self.quads("dragon_wall_head")), 42)

    def test_paired_brightness(self):
        # The rightmost cell has block light 13. Only a valid pair shares its neighbour's 14.
        for left, right, expected in (
            ("red_bed[facing=east,part=foot]", "red_bed[facing=east,part=head,occupied=true]", 14),
            ("red_bed[facing=east,part=foot]", "blue_bed[facing=east,part=head]", 13),
            (
                "chest[facing=south,type=right]",
                "chest[facing=south,type=left,waterlogged=true]",
                14,
            ),
            ("chest[facing=south,type=right]", "trapped_chest[facing=south,type=left]", 13),
        ):
            scene = Scene(np.array([[[1, 2, 3]]], "u2"), ["air", "glowstone", left, right], self.assets)
            entity = scene.table.info[scene.faces[:, 3], SHADE] < 0
            light = scene.levels[entity & (scene.faces[:, 0] == 2), :, 1]
            self.assertTrue(light.size)
            np.testing.assert_array_equal(light, expected * 16)


if __name__ == "__main__":
    unittest.main()
