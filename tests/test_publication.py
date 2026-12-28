"""A check report must never certify a partially replaced set of outputs."""

import json
import os
import runpy
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "minecraft-architect" / "scripts"


class PublicationTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name)
        self.report = self.out / "shop-check.json"

    def build(self, *options, expected=0):
        args = [
            str(SCRIPTS / "build.py"),
            str(SCRIPTS / "examples/river_bookshop.py"),
            "--out",
            str(self.out),
            "--name",
            "shop",
            "--views",
            "none",
            *options,
        ]
        errors = StringIO()
        with (
            patch.object(sys, "path", [str(SCRIPTS), *sys.path]),
            patch.object(sys, "argv", args),
            patch.object(sys, "dont_write_bytecode", True),
            redirect_stdout(StringIO()),
            redirect_stderr(errors),
            self.assertRaises(SystemExit) as result,
        ):
            runpy.run_path(args[0], run_name="__main__")
        self.assertEqual(result.exception.code, expected, errors.getvalue())
        return errors.getvalue()

    def verified(self):
        return json.loads(self.report.read_text(encoding="utf8"))["verified_files"]

    def check_interruption(self, fail_at):
        self.build("--replace")
        self.assertEqual(self.verified(), ["shop.schem", "shop.litematic"])
        replace = os.replace
        published = []

        def interrupt(src, dst):
            if len(published) + 1 == fail_at:
                raise PermissionError("injected write failure")
            replace(src, dst)
            published.append(dst.name)

        with patch("os.replace", interrupt):
            errors = self.build("--replace", expected=2)
        self.assertIn("injected write failure", errors)
        self.assertEqual(len(published), fail_at - 1)
        self.assertNotIn(self.report.name, published)
        self.assertFalse(self.report.exists())

    def test_interrupted_replace_retires_the_old_report(self):
        self.check_interruption(2)
        self.check_interruption(4)  # Two blueprints and the CSV succeeded, the report failed.

    def test_locked_report_prevents_all_replacements(self):
        self.build()
        old = self.report.read_bytes()
        with (
            patch.object(Path, "unlink", side_effect=PermissionError("locked")),
            patch("os.replace") as move,
        ):
            self.assertIn("locked", self.build("--replace", expected=2))
            move.assert_not_called()
        self.assertEqual(self.report.read_bytes(), old)

    def test_preflight_preserves_previous_delivery(self):
        self.build("--formats", "schem")
        old = {p.name: p.read_bytes() for p in self.out.iterdir()}
        self.build(expected=2)
        collision = self.out / "shop.litematic"
        collision.mkdir()
        self.build("--replace", expected=2)
        self.assertTrue(collision.is_dir())
        self.assertEqual({p.name: p.read_bytes() for p in self.out.iterdir() if p.is_file()}, old)
        self.build("--replace", "--draft")
        self.assertEqual(self.verified(), [])
        self.assertEqual((self.out / "shop.schem").read_bytes(), old["shop.schem"])
