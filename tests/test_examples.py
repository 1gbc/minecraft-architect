"""Exercise the public CLI and both bundled designs in temporary directories."""

import csv
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
import zipfile

from PIL import Image

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "minecraft-architect" / "scripts"


class ExampleTests(unittest.TestCase):
    def build(self, example, *options):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        out = Path(temp.name)
        command = [
            sys.executable, "-B", str(SCRIPTS / "build.py"),
            str(SCRIPTS / "examples" / (example + ".py")),
            "--out", str(out), "--name", example, "--strict",
            "--formats", "schem,litematic,world", "--width", "320", *options,
        ]
        result = subprocess.run(command, cwd=out, capture_output=True, encoding="utf-8", errors="replace")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        report = json.loads((out / (example + "-check.json")).read_text(encoding="utf-8"))
        self.assertEqual(report["errors"], [])
        self.assertEqual(report["warnings"], [])
        self.assertTrue(report["routes"])
        self.assertTrue(all(r["result"] == "ok" for r in report["routes"]))
        with (out / (example + "-blocks.csv")).open(encoding="utf-8-sig", newline="") as f:
            self.assertEqual(sum(int(row["occupied_cells"]) for row in csv.DictReader(f)), report["blocks"])
        for view in report["views"]:
            with Image.open(out / view["file"]) as im:
                self.assertEqual(im.format, "PNG")
                im.verify()
        return out, report

    def check_export(self, example, size, chunks):
        out, report = self.build(example, "--views", "cut")
        self.assertEqual(report["size"], size)
        self.assertEqual(report["verified_chunks"], chunks)
        self.assertEqual([v["file"] for v in report["views"]], [example + "-cut.png"])
        expected = [example + suffix for suffix in (".schem", ".litematic", "-world.zip")]
        self.assertCountEqual(report["verified_files"], expected)
        for name in expected:
            self.assertGreater((out / name).stat().st_size, 0)
        with zipfile.ZipFile(out / expected[-1]) as archive:
            self.assertIsNone(archive.testzip())
            self.assertIn(example + "/level.dat", archive.namelist())
            self.assertIn(example + "/region/r.0.0.mca", archive.namelist())
        return report

    def test_bookshop(self):
        report = self.check_export("river_bookshop", [43, 25, 39], 25)
        self.assertEqual(len(report["walks"]), 4)
        self.assertEqual(len(report["footings"]), 2)
        for check in report["walks"] + report["footings"]:
            self.assertEqual(check["issue_count"], 0)

    def test_hall(self):
        self.check_export("rose_hall", [141, 84, 141], 121)

    def test_draft_produces_only_previews_and_reports(self):
        out, report = self.build("river_bookshop", "--draft", "--views", "cover,detail")
        self.assertEqual(report["verified_files"], [])
        self.assertEqual(len(report["views"]), 2)
        self.assertEqual({f.suffix for f in out.iterdir()}, {".csv", ".png", ".json"})


if __name__ == "__main__":
    unittest.main()
