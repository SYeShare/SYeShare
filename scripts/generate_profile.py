#!/usr/bin/env python3
"""Render only public GitHub data; no external dependencies."""
import argparse
from collections import Counter
from pathlib import Path
import json
import os
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

API = "https://api.github.com"
NS = "{http://www.w3.org/2000/svg}"
COLORS = ["#a78bfa", "#22d3ee", "#f472b6", "#60a5fa", "#34d399", "#fbbf24", "#94a3b8"]

def download(url, token=None):
    headers = {"User-Agent": "SYeShare-profile-assets/2.0"}
    if url.startswith(API + "/"):
        headers["Accept"] = "application/vnd.github+json"
        if token:
            headers["Authorization"] = "Bearer " + token
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=25) as response:
        return response.read()

def fetch_public(owner, token=None):
    def api(path):
        return json.loads(download(API + path, token))
    name = urllib.parse.quote(owner, safe="")
    profile = api("/users/" + name)
    repos = []
    page = 1
    while True:
        batch = api(f"/users/{name}/repos?type=owner&per_page=100&page={page}")
        if not isinstance(batch, list):
            raise ValueError("Unexpected public repository response")
        repos.extend(r for r in batch if r.get("private") is False and r["owner"]["login"].lower() == owner.lower())
        if len(batch) < 100:
            break
        page += 1
    own = [r for r in repos if not r["fork"]]
    languages = Counter()
    for repo in own:
        if repo["name"].lower() == owner.lower() or repo["archived"]:
            continue
        slug = urllib.parse.quote(repo["name"], safe="")
        for lang, amount in api(f"/repos/{name}/{slug}/languages").items():
            if isinstance(amount, int) and amount > 0:
                languages[lang] += amount
    return profile, repos, own, languages

def contribution_cells(svg):
    # snk v3 用 36 进制编排活跃格的类名（c9、ca、…、cz、c10）。
    # 等级只取格子的初始填色，忽略动画关键帧和进度条。
    root = ET.fromstring(svg)
    style = "".join(n.text or "" for n in root.iter(NS + "style"))
    levels = {}
    for identifier, level in re.findall(r"\.c\.(c[0-9a-z]+)\{fill:var\(--c([1-4])\)", style):
        if identifier in levels:
            raise ValueError("Duplicate contribution intensity mapping")
        levels[identifier] = int(level)
    cells = {}
    for rect in root.iter(NS + "rect"):
        classes = rect.get("class", "").split()
        if "c" not in classes:
            continue
        x, y = int(rect.get("x")), int(rect.get("y"))
        if (x-2) % 16 or (y-2) % 16:
            raise ValueError("Unrecognized snake calendar layout")
        col, row = (x-2)//16, (y-2)//16
        if not (0 <= col < 54 and 0 <= row < 7) or (col, row) in cells:
            raise ValueError("Invalid or duplicate calendar cell")
        identifiers = [c for c in classes if c != "c"]
        if len(identifiers) > 1 or (identifiers and identifiers[0] not in levels):
            raise ValueError("Unknown contribution intensity; refusing to invent data")
        cells[col, row] = levels[identifiers[0]] if identifiers else 0
    if not 350 <= len(cells) <= 378:
        raise ValueError("Unexpected number of contribution days")
    return cells

def start(title, height):
    return [f'<svg xmlns="http://www.w3.org/2000/svg" width="900" height="{height}" viewBox="0 0 900 {height}" role="img"><title>{escape(title)}</title>',
        '<defs><linearGradient id="bg" x2="100%" y2="100%"><stop stop-color="#13182b"/><stop offset="1" stop-color="#211b38"/></linearGradient></defs>',
        f'<rect width="900" height="{height}" rx="16" fill="url(#bg)"/><rect x="8" y="8" width="884" height="{height-16}" rx="12" fill="none" stroke="#51416f"/>',
        '<g font-family="Consolas, monospace">']

def text(x, y, label, size=13, color="#c4b5fd", extra=""):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" {extra}>{escape(str(label))}</text>'

def finish(parts):
    return "\n".join(parts + ["</g></svg>", ""])

