import unittest
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory
from scripts import build_site as b

class SiteParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.resources, self.ids, self.anchors = [], [], []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        for attr in ("src", "href"):
            value = attrs.get(attr, "")
            if value.startswith("./"):
                self.resources.append(value[2:])
            if value.startswith("#"):
                self.anchors.append(value[1:])

class SiteTests(unittest.TestCase):
    def test_build_and_all_links(self):
        with TemporaryDirectory() as tmp:
            out = b.build(Path(tmp) / "site")
            found = {p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()}
            _, media=b.render_projects(b.ROOT)
            self.assertEqual(found, set(b.FILES.values()) | set(media.values()) | {".nojekyll"})
            parser = SiteParser()
            parser.feed((out / "index.html").read_text(encoding="utf-8"))
            self.assertTrue(parser.resources)
            for resource in parser.resources:
                self.assertTrue((out / resource).is_file(), resource)
            self.assertEqual(len(parser.ids), len(set(parser.ids)))
            self.assertTrue(set(parser.anchors) <= set(parser.ids))
            self.assertTrue({"theme-toggle","motion-toggle","character-button","greet-button","lumi-message"} <= set(parser.ids))
            self.assertEqual(b.build(out), out)
            html = (out / "index.html").read_text(encoding="utf-8")
            self.assertNotIn("<!-- LUMI_RIG -->", html)
            self.assertEqual(html.count('class="lumi-pupil"'), 2)
            self.assertIn('class="lumi-mouth-sleepy"', html)
            self.assertTrue({"lumi-panel", "lumi-follow", "lumi-rest", "lumi-reset"} <= set(parser.ids))
            self.assertTrue({"lumi-chat","chat-form","chat-settings","chat-log","chat-export","chat-clear"} <= set(parser.ids))
            self.assertTrue((out / "chat.js").is_file())
            version=(b.ROOT/"VERSION").read_text(encoding="utf-8").strip()
            self.assertIn(f'name="site-version" content="{version}"',html)
            self.assertNotIn("<!-- SITE_VERSION -->",html)
            self.assertIn('href="./assets/lumi/avatar.svg"',html)
            self.assertLess((out/"assets/generated/contribution-city.svg").stat().st_size, (b.ROOT/"assets/generated/contribution-city.svg").stat().st_size)

    def test_reject_unexpected_output(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / "private.txt").write_text("keep", encoding="utf-8")
            with self.assertRaises(ValueError):
                b.build(out)
            self.assertEqual((out / "private.txt").read_text(encoding="utf-8"), "keep")

    def test_refuse_linked_source(self):
        import shutil
        with TemporaryDirectory() as tmp:
            base=Path(tmp)
            root=base/"source"
            shutil.copytree(b.ROOT,root,ignore=shutil.ignore_patterns(".git",".build","__pycache__"))
            target=base/"outside.js"
            target.write_text("private data",encoding="utf-8")
            asset=root/"site/app.js"
            asset.unlink()
            try:
                asset.symlink_to(target)
            except OSError:
                self.skipTest("Symbolic link creation not permitted")
            with self.assertRaisesRegex(ValueError,"Unsafe source"):
                b.build(base/"out",root)

    def test_no_source_overwrite(self):
        with self.assertRaises(ValueError):
            b.build(b.ROOT)
        with self.assertRaises(ValueError):
            b.build(b.ROOT / "assets" / "nested-preview")

if __name__ == "__main__":
    unittest.main()
