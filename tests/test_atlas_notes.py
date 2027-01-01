"""Keep the exhibition case notes reachable from an installed copy of the skill."""

import re
import runpy
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills" / "minecraft-architect"
REF = SKILL / "references"
SEARCH = runpy.run_path(str(SKILL / "scripts" / "find_examples.py"))


class AtlasNotesTests(unittest.TestCase):
    def test_multiword_place_with_a_component(self):
        words = SEARCH["query_words"]
        self.assertEqual(words(["Kölner", "Dom", "塔梯", "塔梯"]), ["kölnerdom", "塔梯"])
        self.assertEqual(words(["Art", "Deco", "门窗"]), ["artdeco", "门窗"])
        self.assertEqual(words(["四合院", "", "朝向"]), ["四合院", "朝向"])
        self.assertEqual(SEARCH["find"](["  "]), [])

    def test_find_the_fix_not_a_search_example(self):
        for inquiry, chapter, expected in (
            ("科隆 塔梯", "gothic", "断阶"),
            ("Kölner Dom 塔梯", "gothic", "断阶"),
            ("巴黎圣母院 灾后", "gothic", "灾后"),
            ("故宫 角楼", "courts", "角楼"),
            ("红场 洋葱顶", "courts", "洋葱顶"),
            ("卡萨塔王宫", "monuments", "卡塞塔"),
            ("桥头 错位", "grounds", "桥头"),
            ("巴黎 白边", "paris", "白边"),
            ("巴黎 口字型", "paris", "口字"),
            ("国会大厦 踩错板", "visits", "压力板"),
            ("US Capitol 出生点", "visits", "出生点"),
        ):
            with self.subTest(inquiry=inquiry):
                score, filename, line, section, excerpt = SEARCH["find"](inquiry.split(), 1)[0]
                self.assertEqual(score[0], len(SEARCH["query_words"](inquiry.split())))
                self.assertEqual(filename, f"atlas-{chapter}.md")
                self.assertGreater(line, 0)
                self.assertIn(expected, section + excerpt)
                self.assertNotIn("find_examples.py", excerpt)

    def test_installed_links_and_plain_heading_fragments(self):
        pages = sorted(REF.glob("atlas*.md"))
        entry = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("(references/atlas.md)", entry)
        index = (REF / "atlas.md").read_text(encoding="utf-8")
        for page in pages:
            if page.name != "atlas.md":
                self.assertIn(f"({page.name}", index)
            for link in re.findall(r"\]\(([^)]+)\)", page.read_text(encoding="utf-8")):
                if "://" in link:
                    continue
                with self.subTest(page=page.name, link=link):
                    path, _, fragment = link.partition("#")
                    target = (page.parent / path).resolve() if path else page
                    self.assertTrue(target.is_relative_to(SKILL))
                    self.assertTrue(target.is_file())
                    if fragment:
                        headings = re.findall(
                            r"^#{1,6} (.+)$", target.read_text(encoding="utf-8"), re.M
                        )
                        self.assertIn(fragment, headings)
