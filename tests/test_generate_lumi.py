import unittest
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET
from scripts import generate_lumi as g

NS = "{http://www.w3.org/2000/svg}"

class LumiTests(unittest.TestCase):
    def test_theme_and_animation(self):
        for theme in g.THEMES:
            root = ET.fromstring(g.banner(theme))
            self.assertEqual(root.attrib["viewBox"], "0 0 900 316")
            self.assertGreaterEqual(len(list(root.iter(NS + "animate"))), 50)
            self.assertTrue(root.find(".//" + NS + "image").get("href").startswith("data:image/jpeg;base64,"))
            self.assertTrue(list(root.iter(NS + "animateTransform")))
            self.assertFalse(list(root.iter(NS + "script")))
        self.assertNotEqual(g.banner("dark"), g.banner("light"))

    def test_daily_selection(self):
        day = date(2026, 12, 2)
        self.assertEqual(g.greeting_for(day), g.greeting_for(day))
        self.assertGreater(len({g.greeting_for(day + timedelta(days=i)) for i in range(30)}), 1)
        for theme in g.THEMES:
            svg = ET.fromstring(g.greeting_svg(theme, day))
            self.assertIn(g.greeting_for(day)[0], "".join(svg.itertext()))

    def test_static_avatar_and_output(self):
        root = ET.fromstring(g.avatar())
        self.assertEqual(root.get("viewBox"), "0 0 512 512")
        self.assertFalse(list(root.iter(NS + "animateTransform")))
        with TemporaryDirectory() as temp:
            path = Path(temp) / "test" / "avatar.svg"
            g.write(path, g.avatar())
            self.assertEqual(path.read_text(encoding="utf-8").strip(), g.avatar())

if __name__ == "__main__":
    unittest.main()
