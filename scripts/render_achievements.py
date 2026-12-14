"""Original vector badges and isolated achievement wall preview."""
from html import escape

try:
    from .rpg_achievements import load_achievements, update_preview
    from .rpg_config import load_config
    from .rpg_engine import new_ledger
    from .generate_rpg import read_json
    from .render_rpg import render_html, source_path, THEMES
except ImportError:
    from rpg_achievements import load_achievements, update_preview
    from rpg_config import load_config
    from rpg_engine import new_ledger
    from generate_rpg import read_json
    from render_rpg import render_html, source_path, THEMES

# Original 32x32 line-art symbols; all geometry is local and deterministic.
MOTIFS = (
    "M16 4v24M4 16h24M8 8l16 16M24 8L8 24",
    "M5 23l7-8 5 4 10-12M20 7h7v7",
    "M6 26V6h20v20zM10 12h12M10 17h12M10 22h7",
    "M16 4l4 8 9 1-6 7 1 9-8-4-8 4 1-9-6-7 9-1z",
    "M18 3c0 8-10 9-10 18a8 8 0 0016 0c0-5-3-8-6-11 1 6-5 8-5 12",
    "M16 3c6 7 12 12 12 19a12 12 0 01-24 0c0-7 6-12 12-19zM16 14l5 9-5 5-5-5z",
    "M4 9h10l3 4h11v14H4zM4 9V5h10l3 4h10",
    "M5 12l11-7 11 7-11 7zM5 12v12l11 6 11-6V12M16 19v11",
    "M4 8h24v18H4zM10 8V4h12v4M4 17h24M13 15h6v4h-6z",
    "M5 5h22v7H5zM5 14h22v7H5zM5 23h22v5H5zM9 8h2M9 17h2M9 25h2",
    "M16 4l3 8 9 1-7 6 2 9-7-5-7 5 2-9-7-6 9-1z",
    "M16 5l3 6 7 1-5 5 1 7-6-3-6 3 1-7-5-5 7-1zM5 5h4M7 3v4M24 26h5M27 24v5",
    "M16 3l4 9 10 4-10 4-4 9-4-9-10-4 10-4zM16 9v14M9 16h14",
    "M5 19L19 5h8v8L13 27 5 19zM22 10h1",
    "M8 9a12 12 0 112 16M8 4v9h9M16 11v6l5 3",
    "M8 5h16v8c0 6-4 9-8 9s-8-3-8-9zM8 8H4v6l6 4M24 8h4v6l-6 4M16 22v5M9 28h14",
    "M12 5L4 16l8 11M20 5l8 11-8 11M18 7l-4 18",
    "M5 5h10v10H5zM17 5h10v10H17zM5 17h10v10H5zM17 17h10v10H17z",
    "M5 24l11-18 11 18zM10 24h12M16 13v5",
    "M6 16l10-11 10 11-10 11zM10 16l6-6 6 6-6 6z",
    "M4 25h24M7 24V12l9-7 9 7v12M12 24v-8h8v8",
    "M16 4a12 12 0 100 24 12 12 0 000-24zM20 12l-2 6-6 2 2-6zM16 4v4M16 24v4",
    "M4 10l12-6 12 6-12 6zM7 14v10l9 4 9-4V14M16 16v12",
    "M16 3a13 13 0 100 26 13 13 0 000-26zM3 16h26M16 3c-8 6-8 20 0 26M16 3c8 6 8 20 0 26",
)
RARITY={"普通":"#7285aa","稀有":"#329ea4","史诗":"#9a6de0","传说":"#c8953d"}

def esc(value):
    return escape(str(value),quote=True)

