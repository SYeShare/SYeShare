from copy import deepcopy
import unittest

from scripts import rpg_achievements as a
from scripts.generate_rpg import encode


class AchievementTests(unittest.TestCase):
    def setUp(self):
        self.rules, self.skills = a.load_config()
        self.config = a.load_achievements()
        self.base = a.new_ledger(self.rules)
        self.data = a.read_json(a.ROOT / "tests/fixtures/rpg_synthetic.json")["snapshot"]

    def run_update(self, old=None):
        return a.update_preview(self.base if old is None else old, self.data, self.rules, self.skills, self.config)

    def test_thresholds(self):
        expected = [1,7,30,100,7,30,1,3,5,10,1,10,100,1,5,10,2,4,5,10,20,30,50,100]
        rewards = [30,30,50,100,0,0,30,30,50,100,30,50,100,30,50,100,30,50,0,0,0,0,0,0]
        for row, target, xp in zip(a.validate(self.config).values(), expected, rewards, strict=True):
            with self.subTest(id=row["id"]):
                self.assertEqual((row["threshold"], row["xp"]), (target, xp))
                self.assertEqual([a.progress(n, target) for n in (target-1,target,target+1,None)],
                                 [target-1,target,target,None])
                self.assertEqual([a.eligible(row,n) for n in (target-1,target,target+1,None)], [False,True,True,False])

    def test_invalid_config(self):
        for index, changes in [(0,dict(id="A02")), (1,dict(threshold=1)), (0,dict(threshold=True)),
                               (4,dict(xp=50)), (18,dict(xp=30)), (1,dict(metric="level")),
                               (2,dict(metric="A01")), (2,dict(icon="../x")), (3,dict(depends="A04"))]:
            bad = deepcopy(self.config)
            bad["achievements"][index].update(changes)
            with self.assertRaises(ValueError):
                a.validate(bad)

    def test_replay_and_level_after_rewards(self):
        old = deepcopy(self.base)
        first, state = self.run_update()
        self.assertEqual(old, self.base)
        self.assertEqual(set(first["achievements"]), {"A01","A02","A05","A07","A11","A14"})
        self.assertEqual((state["total_xp"], state["level"]), (370, 4))
        self.assertNotIn("achievement:A05", first["events"])
        self.config["achievements"].reverse()
        self.assertEqual(encode(self.run_update(first)), encode((first, state)))
        releases = self.data["projects"]["releases"]
        releases.append(releases[0] | {"id": 900003})
        second, state = self.run_update(first)
        self.assertEqual((state["total_xp"], state["level"]), (400, 5))
        self.assertIn("A19", second["achievements"])
        self.assertNotIn("achievement:A19", second["events"])
        self.assertEqual(self.run_update(second), (second, state))

    def test_history_and_skill_evidence(self):
        projects = self.data["projects"]
        projects["stars"] = projects["repos"][0]["stars"] = 100
        for skill in self.skills["skills"][:4]:
            skill.update(confirmed=True, evidence=[projects["repos"][0]["name"]])
        ledger, state = self.run_update()
        self.assertTrue({"A12","A13","A17","A18"} <= ledger["achievements"].keys())
        self.config["achievements"][0]["xp"] = 100
        projects.update(stars=0, repos=[], releases=[])
        self.data["observed_on"] = "2026-12-12"
        self.data["calendar"].update({"from":"2025-12-12","to":"2026-12-11","active_dates":[]})
        later, summary = self.run_update(ledger)
        self.assertEqual(later["achievements"], ledger["achievements"])
        self.assertEqual(later["events"], ledger["events"])
        self.assertEqual(summary["total_xp"], state["total_xp"])
        self.assertEqual(summary["achievements"][0]["xp"], 30)
        self.assertEqual(summary["achievements"][12]["progress"], 100)

    def test_unknown_and_corruption(self):
        self.data["calendar"].update(status="unknown", coverage=None, active_dates=None)
        ledger, state = self.run_update()
        for entry in state["achievements"][:6]:
            self.assertIsNone(entry["progress"])
            self.assertIsNone(entry["unlocked_on"])
        for key in ("events","achievements"):
            bad = deepcopy(ledger)
            del bad[key]["achievement:A07" if key=="events" else "A07"]
            with self.assertRaises(ValueError):
                self.run_update(bad)
