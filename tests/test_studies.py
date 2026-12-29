"""Regression checks for the architecture field studies and their audit helpers."""
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "minecraft-architect" / "scripts"
with patch.object(sys, "path", [str(SCRIPTS), *sys.path]):
    from architect import Build, audit
    from architect.access import distance, first_blocker, overhead
    from architect.sections import arch_radii, bay_axes


class StudyTests(unittest.TestCase):
    def test_ten_building_walk(self):
        with patch.object(sys, "path", [str(SCRIPTS), *sys.path]):
            atlas = runpy.run_path(str(SCRIPTS / "examples/atlas.py"))["design"]()
        result = audit(atlas, world=True)
        self.assertFalse(result["errors"])
        self.assertFalse(result["warnings"])
        self.assertTrue(result["routes"])
        self.assertTrue(all(route["result"] == "ok" for route in result["routes"]))
        self.assertGreaterEqual(len(result["walks"]), 2)

    def test_symmetric_bays_and_pointed_arch(self):
        self.assertEqual(bay_axes(13, [1, 2, 1]), (0, 3, 9, 12))
        with self.assertRaises(ValueError):
            bay_axes(10, [1, 1])
        radii = arch_radii(4, 7, "pointed")
        self.assertEqual(len(radii), 7)
        self.assertEqual(sorted(radii, reverse=True), list(radii))

    def test_gate_and_view_probes_leave_the_design_alone(self):
        b = Build((9, 6, 5))
        b.box((0, 0, 0), (8, 0, 4), "stone")
        b.box((4, 1, 0), (4, 4, 4), "bricks")
        b.cut((4, 1, 2), (4, 3, 2))
        left, right = (1, 1, 2), (7, 1, 2)
        before = b.data.copy()
        self.assertEqual(distance(b, left, right), 6)
        self.assertIsNone(distance(b, left, right, exclude=[(4, 1, 2)]))
        self.assertEqual(overhead(b, (4, 1, 2)), 4)
        self.assertIsNone(first_blocker(b, (1, 2, 2), (7, 2, 2)))
        self.assertEqual(first_blocker(b, (1, 2, 1), (7, 2, 1)), (4, 2, 1))
        self.assertTrue((b.data == before).all())

    def test_audit_marks_actual_planting_and_entity_materials(self):
        b = Build((5, 5, 5))
        b.box((0, 0, 0), (4, 0, 4), "stone")
        b.put((1, 1, 1), "azalea")
        b.put((3, 1, 3), "bell")
        report = audit(b)
        self.assertEqual(report["defects"]["planting_surface"]["count"], 1)
        self.assertEqual(report["block_entity_materials"], ["bell"])
        b.put((1, 0, 1), "moss_block")
        b.put((3, 1, 3), "air")
        fixed = audit(b)
        self.assertNotIn("planting_surface", fixed["defects"])
        self.assertEqual(fixed["block_entity_materials"], [])