def badge(row, x=0, y=0):
    n=int(row["id"][1:])-1
    color=RARITY[row["rarity"]] if row["unlocked_on"] else "#8790a2"
    return (f'<g transform="translate({x} {y})" data-badge="{esc(row["id"])}">'
            f'<path d="M32 2L58 17V47L32 62 6 47V17Z" fill="{color}" fill-opacity=".16" stroke="{color}" stroke-width="2"/>'
            f'<path d="{MOTIFS[n]}" transform="translate(12 12) scale(1.25)" fill="none" stroke="{color}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>'
            + (f'<path d="M47 49l4 4 8-9" fill="none" stroke="{color}" stroke-width="3" stroke-linecap="round"/>' if row["unlocked_on"] else '<g fill="#8790a2"><rect x="46" y="48" width="12" height="10" rx="2"/><path d="M48 48v-3a4 4 0 018 0v3" fill="none" stroke="#8790a2" stroke-width="2"/></g>')
            + '</g>')

def badge_svg(row):
    return f'<svg viewBox="0 0 64 64" width="64" height="64" aria-hidden="true">{badge(row)}</svg>'

def collection_svg(rows,theme,preview=True):
    label = 'SYNTHETIC PREVIEW' if preview else 'PUBLIC ACHIEVEMENTS'
    t=THEMES[theme]
    unlocked=[r for r in rows if r["unlocked_on"]]
    locked=[r for r in rows if not r["unlocked_on"]]
    visible=unlocked[:4]+locked[:4]
    parts=[f'<svg xmlns="http://www.w3.org/2000/svg" width="900" height="188" viewBox="0 0 900 188" role="img" aria-label="{label}: {len(unlocked)} of {len(rows)}">',
           f'<rect x="1" y="1" width="898" height="186" rx="16" fill="{t["bg"]}" stroke="{t["line"]}"/>',
           f'<g font-family="Segoe UI,Arial,sans-serif" fill="{t["ink"]}"><text x="24" y="30" font-size="16" font-weight="600">ACHIEVEMENT COLLECTION</text>',
           f'<text x="876" y="30" text-anchor="end" font-size="13" fill="{t["accent"]}">{label} · {len(unlocked)} / {len(rows)}</text>']
    for i,row in enumerate(visible):
        x=24+i*107
        parts.append(f'<rect x="{x}" y="46" width="100" height="122" rx="10" fill="{t["panel"]}"/>')
        parts.append(badge(row,x+18,54))
        parts.append(f'<text x="{x+50}" y="137" text-anchor="middle" font-size="13">{esc(row["name"])}</text>')
        label="Unlocked" if row["unlocked_on"] else "Locked"
        parts.append(f'<text x="{x+50}" y="154" text-anchor="middle" font-size="10" fill="{t["muted"]}">{label}</text>')
    return "".join(parts)+"</g></svg>"

# Preview-only script; no account data or mutable rewards in the browser.
FILTER_SCRIPT="""<script>
(()=>{const wall=document.querySelector('#achievement-preview');if(!wall)return;
const cat=wall.querySelector('#achievement-category'),status=wall.querySelector('#achievement-status'),
cards=[...wall.querySelectorAll('[data-achievement]')],count=wall.querySelector('#achievement-count');
function apply(){let n=0;for(const c of cards){c.hidden=!(cat.value==='all'||c.dataset.category===cat.value)||!(status.value==='all'||c.dataset.status===status.value);if(!c.hidden)n++;}count.textContent=n+' / '+cards.length+' 项';wall.querySelector('#achievement-empty').hidden=n!==0;}
wall.querySelector('.achievement-filters').hidden=false;cat.addEventListener('change',apply);status.addEventListener('change',apply);apply();
})();
</script>"""

