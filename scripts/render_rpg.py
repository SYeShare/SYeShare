"""Static RPG views. Public builds never read synthetic preview files."""
import argparse
from html import escape
from pathlib import Path
import re
try:
    from .rpg_config import ROOT, load_config
    from .rpg_engine import new_ledger, update, display_state, level_stats
    from .rpg_sources import iso_day, nonnegative
    from .generate_rpg import read_json
except ImportError:
    from rpg_config import ROOT, load_config
    from rpg_engine import new_ledger, update, display_state, level_stats
    from rpg_sources import iso_day, nonnegative
    from generate_rpg import read_json

THEMES={
    "dark":dict(bg="#15182d",panel="#20243e",ink="#f0edff",muted="#b1b5d1",line="#3d3a59",accent="#72e5ef",purple="#b59dfb"),
    "light":dict(bg="#faf8ff",panel="#f0ebfa",ink="#28243d",muted="#554e6d",line="#d6cce9",accent="#087b91",purple="#7151b5"),
}
STATE_KEYS={"schema","rules_version","owner","as_of","tracking_start","coverage","total_xp","level","level_xp","next_level_xp","xp_per_level","title","active_days","current_streak","longest_streak","public_projects","public_stars","formal_releases","skills","achievements","unlocked_furniture"}

def source_path(root,relative):
    path=root/relative
    if path.resolve()!=path or not path.is_file():
        raise ValueError("Missing or unsafe RPG source")
    return path

def checked_state(state,rules,skills,achievement_config=None,room_rows=None):
    if not isinstance(state,dict) or set(state)!=STATE_KEYS or type(state["schema"]) is not int or state["schema"]!=1 or state["owner"]!=rules["owner"] or state["rules_version"]!=rules["rules_version"]:
        raise ValueError("Invalid public RPG state")
    iso_day(state["as_of"])
    stats=level_stats(nonnegative(state["total_xp"]),rules)
    if any(state[key]!=value or type(state[key]) is not type(value) for key,value in stats.items()):
        raise ValueError("RPG level summary mismatch")
    coverage=state["coverage"]
    if set(coverage)!={"status","calendar_end","window_days","gap_count"} or coverage["status"] not in {"complete","unknown"}:
        raise ValueError("Invalid calendar coverage")
    nonnegative(coverage["gap_count"])
    if coverage["status"]=="complete":
        start=iso_day(state["tracking_start"])
        end=iso_day(coverage["calendar_end"])
        if not start<=end<iso_day(state["as_of"]) or coverage["window_days"]!=365:
            raise ValueError("Invalid calendar bounds")
        for field in ("active_days","current_streak","longest_streak"):
            nonnegative(state[field])
        if not state["current_streak"]<=state["longest_streak"]<=state["active_days"]:
            raise ValueError("Invalid streak summary")
    elif any(state[k] is not None for k in ("tracking_start","active_days","current_streak","longest_streak")) or coverage["calendar_end"] is not None or coverage["window_days"] is not None:
        raise ValueError("Unknown calendar must not contain activity counts")
    for field in ("public_projects","public_stars","formal_releases"):
        nonnegative(state[field])
    configured={row["id"]:row for row in skills["skills"]}
    if not isinstance(state["skills"],list) or len(state["skills"])!=len(configured):
        raise ValueError("Invalid skill summary")
    seen=set()
    for row in state["skills"]:
        if set(row)!={"id","label","confirmed","evidence"} or row["id"] not in configured or row["id"] in seen:
            raise ValueError("Invalid skill ID")
        seen.add(row["id"])
        allowed=configured[row["id"]]
        evidence=row["evidence"]
        if row["label"]!=allowed["label"] or type(row["confirmed"]) is not bool or not isinstance(evidence,list) or row["confirmed"]!=bool(evidence):
            raise ValueError("Invalid skill evidence")
        if evidence and (not allowed["confirmed"] or any(not isinstance(n,str) or n.lower() not in {x.lower() for x in allowed["evidence"]} for n in evidence)):
            raise ValueError("Unreviewed skill evidence")
    if state["unlocked_furniture"]!=[]:
        if room_rows is None:
            raise ValueError("Furniture configuration required")
        try:
            from .rpg_room import validate_summary as validate_room
        except ImportError:
            from rpg_room import validate_summary as validate_room
        validate_room(state,room_rows)
    if state["achievements"]!=[]:
        if achievement_config is None:
            raise ValueError("Achievement configuration required")
        try:
            from .rpg_achievements import validate_summary
        except ImportError:
            from rpg_achievements import validate_summary
        validate_summary(state,achievement_config)
    return state

