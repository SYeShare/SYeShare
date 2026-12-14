import copy
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from scripts import rpg_room as room, render_pixel_room as render, build_site as build
from scripts.rpg_achievements import load_achievements, validate as validate_achievements

class RoomTests(unittest.TestCase):
    def setUp(self):
        self.rows=room.load_furniture()

    def test_thresholds_and_resources(self):
        self.assertEqual(len(self.rows),22)
        self.assertEqual(set(room.unlock(self.rows,1)),{"base-room","desk","chair","pc"})
        for key,row in self.rows.items():
            level=row["level"]
            if level is not None:
                if level>1:
                    self.assertNotIn(key,room.unlock(self.rows,level-1))
                self.assertIn(key,room.unlock(self.rows,level))
            else:
                self.assertNotIn(key,room.unlock(self.rows,100))
                self.assertIn(key,room.unlock(self.rows,1,[row["achievement"]]))
        self.assertEqual(len(room.unlock(self.rows,100,["A05","A13","A14"])),22)

    def test_permanent_unlock_and_variants(self):
        unlocked=room.unlock(self.rows,100,["A05","A13","A14"])
        self.assertEqual(room.unlock(self.rows,1,previous=unlocked),unlocked)
        self.assertEqual(room.unlock(self.rows,100,["A05","A13","A14"],unlocked),unlocked)
        for level,monitor,scene in ((1,"pc","base-room"),(5,"dual-monitor","base-room"),(50,"dual-monitor","studio-upgrade"),(100,"dual-monitor","lab-upgrade")):
            layout=room.default_layout(self.rows,room.unlock(self.rows,level))
            self.assertEqual(layout["monitor"],monitor)
            self.assertEqual(layout["scene"],scene)
            self.assertEqual(len(set(layout.values())),len(layout))
        self.assertNotIn("dual-monitor",room.default_layout(self.rows,room.unlock(self.rows,3)).values())

    def test_invalid_configuration(self):
        config=room.read_json(room.ROOT/"config/rpg/furniture.json")
        achievements=validate_achievements(load_achievements())
        for field,value in (("resource","../secret"),("slot","monitor"),("rank",9),("anchor",[9,7]),("footprint",[0,0]),("achievement","A99"),("level",True),("z_index",True)):
            invalid=copy.deepcopy(config)
            invalid["furniture"][0][field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):
                room.validate(invalid,achievements)
        for change in ("duplicate","missing"):
            invalid=copy.deepcopy(config)
            if change=="duplicate": invalid["furniture"].append(invalid["furniture"][0])
            else: invalid["furniture"].pop()
            with self.assertRaises(ValueError):
                room.validate(invalid,achievements)
        for call in (lambda:room.unlock(self.rows,0),lambda:room.unlock(self.rows,1,["A99"]),lambda:room.unlock(self.rows,1,previous=["unknown"]),lambda:room.default_layout(self.rows,["unknown"])):
            with self.assertRaises(ValueError):call()

    def test_svg_all_levels_and_themes(self):
        rendered=set()
        for level in (1,3,5,8,10,15,20,30,50,100):
            for achievements in ((),("A05","A13","A14")):
                unlocked=room.unlock(self.rows,level,achievements)
                layout=room.default_layout(self.rows,unlocked)
                for theme in ("dark","light"):
                    svg=render.render_svg(self.rows,unlocked,level,theme)
                    xml=ET.fromstring(svg)
                    actual={node.attrib["data-furniture"] for node in xml.iter() if "data-furniture" in node.attrib}
                    self.assertEqual(actual,set(layout.values())-{layout["scene"]})
                    rendered.update(actual)
                    self.assertLess(len(svg.encode()),300*1024)
                    self.assertIn("SYNTHETIC ROOM PREVIEW",svg)
                    self.assertEqual(svg,render.render_svg(self.rows,unlocked,level,theme))
        self.assertEqual(rendered,set(self.rows)-{"base-room","studio-upgrade","lab-upgrade"})

    def test_interactive_panel_only_unlocked_options(self):
        keys=room.unlock(self.rows,5,["A05"])
        html=render.render_panel(self.rows,keys,5)
        self.assertIn('value="pc"',html)
        self.assertIn('value="dual-monitor"',html)
        self.assertNotIn('value="server-rack"',html)
        self.assertNotIn('data-room-item="server-rack"',html)
        self.assertIn('data-room-inventory="server-rack"',html)
        self.assertEqual(html.count('data-room-inventory='),22)
        self.assertIn('data-room-default="dual-monitor"',html)

    def test_isolated_preview_build(self):
        with TemporaryDirectory() as temp:
            normal=build.build(Path(temp)/"site")
            self.assertNotIn('id="room-preview"',(normal/"index.html").read_text(encoding="utf-8"))
            with self.assertRaises(ValueError):
                build.build(Path(temp)/"room",room_preview=True)
        preview=build.build(build.ROOT/".build/rpg-preview/site/room-test",room_preview=True)
        html=(preview/"index.html").read_text(encoding="utf-8")
        self.assertEqual(html.count("data-room-level="),6)
        self.assertEqual(html.count("SYNTHETIC ROOM PREVIEW, level"),14)
        self.assertIn('id="pixel-room"',html)
        self.assertIn('sye-room-preview-layout-v1',html)
        self.assertFalse((preview/"assets/rpg/ledger.json").exists())
        self.assertFalse((preview/"config/rpg/furniture.json").exists())

if __name__=="__main__":
    unittest.main()
