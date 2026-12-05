import unittest
from unittest.mock import patch
import random
import xml.etree.ElementTree as ET
from scripts import generate_growing_snake as s

NS="{http://www.w3.org/2000/svg}"

class GrowingSnakeTests(unittest.TestCase):
    def check_route(self,cells,cap=32):
        frames,eaten,colors=s.simulate(cells,cap)
        self.assertEqual(set(eaten),{p for p,v in cells.items() if v})
        self.assertEqual(frames[0],((0,-1),(-1,-1),(-2,-1),(-3,-1)))
        self.assertEqual(len(frames[-1]),min(cap,4+len(eaten)))
        self.assertEqual(len(colors),len(frames[-1]))
        self.assertLessEqual(len(frames)-1,s.SIZE)
        self.assertEqual(colors[4:], [cells[p] for p in sorted(eaten,key=eaten.get)][:cap-4])
        for i,b in enumerate(frames):
            self.assertEqual(len(set(b)),len(b))
            self.assertTrue(all(p in s.INDEX for p in b))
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
            self.assertEqual(sum(a.get("attributeName")=="opacity" and a.get("values").startswith("0;1") for g in root.iter(NS+"g") if "data-segment" in g.attrib for a in g.findall(NS+"animate")),3)
            labels=[n for n in root.iter(NS+"text") if "data-count" in n.attrib]
            self.assertEqual({n.get("data-count") for n in labels},{"0","1","2","3"})
            self.assertTrue(any(n.get("data-returning")=="1" for n in labels))
            self.assertIn("4 to 7",root.find(NS+"title").text)
            self.assertFalse(list(root.iter(NS+"style")), "Animation must not hide the whole snake under inherited CSS preferences")
            segments=[g for g in root.iter(NS+"g") if "data-segment" in g.attrib]
            self.assertEqual(sum(g.get("opacity")=="1" for g in segments),4)
            self.assertEqual(sum("data-food" in r.attrib for r in root.iter(NS+"rect")),len(cells))
        self.assertNotEqual(s.render(cells,"light"),s.render(cells,"dark"))
    def test_cycle_and_nearest_target(self):
        self.assertEqual(len(s.CYCLE),57*8)
        self.assertEqual(len(s.INDEX),len(s.CYCLE))
        for a,b in zip(s.CYCLE,s.CYCLE[1:]+s.CYCLE[:1]):
            self.assertEqual(abs(a[0]-b[0])+abs(a[1]-b[1]),1)
        frames,eaten=self.check_route({(40,1):2,(3,0):1})
        self.assertEqual(eaten[(3,0)],4)
        self.assertLess(eaten[(3,0)],eaten[(40,1)])
        frames,eaten=self.check_route({(35,3):1,(38,4):1,(51,5):4,(51,6):4,(52,3):4,(52,4):4})
        self.assertEqual(eaten[(35,3)],39)
        self.assertLess(len(frames)-1,123)
    def test_targets_change_route(self):
        left,_,_=s.simulate({(2,5):1})
        right,_,_=s.simulate({(8,0):1})
        self.assertNotEqual([b[0] for b in left],[b[0] for b in right])
        self.assertEqual(len(left)-1,8)
        self.assertEqual(len(right)-1,9)
    def test_backup_and_growth_safety(self):
        cells={(x,y):4 for x in range(54) for y in range(7)}
        frames,eaten,_=s.plan(cells,378,backup=True)
        self.assertEqual(set(eaten),set(cells))
        self.assertTrue(all(s.ordered(b) for b in frames))
        self.assertLessEqual(len(frames)-1,s.SIZE)
        body=((1,0),(1,-1),(0,-1),(0,0))
        self.assertEqual(s.advance(body,(0,0),{},32)[0],(0,0))
        with self.assertRaises(RuntimeError):
            s.advance(body,(0,0),{(0,0):1},32)
    def test_failed_dynamic_plan_restarts_safely(self):
        cells={(1,1):2,(5,4):3}
        expected=s.plan(cells,32,backup=True)
        with patch.object(s,"nearest_safe_path",return_value=[]):
            self.assertEqual(s.simulate(cells),expected)
        self.assertEqual(expected[0][0],s.START)
    def test_maximum_length_stress(self):
        self.check_route({(x,y):4 for x in range(54) for y in range(7)},378)
    def check_closed_cycle(self,cells,cap=32):
        frames,eaten,colors=s.cycle_frames(cells,cap)
        self.assertEqual(frames[0],s.START)
        self.assertEqual(frames[-1],s.START)
        self.assertEqual(set(eaten),{p for p,v in cells.items() if v})
        if not eaten:
            self.assertEqual(len(frames),1)
            return
        last=max(eaten.values())
        self.assertGreater(len(frames)-1,last)
        self.assertEqual(len(frames[last]),len(colors))
        for i,(a,b) in enumerate(zip(frames,frames[1:]),1):
            self.assertEqual(len(set(b)),len(b))
            self.assertEqual(abs(a[0][0]-b[0][0])+abs(a[0][1]-b[0][1]),1)
            self.assertTrue(all(p in s.INDEX for p in b))
            self.assertEqual(b[1:],a[:len(b)-1])
            if i>last:
                self.assertLessEqual(len(b),len(a))
        return frames,eaten
    def test_continuous_return_and_docking(self):
        cells={(35,3):1,(38,4):1,(51,5):4,(51,6):4,(52,3):4,(52,4):4}
        frames,eaten=self.check_closed_cycle(cells)
        self.assertEqual(max(eaten.values()),64)
        self.assertLess(len(frames)-1-max(eaten.values()),80)
        self.check_closed_cycle({(0,0):1})
        self.check_closed_cycle({})
    def test_return_stress(self):
        for cap in (4,32,378):
            self.check_closed_cycle({(x,y):4 for x in range(54) for y in range(7)},cap)
        rng=random.Random(77)
        for _ in range(20):
            self.check_closed_cycle({(x,y):rng.choice([0,0,0,1,2]) for x in range(53) for y in range(7)})
    def test_return_fallback_is_closed(self):
        cells={(1,1):2,(5,4):3}
        original=s.return_home
        with patch.object(s,"return_home",side_effect=lambda body,backup=False:original(body,backup=True) if backup else None):
            self.check_closed_cycle(cells)
    def test_invalid(self):
        with self.assertRaises(ValueError):s.simulate({(0,0):5})
        with self.assertRaises(ValueError):s.simulate({},3)
        with self.assertRaises(ValueError):s.render({},"dark",step_ms=0)
