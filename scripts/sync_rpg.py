"""Synchronize the approved public RPG ledger and its derived cards.

Network-only production input; tests inject a fetcher into the pure orchestration.
No automatic initialization. Dry runs never write files.
"""
import argparse
from copy import deepcopy
import hashlib
import os
from pathlib import Path
import shutil
import tempfile
import urllib.error
from xml.etree import ElementTree as ET
try:
    from .rpg_config import ROOT, load_config
    from .rpg_engine import new_ledger, update, validate_ledger, event_days
    from .rpg_sources import collect_snapshot, public_get, actions_fetch
    from .generate_rpg import encode, read_json
    from .render_rpg import checked_state, render_svg, THEMES, load_view, source_path
    from .rpg_achievements import update_preview, validate_batch, validate, load_achievements
    from .render_achievements import collection_svg
    from . import rpg_room
    from .render_pixel_room import render_svg as room_svg
except ImportError:
    from rpg_config import ROOT, load_config
    from rpg_engine import new_ledger, update, validate_ledger, event_days
    from rpg_sources import collect_snapshot, public_get, actions_fetch
    from generate_rpg import encode, read_json
    from render_rpg import checked_state, render_svg, THEMES, load_view, source_path
    from rpg_achievements import update_preview, validate_batch, validate, load_achievements
    from render_achievements import collection_svg
    import rpg_room
    from render_pixel_room import render_svg as room_svg

LEDGER="assets/rpg/ledger.json"
STATE="assets/generated/rpg-state.json"
MANIFEST="assets/rpg/batch.json"
CARDS={theme:f"assets/generated/rpg-status-{theme}.svg" for theme in THEMES}
PAYLOADS=(LEDGER,STATE,*CARDS.values())
PATHS=(*PAYLOADS,MANIFEST)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def targets(root):
    root=Path(root).resolve()
    result={name:root/name for name in PATHS}
    if any(path.resolve()!=path or path.is_symlink() or (path.exists() and not path.is_file()) for path in result.values()):
        raise ValueError("Unsafe RPG batch path")
    return result

def cards(state,rules,skills,achievement_config=None,room_rows=None):
    checked_state(state,rules,skills,achievement_config,room_rows)
    view={"mode":"live","state":state,"rules":rules,"skills":skills}
    result={}
    for theme,path in CARDS.items():
        svg=render_svg(view,theme)
        if state["achievements"]:
            # Preserve the existing two README paths and five-file atomicity boundary.
            summary=collection_svg(state["achievements"],theme,preview=False)
            svg=(svg.replace('height="254" viewBox="0 0 900 254"', 'height="450" viewBox="0 0 900 450"',1)
                 .replace('</svg>\n','<g transform="translate(0 262)">'+summary+'</g></svg>\n'))
        if state["unlocked_furniture"]:
            height=450 if state["achievements"] else 254
            room=room_svg(room_rows,state["unlocked_furniture"],state["level"],theme,preview=False)
            svg=(svg.replace(f'height="{height}" viewBox="0 0 900 {height}"',f'height="{height+573}" viewBox="0 0 900 {height+573}"',1)
                 .replace('</svg>\n',f'<g transform="translate(0 {height+8})">'+room+'</g></svg>\n'))
        content=svg.encode("utf-8")
        ET.fromstring(content)
        if len(content)>150*1024:
            raise ValueError("RPG SVG exceeds size budget")
        result[path]=content
    return result

