import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from scripts import sync_projects as s
from scripts.project_cards import render

def repo(name="ToolsProject", **extra):
    return dict(name=name, private=False, visibility="public", fork=False,
                owner={"login":"SYeShare"}, language="Python",
                stargazers_count=2, forks_count=1, pushed_at="2026-12-02T00:00:00Z", archived=False) | extra

class PortfolioTests(unittest.TestCase):
    def test_public_only_and_release_filter(self):
        rows=[{"repo":"ToolsProject"},{"repo":"Private"},{"repo":"Fork"},{"repo":"Missing"},{"repo":"WrongOwner"}]
        def fetch(path):
            name=path.split("/")[3].split("?")[0]
            if name=="Missing": return None
            if name=="Private": return repo(name,private=True)
            if name=="Fork": return repo(name,fork=True)
            if name=="WrongOwner": return repo(name,owner={"login":"other"})
            if path.endswith("/languages"): return {"Python":100,"C++":50,"Empty":0}
            if "/releases?" in path:
                return [{"tag_name":"v1","name":"Stable","published_at":"2026-01-01T00:00:00Z","draft":False},
                        {"tag_name":"draft","published_at":"2026-01-02","draft":True}]
            return repo()
        data=s.collect(rows, fetch)
        self.assertEqual([p["repo"] for p in data["projects"]],["ToolsProject"])
        project=data["projects"][0]
        self.assertEqual(project["languages"],["Python","C++"])
        self.assertEqual([r["tag"] for r in project["releases"]],["v1"])

    def test_render_escapes_and_approved_media(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"site").mkdir()
            (root/"assets/generated").mkdir(parents=True)
            row={"repo":"ToolsProject","title":"<script>alert(1)</script>","category":"desktop","summary":"<img src=x>","screenshots":[{"path":"assets/projects/ToolsProject/test.png","caption":"test <caption>"}]}
            catalog=root/"site/project-catalog.json"
            catalog.write_text(json.dumps([row]),encoding="utf-8")
            data={"schema":1,"projects":[{"repo":"ToolsProject","languages":["Python"],"stars":0,"forks":0,"updated":"2026-12-02","archived":False,"releases":[]}]}
            (root/"assets/generated/projects.json").write_text(json.dumps(data),encoding="utf-8")
            with self.assertRaises(ValueError):
                render(root)
            shot=root/row["screenshots"][0]["path"]
            shot.parent.mkdir(parents=True)
            shot.write_bytes(b"test fixture")
            html,media=render(root)
            self.assertNotIn("<script>",html)
            self.assertIn("&lt;script&gt;",html)
            self.assertIn("&lt;caption&gt;",html)
            self.assertEqual(set(media),{row["screenshots"][0]["path"]})
            row["screenshots"][0]["path"]="assets/projects/ToolsProject/../../private.png"
            catalog.write_text(json.dumps([row]),encoding="utf-8")
            with self.assertRaises(ValueError): render(root)

    def test_missing_snapshot_project_not_rendered(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"site").mkdir()
            (root/"assets/generated").mkdir(parents=True)
            (root/"site/project-catalog.json").write_text(json.dumps([{"repo":"Hidden","title":"Hidden","category":"desktop","summary":"hidden"}]),encoding="utf-8")
            (root/"assets/generated/projects.json").write_text('{"schema":1,"projects":[]}',encoding="utf-8")
            html,media=render(root)
            self.assertNotIn("Hidden",html)
            self.assertEqual(media,{})
if __name__=="__main__":
    unittest.main()