STYLE="""<style>
#achievement-preview{margin-top:24px}
#achievement-preview .achievement-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,210px),1fr));gap:10px}
#achievement-preview .achievement-card{padding:14px;min-width:0;display:grid;grid-template-columns:64px minmax(0,1fr);gap:12px;align-items:start}
#achievement-preview [hidden]{display:none!important}
#achievement-preview .achievement-card h4{margin:0 0 4px;font-size:16px;overflow-wrap:anywhere}
#achievement-preview .achievement-card p{margin:4px 0;font-size:12px;color:var(--soft);overflow-wrap:anywhere}
#achievement-preview .achievement-card progress{width:100%;height:8px;accent-color:var(--accent)}
#achievement-preview .achievement-filters{display:flex;flex-wrap:wrap;gap:12px;align-items:center;margin:12px 0}
#achievement-preview .achievement-filters label{display:flex;align-items:center;gap:6px;font-size:13px}
#achievement-preview .achievement-filters select{max-width:100%;background:var(--panel-soft);color:var(--ink);border:1px solid var(--line);padding:7px;border-radius:7px}
#achievement-preview .achievement-summary svg{width:100%;height:auto;display:block}
#achievement-preview .summary-light{display:none}
:root[data-theme=light] #achievement-preview .summary-dark{display:none}
:root[data-theme=light] #achievement-preview .summary-light{display:block}
</style>"""

def wall(rows,preview=True):
    label='SYNTHETIC PREVIEW' if preview else 'PUBLIC ACHIEVEMENTS'
    notice='合成数据预览 · 不代表真实成就' if preview else '真实公开成长记录 · 解锁后永久保留'
    total=sum(bool(row["unlocked_on"]) for row in rows)
    parts=[STYLE,'<section id="achievement-preview" aria-labelledby="achievement-title">',
           f'<div class="section-heading"><div><p class="eyebrow">ACHIEVEMENTS / {label}</p><h3 id="achievement-title">成就收藏墙 · {total}/{len(rows)}</h3></div><p>{notice}</p></div>',
           '<details class="panel rpg-rules achievement-summary"><summary>README 精简收藏卡片</summary>',
           '<div class="summary-dark">'+collection_svg(rows,"dark",preview)+'</div><div class="summary-light">'+collection_svg(rows,"light",preview)+'</div></details>',
           '<div class="achievement-filters" hidden><label>类别<select id="achievement-category"><option value="all">全部</option>',
           ''.join(f'<option value="{c}">{c}</option>' for c in ("活跃","项目","开发","成长")),
           '</select></label><label>状态<select id="achievement-status"><option value="all">全部</option><option value="unlocked">已解锁</option><option value="locked">未解锁</option></select></label><span id="achievement-count" role="status"></span></div><div class="achievement-grid">']
    for row in rows:
        unlocked=bool(row["unlocked_on"])
        value=row["progress"]
        target=row["threshold"]
        bar=f'<progress value="{value}" max="{target}" aria-label="完成进度"></progress>' if value is not None else '<p>进度未知</p>'
        text=f'{value} / {target}' if value is not None else '未知'
        parts.append(f'<article class="panel achievement-card" data-achievement="{esc(row["id"])}" data-category="{esc(row["category"])}" data-status="{"unlocked" if unlocked else "locked"}">{badge_svg(row)}<div>'
                     f'<h4>{esc(row["name"])}</h4><p>{esc(row["rarity"])} · {"已解锁" if unlocked else "未解锁"} · {esc(row["category"])}</p>'
                     f'<p>{esc(row["description"])}</p>{bar}<p>{text} · +{row["xp"]} EXP</p>'
                     + (f'<p>解锁日期：{esc(row["unlocked_on"])}</p>' if unlocked else '')+'</div></article>')
    parts.append('</div><p id="achievement-empty" hidden>没有符合筛选条件的成就。</p></section>'+FILTER_SCRIPT)
    return "".join(parts)

def render_preview(root):
    rules,skills=load_config(root)
    fixture=read_json(source_path(root,"tests/fixtures/rpg_synthetic.json"))
    if set(fixture)!={"synthetic","snapshot"} or fixture["synthetic"] is not True:
        raise ValueError("Expected synthetic fixture")
    source_path(root,"config/rpg/achievements.json")
    _,state=update_preview(new_ledger(rules),fixture["snapshot"],rules,skills,load_achievements(root))
    return render_html({"mode":"preview","state":state,"rules":rules,"skills":skills})+wall(state["achievements"])
