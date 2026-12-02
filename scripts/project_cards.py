"""Render curated project cards at build time; no runtime network access."""
import json
from html import escape
from urllib.parse import quote
from pathlib import Path
try:
    from .sync_projects import config, OWNER, CATEGORIES
except ImportError:
    from sync_projects import config, OWNER, CATEGORIES

def render(root):
    root = Path(root)
    raw = json.loads((root / "assets/generated/projects.json").read_text(encoding="utf-8"))
    if raw.get("schema") != 1:
        raise ValueError("Unsupported project snapshot schema")
    snapshot = {r["repo"]: r for r in raw["projects"]}
    cards, media = [], {}
    for row in config(root):
        item = snapshot.get(row["repo"])
        if not item:
            continue
        category = row["category"]
        name = escape(row["title"])
        desc = escape(row["summary"])
        url = f"https://github.com/{OWNER}/{quote(row['repo'], safe='')}"
        langs = item["languages"]
        tags = "".join(f"<span>{escape(x)}</span>" for x in langs[:5])
        all_tags = "".join(f"<span>{escape(x)}</span>" for x in langs) or "<span>未识别语言</span>"
        updated = escape(item["updated"] or "未记录")
        releases = []
        for r in item["releases"]:
            rel_url = url + "/releases/tag/" + quote(r["tag"], safe="")
            label = " · 预发布" if r["prerelease"] else ""
            releases.append(f'<li><a href="{escape(rel_url, quote=True)}">{escape(r["name"])}</a> <span>{escape(r["date"])}{label}</span></li>')
        version_html = "<ul>" + "".join(releases) + "</ul>" if releases else '<p>暂无公开 GitHub Release，不能据此推断实际软件版本。<a href="' + url + '/tags">查看 Git 标签 ↗</a></p>'
        shots = []
        for shot in row.get("screenshots", []):
            path = shot["path"]
            local = root / path
            if not local.is_file() or local.is_symlink() or not local.resolve().is_relative_to(root.resolve()):
                raise ValueError("Missing or unsafe approved screenshot: " + path)
            media[path] = path
            cap = escape(shot["caption"])
            shots.append(f'<figure><img src="./{escape(path, quote=True)}" alt="{cap}" loading="lazy"><figcaption>{cap}</figcaption></figure>')
        gallery = '<div class="project-gallery">' + "".join(shots) + '</div>' if shots else '<p class="project-no-shot">暂无已审核的公开软件截图。</p>'
        stars = max(0, int(item["stars"]))
        forks = max(0, int(item["forks"]))
        searchable = escape(" ".join([row["repo"],row["title"],row["summary"],CATEGORIES[category],*langs]).casefold(),quote=True)
        card = f'''<article class="panel project" data-project data-category="{category}" data-search="{searchable}" data-name="{escape(row['repo'],quote=True)}" data-stars="{stars}" data-updated="{updated}">
<span class="project-number">{escape(CATEGORIES[category])}</span><div class="project-icon" aria-hidden="true">{"⌘" if category=="desktop" else "⌨" if category=="web" else "◇"}</div>
<h3>{name}</h3><p>{desc}</p><div class="tags">{tags}</div>
<div class="project-meta"><span>★ {stars} Star</span><span>{forks} Fork</span><span>更新 {updated}</span>{'<span>已归档</span>' if item["archived"] else ''}</div>
<details class="project-detail"><summary>项目详情</summary><h4>技术栈（GitHub 语言识别）</h4><div class="tags">{all_tags}</div><h4>公开版本记录</h4>{version_html}<h4>软件截图</h4>{gallery}</details>
<a href="{url}">查看 GitHub 仓库 ↗</a></article>'''
        cards.append(card)
    return "\n".join(cards), media
