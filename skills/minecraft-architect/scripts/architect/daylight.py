"""Deterministic Studio lighting. No renderer imports, including for CLI validation."""

from dataclasses import dataclass
from math import asin, atan2, cos, degrees, isfinite, radians, sin, tau

# A south-tilted orbit leaves enough relief to read a facade even at noon.
_TILT = radians(41)
_DEFAULT = 4400
_TIMES = {"day": 1000, "noon": 6000, "dusk": 11100, "night": 13000, "midnight": 18000}


def _wrap(value, period):
    # A tiny negative remainder can round up to the period, e.g. north at midnight.
    result = value % period
    return 0.0 if result == period else result


@dataclass(frozen=True)
class Sun:
    time: float
    elevation: float
    azimuth: float
    exposure: float = 0.0

    @property
    def direction(self):
        # North is -Z, east is +X. Angles increase clockwise on the plan.
        h, a = radians(self.elevation), radians(self.azimuth)
        return sin(a) * cos(h), sin(h), -cos(a) * cos(h)

    @property
    def clock(self):
        phase = tau * self.time / 24000
        return sin(phase) * cos(_TILT), cos(phase)


def lighting(light="studio", *, time=None, sun_elevation=None, sun_azimuth=None, exposure=None):
    """Resolve old shot names once. All photographic views share a single continuous clock."""
    if light == "solid":
        if any(x is not None for x in (time, sun_elevation, sun_azimuth, exposure)):
            raise ValueError("Solid is fixed. Use --studio for sun controls or --exposure.")
        return None
    if light not in ("studio", "day", "dusk"):
        raise ValueError("Use studio or solid (legacy day and dusk are also accepted)")
    if time is None:
        time = _TIMES["dusk"] if light == "dusk" else _DEFAULT
    try:
        ticks = float(_TIMES.get(str(time).lower(), time))
    except (TypeError, ValueError, OverflowError):
        raise ValueError("Use day, noon, dusk, night, midnight or a time in ticks") from None
    if not isfinite(ticks):
        raise ValueError("Time must be finite")
    ticks = _wrap(ticks, 24000)
    phase = tau * ticks / 24000
    if sun_elevation is None:
        sun_elevation = degrees(asin(sin(phase) * cos(_TILT)))
    if sun_azimuth is None:
        sun_azimuth = degrees(atan2(cos(phase), -sin(phase) * sin(_TILT)))
    if not -90 <= sun_elevation <= 90 or not isfinite(sun_azimuth):
        raise ValueError("Use a sun elevation in [-90,90] and a finite azimuth, in degrees")
    # Leave headroom for the half-float scattering pyramid at high gain.
    try:
        ev = 0.0 if exposure is None else float(exposure)
    except (TypeError, ValueError, OverflowError):
        raise ValueError("Use a number for --exposure (EV)") from None
    if not -24 <= ev <= 24:
        raise ValueError("Use a finite --exposure between -24 and +24 EV")
    return Sun(ticks, float(sun_elevation), _wrap(float(sun_azimuth), 360), ev)
