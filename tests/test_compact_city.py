import unittest
import xml.etree.ElementTree as ET
from decimal import Decimal
from scripts.compact_city import compact_city, NS
from scripts.build_site import ROOT

def signature(polygons, x=0,y=0):
    return [(p.get("fill"),[(Decimal(a)+x,Decimal(b)+y) for a,b in (s.split(",") for s in p.get("points").split())]) for p in polygons]

class CompactCityTests(unittest.TestCase):
    def test_current_geometry_exact(self):
        source=(ROOT/"assets/generated/contribution-city.svg").read_text(encoding="utf-8")
        compact=compact_city(source)
        old=ET.fromstring(source);new=ET.fromstring(compact)
        old_groups=[g for g in old.iter(NS+"g") if len(g)==4 and g[0].tag==NS+"title" and (g[0].text or "").startswith("Calendar cell")]
        definitions={g.get("id"):g for g in new.iter(NS+"g") if g.get("id")}
        uses=list(new.iter(NS+"use"))
        self.assertEqual(len(old_groups),len(uses))
        self.assertGreater(len(uses),350)
        for group,use in zip(old_groups,uses):
            self.assertEqual(group[0].text,use[0].text)
            self.assertEqual(signature(list(group)[1:]),signature(definitions[use.get("href")[1:]],Decimal(use.get("x")),Decimal(use.get("y"))))
        self.assertLess(len(compact.encode()),len(source.encode())*.55)
        self.assertEqual(compact_city(compact),compact)
    def test_unrecognized_svg_unchanged(self):
        source='<svg xmlns="http://www.w3.org/2000/svg"><circle r="5"/></svg>'
        self.assertEqual(compact_city(source),source)