def load_view(root=ROOT,preview=False,today=None):
    root=Path(root).resolve()
    for rel in ("config/rpg/rules.json","config/rpg/skills.json"):
        source_path(root,rel)
    rules,skills=load_config(root)
    if preview:
        wrapper=read_json(source_path(root,"tests/fixtures/rpg_synthetic.json"))
        if set(wrapper)!={"synthetic","snapshot"} or wrapper["synthetic"] is not True:
            raise ValueError("Expected marked synthetic fixture")
        _,state=update(new_ledger(rules),wrapper["snapshot"],rules,skills)
        return {"mode":"preview","state":checked_state(state,rules,skills),"rules":rules,"skills":skills}
    path=root/"assets/generated/rpg-state.json"
    if path.is_symlink() or path.resolve()!=path:
        raise ValueError("Unsafe RPG snapshot path")
    if not path.exists():
        return {"mode":"pending","state":None,"rules":rules,"skills":skills}
    # 工作流在构建 Pages 前校验发布批次。
    # 快照损坏时显示不可用，禁止用零值或测试数据替代。
    try:
        raw=read_json(source_path(root,"assets/generated/rpg-state.json"))
        config=read_json(source_path(root,"config/rpg/achievements.json")) if raw.get("achievements") else None
        room_rows=None
        if raw.get("unlocked_furniture"):
            try:
                from .rpg_room import load_furniture
            except ImportError:
                from rpg_room import load_furniture
            room_rows=load_furniture(root)
        state=checked_state(raw,rules,skills,config,room_rows)
        state=display_state(state,today)
    except (ValueError,TypeError,KeyError,OSError,AttributeError):
        return {"mode":"unavailable","state":None,"rules":rules,"skills":skills}
    return {"mode":"live","state":state,"rules":rules,"skills":skills}

def e(value):
    return escape(str(value),quote=True)

def number(state,key):
    return "—" if state is None or state.get(key) is None else str(state[key])

def status(view):
    mode=view["mode"]
    state=view["state"]
    if mode=="preview":
        return "SYNTHETIC PREVIEW","合成数据预览 · 非真实 GitHub 等级"
    if mode=="pending":
        return "AWAITING INITIALIZATION","待初始化 · 尚未发放真实经验"
    if mode=="unavailable":
        return "DATA UNAVAILABLE","数据不可用 · 不显示估算等级"
    if state.get("data_status")=="stale":
        return "LAST VERIFIED SNAPSHOT","上次有效快照 · 数据已过期"
    return "PUBLIC ACTIVITY","已验证公开活动快照"

