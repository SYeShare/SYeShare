import json
import os
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError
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

    def test_actions_access_limited_to_curated_public_projects(self):
        rows = [{"repo": "ToolsProject"}]
        base = "/repos/SYeShare/ToolsProject"
        env = {"GITHUB_ACTIONS": "true", "GITHUB_REPOSITORY": "SYeShare/SYeShare",
               "PROJECTS_ACTIONS_TOKEN": "test-only"}
        with patch.object(s.urllib.request, "build_opener") as factory:
            opener = factory.return_value
            response = opener.open.return_value.__enter__.return_value
            response.read.return_value = json.dumps(repo()).encode()
            for overrides, expected in (({}, "Bearer test-only"), ({"GITHUB_ACTIONS": "false"}, None),
                                        ({"GITHUB_REPOSITORY": "Other/SYeShare"}, None)):
                with patch.dict(os.environ, env | overrides, clear=True):
                    fetch = s.portfolio_fetch(rows)
                    self.assertIsInstance(factory.call_args.args[0], s.NoRedirect)
                    for path in (base, base + "/languages", base + "/releases?per_page=5"):
                        fetch(path)
                        request = opener.open.call_args.args[0]
                        self.assertEqual(request.get_method(), "GET")
                        self.assertEqual(request.full_url, s.API + path)
                        self.assertEqual(request.get_header("Authorization"), expected)
                    for path in ("/repos/SYeShare/Other", base + "/contents", base + "/../Other"):
                        with self.assertRaises(ValueError):
                            fetch(path)
            self.assertEqual(opener.open.call_count, 9)

    def test_portfolio_errors_do_not_replace_snapshot(self):
        with TemporaryDirectory() as tmp, patch.object(s, "ROOT", Path(tmp)), \
                patch.object(s, "config", return_value=[{"repo": "ToolsProject"}]), \
                patch.object(s.urllib.request, "build_opener") as factory, \
                patch("sys.argv", ["sync_projects.py"]):
            target = Path(tmp) / "assets/generated/projects.json"
            target.parent.mkdir(parents=True)
            target.write_bytes(b"last good")
            opener = factory.return_value
            for status in (301, 403, 429, 503):
                opener.open.side_effect = HTTPError(s.API, status, "source error", {}, None)
                with self.assertRaises(HTTPError):
                    s.main()
                self.assertEqual(target.read_bytes(), b"last good")
            opener.open.side_effect = None
            for data in (b"null", b"{}"):
                opener.open.return_value.__enter__.return_value.read.return_value = data
                with self.assertRaises(ValueError):
                    s.main()
                self.assertEqual(target.read_bytes(), b"last good")
            opener.open.side_effect = HTTPError(s.API, 404, "missing", {}, None)
            self.assertEqual(s.collect([{"repo": "ToolsProject"}])["projects"], [])

    def test_non_public_metadata_stops_before_detail_requests(self):
        for item in (repo(private=True), repo(visibility="private"), repo(fork=True), repo(name="Renamed")):
            fetch = Mock(return_value=item)
            self.assertEqual(s.collect([{"repo": "ToolsProject"}], fetch)["projects"], [])
            fetch.assert_called_once_with("/repos/SYeShare/ToolsProject")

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
