"""同步人工精选的公开作品集，本地使用匿名请求。"""
import argparse
import json
import os
import re
import urllib.request
import urllib.error
from pathlib import Path
if __package__:
    from .rpg_sources import API, NoRedirect
else:
    from rpg_sources import API, NoRedirect

ROOT = Path(__file__).resolve().parents[1]
OWNER = "SYeShare"
CATEGORIES = {"desktop": "桌面工具", "web": "Web 应用", "learning": "学习与实验"}
NAME = re.compile(r"[A-Za-z0-9_.-]{1,100}\Z")
IMAGE = re.compile(r"assets/projects/[A-Za-z0-9_-]+/[A-Za-z0-9_-]+\.(?:png|jpg|jpeg|webp)\Z", re.I)

def config(root=ROOT):
    rows = json.loads((root / "site/project-catalog.json").read_text(encoding="utf-8"))
    seen = set()
    for row in rows:
        name = row["repo"]
        if not NAME.fullmatch(name) or name in {".", ".."} or name.lower() in seen:
            raise ValueError("Invalid or duplicate project name")
        seen.add(name.lower())
        if row["category"] not in CATEGORIES:
            raise ValueError("Invalid category")
        for shot in row.get("screenshots", []):
            path = shot["path"]
            if not IMAGE.fullmatch(path) or path.split("/")[2].lower() != name.lower():
                raise ValueError("Screenshot must be a curated raster image in its project directory")
    return rows

def portfolio_fetch(rows):
    # 本地始终匿名。仅本仓库日更步骤显式传入临时令牌，避免共享匿名配额耗尽。
    headers = {"User-Agent": "SYeShare-public-portfolio", "Accept": "application/vnd.github+json"}
    if (os.environ.get("GITHUB_ACTIONS") == "true"
            and os.environ.get("GITHUB_REPOSITORY", "").lower() == f"{OWNER}/{OWNER}".lower()
            and os.environ.get("PROJECTS_ACTIONS_TOKEN")):
        headers["Authorization"] = "Bearer " + os.environ["PROJECTS_ACTIONS_TOKEN"]
    opener = urllib.request.build_opener(NoRedirect())
    allowed = {f"/repos/{OWNER}/{row['repo']}{suffix}" for row in rows
               for suffix in ("", "/languages", "/releases?per_page=5")}

    def request(path):
        if path not in allowed:
            raise ValueError("Unexpected portfolio API route")
        req = urllib.request.Request(API + path, headers=headers)
        try:
            with opener.open(req, timeout=20) as response:
                data = json.load(response)
                if data is None:
                    raise ValueError("Empty portfolio API response")
                return data
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            raise

    return request

def collect(rows, fetch=None):
    if fetch is None:
        fetch = portfolio_fetch(rows)
    projects = []
    for row in rows:
        base = f"/repos/{OWNER}/{row['repo']}"
        repo = fetch(base)
        if repo is None:
            continue
        if (not isinstance(repo, dict) or type(repo.get("private")) is not bool
                or type(repo.get("fork")) is not bool or not isinstance(repo.get("visibility"), str)):
            raise ValueError("Invalid portfolio repository metadata")
        if repo["private"] or repo["visibility"] != "public" or repo["fork"]:
            continue
        if (repo["owner"]["login"].lower() != OWNER.lower()
                or repo["name"].lower() != row["repo"].lower()):
            continue
        languages = fetch(base + "/languages")
        if languages is None:
            continue
        releases = fetch(base + "/releases?per_page=5")
        if releases is None:
            continue
        if not isinstance(languages, dict) or not isinstance(releases, list):
            raise ValueError("Unexpected public API response")
        projects.append({
            "repo": row["repo"],
            "language": repo.get("language") or "",
            "languages": [k for k, v in sorted(languages.items(), key=lambda kv: (-kv[1], kv[0])) if isinstance(v,int) and v > 0],
            "stars": int(repo["stargazers_count"]),
            "forks": int(repo["forks_count"]),
            "updated": (repo.get("pushed_at") or "")[:10],
            "archived": bool(repo.get("archived")),
            "releases": [{"tag": r["tag_name"], "name": r.get("name") or r["tag_name"], "date": (r.get("published_at") or "")[:10], "prerelease": bool(r.get("prerelease"))} for r in releases if not r.get("draft") and r.get("published_at") and r.get("tag_name")]
        })
    return {"schema": 1, "projects": projects}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    snapshot = collect(config())
    target = ROOT / "assets/generated/projects.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix(".json.tmp")
    temp.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    temp.replace(target)
    print(f"Synced {len(snapshot['projects'])} curated public projects")

if __name__ == "__main__":
    main()
