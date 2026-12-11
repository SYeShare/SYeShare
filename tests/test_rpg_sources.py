import copy
import json
import unittest
from datetime import date
from unittest.mock import Mock
from scripts import rpg_config as config
from scripts import rpg_sources as src

def html_year(year,active=()):
    return "".join(f'<td class="ContributionCalendar-day" data-date="{d.isoformat()}" data-level="{int(d.isoformat() in active)}"></td>' for d in sorted(src.days(date(year,1,1),date(year,12,31))))

def repo(rid,name,**kwargs):
    return dict(id=rid,name=name,owner={"login":"SYeShare"},private=False,visibility="public",fork=False,archived=False,stargazers_count=0) | kwargs

def release(rid,**kwargs):
    return dict(id=rid,draft=False,prerelease=False,published_at="2026-01-01T00:00:00Z") | kwargs

class ConfigTests(unittest.TestCase):
    def test_config(self):
        rules,skills=config.load_config()
        self.assertEqual(rules["rewards"]["day"],10)
        self.assertEqual(len(skills["skills"]),6)
        for change in ({"xp_per_level":True},{"backfill_days":0},{"rules_version":99},{"titles":[{"level":2,"title":"bad"}]}):
            with self.assertRaises(ValueError):
                config.validate_rules(rules|change)
        bad=copy.deepcopy(skills)
        bad["skills"][0]["confirmed"]=True
        with self.assertRaises(ValueError):
            config.validate_skills(bad,rules["owner"])

class CalendarTests(unittest.TestCase):
    def test_cross_year_and_cutoff(self):
        fetch=Mock(side_effect=[(html_year(2025,{"2025-12-11","2025-12-10"}),""),(html_year(2026,{"2026-12-10","2026-12-11"}),"")])
        result=src.collect_calendar("SYeShare",date(2026,12,11),fetch,True)
        self.assertEqual(result["active_dates"],["2025-12-11","2026-12-10"])
        self.assertEqual(result["coverage"],365)
        self.assertEqual(fetch.call_count,2)
    def test_leap_year(self):
        self.assertEqual(len(src.parse_year(html_year(2024),2024)),366)
        fetch=Mock(side_effect=[(html_year(2024,{"2024-02-29"}),""),(html_year(2025),"")])
        self.assertEqual(src.collect_calendar("SYeShare",date(2025,2,28),fetch,True)["active_dates"],["2024-02-29"])
    def test_incomplete_duplicate_wrong_year_and_invalid_level(self):
        text=html_year(2026)
        for broken in (text.replace('data-date="2026-01-01"','data-date="2026-01-02"'),text.replace('data-level="0"','data-level="5"',1),html_year(2025),text[:len(text)//2]):
            with self.assertRaises(ValueError):
                src.parse_year(broken,2026)
    def test_disabled_no_request(self):
        fetch=Mock(side_effect=AssertionError)
        result=src.collect_calendar("SYeShare",date(2026,12,11),fetch)
        self.assertIsNone(result["active_dates"])
        self.assertEqual(result["status"],"unknown")
        fetch.assert_not_called()
    def test_coverage_gap(self):
        fetch=Mock(side_effect=[(html_year(2025),""),(html_year(2026),"")])
        result=src.collect_calendar("SYeShare",date(2026,12,11),fetch,True,"2025-12-01")
        self.assertEqual(result["coverage_gap"],{"from":"2025-12-02","to":"2025-12-10"})
        with self.assertRaises(ValueError):
            src.collect_calendar("SYeShare",date(2026,12,11),previous_end="2026-12-11")
    def test_fetch_failure(self):
        with self.assertRaises(TimeoutError):
            src.collect_calendar("SYeShare",date(2026,12,11),Mock(side_effect=TimeoutError),True)

class ProjectTests(unittest.TestCase):
    def test_pagination_filter_stable_ids(self):
        base=src.API+"/users/SYeShare/repos?type=owner&per_page=100&page="
        rel=src.API+"/repositories/1/releases?per_page=100&page="
        responses={
            base+"1":([repo(1,"NewName",stargazers_count=2),repo(2,"SYeShare"),repo(3,"fork",fork=True),repo(4,"private",private=True,visibility="private")],f'<{base}2>; rel="next"'),
            base+"2":([repo(1,"NewName",stargazers_count=2),repo(5,"archived",archived=True)],""),
            src.API+"/repos/SYeShare/NewName/releases?per_page=100&page=1":([release(10),release(11,draft=True),release(12,prerelease=True)],f'<{rel}2>; rel="next"'),
            rel+"2":([release(10),release(13)],""),
            src.API+"/repos/SYeShare/archived/releases?per_page=100&page=1":([], ""),
        }
        def fetch(url):
            rows,link=responses[url]
            return json.dumps(rows),link
        out=src.collect_projects("SYeShare",fetch)
        self.assertEqual([x["id"] for x in out["repos"]],[1,5])
        self.assertEqual([x["id"] for x in out["releases"]],[10,13])
        self.assertEqual(out["stars"],2)
        self.assertTrue(out["repos"][1]["archived"])
    def test_pagination_failures(self):
        path="/users/SYeShare/repos?type=owner&per_page=100&page=1"
        for link in ('<https://other.invalid/x>; rel="next"',f'<{src.API+path}>; rel="next"','garbage'):
            with self.assertRaises(ValueError):
                list(src.pages(path,Mock(return_value=("[]",link))))
        with self.assertRaises(ValueError):
            list(src.pages(path,Mock(return_value=('{"message":"rate limit exceeded"}',""))))
        with self.assertRaises(TimeoutError):
            list(src.pages(path,Mock(side_effect=TimeoutError)))
    def test_invalid_identity_and_conflicting_duplicate(self):
        for rows in ([repo(1,"x",owner={"login":"Other"})],[repo(1,"x",stargazers_count=-1)],[repo(1,"x"),repo(1,"y")]):
            with self.assertRaises(ValueError):
                src.collect_projects("SYeShare",Mock(return_value=(json.dumps(rows),"")))
    def test_invalid_release(self):
        fetch=Mock(side_effect=[(json.dumps([repo(1,"x")]),""),(json.dumps([release(10,published_at=None)]),"")])
        with self.assertRaises(ValueError):
            src.collect_projects("SYeShare",fetch)
    def test_snapshot_unknown_calendar(self):
        out=src.collect_snapshot("SYeShare",date(2026,12,11),Mock(return_value=("[]","")))
        self.assertEqual(out["observed_on"],"2026-12-11")
        self.assertEqual(out["calendar"]["status"],"unknown")
        self.assertEqual(out["projects"]["status"],"complete")

if __name__=="__main__":
    unittest.main()
