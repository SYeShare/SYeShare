import json
import shutil
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from scripts import render_rpg as r, build_site as b

class RpgRenderTests(unittest.TestCase):
    def test_pending_svg_and_readme(self):
        view=r.load_view()
        self.assertIn(view["mode"],{"pending","live"})
        for theme in r.THEMES:
            svg=r.render_svg(view,theme)
            path=b.ROOT/f"assets/generated/rpg-status-{theme}.svg"
            actual=path.read_text(encoding="utf-8")
            ET.fromstring(actual)
            if view["mode"]=="pending":
                self.assertEqual(actual,svg)
                self.assertIn("AWAITING INITIALIZATION",svg)
                self.assertIn("Lv. —",svg)
            else:
                from scripts.sync_rpg import check_batch
                self.assertIsNotNone(check_batch())
            self.assertNotIn("SYNTHETIC PREVIEW",actual)
            self.assertIn(path.name,(b.ROOT/"README.md").read_text(encoding="utf-8"))
    def test_synthetic_preview(self):
        view=r.load_view(preview=True)
        self.assertEqual(view["state"]["total_xp"],220)
        self.assertEqual(view["state"]["level"],3)
        for theme in r.THEMES:
            svg=r.render_svg(view,theme)
            ET.fromstring(svg)
            self.assertIn("SYNTHETIC PREVIEW",svg)
            self.assertIn("Total XP: 220",svg)
        html=r.render_html(view)
        self.assertIn("合成数据预览",html)
        self.assertIn('value="20"',html)
        self.assertEqual(html.count("data-skill="),6)
        self.assertNotIn("ExampleFixture",html)
    def render_snapshot(self,state,today):
        with TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            shutil.copytree(b.ROOT/"config",root/"config")
            folder=root/"assets/generated"
            folder.mkdir(parents=True)
            (folder/"rpg-state.json").write_text(json.dumps(state),encoding="utf-8")
            view=r.load_view(root,today=today)
            self.assertEqual(view["mode"],"live")
            return r.render_html(view)

    def test_unknown_calendar_keeps_project_xp(self):
        rules,skills=r.load_config()
        snapshot=json.loads((b.ROOT/"tests/fixtures/rpg_synthetic.json").read_text(encoding="utf-8"))["snapshot"]
        snapshot["calendar"].update(status="unknown",coverage=None,active_dates=None)
        _,state=r.update(r.new_ledger(rules),snapshot,rules,skills)
        html=self.render_snapshot(state,date(2026,12,11))
        self.assertIn("已验证公开项目快照",html)
        self.assertIn("日历状态未知",html)
        self.assertIn('id="rpg-xp">100<',html)
        for key in ("active_days","current_streak","longest_streak"):
            self.assertIn(f'data-rpg-metric="{key}">—<',html)

    def test_history_gaps_and_stale_snapshot(self):
        state=r.load_view(preview=True)["state"]
        state["coverage"]["gap_count"]=2
        html=self.render_snapshot(state,date(2026,12,11))
        self.assertIn("日历截至 2026-12-10",html)
        self.assertIn("截止日连续天数",html)
        self.assertIn('data-rpg-metric="current_streak">7<',html)
        self.assertIn("历史日历有 2 段缺口",html)
        self.assertNotIn("已过期",html)
        stale=self.render_snapshot(state,date(2026,12,12))
        self.assertIn("已过期",stale)
        self.assertIn("历史日历有 2 段缺口",stale)
        self.assertIn('data-rpg-metric="current_streak">—<',stale)
        self.assertIn('data-rpg-metric="longest_streak">7<',stale)
        self.assertIn('id="rpg-xp">220<',stale)

    def test_state_validation(self):
        view=r.load_view(preview=True)
        state=view["state"]
        self.assertEqual(r.checked_state(state,view["rules"],view["skills"]),state)
        for changes in ({"preview":"synthetic"},{"level":99},{"total_xp":-1},{"owner":"Other"},{"events":{}},{"schema":True}):
            with self.assertRaises(ValueError):
                r.checked_state(state|changes,view["rules"],view["skills"])
        bad=json.loads(json.dumps(state))
        bad["skills"][0].update(confirmed=True,evidence=["Unreviewed"])
        with self.assertRaises(ValueError):
            r.checked_state(bad,view["rules"],view["skills"])
    def test_public_build_no_preview_data(self):
        with TemporaryDirectory() as tmp:
            out=b.build(Path(tmp)/"site")
            html=(out/"index.html").read_text(encoding="utf-8")
            mode=r.load_view()["mode"]
            self.assertIn(f'data-rpg-mode="{mode}"',html)
            if mode=="pending":
                self.assertIn("尚未发放真实经验",html)
            self.assertNotIn("SYNTHETIC PREVIEW",html)
            self.assertNotIn('<!-- RPG_PANEL -->',html)
            self.assertEqual(html.count("data-skill="),6)
            self.assertFalse(any(p.name in {"ledger.json","rpg_synthetic.json","rpg-state.json"} for p in out.rglob("*")))
            with self.assertRaises(ValueError):
                b.build(Path(tmp)/"preview",rpg_preview=True)
    def test_invalid_public_snapshot_fallback(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            shutil.copytree(b.ROOT/"config",root/"config")
            folder=root/"assets/generated"
            folder.mkdir(parents=True)
            (folder/"rpg-state.json").write_text('{"preview":"synthetic"}',encoding="utf-8")
            view=r.load_view(root)
            self.assertEqual(view["mode"],"unavailable")
            html=r.render_html(view)
            self.assertIn("数据不可用",html)
            self.assertNotIn("220",html)
            self.assertNotIn("初始化",html)
            self.assertIn('class="rpg-empty-track" aria-hidden="true"',html)
    def test_no_script_required(self):
        html=r.render_html(r.load_view())
        self.assertIn("<details",html)
        self.assertNotIn("<script",html)
        self.assertNotIn("fetch(",html)

if __name__=="__main__":
    unittest.main()
