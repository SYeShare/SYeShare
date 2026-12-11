import copy
import json
import os
from datetime import date, timedelta
from pathlib import Path
import shutil
import tempfile
import unittest
from scripts import rpg_config as config, rpg_engine as engine, rpg_sources as sources
from scripts import generate_rpg as cli

def snapshot(day="2026-12-11",active=(),repos=(),releases=()):
    observed=date.fromisoformat(day)
    start,end=sources.window(observed)
    return {"schema":1,"owner":"SYeShare","observed_on":day,
            "calendar":{"source":"github-public-calendar-html","from":start.isoformat(),"to":end.isoformat(),
                        "status":"unknown" if active is None else "complete",
                        "active_dates":None if active is None else list(active),
                        "coverage":None if active is None else 365,"coverage_gap":None},
            "projects":{"status":"complete","repos":list(repos),"releases":list(releases),
                        "stars":sum(r["stars"] for r in {r["id"]:r for r in repos}.values())}}

def repo(rid=1,name="Example",stars=0,archived=False):
    return dict(id=rid,name=name,stars=stars,archived=archived)

def release(rid=1,rel=10):
    return dict(repo_id=rid,id=rel,published_at="2026-01-01T00:00:00+00:00")

def run_days(end,count):
    end=date.fromisoformat(end)
    return [(end-timedelta(days=i)).isoformat() for i in range(count)]

