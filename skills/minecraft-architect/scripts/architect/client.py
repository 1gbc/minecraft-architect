"""Find or opt in to caching the original Java client for read-only preview assets."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import sys
import time
import zipfile
from contextlib import ExitStack, contextmanager
from http.client import HTTPException
from pathlib import Path
from urllib.request import HTTPRedirectHandler, build_opener

VERSION = "1.21.1"
DATA_VERSION = 3955
# Pin the same release as the block-state tables. This also verifies offline hits.
_SIZE = 26_836_906
_SHA1 = "30c73b1c5da787909b2f73340419fdf13b9def88"
_MANIFEST = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"
_LOCK_SECONDS = 120
DOWNLOAD_NOTICE = (
    f"Allow Minecraft Architect to download the Minecraft Java {VERSION} client JAR "
    "from Mojang over HTTPS when missing or damaged, and cache it for local preview "
    "textures and models. Enable only if you have the right to use the game and "
    "agree to the Minecraft EULA (https://www.minecraft.net/en-us/eula) and follow the "
    "Usage Guidelines (https://www.minecraft.net/en-us/usage-guidelines). "
    "Do not redistribute the JAR or its assets. Permission is saved for this version. "
    "Use --offline to prevent downloads or python -m architect.client --clear to "
    "remove the cached JAR and revoke permission."
)
_CONSENT = DOWNLOAD_NOTICE.encode("utf-8")


class ClientError(RuntimeError):
    """The requested client could not be located, verified or cached."""


def _path(value):
    try:
        return Path(value).expanduser()
    except (RuntimeError, TypeError, ValueError) as exc:
        raise ClientError(f"Invalid client path: {value!r}") from exc


def _dir(name, fallback):
    path = Path(os.environ.get(name) or fallback)
    return path if path.is_absolute() else fallback


def cache_root() -> Path:
    """Return the application cache root without creating it."""
    override = os.getenv("MINECRAFT_ARCHITECT_CACHE")
    if override:
        path = _path(override)
        if not path.is_absolute():
            raise ClientError("MINECRAFT_ARCHITECT_CACHE must be an absolute path")
        return path
    home = Path.home()
    if sys.platform == "win32":
        base = _dir("LOCALAPPDATA", home / "AppData/Local")
    elif sys.platform == "darwin":
        base = home / "Library/Caches"
    else:
        base = _dir("XDG_CACHE_HOME", home / ".cache")
    return base / "minecraft-architect"


def client_cache_dir() -> Path:
    folder = cache_root() / "clients" / VERSION
    for path in (folder.parent, folder):
        try:
            info = path.lstat()
        except FileNotFoundError:
            continue
        except OSError as exc:
            raise ClientError(f"Cannot inspect {path}: {exc}") from exc
        if not stat.S_ISDIR(info.st_mode) or getattr(info, "st_reparse_tag", 0):
            raise ClientError(f"Expected a regular cache directory at {path}")
    return folder


def _installed():
    home = Path.home()
    if sys.platform == "win32":
        base = _dir("APPDATA", home / "AppData/Roaming")
        official = base / ".minecraft"
        prism = [base / "PrismLauncher", home / "scoop/persist/prismlauncher"]
    elif sys.platform == "darwin":
        base = home / "Library/Application Support"
        official = base / "minecraft"
        prism = [base / "PrismLauncher"]
    else:
        official = home / ".minecraft"
        prism = [
            _dir("XDG_DATA_HOME", home / ".local/share") / "PrismLauncher",
            home / ".var/app/org.prismlauncher.PrismLauncher/data/PrismLauncher",
        ]
    yield official / "versions" / VERSION / f"{VERSION}.jar"
    if os.getenv("PRISMLAUNCHER_HOME"):
        prism.insert(0, _path(os.environ["PRISMLAUNCHER_HOME"]).absolute())
    for root in prism:
        yield root / "libraries/com/mojang/minecraft" / VERSION / f"minecraft-{VERSION}-client.jar"


def _verify(source, output=None):
    digest = hashlib.sha1(usedforsecurity=False)
    remaining = _SIZE
    while chunk := source.read(min(256 * 1024, remaining + 1)):
        remaining -= len(chunk)
        if remaining < 0:
            return False
        digest.update(chunk)
        if output is not None:
            output.write(chunk)
    return remaining == 0 and digest.hexdigest() == _SHA1


def _valid(path):
    try:
        if path.is_file() and path.stat().st_size == _SIZE:
            with path.open("rb") as source:
                return _verify(source)
    except OSError:
        pass
    return False


def open_client(source) -> zipfile.ZipFile:
    """Open a local file or the staged download. The caller owns the returned archive."""
    with ExitStack() as stack:
        try:
            jar = stack.enter_context(zipfile.ZipFile(source))
            data = json.loads(jar.read("version.json"))
            valid = data["id"] == VERSION and data["world_version"] == DATA_VERSION
        except (OSError, zipfile.BadZipFile, KeyError, TypeError, ValueError, RuntimeError) as exc:
            raise ClientError(f"Cannot open Minecraft client or read version.json: {exc}") from exc
        if not valid:
            raise ClientError(f"Client must be Minecraft Java {VERSION}, DataVersion {DATA_VERSION}")
        stack.pop_all()
        return jar


def _official(url):
    if not isinstance(url, str) or not re.fullmatch(
        r"https://piston-(meta|data)\.mojang\.com/[\w./-]+", url, re.ASCII
    ):
        raise ClientError("Refusing a non-official or non-HTTPS Minecraft download URL")
    return url


class _Redirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return super().redirect_request(req, fp, code, msg, headers, _official(newurl))


@contextmanager
def _response(url):
    with build_opener(_Redirects()).open(_official(url), timeout=30) as response:
        _official(response.geturl())
        if response.status != 200:
            raise ClientError(f"Unexpected Mojang HTTP status {response.status}")
        yield response


def _metadata(url, expected=None):
    limit = 4 * 1024 * 1024
    with _response(url) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ClientError("Oversized Mojang metadata")
    if expected is not None and hashlib.sha1(data, usedforsecurity=False).hexdigest() != expected:
        raise ClientError("Mojang version metadata SHA-1 mismatch")
    return json.loads(data)


def _client_url():
    try:
        versions = _metadata(_MANIFEST)["versions"]
        entry = next(v for v in versions if v["id"] == VERSION and v["type"] == "release")
        if not re.fullmatch("[0-9a-f]{40}", entry["sha1"]):
            raise ClientError("Missing Mojang version metadata SHA-1")
        release = _metadata(entry["url"], entry["sha1"])
        if release["id"] != VERSION or release["type"] != "release":
            raise ClientError(f"Expected Minecraft Java {VERSION} release metadata")
        client = release["downloads"]["client"]
        if client["size"] != _SIZE or client["sha1"] != _SHA1:
            raise ClientError(f"Unexpected size or SHA-1 for Minecraft Java {VERSION}")
        return _official(client["url"])
    except (KeyError, StopIteration, TypeError, ValueError, RecursionError) as exc:
        raise ClientError(f"Invalid or missing Mojang metadata for {VERSION}") from exc


@contextmanager
def _locked(folder):
    """Serialize writers across processes. The OS releases the lock even on a crash."""
    folder.mkdir(parents=True, exist_ok=True)
    # Keep the empty lock file so competing processes always lock the same inode.
    path = folder / ".lock"
    if path.is_symlink():
        raise ClientError(f"Cannot use a linked lock file at {path}")
    with path.open("a+b") as lock:
        lock.seek(0)
        deadline = time.monotonic() + _LOCK_SECONDS
        while True:
            try:
                if os.name == "nt":
                    import msvcrt

                    msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except (BlockingIOError, PermissionError):
                if time.monotonic() >= deadline:
                    raise ClientError(f"Client cache busy at {folder}") from None
                time.sleep(0.1)
        yield


@contextmanager
def _atomic(path):
    # Only called under _locked. Drop any partial file from an interrupted process.
    temp = path.with_name(path.name + ".part")
    temp.unlink(missing_ok=True)
    try:
        with temp.open("x+b") as output:
            yield output
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def download_allowed() -> bool:
    """Only an explicit, version-specific opt-in enables future network access."""
    marker = client_cache_dir() / "consent.txt"
    try:
        if stat.S_ISREG(marker.lstat().st_mode):
            with marker.open("rb") as stream:
                return stream.read(len(_CONSENT) + 1) == _CONSENT
    except OSError:
        pass
    return False


def clear_client_cache() -> bool:
    """Forget permission and remove only this version's managed files."""
    folder = client_cache_dir()
    changed = False
    try:
        if folder.is_dir():
            with _locked(folder):
                for name in ("consent.txt", "client.jar", "consent.txt.part", "client.jar.part"):
                    try:
                        (folder / name).unlink()
                        changed = True
                    except FileNotFoundError:
                        pass
    except OSError as exc:
        raise ClientError(f"Cannot clear {folder}: {exc}") from exc
    return changed