def render_svg(view,theme):
    t=THEMES[theme];state=view["state"];label,_=status(view)
    level="Lv. —" if state is None else f"Lv. {state['level']}"
    progress=0 if state is None else state["level_xp"] / state["xp_per_level"]
    exp="— / 100 EXP" if state is None else f"{state['level_xp']} / {state['xp_per_level']} EXP"
    parts=[f'<svg xmlns="http://www.w3.org/2000/svg" width="900" height="254" viewBox="0 0 900 254" role="img" aria-labelledby="title desc">',
           f'<title id="title">Developer RPG · {e(label)}</title><desc id="desc">{e(level)} · {e(exp)} · Total XP {e(number(state,"total_xp"))}</desc>',
           f'<rect x="1" y="1" width="898" height="252" rx="18" fill="{t["bg"]}" stroke="{t["line"]}"/>',
           f'<defs><linearGradient id="xp"><stop stop-color="{t["purple"]}"/><stop offset="1" stop-color="{t["accent"]}"/></linearGradient></defs>',
           f'<g font-family="Segoe UI, Arial, sans-serif" fill="{t["ink"]}">',
           f'<text x="26" y="30" font-size="13" letter-spacing="2" fill="{t["purple"]}">DEVELOPER RPG / SYE SHARE</text>',
           f'<text x="874" y="30" text-anchor="end" font-size="11" letter-spacing=".6" fill="{t["accent"]}">{e(label)}</text>',
           f'<rect x="26" y="48" width="160" height="116" rx="12" fill="{t["panel"]}"/>',
           f'<path d="M106 58l12 7v14l-12 7-12-7V65z" fill="none" stroke="{t["accent"]}" stroke-width="2"/>',
           f'<text x="106" y="123" text-anchor="middle" font-size="30" font-weight="700">{e(level)}</text>',
           f'<text x="106" y="145" text-anchor="middle" font-size="11" fill="{t["muted"]}">DEVELOPER LEVEL</text>',
           f'<text x="210" y="70" font-size="20" font-weight="600">{e(state["title"] if state else "Growth system pending")}</text>',
           f'<text x="210" y="100" font-size="13" fill="{t["muted"]}">Experience to next level</text>',
           f'<text x="874" y="100" text-anchor="end" font-size="13">{e(exp)}</text>',
           f'<rect x="210" y="111" width="664" height="12" rx="6" fill="{t["panel"]}" stroke="{t["line"]}"/>',
           f'<rect x="210" y="111" width="{664*progress:.2f}" height="12" rx="6" fill="url(#xp)"/>',
           f'<text x="210" y="151" font-size="12" fill="{t["muted"]}">Total XP: {e(number(state,"total_xp"))}  ·  Next: {e(number(state,"next_level_xp"))}</text>',
           f'<text x="874" y="151" text-anchor="end" font-size="12" fill="{t["muted"]}">As of: {e(number(state,"as_of"))}</text>']
    for i,(key,name) in enumerate((("active_days","ACTIVE DAYS"),("longest_streak","BEST STREAK"),("public_projects","PROJECTS"),("public_stars","STARS"),("formal_releases","RELEASES"))):
        x=26+i*172
        parts.extend([f'<rect x="{x}" y="180" width="160" height="54" rx="9" fill="{t["panel"]}"/>',
                      f'<text x="{x+12}" y="199" font-size="10" fill="{t["muted"]}">{name}</text>',
                      f'<text x="{x+12}" y="224" font-size="20" font-weight="600">{e(number(state,key))}</text>'])
    return "".join(parts)+"</g></svg>\n"

def activity_note(state):
    if state is None:
        return "“—”表示暂无可用数据。"
    coverage=state["coverage"]
    note=f'同步于 {state["as_of"]}（UTC）。'
    if coverage["status"]=="unknown":
        return note+"日历状态未知，暂无法统计活跃日和连续天数。"
    note+=f'日历截至 {coverage["calendar_end"]}。活跃日按 GitHub 公开可见的日期统计，同一天只计一次。'
    if coverage["gap_count"]:
        note+=f'历史日历有 {coverage["gap_count"]} 段缺口，连续天数只计算已确认且相邻的活跃日。'
    if coverage["status"]=="stale":
        note+="快照已过期，暂不显示截止日连续天数。"
    return note