def make_batch(ledger,state,rules,skills,achievement_config=None,room_rows=None):
    checked_state(state,rules,skills,achievement_config,room_rows)
    base=rpg_room.validate_batch(ledger,state,room_rows) if state["unlocked_furniture"] else ledger
    if state["achievements"]:
        validate_batch(base,state,rules,achievement_config)
    else:
        validate_ledger(base,rules)
    if (state["total_xp"]!=sum(e["xp"] for e in ledger["events"].values())
        or state["as_of"]!=ledger["observed_on"]
        or state["tracking_start"]!=ledger["tracking_start"]
        or state["coverage"]["calendar_end"]!=ledger["calendar_end"]
        or state["coverage"]["gap_count"]!=len(ledger["coverage_gaps"])):
        raise ValueError("Ledger and state mismatch")
    known=ledger["tracking_start"] is not None
    if known and (state["active_days"]!=len(event_days(ledger)) or state["longest_streak"]!=ledger["longest_streak"]):
        raise ValueError("Ledger activity mismatch")
    files={LEDGER:encode(ledger),STATE:encode(state),**cards(state,rules,skills,achievement_config,room_rows)}
    files[MANIFEST]=encode({"schema":1,"sha256":{name:sha(content) for name,content in files.items()}})
    return files

def canonical_bytes(path):
    # Windows 上 Git 检出时可能转换为 CRLF，校验前统一换行并编码为 UTF-8。
    return path.read_text(encoding="utf-8").encode("utf-8")

def check_batch(root=ROOT):
    root=Path(root).resolve()
    rules,skills=load_config(root)
    files=targets(root)
    exists=[files[name].exists() for name in (LEDGER,STATE,MANIFEST)]
    if not any(exists):
        view=load_view(root)
        for theme,name in CARDS.items():
            if canonical_bytes(files[name])!=render_svg(view,theme).encode("utf-8"):
                raise ValueError("Invalid pending RPG cards")
        return None
    if not all(exists) or not all(path.exists() for path in files.values()):
        raise ValueError("Incomplete RPG batch; restore last valid commit")
    ledger=read_json(files[LEDGER])
    state=read_json(files[STATE])
    config=None
    if state["achievements"]:
        source_path(root,"config/rpg/achievements.json")
        config=load_achievements(root)
    room_rows=rpg_room.load_furniture(root) if state["unlocked_furniture"] else None
    expected=make_batch(ledger,state,rules,skills,config,room_rows)
    if any(canonical_bytes(files[name])!=content for name,content in expected.items()):
        raise ValueError("RPG batch mismatch; restore last valid commit")
    return ledger,state

class RecoveryError(OSError):
    """有文件未能还原，需要从保留的备份或上一有效提交恢复。"""

def write_batch(root,files,replace=os.replace):
    """先暂存再逐个替换，最后写清单。进程意外中断仍需用清单检查完整性。"""
    if set(files)!=set(PATHS):
        raise ValueError("Incomplete batch payload")
    destinations=targets(root)
    before={name:p.read_bytes() if p.exists() else None for name,p in destinations.items()}
    root=Path(root).resolve()
    stage=Path(tempfile.mkdtemp(prefix=".rpg-stage-",dir=root))
    keep=False
    try:
        for i,name in enumerate(PATHS):
            (stage/str(i)).write_bytes(files[name])
            if before[name] is not None:
                backup=stage/"previous"/name
                backup.parent.mkdir(parents=True,exist_ok=True)
                backup.write_bytes(before[name])
        changed=[]
        try:
            for i,name in enumerate(PATHS):
                path=destinations[name]
                if before[name]!=files[name]:
                    path.parent.mkdir(parents=True,exist_ok=True)
                    replace(stage/str(i),path)
                    changed.append(name)
            check_batch(root)
        except BaseException as error:
            # 单个目标被占用时继续恢复其他文件。只在全部恢复后清理暂存目录。
            keep=True
            failed=[]
            for name in reversed(changed):
                try:
                    if before[name] is None:
                        destinations[name].unlink(missing_ok=True)
                    else:
                        os.replace(stage/"previous"/name,destinations[name])
                except OSError:
                    failed.append(name)
            if failed:
                raise RecoveryError(f"RPG rollback incomplete: {', '.join(failed)}. "
                                    f"Keep {stage.name}/previous and restore the last valid batch.") from error
            keep=False
            raise
    finally:
        if not keep and stage.resolve().parent==root:
            shutil.rmtree(stage)

