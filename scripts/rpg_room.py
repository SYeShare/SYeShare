"""Pure room rules; furniture history never awards or consumes experience."""
from pathlib import Path
import re
from math import isfinite
from copy import deepcopy
from datetime import date
try:
    from .rpg_config import ROOT, integer
    from .generate_rpg import read_json
    from .rpg_achievements import load_achievements, validate as validate_achievements
except ImportError:
    from rpg_config import ROOT, integer
    from generate_rpg import read_json
    from rpg_achievements import load_achievements, validate as validate_achievements

IDS = frozenset(["base-room","desk","chair","pc","lamp","plant","dual-monitor","keyboard","bookshelf","controller","lumi-companion","server-rack","workbench","pixel-pet","window","neon-lights","hologram","studio-upgrade","lab-upgrade","flame-ornament","release-trophy","star-lamp"])
# Slot identities are stable; a config edit must not silently replace unrelated furniture.
SPECIAL_SLOTS={"base-room":("scene",1),"studio-upgrade":("scene",2),"lab-upgrade":("scene",3),
               "pc":("monitor",1),"dual-monitor":("monitor",2),"lumi-companion":("companion",1),
               "server-rack":("server",1),"pixel-pet":("pet",1),"neon-lights":("neon",1),
               "flame-ornament":("flame",1),"release-trophy":("trophy",1),"star-lamp":("star",1)}
FIELDS={"id","name","level","achievement","slot","rank","anchor","footprint","z_index","resource"}

def validate(config, achievements):
    if not isinstance(config,dict) or set(config)!={"schema","version","source","furniture"}:
        raise ValueError("Invalid furniture configuration")
    if integer(config["schema"])!=1 or integer(config["version"])!=1 or not isinstance(config["source"],str) or not config["source"]:
        raise ValueError("Unsupported furniture configuration")
    if not isinstance(config["furniture"],list):
        raise ValueError("Invalid furniture list")
    rows={}
    variants=set()
    for row in config["furniture"]:
        if not isinstance(row,dict) or set(row)!=FIELDS:
            raise ValueError("Invalid furniture row")
        key=row["id"]
        if not isinstance(key,str) or key not in IDS or key in rows or row["resource"]!="pixel-room:"+key:
            raise ValueError("Unknown, duplicate or unsafe furniture resource")
        if not isinstance(row["name"],str) or not row["name"].strip():
            raise ValueError("Missing furniture name")
        if not isinstance(row["slot"],str) or not re.fullmatch(r"[a-z][a-z-]*",row["slot"]):
            raise ValueError("Invalid slot")
        rank=integer(row["rank"],1)
        if (row["slot"],rank)!=SPECIAL_SLOTS.get(key,(key,1)):
            raise ValueError("Unexpected furniture slot or variant")
        if (row["slot"],rank) in variants:
            raise ValueError("Conflicting slot rank")
        variants.add((row["slot"],rank))
        if row["level"] is not None:
            integer(row["level"],1)
        if row["achievement"] is not None and (not isinstance(row["achievement"],str) or row["achievement"] not in achievements):
            raise ValueError("Unknown achievement reference")
        if row["level"] is None and row["achievement"] is None:
            raise ValueError("Furniture needs an unlock condition")
        for field in ("anchor","footprint"):
            v=row[field]
            if not isinstance(v,list) or len(v)!=2 or any(type(n) not in (int,float) or not isfinite(n) or n<0 for n in v):
                raise ValueError("Invalid furniture geometry")
        x,y=row["anchor"]; w,d=row["footprint"]
        if w<=0 or d<=0 or x+w>10.00001 or y+d>8.00001:
            raise ValueError("Furniture outside room")
        if type(row["z_index"]) is not int or row["z_index"] not in (-1,0,2):
            raise ValueError("Invalid furniture layer")
        rows[key]=row
    if rows.keys()!=IDS:
        raise ValueError("Missing furniture resource")
    if any(rows[key]["level"]!=1 or rows[key]["achievement"] is not None for key in ("base-room","desk","chair","pc")):
        raise ValueError("Base furniture must be available at level 1")
    return rows

def load_furniture(root=ROOT):
    root=Path(root).resolve()
    for name in ("furniture","achievements"):
        path=root/f"config/rpg/{name}.json"
        if path.resolve()!=path or not path.is_file():
            raise ValueError("Missing or unsafe room config")
    return validate(read_json(root/"config/rpg/furniture.json"),validate_achievements(load_achievements(root)))

def unlock(rows,level,achievements=(),previous=()):
    integer(level,1)
    achieved=set(achievements)
    if not achieved <= {f"A{i:02}" for i in range(1,25)}:
        raise ValueError("Unknown achievement")
    result=set(previous)
    if not result <= rows.keys():
        raise ValueError("Unknown historical furniture")
    for key,row in rows.items():
        if (row["level"] is not None and level>=row["level"]) or (row["achievement"] is not None and row["achievement"] in achieved):
            result.add(key)
    return sorted(result)

def default_layout(rows,unlocked):
    if not set(unlocked)<=rows.keys():
        raise ValueError("Unknown unlocked furniture")
    slots={}
    for key in sorted(set(unlocked)):
        row=rows[key]
        old=slots.get(row["slot"])
        if old is None or row["rank"]>rows[old]["rank"]:
            slots[row["slot"]]=key
    return slots

def achievement_ids(state):
    return {row["id"] for row in state["achievements"] if row["unlocked_on"] is not None}

def validate_history(history, observed_on, rows):
    if not isinstance(history,dict) or not history.keys()<=rows.keys():
        raise ValueError("Invalid furniture history")
    observed=date.fromisoformat(observed_on)
    for value in history.values():
        if not isinstance(value,str) or date.fromisoformat(value).isoformat()!=value or value>observed.isoformat():
            raise ValueError("Invalid furniture unlock date")

def split_history(ledger,rows):
    base=deepcopy(ledger)
    history=base["furniture"]
    if history:
        validate_history(history,base["observed_on"],rows)
    elif history!={}:
        raise ValueError("Invalid furniture history")
    base["furniture"]={}
    return base,history

def attach_history(ledger,state,history,rows):
    validate_history(history,state["as_of"],rows)
    keys=unlock(rows,state["level"],achievement_ids(state),history)
    ledger["furniture"]={key:history.get(key,state["as_of"]) for key in keys}
    state["unlocked_furniture"]=keys
    return ledger,state

def validate_summary(state,rows):
    keys=state["unlocked_furniture"]
    if not isinstance(keys,list) or any(not isinstance(key,str) or key not in rows for key in keys) or keys!=sorted(set(keys)):
        raise ValueError("Invalid furniture summary")
    if keys and not set(unlock(rows,state["level"],achievement_ids(state)))<=set(keys):
        raise ValueError("Eligible furniture missing")

def validate_batch(ledger,state,rows):
    base,history=split_history(ledger,rows)
    validate_summary(state,rows)
    if not history or sorted(history)!=state["unlocked_furniture"]:
        raise ValueError("Furniture history mismatch")
    return base
