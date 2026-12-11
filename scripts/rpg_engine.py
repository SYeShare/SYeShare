"""Pure RPG calculation. The caller owns I/O, source approval and publication."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import re
try:
    from .rpg_config import validate_rules, validate_skills
    from .rpg_sources import iso_day, nonnegative, window
except ImportError:
    from rpg_config import validate_rules, validate_skills
    from rpg_sources import iso_day, nonnegative, window

SCHEMA = 1
EVENT_PATTERNS = {
    "day": r"day:(\d{4}-\d{2}-\d{2})",
    "repo": r"repo:([1-9]\d*)",
    "release": r"release:([1-9]\d*):([1-9]\d*)",
    "star_first": r"star:first:([1-9]\d*)",
    "streak_7": r"streak:7",
    "streak_30": r"streak:30",
}
LEDGER_FIELDS = {"schema","owner","rules_version","tracking_start","calendar_end",
                 "coverage_gaps","observed_on","events","achievements","furniture","longest_streak"}

def new_ledger(rules):
    """Explicit initialization only. No implicit reset on missing/corrupt files."""
    validate_rules(rules)
    return {"schema":SCHEMA,"owner":rules["owner"],"rules_version":rules["rules_version"],
            "tracking_start":None,"calendar_end":None,"coverage_gaps":[],"observed_on":None,
            "events":{},"achievements":{},"furniture":{},"longest_streak":0}

def streaks(active):
    best=run=0
    previous=None
    for day in sorted(set(active)):
        run=run+1 if previous is not None and (day-previous).days==1 else 1
        best=max(best,run)
        previous=day
    return best

def event_days(ledger):
    return {iso_day(key[4:]) for key in ledger["events"] if key.startswith("day:")}

def validate_ledger(ledger,rules):
    validate_rules(rules)
    if not isinstance(ledger,dict) or set(ledger)!=LEDGER_FIELDS:
        raise ValueError("Invalid ledger fields")
    if nonnegative(ledger["schema"],1)!=SCHEMA or ledger["owner"]!=rules["owner"]:
        raise ValueError("Unsupported ledger schema or owner")
    version=nonnegative(ledger["rules_version"],1)
    if version!=rules["rules_version"]:
        raise ValueError("Rule version mismatch; explicit migration required")
    observed=iso_day(ledger["observed_on"]) if ledger["observed_on"] is not None else None
    start=iso_day(ledger["tracking_start"]) if ledger["tracking_start"] is not None else None
    end=iso_day(ledger["calendar_end"]) if ledger["calendar_end"] is not None else None
    if (start is None)!=(end is None) or (start is not None and (observed is None or not start<=end<observed)):
        raise ValueError("Invalid tracked calendar range")
    gaps=ledger["coverage_gaps"]
    if not isinstance(gaps,list):
        raise ValueError("Invalid coverage gaps")
    previous=None
    for gap in gaps:
        if not isinstance(gap,dict) or set(gap)!={"from","to"}:
            raise ValueError("Invalid coverage gap")
        a,b=iso_day(gap["from"]),iso_day(gap["to"])
        if start is None or not start<=a<=b<end or (previous is not None and a<=previous):
            raise ValueError("Invalid gap bounds")
        previous=b
    if not isinstance(ledger["events"],dict):
        raise ValueError("Invalid event map")
    for key,event in ledger["events"].items():
        if not isinstance(key,str) or not isinstance(event,dict) or set(event)!={"kind","xp","observed_on"}:
            raise ValueError("Invalid event fields")
        kind=event["kind"]
        if not isinstance(kind,str) or kind not in EVENT_PATTERNS or not re.fullmatch(EVENT_PATTERNS[kind],key):
            raise ValueError("Invalid event ID or type")
        nonnegative(event["xp"])
        seen=iso_day(event["observed_on"])
        if observed is None or seen>observed:
            raise ValueError("Invalid event observation date")
        if kind=="day":
            day=iso_day(key[4:])
            if start is None or not start<=day<=end or day>=seen:
                raise ValueError("Unverified activity date")
        if kind in {"release","star_first"}:
            rid=key.split(":")[1 if kind=="release" else 2]
            if f"repo:{rid}" not in ledger["events"]:
                raise ValueError("Missing repository event")
    # Future stages extend the schema deliberately, not by accepting unknown rewards.
    if ledger["achievements"]!={} or ledger["furniture"]!={}:
        raise ValueError("Achievement/furniture data requires a later engine")
    longest=nonnegative(ledger["longest_streak"])
    if longest!=streaks(event_days(ledger)):
        raise ValueError("Invalid stored longest streak")
    for threshold in (7,30):
        if (f"streak:{threshold}" in ledger["events"])!=(longest>=threshold):
            raise ValueError("Streak reward inconsistent with history")
    if observed is None and (ledger["events"] or start is not None or gaps):
        raise ValueError("Uninitialized ledger has history")

def migrate_ledger(ledger,old_rules,new_rules):
    """Explicit forward migration of rule v1 schema; historical XP is unchanged."""
    validate_ledger(ledger,old_rules)
    validate_rules(new_rules)
    if new_rules["owner"]!=old_rules["owner"] or new_rules["rules_version"]<=old_rules["rules_version"]:
        raise ValueError("Migration must advance rules for the same owner")
    result=deepcopy(ledger)
    result["rules_version"]=new_rules["rules_version"]
    validate_ledger(result,new_rules)
    return result

def normalize_snapshot(snapshot,rules):
    if not isinstance(snapshot,dict) or snapshot.get("schema")!=1 or type(snapshot.get("schema")) is not int or snapshot.get("owner")!=rules["owner"]:
        raise ValueError("Invalid snapshot schema or owner")
    observed=iso_day(snapshot["observed_on"])
    cal=snapshot["calendar"]
    start,end=window(observed)
    if cal["source"]!="github-public-calendar-html" or iso_day(cal["from"])!=start or iso_day(cal["to"])!=end:
        raise ValueError("Invalid calendar source/window")
    if cal["status"]=="complete":
        if nonnegative(cal["coverage"])!=365 or not isinstance(cal["active_dates"],list):
            raise ValueError("Incomplete calendar")
        active={iso_day(d) for d in cal["active_dates"]}
        if len(active)!=len(cal["active_dates"]) or any(not start<=d<=end for d in active):
            raise ValueError("Invalid or duplicate activity dates")
    elif cal["status"]=="unknown" and cal["active_dates"] is None and cal["coverage"] is None:
        active=None
    else:
        raise ValueError("Unsupported calendar status")
    projects=snapshot["projects"]
    if projects["status"]!="complete" or not isinstance(projects["repos"],list) or not isinstance(projects["releases"],list):
        raise ValueError("Incomplete project source")
    repos,names={},{}
    for row in projects["repos"]:
        rid=nonnegative(row["id"],1)
        name=row["name"]
        if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}",name) or name in {".",".."} or name.lower()==rules["owner"].lower():
            raise ValueError("Invalid eligible project name")
        stars=nonnegative(row["stars"])
        if type(row["archived"]) is not bool:
            raise ValueError("Invalid archived flag")
        clean={"id":rid,"name":name,"stars":stars,"archived":row["archived"]}
        if (rid in repos and repos[rid]!=clean) or (name.lower() in names and names[name.lower()]!=rid):
            raise ValueError("Conflicting project identity")
        repos[rid]=clean
        names[name.lower()]=rid
    releases={}
    for row in projects["releases"]:
        rid,rel=nonnegative(row["repo_id"],1),nonnegative(row["id"],1)
        if rid not in repos:
            raise ValueError("Release outside eligible projects")
        # Normalized source already verifies a timezone-aware publication timestamp.
        published=datetime.fromisoformat(row["published_at"])
        if published.tzinfo is None or published.date()>observed:
            raise ValueError("Invalid release observation")
        key=(rid,rel)
        if key in releases and releases[key]!=published:
            raise ValueError("Conflicting release identity")
        releases[key]=published
    if nonnegative(projects["stars"])!=sum(r["stars"] for r in repos.values()):
        raise ValueError("Project star aggregate mismatch")
    return observed,start,end,active,repos,releases

def level_stats(total,rules):
    nonnegative(total)
    unit=rules["xp_per_level"]
    level=total//unit+1
    title=next(row["title"] for row in reversed(rules["titles"]) if row["level"]<=level)
    return {"total_xp":total,"level":level,"level_xp":total%unit,
            "next_level_xp":unit-total%unit,"xp_per_level":unit,"title":title}

def display_state(state,today=None):
    """Age a view without altering the saved last-known-good snapshot."""
    today=today or datetime.now(timezone.utc).date()
    result=deepcopy(state)
    observed=iso_day(result["as_of"])
    if observed>today:
        raise ValueError("Display snapshot is from the future")
    result["data_status"]="stale" if observed<today else "current"
    if observed<today:
        if result["coverage"]["status"]=="complete":
            result["coverage"]["status"]="stale"
        result["current_streak"]=None
    return result

def update(ledger,snapshot,rules,skills):
    """Return a new ledger and allowlisted display snapshot, without mutating inputs."""
    validate_ledger(ledger,rules)
    validate_skills(skills,rules["owner"])
    observed,start,end,active,repos,releases=normalize_snapshot(snapshot,rules)
    if ledger["observed_on"] is not None and observed<iso_day(ledger["observed_on"]):
        raise ValueError("Source snapshot is older than ledger")
    result=deepcopy(ledger)
    result["observed_on"]=observed.isoformat()
    events=result["events"]
    def award(key,kind):
        if key not in events:
            events[key]={"kind":kind,"xp":rules["rewards"][kind],"observed_on":observed.isoformat()}
    for rid,row in sorted(repos.items()):
        award(f"repo:{rid}","repo")
        if row["stars"]>0:
            award(f"star:first:{rid}","star_first")
    for rid,rel in sorted(releases):
        award(f"release:{rid}:{rel}","release")
    current=None
    if active is None:
        if result["calendar_end"] is not None:
            raise ValueError("Previously enabled calendar is unavailable; retain last batch")
    else:
        if result["tracking_start"] is None:
            result["tracking_start"]=start.isoformat()
        if result["calendar_end"] is not None:
            prev=iso_day(result["calendar_end"])
            if start>prev+timedelta(days=1):
                result["coverage_gaps"].append({"from":(prev+timedelta(days=1)).isoformat(),"to":(start-timedelta(days=1)).isoformat()})
        result["calendar_end"]=end.isoformat()
        floor=iso_day(result["tracking_start"])
        for day in sorted(active):
            if day>=floor:
                award("day:"+day.isoformat(),"day")
        historical=event_days(result)
        result["longest_streak"]=streaks(historical)
        for threshold in (7,30):
            if result["longest_streak"]>=threshold:
                award(f"streak:{threshold}",f"streak_{threshold}")
        # Current streak uses the latest complete window, not historical rewards
        # for dates whose visibility has changed. Only extend beyond the window
        # using previously observed contiguous dates.
        current=0
        day=end
        while day>=floor and (day in active if day>=start else day in historical):
            current+=1
            day-=timedelta(days=1)
    validate_ledger(result,rules)
    eligible={row["name"].lower():row["name"] for row in repos.values() if not row["archived"]}
    public_skills=[]
    for row in skills["skills"]:
        evidence=sorted({eligible[name.lower()] for name in row["evidence"] if name.lower() in eligible}) if row["confirmed"] else []
        public_skills.append({"id":row["id"],"label":row["label"],"confirmed":bool(evidence),"evidence":evidence})
    known=result["tracking_start"] is not None
    state={"schema":SCHEMA,"rules_version":result["rules_version"],"owner":rules["owner"],
           "as_of":observed.isoformat(),"tracking_start":result["tracking_start"],
           "coverage":{"status":"complete" if known else "unknown","calendar_end":result["calendar_end"],
                       "window_days":365 if known else None,"gap_count":len(result["coverage_gaps"])},
           **level_stats(sum(event["xp"] for event in events.values()),rules),
           "active_days":len(event_days(result)) if known else None,"current_streak":current,
           "longest_streak":result["longest_streak"] if known else None,
           "public_projects":len(repos),"public_stars":sum(row["stars"] for row in repos.values()),
           "formal_releases":len(releases),"skills":public_skills,"achievements":[],"unlocked_furniture":[]}
    return result,state
