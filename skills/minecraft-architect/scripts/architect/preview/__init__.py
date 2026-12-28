"""Optional Java preview. Importing architect itself never loads Numba or the client."""

from numba import config

from .models import Assets

# Numba chooses the cache locator when each function is decorated. Keep JIT files
# out of the installation without changing the caller's environment or thread count.
_previous = config.CACHE_DIR
try:
    if not _previous:
        from ..client import cache_root

        config.CACHE_DIR = str(cache_root() / "numba")
    from . import irradiance as irradiance
    from .scene import Scene
except RuntimeError as exc:
    # Numba resolves @njit(cache=True) during import, before any scene is built.
    if not str(exc).startswith("cannot cache function ") or "no locator available" not in str(exc):
        raise
    from ..render import PreviewError

    raise PreviewError(
        "Numba cannot cache preview code. Set NUMBA_CACHE_DIR to a writable directory."
    ) from exc
finally:
    config.CACHE_DIR = _previous

__all__ = ["Assets", "Scene"]