def verified_update(ledger,snapshot,rules,skills,achievement_config=None,room_rows=None):
    """校验新增奖励和同一份采集结果的重放，不额外访问网络。"""
    def calculate(old):
        base,history=rpg_room.split_history(old,room_rows) if room_rows is not None else (deepcopy(old),{})
        if achievement_config is not None:
            result,state=update_preview(base,snapshot,rules,skills,achievement_config)
        else:
            result,state=update(base,snapshot,rules,skills)
        if room_rows is not None:
            return rpg_room.attach_history(result,state,history,room_rows)
        return result,state
    result,state=calculate(ledger)
    if any(result["achievements"].get(key)!=day for key,day in ledger["achievements"].items()):
        raise ValueError("Historical achievement changed")
    if any(result["furniture"].get(key)!=day for key,day in ledger["furniture"].items()):
        raise ValueError("Historical furniture changed")
    before=ledger["events"]
    after=result["events"]
    if any(after.get(key)!=event for key,event in before.items()):
        raise ValueError("Historical RPG event removed or changed")
    added=after.keys()-before.keys()
    definitions=validate(achievement_config) if achievement_config is not None else {}
    for key in added:
        event=after[key]
        expected=(definitions[key.removeprefix("achievement:")]["xp"] if event["kind"]=="achievement"
                  else rules["rewards"][event["kind"]])
        if (event["observed_on"]!=snapshot["observed_on"] or event["xp"]!=expected):
            raise ValueError("Unexpected new RPG reward")
    earned=sum(after[key]["xp"] for key in added)
    if state["total_xp"]!=sum(event["xp"] for event in before.values())+earned:
        raise ValueError("RPG XP delta mismatch")
    # 两次联网之间可能有新活动。固定本次输入再计算，账本和公开摘要都必须不变。
    replay=calculate(result)
    if encode(replay)!=encode((result,state)):
        raise ValueError("RPG replay changed ledger or public state")
    return result,state,len(added),earned

