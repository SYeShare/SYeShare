import unittest
import random
import xml.etree.ElementTree as ET
from scripts import generate_growing_snake as s

NS="{http://www.w3.org/2000/svg}"

class GrowingSnakeTests(unittest.TestCase):
    def check_route(self,cells,cap=32):
        frames,eaten,colors=s.simulate(cells,cap)
        self.assertEqual(set(eaten),{p for p,v in cells.items() if v})
        self.assertEqual(len(frames[0]),4)
        self.assertEqual(len(frames[-1]),min(cap,4+len(eaten)))
        self.assertEqual(len(colors),len(frames[-1]))
        self.assertEqual(colors[4:], [cells[p] for p in sorted(eaten,key=eaten.get)][:cap-4])
        for i,b in enumerate(frames):
            self.assertEqual(len(set(b)),len(b))
            for p,q in zip(b,b[1:]):
                self.assertEqual(abs(p[0]-q[0])+abs(p[1]-q[1]),1)
            if i:
                old=frames[i-1]
                grow=b[0] in eaten and eaten[b[0]]==i and len(old)<cap
                self.assertEqual(b[1:],old if grow else old[:-1])
                self.assertEqual(len(b),len(old)+int(grow))
        return frames,eaten
    def test_full_grid(self):
        self.check_route({(x,y):1+(x+y)%4 for x in range(54) for y in range(7)})
        svg=s.render({(x,y):1+(x+y)%4 for x in range(54) for y in range(7)},"dark")
        root=ET.fromstring(svg)
        self.assertEqual(sum("data-segment" in g.attrib for g in root.iter(NS+"g")),32)
        self.assertEqual(sum("data-food" in r.attrib for r in root.iter(NS+"rect")),378)
        self.assertLess(len(svg.encode("utf-8")),1_000_000)
    def test_sparse_and_empty(self):
        self.check_route({})
        self.check_route({(53,6):4,(51,2):1,(52,5):0})
        self.check_route({(0,0):1,(1,6):4},4)
    def test_random_calendars(self):
        rng=random.Random(42)
        for _ in range(30):
            self.check_route({(x,y):rng.choice([0,0,0,1,2,3,4]) for x in range(53) for y in range(7)},rng.choice([4,8,32,64]))
    def test_svg_keyframes_and_visibility(self):
        cells={(0,0):1,(0,1):4,(1,6):2}
        for theme in s.THEMES:
            root=ET.fromstring(s.render(cells,theme))
            anims=list(root.iter(NS+"animate"))+list(root.iter(NS+"animateTransform"))
            self.assertGreater(len(anims),5)
            for a in anims:
                times=list(map(float,a.get("keyTimes").split(";")))
                self.assertEqual(len(times),len(a.get("values").split(";")))
                self.assertEqual(times[0],0)
                self.assertEqual(times[-1],1)
                self.assertTrue(all(x<y for x,y in zip(times,times[1:])))
                self.assertEqual(a.get("repeatCount"),"indefinite")
            self.assertEqual(sum(a.get("attributeName")=="opacity" and a.get("values").startswith("0;1") for a in anims),3)
            self.assertIn("4 to 7",root.find(NS+"title").text)
            self.assertFalse(list(root.iter(NS+"style")), "Animation must not hide the whole snake under inherited CSS preferences")
            segments=[g for g in root.iter(NS+"g") if "data-segment" in g.attrib]
            self.assertEqual(sum(g.get("opacity")=="1" for g in segments),4)
            self.assertEqual(sum("data-food" in r.attrib for r in root.iter(NS+"rect")),len(cells))
        self.assertNotEqual(s.render(cells,"light"),s.render(cells,"dark"))
    def test_invalid(self):
        with self.assertRaises(ValueError):s.simulate({(0,0):5})
        with self.assertRaises(ValueError):s.simulate({},3)
        with self.assertRaises(ValueError):s.render({},"dark",step_ms=0)