def stats(profile, repos, own, languages, cells):
    a = start("Public GitHub developer statistics and language distribution", 310)
    a += [text(30, 37, "01 / DEVELOPER STATUS", 16, "#67e8f9"),
          text(870, 37, "PUBLIC DATA ONLY", 11, extra='text-anchor="end"')]
    stats = [("Public repos", len(repos)), ("Own repos", len(own)),
             ("Stars earned*", sum(r["stargazers_count"] for r in own)),
             ("Active days**", sum(v > 0 for v in cells.values()))]
    for i, (label, value) in enumerate(stats):
        x = 30 + i*213
        a += [f'<rect x="{x}" y="54" width="201" height="72" rx="9" fill="#201f36" stroke="#4e4269"/>',
              text(x+14, 76, label, 12), text(x+14, 111, value, 28, "#f4efff", 'font-weight="bold"')]
    a += [text(30, 156, "02 / LANGUAGE MIX", 16, "#67e8f9")]
    total = sum(languages.values())
    top = languages.most_common(5)
    remaining = total - sum(n for _, n in top)
    if remaining:
        top.append(("Other", remaining))
    if total:
        x = 30.0
        for i, (lang, n) in enumerate(top):
            width = 840*n/total
            a.append(f'<rect x="{x:.3f}" y="171" width="{width:.3f}" height="15" fill="{COLORS[i]}"><title>{escape(lang)}: {n/total:.1%}</title></rect>')
            x += width
            lx = 30 + (i%3)*284
            ly = 210 + (i//3)*25
            a += [f'<rect x="{lx}" y="{ly-10}" width="10" height="10" rx="2" fill="{COLORS[i]}"/>',
                  text(lx+17, ly, f"{lang[:21]}  {n/total:.1%}", 13, "#e9e0ff")]
    else:
        a.append(text(30, 210, "No public language data available."))
    a += [text(30, 268, "* Stars on own public repos. ** Active cells in the contribution calendar.", 11),
          text(30, 287, "Languages by bytes; excludes forks, archived repos and this profile repo.", 11)]
    return finish(a)

def city(cells):
    a = start("Isometric contribution city based on contribution calendar intensity levels", 262)
    a += [text(30, 37, "03 / NEON CONTRIBUTION CITY", 16, "#67e8f9"),
          text(870, 37, "LAST ~52 WEEKS", 11, extra='text-anchor="end"')]
    tops = ["#2d2945", "#5b437c", "#8c62d3", "#b192f5", "#6ae5ea"]
    # 从后向前绘制，等距瓦片的高度对应日历活跃等级（0–4），不表示提交次数。
    for (col, row), level in sorted(cells.items(), key=lambda item: item[0][0]+item[0][1]):
        x = 105 + col*14 - row*7
        y = 99 + col*0.9 + row*7
        h = 2 + level*11
        points = lambda pts: " ".join(f"{u:.1f},{v:.1f}" for u,v in pts)
        top = [(x,y-h-3),(x+6,y-h),(x,y-h+3),(x-6,y-h)]
        left = [(x-6,y-h),(x,y-h+3),(x,y+3),(x-6,y)]
        right = [(x,y-h+3),(x+6,y-h),(x+6,y),(x,y+3)]
        a += [f'<g><title>Calendar cell · level {level}/4</title><polygon points="{points(left)}" fill="#352949"/><polygon points="{points(right)}" fill="#4c3b72"/><polygon points="{points(top)}" fill="{tops[level]}"/></g>']
    for level, color in enumerate(tops):
        x = 30 + level*28
        a += [f'<rect x="{x}" y="220" width="12" height="12" rx="2" fill="{color}"/>', text(x+15,230,level,10)]
    a += [text(195,230,"Calendar intensity (not commit count)",12), text(870,230,f"{sum(v>0 for v in cells.values())} active days",12,"#67e8f9",'text-anchor="end"')]
    return finish(a)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--owner", default="SYeShare")
    ap.add_argument("--snake", type=Path, help="Use freshly generated local snk SVG")
    ap.add_argument("--out", type=Path, default=Path("assets/generated"))
    args = ap.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9-]{1,39}", args.owner):
        ap.error("Invalid GitHub username")
    snake = args.snake.read_bytes() if args.snake else download(f"https://raw.githubusercontent.com/{args.owner}/{args.owner}/output/github-contribution-grid-snake.svg")
    cells = contribution_cells(snake)
    profile, repos, own, languages = fetch_public(args.owner, os.getenv("GITHUB_TOKEN"))
    rendered = {"developer-stats.svg": stats(profile, repos, own, languages, cells), "contribution-city.svg": city(cells)}
    for content in rendered.values():
        ET.fromstring(content)
    args.out.mkdir(parents=True, exist_ok=True)
    for name, content in rendered.items():
        (args.out / name).write_text(content, encoding="utf-8", newline="\n")
    print(f"Rendered {len(rendered)} SVGs: {len(repos)} public repos, {len(own)} own, {len(cells)} calendar cells, {sum(v>0 for v in cells.values())} active days, {len(languages)} languages")

if __name__ == "__main__":
    main()
