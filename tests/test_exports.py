"""Corrupt export headers while leaving the encoded block data intact."""

import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "minecraft-architect" / "scripts"
with patch.object(sys, "path", [str(SCRIPTS), *sys.path]):
    from architect import Build, litematic, nbt, sponge, world


class ReadbackTests(unittest.TestCase):
    def check_rejected(self, writer, mutate, reason):
        b = Build((3, 3, 3))
        b.box((0, 0, 0), (2, 0, 2), "stone")
        encode = nbt.root

        def corrupt(doc):
            if writer is not world or "sections" in doc:
                mutate(doc)
            return encode(doc)

        with TemporaryDirectory() as out, patch.object(nbt, "root", corrupt):
            path = Path(out) / "test"
            with self.assertRaisesRegex(ValueError, reason):
                if writer is world:
                    world(b, path, "test", (1, 1, 1))
                else:
                    writer(b, path)

    def test_schematic_headers(self):
        self.check_rejected(
            sponge, lambda d: d["Schematic"].update(Offset=nbt.ints((1, 0, 0))), "Sponge header"
        )
        self.check_rejected(litematic, lambda d: d.update(Version=5), "Litematica header")
        self.check_rejected(litematic, lambda d: d.update(SubVersion=0), "Litematica header")
        self.check_rejected(
            litematic, lambda d: d["Regions"]["Main"]["Position"].update(y=1), "Litematica header"
        )

    def test_chunk_headers(self):
        self.check_rejected(world, lambda d: d.update(yPos=0), "Anvil chunk header")
        self.check_rejected(world, lambda d: d.update(Status="minecraft:empty"), "Anvil chunk header")
        self.check_rejected(
            world, lambda d: d["sections"].append(d["sections"][0]), "duplicate Anvil section"
        )
