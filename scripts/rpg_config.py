"""Load versioned RPG rules; no network or ledger writes."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REWARDS = {"day", "repo", "release", "star_first", "streak_7", "streak_30"}
SKILLS = {"cpp", "qt", "python", "vision", "ai", "web"}

def integer(value, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError("Invalid integer in RPG configuration")
    return value

def load_config(root=ROOT):
    base = Path(root) / "config/rpg"
    rules = json.loads((base / "rules.json").read_text(encoding="utf-8"))
    skills = json.loads((base / "skills.json").read_text(encoding="utf-8"))
    validate_rules(rules)
    validate_skills(skills, rules["owner"])
    return rules, skills

def validate_rules(rules):
    if integer(rules["schema"], 1) != 1:
        raise ValueError("Unsupported RPG rules schema")
    integer(rules["rules_version"], 1)
    if not isinstance(rules["owner"], str) or not re.fullmatch(r"[A-Za-z0-9-]{1,39}", rules["owner"]):
        raise ValueError("Invalid owner")
    if integer(rules["backfill_days"], 1) != 365:
        raise ValueError("Rule v1 requires a 365-day window")
    if integer(rules["xp_per_level"], 1) != 100:
        raise ValueError("Schema v1 requires 100 XP per level")
    if set(rules["rewards"]) != REWARDS:
        raise ValueError("Unexpected reward IDs")
    for value in rules["rewards"].values():
        integer(value)
    levels = [integer(row["level"], 1) for row in rules["titles"]]
    if not levels or levels[0] != 1 or levels != sorted(set(levels)):
        raise ValueError("Title levels must be unique and increasing from 1")
    for row in rules["titles"]:
        if not isinstance(row["title"], str) or not row["title"].strip():
            raise ValueError("Invalid title")

def validate_skills(config, owner):
    if integer(config["schema"], 1) != 1:
        raise ValueError("Unsupported skill schema")
    rows = config["skills"]
    ids = [row["id"] for row in rows]
    if set(ids) != SKILLS or len(ids) != len(SKILLS):
        raise ValueError("Invalid or duplicate skill IDs")
    for row in rows:
        if type(row["confirmed"]) is not bool or not isinstance(row["label"], str) or not row["label"].strip():
            raise ValueError("Invalid skill")
        evidence = row["evidence"]
        if not isinstance(evidence, list) or any(not isinstance(repo,str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}",repo) or repo in {".",".."} for repo in evidence):
            raise ValueError("Skill evidence must use curated repository names")
        if len({repo.lower() for repo in evidence}) != len(evidence):
            raise ValueError("Duplicate skill evidence")
        if row["confirmed"] and not evidence:
            raise ValueError("Confirmed skill requires reviewed evidence")
