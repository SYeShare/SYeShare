import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from scripts import build_site as b, rpg_achievements as a, render_achievements as r

class AchievementRenderTests(unittest.TestCase):
    def setUp(self):
        rules,skills=a.load_config()
        data=a.read_json(a.ROOT/"tests/fixtures/rpg_synthetic.json")["snapshot"]
        _,self.state=a.update_preview(a.new_ledger(rules),data,rules,skills,a.load_achievements())
        self.rows=self.state["achievements"]

    def test_badges_and_summary(self):
        self.assertEqual(len(set(r.MOTIFS)),24)
        for row in self.rows:
            ET.fromstring(r.badge_svg(row))
        for theme in ("dark","light"):
            svg=r.collection_svg(self.rows,theme)
            ET.fromstring(svg)
            self.assertIn("SYNTHETIC PREVIEW · 6 / 24",svg)
            self.assertEqual(svg.count("data-badge="),8)
            self.assertLess(len(svg.encode()),150*1024)

    def test_wall_state_and_unknown(self):
        html=r.wall(self.rows)
        self.assertEqual(html.count('data-achievement='),24)
        self.assertEqual(html.count('data-status="unlocked"'),6)
        self.assertEqual(html.count('data-status="locked"'),18)
        self.assertIn("不代表真实成就",html)
        self.assertIn("解锁日期：2026-12-11",html)
        row={**self.rows[0],"progress":None,"unlocked_on":None,"name":"<unsafe>"}
        html=r.wall([row])
        self.assertIn("进度未知",html)
        self.assertIn("&lt;unsafe&gt;",html)
        self.assertNotIn("<unsafe>",html)

    def test_public_and_preview_build_separation(self):
        with TemporaryDirectory() as temp:
            public=b.build(Path(temp)/"site")
            html=(public/"index.html").read_text(encoding="utf-8")
            from scripts.sync_rpg import check_batch
            batch=check_batch()
            self.assertEqual('id="achievement-preview"' in html,bool(batch and batch[1]["achievements"]))
            self.assertNotIn("SYNTHETIC PREVIEW",html)
            with self.assertRaises(ValueError):
                b.build(Path(temp)/"preview",achievement_preview=True)
        # Verify isolated output path without changing source or public assets.
        out=b.ROOT/".build/rpg-preview/site/achievement-test"
        preview=b.build(out,achievement_preview=True)
        html=(preview/"index.html").read_text(encoding="utf-8")
        self.assertEqual(html.count("data-achievement="),24)
        self.assertIn('id="rpg-xp">370',html)
        self.assertIn('data-rpg-mode="preview"',html)
        self.assertFalse((preview/"assets/rpg/ledger.json").exists())

if __name__=="__main__":
    unittest.main()