def render_html(view):
    state=view["state"]
    label,notice=status(view)
    level="—" if state is None else str(state["level"])
    exp=number(state,"level_xp")
    if state:
        title=state["title"]
        bar=f'<progress id="rpg-progress" max="100" aria-label="当前等级经验" value="{exp}"></progress>'
        if view["mode"]=="live" and state.get("data_status")=="current" and state["coverage"]["status"]=="unknown":
            notice="已验证公开项目快照"
    else:
        title="等待成长数据" if view["mode"]=="pending" else "成长数据暂不可用"
        bar='<div class="rpg-empty-track" aria-hidden="true"></div>'
    items=[f'<div class="rpg-grid" data-rpg-mode="{view["mode"]}">',
           '<article class="panel rpg-main">',
           f'<div class="rpg-status"><span class="eyebrow">{e(label)}</span><span id="rpg-notice">{e(notice)}</span></div>',
           '<div class="rpg-head"><div class="rpg-level"><span aria-hidden="true">✦</span>',
           f'<strong id="rpg-level">Lv. {e(level)}</strong><small>DEVELOPER</small></div>',
           f'<div class="rpg-growth"><h3>{e(title)}</h3><div class="rpg-progress-label"><span>等级经验</span><strong>{e(exp)} / 100 EXP</strong></div>{bar}',
           f'<div class="rpg-progress-label"><span>累计经验 <strong id="rpg-xp">{e(number(state,"total_xp"))}</strong></span><span>下一级还需 {e(number(state,"next_level_xp"))} EXP</span></div></div></div>',
           '<dl class="rpg-metrics">']
    for key,name in (("active_days","累计活跃日"),("current_streak","截止日连续天数"),("longest_streak","最长连续天数"),("public_projects","公开项目"),("public_stars","Star"),("formal_releases","正式版本")):
        items.append(f'<div><dt>{name}</dt><dd data-rpg-metric="{key}">{e(number(state,key))}</dd></div>')
    items.extend(['</dl>',f'<p class="rpg-footnote">{e(activity_note(state))}</p>',
                  '</article><article class="panel rpg-skills"><p class="eyebrow">SKILL PATHS</p><h3>技能分支</h3><p class="rpg-footnote">手工确认的公开作品证据，不代表专业能力评分。</p><div class="rpg-skill-grid">'])
    rows=state["skills"] if state else view["skills"]["skills"]
    for row in rows:
        confirmed=bool(state and row["confirmed"] and row["evidence"])
        items.append(f'<details class="rpg-skill" data-skill="{e(row["id"])}"><summary><strong>{e(row["label"])}</strong><small>{"已确认" if confirmed else "待确认"}</small></summary>')
        if confirmed:
            for name in row["evidence"]:
                items.append(f'<a href="https://github.com/{e(view["rules"]["owner"])}/{e(name)}">{e(name)} ↗</a>')
        else:
            items.append('<p>暂无已确认的公开作品证据。</p>')
        items.append('</details>')
    items.append('</div></article></div><details class="panel rpg-rules"><summary>经验规则与数据说明</summary><p>每 100 EXP 升一级；经验为游戏化活动指标，不代表技术能力。已确认历史奖励不会随日历滚动撤销。</p><dl>')
    for key,name in (("day","活跃日"),("repo","公开自有项目"),("release","正式 Release"),("star_first","每项目首次 Star"),("streak_7","首次连续 7 日"),("streak_30","首次连续 30 日")):
        items.append(f'<div><dt>{name}</dt><dd>+{e(view["rules"]["rewards"][key])} EXP</dd></div>')
    items.append('</dl></details>')
    return "".join(items)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-placeholder",action="store_true",required=True)
    args=parser.parse_args()
    view=load_view()
    if view["mode"]!="pending":
        raise SystemExit("Refusing to overwrite a real/unavailable RPG snapshot")
    for theme in THEMES:
        target=ROOT/f"assets/generated/rpg-status-{theme}.svg"
        if target.resolve()!=target:
            raise ValueError("Unsafe SVG target")
        target.write_text(render_svg(view,theme),encoding="utf-8",newline="\n")
    print("Generated two public pending RPG cards (no real XP)")

if __name__=="__main__":
    main()