def synchronize(root=ROOT,*,dry_run=False,initialize=False,auto=False,calendar=False,
                fetch=public_get,today=None,replace=os.replace,enable_achievements=False,enable_room=False):
    root=Path(root).resolve()
    for name in ("config/rpg/rules.json","config/rpg/skills.json"):
        source_path(root,name)
    rules,skills=load_config(root)
    existing=check_batch(root)
    if existing is None:
        if auto:
            return None
        if not (dry_run or initialize):
            raise ValueError("No real ledger; explicit initialization required")
        ledger=new_ledger(rules)
    else:
        if initialize:
            raise ValueError("Already initialized; refusing reset")
        ledger=existing[0]
    # 匿名公开日历启用后，来源失效时必须停止更新。
    if enable_achievements and existing is None:
        raise ValueError("Initialize the base ledger first")
    config=None
    if enable_achievements or (existing is not None and existing[1]["achievements"]):
        source_path(root,"config/rpg/achievements.json")
        config=load_achievements(root)
        validate(config)
    if enable_room and (existing is None or not existing[1]["achievements"]):
        raise ValueError("Activate achievements before enabling room")
    room_rows=rpg_room.load_furniture(root) if enable_room or (existing is not None and existing[1]["unlocked_furniture"]) else None
    calendar=calendar or ledger["calendar_end"] is not None
    snapshot=collect_snapshot(rules["owner"],today,fetch,calendar,ledger["calendar_end"])
    result,state,added,earned=verified_update(ledger,snapshot,rules,skills,config,room_rows)
    files=make_batch(result,state,rules,skills,config,room_rows)
    report={"as_of":state["as_of"],"calendar_status":state["coverage"]["status"],
            "calendar_end":state["coverage"]["calendar_end"],"tracking_start":state["tracking_start"],
            "active_days":state["active_days"],"public_projects":state["public_projects"],
            "public_stars":state["public_stars"],"formal_releases":state["formal_releases"],
            "calendar_coverage":snapshot["calendar"]["coverage"],
            "new_events":added,"new_xp":earned,"replay_verified":True,
            "total_xp":state["total_xp"],"level":state["level"]}
    if config is not None:
        report["achievements_unlocked"]=len(result["achievements"])
        report["new_achievements"]=len(result["achievements"])-len(ledger["achievements"])
    if room_rows is not None:
        report["furniture_unlocked"]=len(result["furniture"])
        report["new_furniture"]=len(result["furniture"])-len(ledger["furniture"])
    if not dry_run:
        write_batch(root,files,replace)
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    modes=parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--dry-run",action="store_true",help="Read and calculate without writing")
    modes.add_argument("--initialize",action="store_true",help="Initialize only after approving public ledger")
    modes.add_argument("--auto",action="store_true",help="Refresh existing ledger, skip if pending")
    modes.add_argument("--enable-calendar",action="store_true",help="Enable visible activity dates on an existing ledger")
    modes.add_argument("--enable-achievements",action="store_true",help="Activate achievements on an existing ledger")
    modes.add_argument("--enable-room",action="store_true",help="Activate furniture on an existing achievement ledger")
    modes.add_argument("--check",action="store_true",help="Verify existing or pending batch offline")
    parser.add_argument("--calendar",action="store_true",help="Opt in to anonymous visible activity dates")
    parser.add_argument("--preview-achievements",action="store_true",help="Include achievement migration in dry run")
    parser.add_argument("--preview-room",action="store_true",help="Include room activation in dry run")
    parser.add_argument("--approve-public-ledger",action="store_true",help="Confirm public history contains event IDs and active dates")
    args=parser.parse_args()
    if (args.initialize or args.enable_calendar) and not args.approve_public_ledger:
        parser.error("Initialization/calendar opt-in requires --approve-public-ledger")
    if args.calendar and not (args.dry_run or (args.initialize and args.approve_public_ledger)):
        parser.error("Calendar may only be newly enabled at approved initialization; existing mode persists")
    if args.preview_achievements and not args.dry_run:
        parser.error("--preview-achievements requires --dry-run")
    if args.preview_room and not args.dry_run:
        parser.error("--preview-room requires --dry-run")
    try:
        if args.check:
            print("RPG batch valid:", "initialized" if check_batch() else "pending")
            return
        fetch=public_get
        if (args.auto or args.dry_run or args.initialize or args.enable_calendar or args.enable_achievements or args.enable_room) and os.environ.get('GITHUB_ACTIONS')=='true' and os.environ.get('GITHUB_REPOSITORY','').lower()=='syeshare/syeshare' and os.environ.get('RPG_ACTIONS_TOKEN'):
            fetch=actions_fetch('SYeShare',os.environ['RPG_ACTIONS_TOKEN'])
        report=synchronize(dry_run=args.dry_run,initialize=args.initialize,auto=args.auto,calendar=args.calendar or args.enable_calendar,fetch=fetch,enable_achievements=args.enable_achievements or args.preview_achievements,enable_room=args.enable_room or args.preview_room)
        if report is None:
            print("RPG pending initialization; no network or write")
        else:
            print("RPG "+("READ-ONLY PREVIEW" if args.dry_run else "updated"))
            print(encode(report).decode("utf-8"),end="")
    except urllib.error.HTTPError as exc:
        raise SystemExit(f"RPG source failed: HTTP {exc.code}; no batch published")
    except urllib.error.URLError:
        raise SystemExit("RPG source failed: network/TLS error; no batch published")
    except RecoveryError as exc:
        raise SystemExit(str(exc)) from None
    except (ValueError,KeyError,TypeError,OSError) as exc:
        # 日志中不得包含原始 API 响应或带凭据的请求头。
        raise SystemExit(f"RPG update refused ({type(exc).__name__}); inspect source/batch locally")

if __name__=="__main__":
    main()
