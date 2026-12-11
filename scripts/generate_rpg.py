"""Offline RPG batch preview. No real ledger writes in B09-B20."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import os
import tempfile
try:
    from .rpg_config import ROOT, load_config
    from .rpg_engine import new_ledger, update, validate_ledger
except ImportError:
    from rpg_config import ROOT, load_config
    from rpg_engine import new_ledger, update, validate_ledger

LEDGER="ledger.json"
STATE="rpg-state.json"

def encode(value):
    return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode("utf-8")

def read_json(path):
    # Do not silently let a duplicate JSON object key overwrite an event.
    def unique(pairs):
        result={}
        for key,value in pairs:
            if key in result:
                raise ValueError("Duplicate JSON key")
            result[key]=value
        return result
    return json.loads(Path(path).read_text(encoding="utf-8"),object_pairs_hook=unique)

def digest(value):
    return hashlib.sha256(encode(value)).hexdigest()

def safe_output(out,root=ROOT):
    """All synthetic outputs must remain under the ignored .build/rpg-preview."""
    base=Path(root).resolve()/".build"/"rpg-preview"
    out=Path(out).absolute()
    if base.resolve()!=base or out.resolve()!=out or not out.is_relative_to(base):
        raise ValueError("Offline output must be inside .build/rpg-preview without links")
    return out

def load_batch(out,rules,initialize=False):
    paths=[out/LEDGER,out/STATE]
    if any(p.is_symlink() for p in paths):
        raise ValueError("Linked preview file")
    present=[p.exists() for p in paths]
    if not any(present) and initialize:
        return new_ledger(rules)
    if not all(present) or initialize:
        raise ValueError("Missing/inconsistent preview batch or already initialized")
    ledger,state=map(read_json,paths)
    validate_ledger(ledger,rules)
    if state.get("preview")!="synthetic" or state.get("ledger_sha256")!=digest(ledger) or state.get("total_xp")!=sum(e["xp"] for e in ledger["events"].values()):
        raise ValueError("Preview batch mismatch")
    return ledger

def commit_batch(out,ledger,state,replace=os.replace):
    """Stage both files first, restore old bytes if a normal replace fails.
    Abrupt process/OS failure can leave a mismatched pair; load_batch refuses it.
    The preview is single-writer, not a database transaction.
    """
    out.mkdir(parents=True,exist_ok=True)
    targets=[out/LEDGER,out/STATE]
    before=[p.read_bytes() if p.exists() else None for p in targets]
    payloads=[encode(ledger),encode(state)]
    with tempfile.TemporaryDirectory(prefix=".rpg-",dir=out) as temp:
        staging=Path(temp)
        for i,payload in enumerate(payloads):
            (staging/str(i)).write_bytes(payload)
            if before[i] is not None:
                (staging/f"old-{i}").write_bytes(before[i])
        changed=[]
        try:
            for i,target in enumerate(targets):
                if before[i]!=payloads[i]:
                    replace(staging/str(i),target)
                    changed.append(i)
        except Exception:
            for i in reversed(changed):
                if before[i] is None:
                    targets[i].unlink()
                else:
                    os.replace(staging/f"old-{i}",targets[i])
            raise

def preview(fixture,out,initialize=False,dry_run=False,root=ROOT,replace=os.replace):
    rules,skills=load_config(root)
    out=safe_output(out,root)
    fixture=Path(fixture)
    # Fixtures explicitly identify themselves; actual adapter responses are rejected.
    wrapper=read_json(fixture)
    if set(wrapper)!={"synthetic","snapshot"} or wrapper["synthetic"] is not True:
        raise ValueError("Only explicitly synthetic offline fixtures are accepted")
    ledger=load_batch(out,rules,initialize)
    next_ledger,state=update(ledger,wrapper["snapshot"],rules,skills)
    state={**state,"preview":"synthetic","ledger_sha256":digest(next_ledger)}
    if not dry_run:
        commit_batch(out,next_ledger,state,replace)
    return state

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline-fixture",type=Path,required=True)
    parser.add_argument("--out",type=Path,default=ROOT/".build/rpg-preview")
    parser.add_argument("--initialize",action="store_true",help="Explicitly create an empty preview ledger")
    parser.add_argument("--dry-run",action="store_true",help="Calculate only; write nothing")
    args=parser.parse_args()
    state=preview(args.offline_fixture,args.out,args.initialize,args.dry_run)
    print(f"SYNTHETIC PREVIEW: Lv.{state['level']}, XP {state['total_xp']}; {'dry run' if args.dry_run else 'offline batch written'}")

if __name__=="__main__":
    main()
