import json
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET
from scripts import generate_profile as g

def calendar(level=4, bad=False):
    cells = []
    for col in range(53):
        for row in range(7):
            cls = "c c0" if col == row == 0 else "c"
            cells.append(f'<rect class="{cls}" x="{2+col*16}" y="{2+row*16}"/>')
    style = "" if bad else f".c.c0{{fill:var(--c{level})}}"
    return f'<svg xmlns="http://www.w3.org/2000/svg"><style>{style}</style>{"".join(cells)}</svg>'

class ProfileTests(unittest.TestCase):
    def test_real_level_mapping_and_invalid_format(self):
        cells = g.contribution_cells(calendar())
        self.assertEqual(len(cells), 371)
        self.assertEqual(cells[0, 0], 4)
        self.assertEqual(sum(v > 0 for v in cells.values()), 1)
        with self.assertRaises(ValueError):
            g.contribution_cells(calendar(bad=True))
        with self.assertRaises(ValueError):
            g.contribution_cells(calendar().replace('x="2" y="2"', 'x="3" y="2"', 1))

    def test_snk_base36_ids_use_initial_fill(self):
        # 第 11 格起会出现字母；第 37 格起使用多位编号。
        ids = ["c" + suffix for suffix in "0123456789abcdefghijklmnopqrstuvwxyz"] + ["c10", "c11"]
        style = "".join(
            f"@keyframes {key}{{100%{{fill:var(--ce)}}}}"
            f".c.{key}{{fill:var(--c{i % 4 + 1});animation-name:{key}}}"
            for i, key in enumerate(ids)
        )
        svg = calendar(bad=True).replace("<style></style>", f"<style>{style}</style>")
        for key in ids[1:]:
            svg = svg.replace('class="c"', f'class="c {key}"', 1)
        cells = g.contribution_cells(svg)
        self.assertEqual(sum(v > 0 for v in cells.values()), len(ids))
        for i in range(len(ids)):
            self.assertEqual(cells[divmod(i, 7)], i % 4 + 1)
        for broken in (svg.replace(".c.ca{", ".c.cmissing{"),
                       svg.replace(".c.cz{fill:var(--c4)", ".c.cz{fill:var(--c5)"),
                       svg.replace("</style>", ".c.ca{fill:var(--c1)}</style>")):
            with self.assertRaises(ValueError):
                g.contribution_cells(broken)

    def test_public_only_language_filter(self):
        def repo(name, fork=False, archived=False, private=False):
            return dict(name=name, fork=fork, archived=archived, private=private,
                        owner={"login": "SYeShare"}, stargazers_count=2)
        responses = [
            {"login": "SYeShare"},
            [repo("Tools"), repo("Fork", fork=True), repo("Archive", archived=True),
             repo("Private", private=True), repo("SYeShare")],
            {"C++": 75, "Python": 25},
        ]
        with patch.object(g, "download", side_effect=[json.dumps(x).encode() for x in responses]) as d:
            profile, repos, own, lang = g.fetch_public("SYeShare")
        self.assertEqual(len(repos), 4)
        self.assertEqual(len(own), 3)
        self.assertEqual(dict(lang), {"C++": 75, "Python": 25})
        self.assertEqual(d.call_count, 3)
        self.assertTrue(d.call_args.args[0].endswith("/Tools/languages"))
        cells = g.contribution_cells(calendar())
        card = g.stats(profile, repos, own, lang, cells)
        self.assertIn("75.0%", card)
        self.assertIn("25.0%", card)
        ET.fromstring(card)
        ET.fromstring(g.city(cells))

if __name__ == "__main__":
    unittest.main()