def find_client(jar=None, *, allow_download=False, offline=False) -> Path:
    """Prefer an explicit JAR, installations and cache. Offline always wins."""
    explicit = jar if jar is not None else os.getenv("CLIENT_JAR") or None
    if explicit is not None:
        path = _path(explicit).absolute()
        if _valid(path):
            return path
        raise ClientError(f"Expected the original Minecraft Java {VERSION} client JAR at {path}")
    for path in _installed():
        if _valid(path):
            return path
    folder = client_cache_dir()
    target = folder / "client.jar"
    if _valid(target):
        return target
    if offline or (allow_download is not True and not download_allowed()):
        reason = "Offline mode" if offline else "Download permission required"
        raise ClientError(
            f"{reason}. No verified Minecraft Java {VERSION} client found. "
            "Set CLIENT_JAR, pass --client-jar to build.py, or see --allow-client-download in its help."
        )
    try:
        with _locked(folder):
            if allow_download is True and not download_allowed():
                with _atomic(folder / "consent.txt") as marker:
                    marker.write(_CONSENT)
            if _valid(target):
                return target
            if not download_allowed():
                raise ClientError("Client download permission revoked")
            with _response(_client_url()) as response, _atomic(target) as output:
                if not _verify(response, output):
                    raise ClientError(f"Minecraft Java {VERSION} client size or SHA-1 mismatch")
                open_client(output).close()
            return target
    except (OSError, HTTPException, ValueError) as exc:
        raise ClientError(f"Cannot download or cache Minecraft Java {VERSION}: {exc}") from exc


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Locate the original client offline, or manage the preview cache.",
        allow_abbrev=False,
        epilog=DOWNLOAD_NOTICE,
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--download",
        action="store_true",
        help="if no verified local client exists, save permission for this version and download it",
    )
    group.add_argument("--offline", action="store_true", help="only check local files (default)")
    group.add_argument(
        "--clear",
        action="store_true",
        help="remove this version's cached client and revoke consent, leaving installed copies alone",
    )
    args = parser.parse_args(argv)
    try:
        if args.clear:
            print("Client cache cleared." if clear_client_cache() else "Client cache already empty.")
        else:
            if args.download:
                print(DOWNLOAD_NOTICE, file=sys.stderr, flush=True)
            print(find_client(allow_download=args.download, offline=not args.download))
    except ClientError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