class EngineTests(unittest.TestCase):
    def setUp(self):
        self.rules,self.skills=config.load_config()
        self.empty=engine.new_ledger(self.rules)
    def update(self,old,data,rules=None,skills=None):
        return engine.update(old,data,rules or self.rules,skills or self.skills)
    def test_rewards_and_idempotence(self):
        data=snapshot(active=run_days("2026-12-10",30),repos=[repo(stars=2)],releases=[release()])
        ledger,state=self.update(self.empty,data)
        self.assertEqual(state["total_xp"],650)
        self.assertEqual((state["level"],state["level_xp"],state["next_level_xp"]),(7,50,50))
        self.assertEqual(state["longest_streak"],30)
        self.assertEqual(state["current_streak"],30)
        self.assertEqual(self.update(ledger,data),(ledger,state))
        self.assertEqual(self.empty["events"],{})
        self.assertEqual(len(ledger["events"]),35)
        self.assertNotIn("events",state)
    def test_level_thresholds(self):
        for total,level,left in [(0,1,100),(99,1,1),(100,2,100),(400,5,100),(9900,100,100),(15000,151,100)]:
            out=engine.level_stats(total,self.rules)
            self.assertEqual((out["level"],out["next_level_xp"]),(level,left))
        self.assertEqual(engine.level_stats(15000,self.rules)["title"],self.rules["titles"][-1]["title"])
    def test_streak_thresholds_and_missing_days(self):
        for n in (6,7,29,30):
            ledger,state=self.update(self.empty,snapshot(active=run_days("2026-12-10",n)))
            self.assertEqual(state["total_xp"],n*10+(50 if n>=7 else 0)+(200 if n>=30 else 0))
        dates=run_days("2026-12-10",8)
        dates.remove("2026-12-07")
        _,state=self.update(self.empty,snapshot(active=dates))
        self.assertEqual((state["active_days"],state["current_streak"],state["longest_streak"]),(7,3,4))
    def test_rename_duplicate_and_stars_decline(self):
        first=snapshot(repos=[repo(stars=3)],releases=[release()])
        ledger,state=self.update(self.empty,first)
        second=snapshot("2026-12-12",repos=[repo(name="Renamed"),repo(name="Renamed")],releases=[release(),release()])
        ledger2,state2=self.update(ledger,second)
        self.assertEqual(ledger2["events"],ledger["events"])
        self.assertEqual(state2["total_xp"],100)
        self.assertEqual(state2["public_stars"],0)
        ledger3,state3=self.update(ledger2,snapshot("2026-12-13"))
        self.assertEqual(state3["total_xp"],100)
        self.assertEqual(state3["public_projects"],0)
    def test_rolling_history_gap_and_late_date(self):
        ledger,state=self.update(self.empty,snapshot(active=["2025-12-11","2026-12-09"]))
        ledger2,state2=self.update(ledger,snapshot("2026-12-12",active=["2026-12-09","2026-12-10","2026-12-11"]))
        self.assertEqual(state2["active_days"],4)
        self.assertEqual(state2["current_streak"],3)
        self.assertEqual(state2["tracking_start"],"2025-12-11")
        ledger3,state3=self.update(ledger2,snapshot("2028-01-01",active=["2027-12-31"]))
        self.assertEqual(state3["active_days"],5)
        self.assertEqual(state3["longest_streak"],3)
        self.assertEqual(state3["current_streak"],1)
        self.assertEqual(state3["coverage"]["gap_count"],1)
        self.assertEqual(ledger3["coverage_gaps"][0]["from"],"2026-12-12")
    def test_current_uses_latest_visibility(self):
        ledger,state=self.update(self.empty,snapshot(active=run_days("2026-12-10",7)))
        ledger2,state2=self.update(ledger,snapshot(active=[]))
        self.assertEqual(state2["current_streak"],0)
        self.assertEqual(state2["longest_streak"],7)
        self.assertEqual(state2["total_xp"],state["total_xp"])
    def test_unknown_calendar_and_enable(self):
        ledger,state=self.update(self.empty,snapshot(active=None,repos=[repo()]))
        self.assertIsNone(state["active_days"])
        self.assertIsNone(state["longest_streak"])
        self.assertEqual(state["total_xp"],50)
        ledger,state=self.update(ledger,snapshot("2026-12-12",active=["2026-12-11"],repos=[repo()]))
        self.assertEqual(state["active_days"],1)
        with self.assertRaises(ValueError):
            self.update(ledger,snapshot("2026-12-13",active=None))
    def test_leap_day_and_year_end(self):
        dates=["2024-02-28","2024-02-29","2024-03-01","2024-12-31","2025-01-01"]
        ledger,state=self.update(self.empty,snapshot("2025-01-02",active=dates))
        self.assertEqual(state["longest_streak"],3)
        self.assertEqual(state["current_streak"],2)
    def test_invalid_snapshot_or_ledger(self):
        for data in (snapshot(active=["2026-12-11"]),snapshot(active=["2026-12-10"]*2),snapshot(releases=[release()]),snapshot(repos=[repo(),repo(name="Conflict")])):
            with self.assertRaises(ValueError):
                self.update(self.empty,data)
        bad=snapshot()
        bad["projects"]["status"]="incomplete"
        with self.assertRaises(ValueError):
            self.update(self.empty,bad)
        ledger,_=self.update(self.empty,snapshot())
        with self.assertRaises(ValueError):
            self.update(ledger,snapshot("2026-12-10"))
        for changes in ({"schema":2},{"rules_version":2},{"owner":"Other"},{"longest_streak":99},{"events":{"repo:0":{"kind":"repo","xp":10,"observed_on":"2026-12-10"}}}):
            with self.assertRaises(ValueError):
                self.update(ledger|changes,snapshot())
    def test_explicit_migration_retains_existing_xp(self):
        ledger,_=self.update(self.empty,snapshot(repos=[repo()]))
        new=copy.deepcopy(self.rules)
        new["rules_version"]=2
        new["rewards"]["repo"]=80
        with self.assertRaises(ValueError):
            self.update(ledger,snapshot(),new)
        migrated=engine.migrate_ledger(ledger,self.rules,new)
        out,state=self.update(migrated,snapshot("2026-12-12",repos=[repo(),repo(2,"Other")]),new)
        self.assertEqual(out["events"]["repo:1"]["xp"],50)
        self.assertEqual(state["total_xp"],130)
        self.assertEqual(engine.migrate_ledger(ledger,self.rules,new),migrated)
        with self.assertRaises(ValueError):
            engine.migrate_ledger(migrated,new,self.rules)
    def test_stale_view_keeps_history_without_current_streak(self):
        _,state=self.update(self.empty,snapshot(active=["2026-12-10"]))
        self.assertEqual(engine.display_state(state,date(2026,12,11))["data_status"],"current")
        aged=engine.display_state(state,date(2026,12,12))
        self.assertEqual(aged["coverage"]["status"],"stale")
        self.assertEqual(aged["data_status"],"stale")
        self.assertIsNone(aged["current_streak"])
        self.assertEqual(aged["total_xp"],state["total_xp"])
        self.assertEqual(state["current_streak"],1)
        self.assertEqual(state["coverage"]["status"],"complete")
        with self.assertRaises(ValueError):
            engine.display_state(state,date(2026,12,10))
    def test_skills_only_current_public_evidence(self):
        skills=copy.deepcopy(self.skills)
        skills["skills"][0].update(confirmed=True,evidence=["Example","Gone","Archive"])
        ledger,state=self.update(self.empty,snapshot(repos=[repo(),repo(2,"Archive",archived=True)]),skills=skills)
        self.assertEqual(state["skills"][0]["evidence"],["Example"])
        _,state=self.update(ledger,snapshot("2026-12-12"),skills=skills)
        self.assertFalse(state["skills"][0]["confirmed"])
        self.assertNotIn("Gone",json.dumps(state))

class PreviewTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name).resolve()
        shutil.copytree(config.ROOT/"config",self.root/"config")
        self.out=self.root/".build/rpg-preview"
        self.fixture=self.root/"synthetic.json"
        self.put(snapshot(repos=[repo()]))
    def put(self,data):
        self.fixture.write_bytes(cli.encode({"synthetic":True,"snapshot":data}))
    def preview(self,**kwargs):
        return cli.preview(self.fixture,self.out,root=self.root,**kwargs)
    def pair(self):
        return [(self.out/name).read_bytes() for name in (cli.LEDGER,cli.STATE)]
    def test_init_dry_run_and_replay(self):
        with self.assertRaises(ValueError):
            self.preview()
        state=self.preview(initialize=True,dry_run=True)
        self.assertFalse(self.out.exists())
        self.assertEqual(state["total_xp"],50)
        self.assertEqual(self.preview(initialize=True),state)
        before=self.pair()
        self.assertEqual(self.preview(),state)
        self.assertEqual(self.pair(),before)
        with self.assertRaises(ValueError):
            self.preview(initialize=True)
    def test_rollback_on_second_replace(self):
        self.preview(initialize=True)
        old=self.pair()
        self.put(snapshot("2026-12-12",repos=[repo(),repo(2,"Other")]))
        def replace(source,target):
            if target.name==cli.STATE:
                raise OSError("simulated failure")
            os.replace(source,target)
        with self.assertRaises(OSError):
            self.preview(replace=replace)
        self.assertEqual(self.pair(),old)
        self.assertEqual(self.preview()["total_xp"],100)
    def test_first_write_failure_removes_partial_pair(self):
        def replace(source,target):
            if target.name==cli.STATE:
                raise OSError("simulated failure")
            os.replace(source,target)
        with self.assertRaises(OSError):
            self.preview(initialize=True,replace=replace)
        self.assertFalse((self.out/cli.LEDGER).exists())
        self.assertFalse((self.out/cli.STATE).exists())
    def test_corruption_and_bad_source_preserves_pair(self):
        self.preview(initialize=True)
        old=self.pair()
        data=snapshot()
        data["projects"]["status"]="error"
        self.put(data)
        with self.assertRaises(ValueError):
            self.preview()
        self.assertEqual(self.pair(),old)
        self.put(snapshot())
        (self.out/cli.LEDGER).write_text('{"events":{},"events":{}}',encoding="utf-8")
        with self.assertRaises(ValueError):
            self.preview()
        self.assertEqual((self.out/cli.STATE).read_bytes(),old[1])
    def test_missing_state_and_wrong_destination(self):
        self.preview(initialize=True)
        (self.out/cli.STATE).unlink()
        with self.assertRaises(ValueError):
            self.preview()
        with self.assertRaises(ValueError):
            cli.preview(self.fixture,self.root/"assets/rpg",initialize=True,root=self.root)
    def test_checked_in_synthetic_fixture(self):
        fixture=config.ROOT/"tests/fixtures/rpg_synthetic.json"
        state=cli.preview(fixture,self.out,initialize=True,root=self.root)
        self.assertEqual(state["total_xp"],220)
        self.assertEqual(state["level"],3)
        self.assertEqual(state["preview"],"synthetic")
        self.assertEqual(cli.preview(fixture,self.out,root=self.root),state)
    def test_reject_unmarked_source(self):
        self.fixture.write_bytes(cli.encode(snapshot()))
        with self.assertRaises(ValueError):
            self.preview(initialize=True)

if __name__=="__main__":
    unittest.main()
