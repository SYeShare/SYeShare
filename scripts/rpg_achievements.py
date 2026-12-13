"""成就阶段的离线计算入口。仅在内存中处理账本副本，不接入正式同步。"""
from copy import deepcopy

try:
    from .generate_rpg import read_json
    from .rpg_config import ROOT, integer, load_config
    from .rpg_engine import level_stats, new_ledger, update
    from .rpg_sources import iso_day
except ImportError:
    from generate_rpg import read_json
    from rpg_config import ROOT, integer, load_config
    from rpg_engine import level_stats, new_ledger, update
    from rpg_sources import iso_day

# 固定 ID 的含义，配置只能依赖基础指标或最终等级。
GROUPS = (
    ("活跃", "active_days", 4), ("活跃", "longest_streak", 2),
    ("项目", "repos", 4), ("项目", "starred", 1), ("项目", "public_stars", 2),
    ("开发", "releases", 3), ("开发", "skills", 2), ("成长", "level", 6),
)
SLOTS = [(category, metric) for category, metric, count in GROUPS for _ in range(count)]
FIELDS = {"id", "name", "category", "description", "metric", "threshold", "xp", "rarity", "icon"}
PREFIX = "achievement:"


def load_achievements(root=ROOT):
    return read_json(root / "config/rpg/achievements.json")


def validate(config):
    if (not isinstance(config, dict) or set(config) != {"schema", "version", "achievements"}
            or integer(config["schema"]) != 1 or integer(config["version"], 1) != 1):
        raise ValueError("Unsupported achievement config")
    rows = config["achievements"]
    if not isinstance(rows, list) or len(rows) != len(SLOTS):
        raise ValueError("Expected 24 achievements")
    by_id = {}
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or set(row) != FIELDS:
            raise ValueError("Invalid achievement fields")
        for field in FIELDS - {"xp", "threshold"}:
            if not isinstance(row[field], str) or not row[field].strip():
                raise ValueError("Invalid achievement text")
        key = row["id"]
        metric = row["metric"]
        threshold = integer(row["threshold"], 1)
        xp = integer(row["xp"])
        if (key in by_id or (metric, threshold) in seen
                or row["icon"] != "badge-" + key.lower()
                or row["rarity"] not in {"普通", "稀有", "史诗", "传说"}):
            raise ValueError("Duplicate or invalid achievement")
        if metric in {"level", "longest_streak"}:
            if xp:
                raise ValueError("Level and streak must not award XP")
        elif not 30 <= xp <= 100:
            raise ValueError("Invalid achievement XP")
        by_id[key] = row
        seen.add((metric, threshold))
    for index, slot in enumerate(SLOTS, 1):
        row = by_id.get(f"A{index:02}")
        if not row or (row["category"], row["metric"]) != slot:
            raise ValueError("Invalid achievement dependency")
        if index in (5, 6, 11) and row["threshold"] != {5: 7, 6: 30, 11: 1}[index]:
            raise ValueError("Invalid shared event threshold")
    return dict(sorted(by_id.items()))


def split_history(ledger, rows):
    """拆出成就事件供基础引擎校验，避免把成就经验再次计入基础经验。"""
    base = deepcopy(ledger)
    unlocked = base["achievements"]
    if not isinstance(unlocked, dict) or not unlocked.keys() <= rows.keys():
        raise ValueError("Unknown achievement history")
    base["achievements"] = {}
    rewards = {}
    for key, day in unlocked.items():
        if iso_day(day) > iso_day(base["observed_on"]):
            raise ValueError("Future achievement")
        if not rows[key]["xp"]:
            continue
        event = base["events"].pop(PREFIX + key, None)
        if (not isinstance(event, dict) or set(event) != {"kind", "observed_on", "xp"}
                or event["kind"] != "achievement" or event["observed_on"] != day
                or not 30 <= integer(event["xp"]) <= 100):
            raise ValueError("Invalid achievement reward history")
        rewards[PREFIX + key] = event
    # 孤立的奖励事件会被基础引擎的事件白名单拒绝。
    return base, unlocked, rewards


def progress(value, threshold):
    return None if value is None else min(integer(value), threshold)


def eligible(row, value):
    return progress(value, row["threshold"]) == row["threshold"]


def update_preview(ledger, snapshot, rules, skills, config):
    rows = validate(config)
    base, unlocked, rewards = split_history(ledger, rows)
    result, state = update(base, snapshot, rules, skills)
    day = state["as_of"]
    kinds = [event["kind"] for event in result["events"].values()]
    metrics = {key: state[key] for key in ("active_days", "longest_streak", "public_stars")}
    metrics.update(repos=kinds.count("repo"), releases=kinds.count("release"),
                   starred=kinds.count("star_first"),
                   skills=sum(1 for s in state["skills"] if s["confirmed"] and s["evidence"]))

    def unlock(key, row):
        value = metrics[row["metric"]]
        if key in unlocked or not eligible(row, value):
            return
        unlocked[key] = day
        if row["xp"]:
            rewards[PREFIX + key] = {"kind": "achievement", "xp": row["xp"], "observed_on": day}

    for key, row in rows.items():
        if row["metric"] != "level":
            unlock(key, row)
    result["events"].update(rewards)
    state.update(level_stats(sum(e["xp"] for e in result["events"].values()), rules))
    metrics["level"] = state["level"]
    for key, row in rows.items():
        if row["metric"] == "level":
            unlock(key, row)
        target = row["threshold"]
        state["achievements"].append({
            **row, "unlocked_on": unlocked.get(key),
            "progress": target if key in unlocked else progress(metrics[row["metric"]], target),
            "xp": rewards.get(PREFIX + key, row)["xp"],
        })
    result["achievements"] = dict(sorted(unlocked.items()))
    return result, state


if __name__ == "__main__":
    rules, skills = load_config()
    fixture = read_json(ROOT / "tests/fixtures/rpg_synthetic.json")
    if fixture.get("synthetic") is not True:
        raise SystemExit("Expected synthetic fixture")
    ledger, state = update_preview(new_ledger(rules), fixture["snapshot"], rules, skills, load_achievements())
    print("SYNTHETIC PREVIEW", state["total_xp"], "XP / Lv.", state["level"])
    print("Unlocked:", *ledger["achievements"])
