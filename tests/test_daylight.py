"""The Studio clock is independent of the client JAR, animator and OpenGL."""

import math
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "minecraft-architect" / "scripts"
with patch.object(sys, "path", [str(SCRIPTS), *sys.path]):
    from architect.daylight import lighting


class Daylight(unittest.TestCase):
    def test_names_wrap_and_legacy_presets(self):
        self.assertEqual(lighting("day"), lighting())
        self.assertEqual(lighting("day").time, 4400)
        self.assertEqual(lighting(time="day").time, 1000)
        self.assertEqual(lighting("dusk"), lighting(time="dusk"))
        self.assertIsNone(lighting("solid"))
        for name, ticks in dict(day=1000, noon=6000, night=13000, midnight=18000).items():
            self.assertEqual(lighting(time=name), lighting(time=str(ticks)))
            self.assertEqual(lighting(time=name), lighting(time=ticks + 24000))
        self.assertEqual(lighting(time=-0.5), lighting(time=23999.5))
        self.assertEqual(lighting(time=-1e-16), lighting(time=0))
        self.assertEqual(lighting(time="midnight").azimuth, 0)

    def test_orbit_and_overrides(self):
        dawn, noon, sunset, midnight = [lighting(time=t) for t in (0, 6000, 12000, 18000)]
        self.assertAlmostEqual(dawn.direction[0], 1)
        self.assertAlmostEqual(sunset.direction[0], -1)
        self.assertGreater(noon.direction[1], 0)
        self.assertAlmostEqual(noon.elevation, -midnight.elevation)
        self.assertEqual(lighting(time="noon", sun_azimuth=-90).elevation, noon.elevation)
        self.assertEqual(lighting(time="noon", sun_elevation=89).azimuth, noon.azimuth)
        north = lighting(time="dusk", sun_elevation=0, sun_azimuth=360)
        self.assertEqual(north.direction, (0, 0, -1))
        for t in range(0, 24001, 250):
            a = lighting(time=t).direction
            self.assertAlmostEqual(math.hypot(*a), 1)
            self.assertLess(math.dist(a, lighting(time=t - 1).direction), 0.0003)

    def test_exposure_is_independent_of_sun_position(self):
        self.assertEqual(lighting(), lighting(exposure=0))
        for ev in (-24, -0.75, 1.25, 24):
            shot = lighting("dusk", exposure=ev)
            self.assertEqual(shot.exposure, ev)
            self.assertEqual(shot.direction, lighting(time="dusk").direction)
        for ev in (float("inf"), float("nan"), -24.1, 24.1, "auto", 10**400, []):
            with self.subTest(ev=ev), self.assertRaisesRegex(ValueError, "exposure"):
                lighting(exposure=ev)

    def test_invalid_controls(self):
        for options in (
            dict(time="winter"),
            dict(time="inf"),
            dict(time=float("nan")),
            dict(sun_elevation=90.1),
            dict(sun_elevation=-91),
            dict(sun_azimuth=float("inf")),
            dict(light="solid", time=0),
            dict(light="solid", sun_elevation=0),
            dict(light="solid", exposure=0),
        ):
            with self.subTest(options=options), self.assertRaises(ValueError):
                lighting(**options)
