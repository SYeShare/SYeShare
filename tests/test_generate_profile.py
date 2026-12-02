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
