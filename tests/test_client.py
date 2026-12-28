"""Test the Java client resolver offline with synthetic payloads and a private cache."""

import hashlib
import json
import os
import subprocess
import sys
import unittest
import zipfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
from urllib.request import Request

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "minecraft-architect" / "scripts"
with patch.object(sys, "path", [str(SCRIPTS), *sys.path]):
    from architect import client


def digest(data):
    return hashlib.sha1(data, usedforsecurity=False).hexdigest()


def fixture(version="1.21.1", world=3955):
    out = BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        archive.writestr("version.json", json.dumps({"id": version, "world_version": world}))
        archive.writestr("filler", b"-" * 270_000)
    return out.getvalue()


PAYLOAD = fixture()
VERSION_URL = "https://piston-meta.mojang.com/v1/packages/test/release.json"
CLIENT_URL = "https://piston-data.mojang.com/v1/objects/test/from-manifest.jar"


class Reply(BytesIO):
    status = 200

    def __init__(self, data, url):
        super().__init__(data)
        self.url = url

    def geturl(self):
        return self.url


class ClientTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.home = Path(stack.enter_context(TemporaryDirectory()))
        stack.enter_context(patch.object(Path, "home", return_value=self.home))
        stack.enter_context(
            patch.dict(
                os.environ,
                {
                    "MINECRAFT_ARCHITECT_CACHE": str(self.home / "cache"),
                    "APPDATA": str(self.home / "roaming"),
                    "XDG_DATA_HOME": str(self.home / "data"),
                    "LOCALAPPDATA": str(self.home / "local"),
                    "XDG_CACHE_HOME": str(self.home / "xdg"),
                },
            )
        )
        os.environ.pop("CLIENT_JAR", None)
        os.environ.pop("PRISMLAUNCHER_HOME", None)
        stack.enter_context(patch.multiple(client, _SIZE=len(PAYLOAD), _SHA1=digest(PAYLOAD)))
        self.open = stack.enter_context(patch.object(client, "build_opener")).return_value.open
        self.open.side_effect = self.serve
        self.payload = PAYLOAD
        self.release = {
            "id": client.VERSION,
            "type": "release",
            "downloads": {"client": {"url": CLIENT_URL, "size": len(PAYLOAD), "sha1": digest(PAYLOAD)}},
        }
        self.cache = client.client_cache_dir()
        self.target = self.cache / "client.jar"

    def serve(self, url, timeout):
        self.assertGreater(timeout, 0)
        detail = json.dumps(self.release).encode()
        entry = {"id": client.VERSION, "type": "release", "url": VERSION_URL, "sha1": digest(detail)}
        files = {
            client._MANIFEST: json.dumps({"versions": [entry]}).encode(),
            VERSION_URL: detail,
            CLIENT_URL: self.payload,
        }
        return Reply(files[url], url)

    def install(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(PAYLOAD)
        return path

    def test_priority_and_invalid_explicit_path(self):
        self.install(self.target)
        official, prism, *_ = list(client._installed())
        self.assertEqual(client.find_client(allow_download=True), self.target)
        self.assertFalse(client.download_allowed())
        self.install(prism)
        self.assertEqual(client.find_client(), prism)
        self.install(official)
        self.assertEqual(client.find_client(), official)
        env = self.install(self.home / "environment.jar")
        os.environ["CLIENT_JAR"] = str(env)
        self.assertEqual(client.find_client(), env)
        explicit = self.install(self.home / "provided.jar")
        self.assertEqual(client.find_client(explicit, allow_download=True), explicit)
        explicit.write_bytes(b"wrong version")
        with self.assertRaises(client.ClientError):
            client.find_client(explicit, allow_download=True)
        os.environ["CLIENT_JAR"] = str(self.home / "missing.jar")
        with self.assertRaises(client.ClientError):
            client.find_client(allow_download=True)
        self.open.assert_not_called()
        self.assertFalse(client.download_allowed())

    def test_layouts(self):
        del os.environ["MINECRAFT_ARCHITECT_CACHE"]
        paths = [
            ("win32", "roaming/.minecraft", "roaming/PrismLauncher", "local"),
            (
                "darwin",
                "Library/Application Support/minecraft",
                "Library/Application Support/PrismLauncher",
                "Library/Caches",
            ),
            ("linux", ".minecraft", "data/PrismLauncher", "xdg"),
        ]
        prism_jar = "libraries/com/mojang/minecraft/1.21.1/minecraft-1.21.1-client.jar"
        for platform, root, prism, cache in paths:
            with self.subTest(platform=platform), patch.object(sys, "platform", platform):
                official, first, *_ = list(client._installed())
                self.assertEqual(official, self.home / root / "versions/1.21.1/1.21.1.jar")
                self.assertEqual(first, self.home / prism / prism_jar)
                self.assertEqual(client.cache_root(), self.home / cache / "minecraft-architect")
        with patch.object(sys, "platform", "linux"):
            flatpak = ".var/app/org.prismlauncher.PrismLauncher/data/PrismLauncher"
            self.assertIn(self.home / flatpak / prism_jar, client._installed())
        os.environ["PRISMLAUNCHER_HOME"] = str(self.home / "portable")
        portable = self.install(self.home / "portable" / prism_jar)
        self.assertEqual(client.find_client(), portable)
        self.assertFalse(client.cache_root().exists())

    def test_missing_and_offline_never_write_or_request(self):
        for kw in (
            {},
            {"offline": True},
            {"allow_download": True, "offline": True},
            {"allow_download": "no"},
        ):
            with self.assertRaises(client.ClientError):
                client.find_client(**kw)
        self.assertFalse(client.clear_client_cache())
        self.assertFalse(client.cache_root().exists())
        self.open.assert_not_called()

    def test_consent_repair_and_clear(self):
        self.assertEqual(client.find_client(allow_download=True), self.target)
        self.assertEqual(
            [c.args[0] for c in self.open.call_args_list], [client._MANIFEST, VERSION_URL, CLIENT_URL]
        )
        self.assertTrue(client.download_allowed())
        self.assertEqual(client.find_client(offline=True), self.target)
        self.assertEqual(client.find_client(), self.target)
        self.target.write_bytes(b"!" * len(PAYLOAD))
        with self.assertRaisesRegex(client.ClientError, "Offline"):
            client.find_client(offline=True)
        self.assertEqual(self.open.call_count, 3)
        self.assertEqual(client.find_client().read_bytes(), PAYLOAD)
        self.assertEqual(self.open.call_count, 6)
        with patch.object(client, "VERSION", "other-version"):
            self.assertFalse(client.download_allowed())
            other = self.install(client.client_cache_dir() / "client.jar")
        unrelated = self.install(self.cache / "keep.txt")
        self.install(self.cache / "client.jar.part")
        self.assertTrue(client.clear_client_cache())
        self.assertFalse(client.clear_client_cache())
        self.assertTrue(unrelated.exists() and other.exists())
        self.assertFalse(self.target.exists() or client.download_allowed())
        with self.assertRaises(client.ClientError):
            client.find_client()
        self.assertEqual(self.open.call_count, 6)

    def test_corrupt_consent_cannot_trigger_requests(self):
        self.cache.mkdir(parents=True)
        for value in (b"yes", b"", client._CONSENT + b"!", b"1.20.1"):
            (self.cache / "consent.txt").write_bytes(value)
            self.assertFalse(client.download_allowed())
            with self.assertRaises(client.ClientError):
                client.find_client()
        self.open.assert_not_called()

    def test_cache_errors_fail_before_network(self):
        with (
            patch.dict(os.environ, MINECRAFT_ARCHITECT_CACHE="relative/path"),
            self.assertRaises(client.ClientError),
        ):
            client.find_client(allow_download=True)
        with (
            patch.object(Path, "replace", side_effect=PermissionError("denied")),
            self.assertRaises(client.ClientError),
        ):
            client.find_client(allow_download=True)
        self.assertFalse(client.download_allowed())
        self.assertFalse(list(self.cache.glob("*.part")))
        self.open.assert_not_called()

    def test_manifest_errors(self):
        for body in (b"invalid JSON", b"{}", b"0", b'{"versions":[]}', b"x" * (4 * 1024**2 + 1)):
            self.open.side_effect = [Reply(body, client._MANIFEST)]
            with self.assertRaises(client.ClientError):
                client.find_client(allow_download=True)
        self.open.side_effect = [self.serve(client._MANIFEST, 30), Reply(b"{}", VERSION_URL)]
        with self.assertRaisesRegex(client.ClientError, "metadata SHA-1"):
            client.find_client(allow_download=True)
        self.assertFalse(self.target.exists())

    def test_release_must_match_before_data_request(self):
        spec = self.release["downloads"]["client"]
        for data, changes in [
            (self.release, {"id": "1.21.2"}),
            (self.release, {"type": "snapshot"}),
            (spec, {"size": len(PAYLOAD) + 1}),
            (spec, {"sha1": "a" * 40}),
            (spec, {"url": "https://untrusted.example/test"}),
        ]:
            with self.subTest(changes=changes), patch.dict(data, changes):
                self.open.reset_mock()
                with self.assertRaises(client.ClientError):
                    client.find_client(allow_download=True)
                self.assertEqual(self.open.call_count, 2)
                self.assertFalse(self.target.exists())

    def test_inner_version_must_match_before_publish(self):
        for payload in (b"not a zip", fixture("1.21.2"), fixture(world=1234)):
            self.payload = payload
            self.release["downloads"]["client"].update(size=len(payload), sha1=digest(payload))
            with (
                patch.multiple(client, _SIZE=len(payload), _SHA1=digest(payload)),
                self.assertRaises(client.ClientError),
            ):
                client.find_client(allow_download=True)
            self.assertFalse(self.target.exists())
            self.assertFalse(list(self.cache.glob("*.part")))

    def test_bad_urls_and_redirects(self):
        redirect = client._Redirects()
        for url in (
            "http://piston-data.mojang.com/a",
            "https://piston-meta.mojang.com.example/a",
            "https://piston-data.mojang.com@host/a",
            "https://piston-data.mojang.com:444/a",
            "file:///local",
            "https://example.org/data",
            None,
        ):
            with self.subTest(url=url), self.assertRaises(client.ClientError):
                redirect.redirect_request(Request(CLIENT_URL), None, 302, "", {}, url)
        request = redirect.redirect_request(Request(VERSION_URL), None, 302, "", {}, CLIENT_URL)
        self.assertEqual(request.full_url, CLIENT_URL)
        self.open.side_effect = [Reply(b"{}", "https://example.org/")]
        with self.assertRaises(client.ClientError):
            client.find_client(allow_download=True)

    def test_interruption_or_mismatch_leaves_original(self):
        self.cache.mkdir(parents=True)
        self.target.write_bytes(b"old")
        responses = [
            Reply(data, CLIENT_URL) for data in (PAYLOAD[:-1], PAYLOAD + b"x", b"?" * len(PAYLOAD))
        ]
        for error in (TimeoutError("connection lost"), KeyboardInterrupt()):
            stream = Reply(b"", CLIENT_URL)
            stream.read = Mock(side_effect=[PAYLOAD[:100], error])
            responses.append(stream)
        for response in responses:
            self.open.side_effect = [
                self.serve(client._MANIFEST, 30),
                self.serve(VERSION_URL, 30),
                response,
            ]
            with self.assertRaises((client.ClientError, KeyboardInterrupt)):
                client.find_client(allow_download=True)
            self.assertFalse(list(self.cache.glob("*.part")))
            self.assertEqual(self.target.read_bytes(), b"old")
        self.install(self.cache / "client.jar.part")
        self.open.side_effect = self.serve
        self.assertEqual(client.find_client().read_bytes(), PAYLOAD)
        self.assertFalse(list(self.cache.glob("*.part")))

    def test_parallel_download(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            paths = list(pool.map(lambda _: client.find_client(allow_download=True), range(4)))
        self.assertEqual(paths, [self.target] * 4)
        self.assertEqual(self.open.call_count, 3)
        self.assertEqual(self.target.read_bytes(), PAYLOAD)

    def test_revoked_while_waiting_for_lock(self):
        client.find_client(allow_download=True)
        self.target.unlink()
        lock = client._locked

        def clear_first(folder):
            # Model a concurrent --clear winning the lock after the first permission check.
            with patch.object(client, "_locked", lock):
                client.clear_client_cache()
            return lock(folder)

        with (
            patch.object(client, "_locked", clear_first),
            self.assertRaisesRegex(client.ClientError, "revoked"),
        ):
            client.find_client()
        self.assertFalse(client.download_allowed())
        self.assertEqual(self.open.call_count, 3)

    def test_second_process_cannot_clear_while_writing(self):
        self.install(self.target)
        with client._locked(self.cache):
            result = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-S",
                    "-c",
                    "import client; client._LOCK_SECONDS = 0; client.clear_client_cache()",
                ],
                cwd=SCRIPTS / "architect",
                timeout=10,
                check=False,
                capture_output=True,
                text=True,
            )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Client cache busy", result.stderr)
        self.assertTrue(self.target.exists())
        self.assertTrue(client.clear_client_cache())

    def test_cli(self):
        result = subprocess.run(
            [sys.executable, "-B", "-S", str(Path(client.__file__)), "--help"],
            cwd=self.home,
            check=True,
            capture_output=True,
            text=True,
        )
        self.assertIn("EULA", result.stdout)
        self.assertIn("--download", result.stdout)
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            client.main(["--download"])
            self.assertIn(client.DOWNLOAD_NOTICE, err.getvalue())
            self.assertIn(str(self.target), out.getvalue())
            client.main(["--clear"])
        self.assertFalse(client.download_allowed())

    def test_cli_errors_exit_without_downloading(self):
        error = Reply(b"", client._MANIFEST)
        error.status = 403
        self.open.side_effect = [error]
        for args in ([], ["--d"], ["--offline", "--download"], ["--download"]):
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit) as failure:
                client.main(args)
            self.assertEqual(failure.exception.code, 2)
        self.assertEqual(self.open.call_count, 1)
        self.assertFalse(self.target.exists())
        # Consent is recorded before the first request, even if the server refuses it.
        self.assertTrue(client.download_allowed())
        self.assertTrue(client.clear_client_cache())
        self.assertFalse(client.download_allowed())


if __name__ == "__main__":
    unittest.main()
