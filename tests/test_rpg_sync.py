import json
import os
import shutil
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
from scripts import sync_rpg as s, rpg_sources as src, render_rpg as r, build_site as b

DAY=date(2026,12,11)
def fetch(url):
    if url.startswith(src.WEB):
        year=int(url.split("from=")[1][:4])
        active={"2026-12-04","2026-12-05","2026-12-06","2026-12-07","2026-12-08","2026-12-09","2026-12-10"}
        return "".join(f'<td class="ContributionCalendar-day" data-date="{d.isoformat()}" data-level="{int(d.isoformat() in active)}"></td>' for d in sorted(src.days(date(year,1,1),date(year,12,31)))),""
    if "/users/" in url:
        return json.dumps([dict(id=1,name="FixtureRepo",owner={"login":"SYeShare"},private=False,visibility="public",fork=False,archived=False,stargazers_count=2)]),""
    if "/releases?" in url:
        return json.dumps([dict(id=10,draft=False,prerelease=False,published_at="2026-12-01T00:00:00Z")]),""
    raise AssertionError(url)

class SyncTests(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve()
        shutil.copytree(s.ROOT/"config",self.root/"config")
        folder=self.root/"assets/generated"
        folder.mkdir(parents=True)
        view=r.load_view(self.root)
        for theme,name in s.CARDS.items():
            (self.root/name).write_bytes(r.render_svg(view,theme).encode("utf-8"))
    def sync(self,**kw):
        return s.synchronize(self.root,today=DAY,fetch=fetch,**kw)
    def contents(self):
        return {name:(self.root/name).read_bytes() if (self.root/name).exists() else None for name in s.PATHS}
    def test_pending_auto_no_network(self):
        before=self.contents()
        f=Mock(side_effect=AssertionError)
        self.assertIsNone(s.synchronize(self.root,auto=True,fetch=f,today=DAY))
        f.assert_not_called()
        self.assertEqual(before,self.contents())
        self.assertIsNone(s.check_batch(self.root))
    def test_dry_run_and_replay(self):
        before=self.contents()
        preview=self.sync(dry_run=True,calendar=True)
        self.assertEqual(preview["total_xp"],220)
        self.assertEqual(preview["active_days"],7)
        self.assertEqual(before,self.contents())
        self.assertEqual(self.sync(initialize=True,calendar=True),preview)
        first=self.contents()
        replay=self.sync(auto=True)
        self.assertEqual(replay["new_events"],0)
        self.assertEqual(replay["new_xp"],0)
        self.assertEqual(replay["calendar_coverage"],365)
        self.assertTrue(replay["replay_verified"])
        self.assertEqual(replay["total_xp"],220)
        self.assertEqual(first,self.contents())
        ledger,state=s.check_batch(self.root)
        self.assertEqual(state["level"],3)
        self.assertNotIn("FixtureRepo",json.dumps(ledger))
        self.assertNotIn("events",state)
        self.assertIn(b"PUBLIC ACTIVITY",first[s.CARDS["dark"]])
        with self.assertRaises(ValueError):
            self.sync(initialize=True)
    def test_achievement_activation_and_replay(self):
        self.sync(initialize=True,calendar=True)
        old,state=s.check_batch(self.root)
        before=self.contents()
        preview=self.sync(dry_run=True,enable_achievements=True)
        self.assertEqual((preview["total_xp"],preview["new_xp"],preview["achievements_unlocked"]),(370,150,6))
        self.assertEqual(before,self.contents())
        self.assertEqual(self.sync(enable_achievements=True),preview)
        ledger,state=s.check_batch(self.root)
        self.assertTrue(all(ledger["events"][k]==v for k,v in old["events"].items()))
        self.assertEqual(len(state["achievements"]),24)
        for theme in s.CARDS:
            svg=self.contents()[s.CARDS[theme]]
            self.assertIn(b"PUBLIC ACHIEVEMENTS",svg)
            self.assertNotIn(b"SYNTHETIC PREVIEW",svg)
        after=self.contents()
        result=self.sync(auto=True)
        self.assertEqual((result["new_xp"],result["new_achievements"],result["new_events"]),(0,0,0))
        self.assertEqual(after,self.contents())
        bad=json.loads(json.dumps(state))
        bad["achievements"][0]["unlocked_on"]="2026-12-10"
        with self.assertRaises(ValueError):
            s.make_batch(ledger,bad,*s.load_config(self.root),s.load_achievements(self.root))

    def test_room_activation_replay_and_history(self):
        self.sync(initialize=True,calendar=True)
        with self.assertRaisesRegex(ValueError,"Activate achievements"):
            self.sync(enable_room=True)
        self.sync(enable_achievements=True)
        old,state=s.check_batch(self.root)
        before=self.contents()
        preview=self.sync(dry_run=True,enable_room=True)
        self.assertEqual((preview["total_xp"],preview["new_xp"],preview["new_events"]),(370,0,0))
        self.assertEqual(preview["new_furniture"],8)
        self.assertEqual(before,self.contents())
        self.assertEqual(self.sync(enable_room=True),preview)
        ledger,state=s.check_batch(self.root)
        self.assertEqual(ledger["events"],old["events"])
        self.assertEqual(ledger["achievements"],old["achievements"])
        self.assertEqual(set(state["unlocked_furniture"]),set(ledger["furniture"]))
        self.assertIn("flame-ornament",ledger["furniture"])
        self.assertIn("release-trophy",ledger["furniture"])
        for theme in s.CARDS:
            self.assertIn(b"DEVELOPER ROOM",self.contents()[s.CARDS[theme]])
            self.assertNotIn(b"SYNTHETIC ROOM PREVIEW",self.contents()[s.CARDS[theme]])
        activated=self.contents()
        replay=self.sync(auto=True)
        self.assertEqual((replay["new_furniture"],replay["new_events"],replay["new_xp"]),(0,0,0))
        self.assertEqual(activated,self.contents())
        bad=json.loads(json.dumps(ledger))
        bad["furniture"]["desk"]="2099-01-01"
        with self.assertRaises(ValueError):
            s.make_batch(bad,state,*s.load_config(self.root),s.load_achievements(self.root),s.rpg_room.load_furniture(self.root))
        bad_state=json.loads(json.dumps(state))
        bad_state["unlocked_furniture"].remove("desk")
        with self.assertRaises(ValueError):
            s.make_batch(ledger,bad_state,*s.load_config(self.root),s.load_achievements(self.root),s.rpg_room.load_furniture(self.root))

    def test_room_activation_rollback(self):
        self.sync(initialize=True,calendar=True)
        self.sync(enable_achievements=True)
        before=self.contents()
        def replace(a,b):
            if b.relative_to(self.root).as_posix()==s.MANIFEST:
                raise OSError("simulated room manifest failure")
            os.replace(a,b)
        with self.assertRaises(OSError):
            self.sync(enable_room=True,replace=replace)
        self.assertEqual(before,self.contents())
        self.assertEqual(s.check_batch(self.root)[1]["unlocked_furniture"],[])

    def test_achievement_activation_rollback(self):
        self.sync(initialize=True,calendar=True)
        before=self.contents()
        def replace(a,b):
            if b.relative_to(self.root).as_posix()==s.MANIFEST:
                raise OSError("simulated activation failure")
            os.replace(a,b)
        with self.assertRaises(OSError):
            self.sync(enable_achievements=True,replace=replace)
        self.assertEqual(before,self.contents())
        self.assertEqual(s.check_batch(self.root)[1]["achievements"],[])

    def test_replay_uses_one_fetch_and_allows_real_changes(self):
        self.sync(initialize=True)
        def more_releases(url):
            data,link=fetch(url)
            if "/releases?" in url:
                rows=json.loads(data)
                data=json.dumps(rows+[rows[0] | {"id":11}])
            return data,link
        source=Mock(side_effect=more_releases)
        report=s.synchronize(self.root,today=DAY,auto=True,fetch=source)
        self.assertEqual(source.call_count,2)  # 项目和版本各取一次，重放不再联网。
        self.assertEqual((report["new_events"],report["new_xp"],report["total_xp"]),(1,30,130))
        self.assertTrue(report["replay_verified"])
        self.assertEqual(self.sync(auto=True)["total_xp"],130)

    def test_reject_modified_history_and_new_reward_before_write(self):
        self.sync(initialize=True)
        before=self.contents()
        update=s.update
        for failure in ("history","new reward","total"):
            def broken(*args):
                ledger,state=update(*args)
                if failure=="history":
                    ledger["events"]["repo:1"]["xp"]+=1
                    state["total_xp"]+=1
                elif failure=="new reward":
                    ledger["events"]["streak:7"]["xp"]+=1
                    state["total_xp"]+=1
                else:
                    state["total_xp"]+=1
                return ledger,state
            with self.subTest(failure=failure), patch.object(s,"update",side_effect=broken), \
                    patch.object(s,"write_batch") as write:
                with self.assertRaisesRegex(ValueError,"Historical|Unexpected new|delta mismatch"):
                    self.sync(calendar=True)
                write.assert_not_called()
                self.assertEqual(self.contents(),before)

    def test_reject_non_idempotent_state_before_write(self):
        before=self.contents()
        update=s.update
        def broken(ledger,*args):
            result,state=update(ledger,*args)
            if ledger["observed_on"] is not None:
                state["public_stars"]+=1
            return result,state
        with patch.object(s,"update",side_effect=broken), patch.object(s,"write_batch") as write:
            with self.assertRaisesRegex(ValueError,"replay"):
                self.sync(initialize=True,calendar=True)
            write.assert_not_called()
        self.assertEqual(self.contents(),before)

    def test_unknown_calendar_then_enable(self):
        result=self.sync(initialize=True)
        self.assertEqual(result["total_xp"],100)
        self.assertIsNone(result["active_days"])
        self.assertEqual(self.sync(calendar=True)["total_xp"],220)
        self.assertEqual(self.sync(auto=True)["total_xp"],220)
    def test_source_failure_preserves_batch(self):
        self.sync(initialize=True)
        before=self.contents()
        with self.assertRaises(TimeoutError):
            s.synchronize(self.root,auto=True,today=DAY,fetch=Mock(side_effect=TimeoutError))
        self.assertEqual(before,self.contents())
    def test_rollback_every_target(self):
        before=self.contents()
        for target in s.PATHS:
            def replace(a,b):
                if b.relative_to(self.root).as_posix()==target:
                    raise OSError("simulated replace failure")
                os.replace(a,b)
            with self.assertRaises(OSError):
                self.sync(initialize=True,calendar=True,replace=replace)
            self.assertEqual(before,self.contents())
            self.assertIsNone(s.check_batch(self.root))
    def test_existing_batch_rollback(self):
        self.sync(initialize=True,calendar=True)
        before=self.contents()
        def replace(a,b):
            if b.relative_to(self.root).as_posix()==s.MANIFEST:
                raise OSError("manifest replacement failed")
            os.replace(a,b)
        with self.assertRaises(OSError):
            s.synchronize(self.root,auto=True,today=date(2026,12,12),fetch=fetch,replace=replace)
        self.assertEqual(before,self.contents())
        self.assertIsNotNone(s.check_batch(self.root))

    def test_failed_restore_retains_backup_and_recovers_other_files(self):
        self.sync(initialize=True,calendar=True)
        before=self.contents()
        replace=os.replace
        blocked=s.CARDS["light"]
        def fail_publish(src,dst):
            if dst==self.root/s.MANIFEST:
                raise OSError("manifest replacement failed")
            replace(src,dst)
        def fail_restore(src,dst):
            if dst==self.root/blocked:
                raise PermissionError("busy")
            replace(src,dst)
        with patch.object(s.os,"replace",side_effect=fail_restore):
            with self.assertRaisesRegex(s.RecoveryError,"rpg-status-light"):
                s.synchronize(self.root,auto=True,today=date(2026,12,12),fetch=fetch,replace=fail_publish)
        stage,=self.root.glob(".rpg-stage-*")
        backup=stage/"previous"/blocked
        self.assertEqual(backup.read_bytes(),before[blocked])
        for name,data in self.contents().items():
            if name!=blocked:
                self.assertEqual(data,before[name],name)
        with self.assertRaises(ValueError):
            s.check_batch(self.root)
        replace(backup,self.root/blocked)
        self.assertIsNotNone(s.check_batch(self.root))

    def test_partial_or_tampered_batch_rejected(self):
        self.sync(initialize=True)
        for name in s.PATHS:
            path=self.root/name
            before=path.read_bytes()
            path.write_bytes(before+b" ")
            with self.assertRaises(ValueError):
                s.check_batch(self.root)
            path.write_bytes(before)
        (self.root/s.MANIFEST).unlink()
        with self.assertRaises(ValueError):
            self.sync(auto=True)
    def test_crlf_checkout_valid(self):
        self.sync(initialize=True)
        for name in s.PATHS:
            path=self.root/name
            path.write_bytes(path.read_bytes().replace(b"\n",b"\r\n"))
        self.assertIsNotNone(s.check_batch(self.root))
    def test_actual_site_build_excludes_batch(self):
        # 所有文件都在临时源码副本中，模拟批次只用于本地验证。
        for folder in ("site","assets"):
            shutil.copytree(s.ROOT/folder,self.root/folder,dirs_exist_ok=True)
        shutil.copyfile(s.ROOT/"VERSION",self.root/"VERSION")
        for name in (s.LEDGER,s.STATE,s.MANIFEST):
            (self.root/name).unlink(missing_ok=True)
        for theme,name in s.CARDS.items():
            (self.root/name).write_bytes(r.render_svg(r.load_view(self.root),theme).encode("utf-8"))
        self.sync(initialize=True,calendar=True)
        out=b.build(self.root/".build/site",self.root)
        html=(out/"index.html").read_text(encoding="utf-8")
        self.assertIn('data-rpg-mode="live"',html)
        self.assertIn('id="rpg-xp">220',html)
        self.assertFalse(any(p.name in {"ledger.json","batch.json","rpg-state.json","rpg_synthetic.json"} for p in out.rglob("*")))
        self.sync(enable_achievements=True)
        activated=b.build(self.root/".build/activated",self.root)
        html=(activated/"index.html").read_text(encoding="utf-8")
        self.assertIn('id="rpg-xp">370',html)
        self.assertIn("PUBLIC ACHIEVEMENTS",html)
        self.assertEqual(html.count("data-achievement="),24)
        self.assertNotIn("SYNTHETIC PREVIEW",html)
        self.assertFalse(any(p.name in {"ledger.json","batch.json","rpg-state.json","achievements.json","rpg_synthetic.json"} for p in activated.rglob("*")))
        self.sync(enable_room=True)
        room_site=b.build(self.root/".build/room",self.root)
        html=(room_site/"index.html").read_text(encoding="utf-8")
        self.assertIn('id="pixel-room"',html)
        self.assertIn('id="rpg-xp">370',html)
        self.assertIn('PUBLIC PIXEL ROOM',html)
        self.assertEqual(html.count('data-room-inventory='),22)
        self.assertNotIn("SYNTHETIC ROOM PREVIEW",html)
        self.assertFalse(any(p.name in {"ledger.json","batch.json","rpg-state.json","furniture.json"} for p in room_site.rglob("*")))
        (self.root/s.MANIFEST).unlink()
        with self.assertRaisesRegex(ValueError,"Incomplete RPG batch"):
            b.build(self.root/".build/second",self.root)

class TokenTests(unittest.TestCase):
    def test_initialize_cli_uses_actions_token_only_after_approval(self):
        env={"GITHUB_ACTIONS":"true","GITHUB_REPOSITORY":"SYeShare/SYeShare","RPG_ACTIONS_TOKEN":"fake-test-token"}
        with patch.dict(os.environ,env,clear=True), patch.object(s,"actions_fetch") as make_fetch, patch.object(s,"synchronize",return_value=None) as sync:
            with patch("sys.argv",["sync_rpg.py","--initialize","--calendar"]):
                with self.assertRaises(SystemExit):
                    s.main()
            sync.assert_not_called()
            make_fetch.assert_not_called()
            with patch("sys.argv",["sync_rpg.py","--initialize","--calendar","--approve-public-ledger"]):
                s.main()
            make_fetch.assert_called_once_with("SYeShare","fake-test-token")
            self.assertTrue(sync.call_args.kwargs["initialize"])
            self.assertTrue(sync.call_args.kwargs["calendar"])
            self.assertIs(sync.call_args.kwargs["fetch"],make_fetch.return_value)

    def test_token_only_rest_and_no_redirect(self):
        with patch.object(src.urllib.request,"build_opener") as opener, patch.object(src,"public_get",return_value=("html","")) as anon:
            response=opener.return_value.open.return_value.__enter__.return_value
            response.read.return_value=b"[]"
            response.headers={}
            f=src.actions_fetch("SYeShare","fake-test-token")
            self.assertIsInstance(opener.call_args.args[0],src.NoRedirect)
            self.assertEqual(f(src.API+"/users/SYeShare/repos?type=owner"),("[]",""))
            req=opener.return_value.open.call_args.args[0]
            self.assertEqual(req.get_header("Authorization"),"Bearer fake-test-token")
            self.assertEqual(f(src.WEB+"/users/SYeShare/contributions"),("html",""))
            anon.assert_called_once()
            for url in ("https://example.invalid/users/SYeShare/repos",src.API+"/user/repos",src.API+"/repos/Other/repo/releases"):
                with self.assertRaises(ValueError):
                    f(url)
            self.assertEqual(opener.return_value.open.call_count,1)

if __name__=="__main__":
    unittest.main()
