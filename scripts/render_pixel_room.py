"""Original isometric room SVG, static and deterministic; no external assets."""
from html import escape
try:
    from .rpg_room import load_furniture, unlock, default_layout
except ImportError:
    from rpg_room import load_furniture, unlock, default_layout

PALETTES={
 "dark": dict(bg="#10162b",wall="#303854",wall2="#262d46",floor="#414661",tile="#505872",edge="#242940",wood="#9c7eaa",side="#675676",front="#7d688e",ink="#e8e6ff",muted="#a4accd",screen="#131f36",accent="#76e8e5",pink="#c1a0f3",metal="#536880",green="#70bd97",gold="#f0c778",shadow="#101425"),
 "light":dict(bg="#f7f4ff",wall="#e2deee",wall2="#d5cfe6",floor="#c9c3dc",tile="#b4afcb",edge="#9e98b6",wood="#ae8db7",side="#786688",front="#957ca4",ink="#322a49",muted="#605a78",screen="#233d58",accent="#3bafb9",pink="#8965c4",metal="#8294ad",green="#438f70",gold="#c78a3f",shadow="#776e99")
}
def esc(value):
    return escape(str(value),quote=True)

class Scene:
    def __init__(self,theme):
        self.t=PALETTES[theme]
        self.parts=[]
    def point(self,x,y,z=0):
        return (450+36*(x-y),190+18*(x+y)-36*z)
    def polygon(self,points,fill,stroke=None):
        coords=" ".join(f"{x:.2f},{y:.2f}" for x,y in (self.point(*p) for p in points))
        self.parts.append(f'<polygon points="{coords}" fill="{fill}"'+(f' stroke="{stroke}" stroke-width="1"' if stroke else '')+'/>')
    def line(self,a,b,color,width=1):
        x,y=self.point(*a);u,v=self.point(*b)
        self.parts.append(f'<path d="M{x:.2f} {y:.2f}L{u:.2f} {v:.2f}" stroke="{color}" stroke-width="{width}" fill="none"/>')
    def box(self,x,y,w,d,h,z=0,colors=None):
        top,front,side=colors or (self.t["wood"],self.t["front"],self.t["side"])
        a=(x,y,z+h);b=(x+w,y,z+h);c=(x+w,y+d,z+h);e=(x,y+d,z+h)
        self.polygon([b,c,(x+w,y+d,z),(x+w,y,z)],side)
        self.polygon([e,c,(x+w,y+d,z),(x,y+d,z)],front)
        self.polygon([a,b,c,e],top)
    def shadow(self,x,y,w,d):
        self.polygon([(x+.1,y+.1,0),(x+w+.15,y+.1,0),(x+w+.15,y+d+.15,0),(x+.1,y+d+.15,0)],self.t["shadow"])
    def label(self,x,y,text,size=13,anchor="start",color=None):
        self.parts.append(f'<text x="{x}" y="{y}" font-family="Segoe UI, sans-serif" font-size="{size}" text-anchor="{anchor}" fill="{color or self.t["ink"]}">{esc(text)}</text>')

def shell(s,variant):
    t=s.t
    s.box(0,0,10,8,.20,-.20,(t["floor"],t["edge"],t["wall2"]))
    s.polygon([(0,0,0),(10,0,0),(10,0,4),(0,0,4)],t["wall"],t["edge"])
    s.polygon([(0,0,0),(0,8,0),(0,8,4),(0,0,4)],t["wall2"],t["edge"])
    for x in range(11):
        s.line((x,0,0),(x,8,0),t["tile"])
    for y in range(9):
        s.line((0,y,0),(10,y,0),t["tile"])
    s.line((0,8,.12),(0,0,.12),t["edge"],4)
    s.line((0,0,.12),(10,0,.12),t["edge"],4)
    # Woven floor mat in the center of the room.
    s.polygon([(2.65,3.4,.025),(6.65,3.4,.025),(6.65,6.2,.025),(2.65,6.2,.025)],t["wall2"])
    for y in (3.58,6.02):
        s.line((2.85,y,.03),(6.45,y,.03),t["pink"],2)
    if variant!="base-room":
        for h in (1.0,3.65):
            s.line((0,8,h),(0,0,h),t["accent"],3)
            s.line((0,0,h),(10,0,h),t["accent"],3)
    if variant=="lab-upgrade":
        for x in (1,3,5,7,9):
            s.line((x,0,.2),(x,0,3.8),t["metal"],3)

def draw(s,row):
    key=row["id"];x,y=row["anchor"];w,d=row["footprint"];t=s.t
    metal=(t["metal"],t["wall2"],t["edge"])
    glow=(t["accent"],t["metal"],t["screen"])
    green=(t["green"],t["green"],t["side"])
    gold=(t["gold"],t["wood"],t["side"])
    s.parts.append(f'<g data-furniture="{esc(key)}"><title>{esc(row["name"])}</title>')
    if key in ("desk","workbench"):
        s.shadow(x,y,w,d)
        for a in (x+.09,x+w-.29):
            for b in (y+.08,y+d-.28):
                s.box(a,b,.20,.20,1.65,colors=metal)
        s.box(x,y,w,d,.16,1.65)
        if key=="workbench":
            s.box(x+.2,y+.2,.75,.55,.30,1.81,metal)
            s.box(x+1.1,y+.18,.42,.50,.16,1.81,glow)
    elif key=="chair":
        s.shadow(x,y,w,d)
        s.box(x+.42,y+.42,.28,.28,.9,colors=metal)
        s.box(x,y,w,d,.20,.88)
        s.box(x,y+d-.16,w,.16,1.05,1.08,(t["pink"],t["front"],t["side"]))
        s.box(x-.07,y+.20,.12,.65,.10,1.35,metal)
        s.box(x+w-.05,y+.20,.12,.65,.10,1.35,metal)
    elif key in ("pc","dual-monitor"):
        count=1 if key=="pc" else 2
        mw=w/count-.08
        for i in range(count):
            a=x+i*(w/count)
            s.box(a+.36,y+.03,.40,.32,.08,1.81,metal)
            s.box(a+mw/2-.07,y+.12,.14,.14,.38,1.89,metal)
            s.box(a,y,mw,.16,.86,2.24,metal)
            s.polygon([(a+.07,y+.17,2.30),(a+mw-.07,y+.17,2.30),(a+mw-.07,y+.17,3.04),(a+.07,y+.17,3.04)],t["screen"])
            for j,fraction in enumerate((.72,.43,.62,.33)):
                z=2.88-j*.13
                s.line((a+.17,y+.18,z),(a+.17+(mw-.34)*fraction,y+.18,z),t["accent"] if j%2==0 else t["pink"],2)
    elif key=="keyboard":
        s.box(x,y,w,d,.08,1.81,metal)
        for j in range(3):
            for i in range(9):
                s.box(x+.08+i*.166,y+.045+j*.10,.11,.06,.025,1.89,(t["pink"] if j==2 else t["accent"],t["metal"],t["metal"]))
    elif key=="lamp":
        s.box(x,y,w,d,.09,1.81,metal)
        s.box(x+.17,y+.17,.09,.09,.70,1.9,metal)
        s.box(x-.03,y-.03,.51,.51,.25,2.60,gold)
        s.line((x+.08,y+.50,2.64),(x+.40,y+.50,2.64),t["gold"],4)
    elif key=="plant":
        s.shadow(x,y,w,d)
        s.box(x+.08,y+.08,w-.16,d-.16,.55,colors=gold)
        s.box(x+.35,y+.36,.12,.12,.95,.55,green)
        for a,b,z in ((.08,.24,1.05),(.43,.1,1.3),(.30,.47,1.55),(.10,.40,1.7)):
            s.box(x+a,y+b,.30,.30,.25,z,green)
    elif key=="bookshelf":
        s.shadow(x,y,w,d)
        s.box(x,y,w,d,3.2,colors=metal)
        # Books on shelves facing the right-hand aisle.
        for z in (.42,1.35,2.25):
            s.box(x+w-.22,y+.10,.25,d-.20,.09,z)
            for j in range(6):
                a=y+.18+j*.32
                s.box(x+w-.14,a,.19,.24,.45+.07*(j%3),z+.09,(t["pink"] if j%2 else t["accent"],t["metal"],t["front"]))
    elif key=="server-rack":
        s.shadow(x,y,w,d)
        s.box(x,y,w,d,3.35,colors=metal)
        for j in range(6):
            z=.28+j*.48
            s.box(x+.08,y+d-.04,w-.16,.08,.32,z,(t["screen"],t["screen"],t["screen"]))
            s.line((x+.2,y+d+.05,z+.16),(x+.65,y+d+.05,z+.16),t["accent"],2)
            s.line((x+.84,y+d+.05,z+.16),(x+.90,y+d+.05,z+.16),t["gold"],3)
    elif key=="window":
        s.polygon([(x,y,1.65),(x,y+d,1.65),(x,y+d,3.45),(x,y,3.45)],t["screen"],t["metal"])
        for j in range(4):
            a=y+.12+j*.59
            s.polygon([(x+.01,a,1.8),(x+.01,a+.43,1.8),(x+.01,a+.43,2.35+j*.16),(x+.01,a,2.35+j*.16)],t["accent"])
        s.line((x+.02,y+d/2,1.65),(x+.02,y+d/2,3.45),t["metal"],4)
        s.line((x+.02,y,2.55),(x+.02,y+d,2.55),t["metal"],4)
    elif key=="neon-lights":
        s.line((x,y,3.55),(x+w,y,3.55),t["pink"],7)
        s.line((x,y,3.55),(x+w,y,3.55),t["accent"],2)
    elif key=="hologram":
        s.shadow(x,y,w,d)
        s.box(x,y,w,d,.24,colors=metal)
        s.box(x+.32,y+.32,.46,.46,.12,.24,glow)
        for z in (.85,1.35,1.85):
            s.polygon([(x+.10,y+.10,z),(x+.95,y+.10,z),(x+.95,y+.95,z),(x+.10,y+.95,z)],"none",t["accent"])
        for a,b in ((.10,.10),(.95,.10),(.95,.95),(.10,.95)):
            s.line((x+a,y+b,.85),(x+a,y+b,1.85),t["accent"],1)
    elif key in ("lumi-companion","pixel-pet"):
        s.shadow(x,y,w,d)
        if key=="lumi-companion":
            s.box(x+.25,y+.22,.34,.35,.63,colors=(t["pink"],t["side"],t["metal"]))
            s.box(x+.14,y+.12,.56,.52,.52,.63,(t["gold"],"#f0c6ad",t["wood"]))
            s.box(x+.10,y+.12,.64,.52,.20,1.15,glow)
            for a in (x-.05,x+.62):
                s.box(a,y+.23,.22,.27,.95,.32,glow)
            for a in (x+.25,x+.48):
                s.line((a,y+.65,.95),(a+.07,y+.65,.95),t["screen"],3)
        else:
            s.box(x,y,w,d,.47,colors=gold)
            for a in (x+.05,x+w-.24):
                s.box(a,y+.05,.19,.19,.28,.47,gold)
            for a in (x+.20,x+.55):
                s.line((a,y+d+.01,.29),(a+.06,y+d+.01,.29),t["screen"],3)
    elif key=="controller":
        s.box(x,y,w,d,.10,1.81,metal)
        s.line((x+.08,y+.12,1.93),(x+.22,y+.12,1.93),t["accent"],3)
        s.line((x+.40,y+.17,1.93),(x+.47,y+.17,1.93),t["pink"],3)
    elif key in ("flame-ornament","release-trophy","star-lamp"):
        z=1.81 if key=="flame-ornament" else 0
        if key=="release-trophy":
            # A separate pedestal: a release may unlock before the bookshelf.
            s.shadow(x,y,w,d)
            s.box(x,y,w,d,1.0,colors=metal)
            z=1.0
        s.box(x,y,w,d,.10,z,gold)
        s.box(x+w*.35,y+d*.35,w*.30,d*.30,.35,z+.10,metal)
        if key=="flame-ornament":
            s.box(x+.10,y+.10,.18,.18,.30,z+.45,gold)
            s.box(x+.17,y+.10,.12,.12,.17,z+.75,(t["pink"],t["gold"],t["side"]))
        elif key=="release-trophy":
            s.box(x+.14,y+.14,.42,.42,.35,z+.45,gold)
            for a in (x+.04,x+.56):
                s.box(a,y+.21,.10,.26,.23,z+.49,gold)
        else:
            cx,cy=s.point(x+w/2,y+d/2,z+.85)
            star=" ".join(f"{cx+a:.2f},{cy+b:.2f}" for a,b in ((0,-16),(5,-5),(16,-5),(8,3),(11,14),(0,8),(-11,14),(-8,3),(-16,-5),(-5,-5)))
            s.parts.append(f'<polygon points="{star}" fill="{t["gold"]}" stroke="{t["accent"]}" stroke-width="2"/>')
    else:
        raise ValueError("No original room geometry for "+key)
    s.parts.append("</g>")

def render_svg(rows,unlocked,level,theme,preview=True,interactive=False):
    layout=default_layout(rows,unlocked)
    s=Scene(theme);t=s.t
    label="SYNTHETIC ROOM PREVIEW" if preview else "DEVELOPER ROOM"
    s.parts.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="900" height="565" viewBox="0 0 900 565" role="img" aria-label="{label}, level {level}, {len(unlocked)} unlocked"><rect x="1" y="1" width="898" height="563" rx="18" fill="{t["bg"]}" stroke="{t["tile"]}"/>')
    s.label(24,30,"DIGITAL ATELIER / PIXEL ROOM",14,color=t["pink"])
    s.label(876,30,f"Lv. {level} · {len(unlocked)}/{len(rows)}",16,"end",t["accent"])
    variant=layout.get("scene","base-room")
    scenes=[key for key in unlocked if rows[key]["slot"]=="scene"] if interactive else [variant]
    for key in scenes:
        hidden=' display="none"' if key!=variant else ''
        s.parts.append(f'<g data-room-scene="{esc(key)}"{hidden}>')
        shell(s,key)
        s.parts.append("</g>")
    # Render wall decorations first, then sort freestanding furniture by
    # ground depth. Desk accessories share the desk's depth band.
    def depth(row):
        x,y=row["anchor"]
        if row["z_index"]==-1:
            return (-1,x+y,0)
        if row["slot"] in {"monitor","lamp","keyboard","controller","flame"}:
            return (0,6.1,row["z_index"]+y/10)
        if row["slot"]=="desk":
            return (0,6.1,0)
        return (0,x+y,row["z_index"])
    chosen=set(layout.values())
    objects=[rows[key] for key in (unlocked if interactive else chosen) if rows[key]["slot"]!="scene"]
    for row in sorted(objects,key=lambda row:(depth(row),row["id"])):
        if interactive:
            hidden=' display="none"' if row["id"] not in chosen else ''
            s.parts.append(f'<g data-room-item="{esc(row["id"])}"{hidden}>')
        draw(s,row)
        if interactive:
            s.parts.append("</g>")
    s.label(24,545,label,12,color=t["muted"])
    s.label(876,545,"Original procedural isometric art",12,"end",t["muted"])
    return "".join(s.parts)+"</svg>\n"


ROOM_STYLE="""<style>
#pixel-room{margin-top:24px}
#pixel-room .room-stage svg{width:100%;height:auto;display:block}
#pixel-room .room-light{display:none}
:root[data-theme=light] #pixel-room .room-light{display:block}
:root[data-theme=light] #pixel-room .room-dark{display:none}
#pixel-room .room-stage[data-day=night] svg{filter:brightness(.82) saturate(1.12)}
#pixel-room .room-stage[data-day=day] svg{filter:brightness(1.08)}
#pixel-room .room-controls{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,180px),1fr));gap:10px;margin:12px 0}
#pixel-room .room-controls label{display:flex;flex-direction:column;gap:4px;min-width:0;font-size:13px}
#pixel-room select,#pixel-room button{font:inherit;max-width:100%;background:var(--panel-soft);color:var(--ink);border:1px solid var(--line);border-radius:7px;padding:8px}
#pixel-room .room-inventory{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,155px),1fr));gap:8px;margin:12px 0;padding:0;list-style:none}
#pixel-room .room-inventory li{border:1px solid var(--line);border-radius:8px;padding:9px;font-size:13px;overflow-wrap:anywhere}
#pixel-room .room-inventory small{display:block;color:var(--soft)}
#pixel-room [hidden]{display:none!important}
</style>"""
ROOM_SCRIPT="""<script>
(()=>{const room=document.getElementById('pixel-room');if(!room)return;
const key=room.dataset.preview==='true'?'sye-room-preview-layout-v1':'sye-room-layout-v1';
const selectors=[...room.querySelectorAll('[data-room-slot]')],stage=room.querySelector('.room-stage');
const day=room.querySelector('#room-day'),notice=room.querySelector('#room-status');
const allowed=(select,value)=>Array.from(select.options).some(o=>o.value===value);
const defaults=()=>({schema:1,slots:{},day_mode:'auto'});
function normalize(value){
 const result=defaults();
 if(!value||value.schema!==1||!value.slots||typeof value.slots!=='object'||Array.isArray(value.slots))return result;
 for(const select of selectors){const v=value.slots[select.dataset.roomSlot];if(typeof v==='string'&&allowed(select,v)&&v!=='auto')result.slots[select.dataset.roomSlot]=v;}
 if(allowed(day,value.day_mode))result.day_mode=value.day_mode;
 return result;
}
let settings=defaults();
try{settings=normalize(JSON.parse(localStorage.getItem(key)));}catch(e){}
function apply(){
 const selected=new Set();
 for(const select of selectors){const slot=select.dataset.roomSlot;select.value=settings.slots[slot]||'auto';const value=select.value==='auto'?select.dataset.roomDefault:select.value;if(value!=='none')selected.add(value);}
 for(const node of stage.querySelectorAll('[data-room-item],[data-room-scene]')){const id=node.dataset.roomItem||node.dataset.roomScene;node.setAttribute('display',selected.has(id)?'inline':'none');}
 day.value=settings.day_mode;const hour=new Date().getHours();stage.dataset.day=day.value==='auto'?(hour>=6&&hour<18?'day':'night'):day.value;
}
function persist(){try{localStorage.setItem(key,JSON.stringify(settings));notice.textContent='布置已保存在本浏览器';}catch(e){notice.textContent='浏览器不允许保存，当前布置仅临时有效';}}
for(const select of selectors)select.addEventListener('change',()=>{if(allowed(select,select.value)){if(select.value==='auto')delete settings.slots[select.dataset.roomSlot];else settings.slots[select.dataset.roomSlot]=select.value;apply();persist();}});
day.addEventListener('change',()=>{if(allowed(day,day.value)){settings.day_mode=day.value;apply();persist();}});
room.querySelector('#room-reset').addEventListener('click',()=>{settings=defaults();try{localStorage.removeItem(key);notice.textContent='已恢复默认布置';}catch(e){notice.textContent='已临时恢复默认布置';}apply();});
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&settings.day_mode==='auto')apply();});
window.addEventListener('focus',()=>{if(settings.day_mode==='auto')apply();});
room.querySelector('.room-settings').hidden=false;apply();
})();
</script>"""

def render_panel(rows,unlocked,level,preview=False):
    unlocked=set(unlocked)
    layout=default_layout(rows,unlocked)
    if not {"scene","desk","chair","monitor"}<=layout.keys():
        raise ValueError("Missing essential room furniture")
    label="SYNTHETIC PREVIEW" if preview else "PUBLIC PIXEL ROOM"
    parts=[ROOM_STYLE,f'<section id="pixel-room" data-preview="{str(preview).lower()}" aria-labelledby="pixel-room-title"><div class="section-heading"><div><p class="eyebrow">PIXEL ROOM / {label}</p><h3 id="pixel-room-title">像素开发者小屋 · {len(unlocked)}/{len(rows)}</h3></div><p>{"合成布置示例" if preview else "真实成长解锁"} · 布置仅影响本浏览器</p></div><div class="panel room-card"><div class="room-stage">']
    for theme in PALETTES:
        parts.append(f'<div class="room-{theme}">'+render_svg(rows,sorted(unlocked),level,theme,preview,interactive=True)+'</div>')
    parts.append('</div><div class="room-settings" hidden><div class="room-controls">')
    required={"scene","desk","chair","monitor"}
    for slot,default in sorted(layout.items()):
        parts.append(f'<label>{esc(rows[default]["name"])}<select data-room-slot="{esc(slot)}" data-room-default="{esc(default)}"><option value="auto">自动选择最佳</option>')
        if slot not in required:
            parts.append('<option value="none">隐藏</option>')
        for row in sorted((rows[k] for k in unlocked if rows[k]["slot"]==slot),key=lambda row:row["rank"]):
            parts.append(f'<option value="{esc(row["id"])}">{esc(row["name"])}</option>')
        parts.append('</select></label>')
    parts.append('<label>场景光照<select id="room-day"><option value="auto">自动（本地时间）</option><option value="day">日间</option><option value="night">夜间</option></select></label></div><button type="button" id="room-reset">恢复默认布置</button><p id="room-status" class="rpg-footnote" role="status">家具不消耗经验；不修改成长账本。</p></div></div><details class="panel rpg-rules"><summary>家具收藏 · 查看已解锁与未解锁</summary><ul class="room-inventory">')
    for row in rows.values():
        conditions=[]
        if row["level"] is not None:
            conditions.append(f'Lv.{row["level"]}')
        if row["achievement"]:
            conditions.append(f'成就 {row["achievement"]}')
        parts.append(f'<li data-room-inventory="{esc(row["id"])}"><strong>{esc(row["name"])}</strong><small>{"已解锁" if row["id"] in unlocked else "未解锁"} · {" 或 ".join(conditions)}</small></li>')
    parts.append('</ul></details></section>'+ROOM_SCRIPT)
    return "".join(parts)

def render_preview(root):
    rows=load_furniture(root)
    parts=['<section id="room-preview" aria-labelledby="room-preview-title"><div class="section-heading"><div><p class="eyebrow">PIXEL ROOM / SYNTHETIC PREVIEW</p><h3 id="room-preview-title">像素开发者小屋 · 成长场景预览</h3></div><p>以下等级与家具均为设计示例，不改变真实经验。</p></div>','<style>#room-preview{margin-top:24px}.room-gallery{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}.room-card{padding:12px;min-width:0}.room-card svg{width:100%;height:auto;display:block}.room-card h4{margin:0 0 8px}.room-card p{font-size:12px;color:var(--soft);overflow-wrap:anywhere}.room-light{display:none}:root[data-theme=light] .room-light{display:block}:root[data-theme=light] .room-dark{display:none}@media(max-width:800px){.room-gallery{grid-template-columns:1fr}}</style><div class="room-gallery">']
    for level in (1,5,15,30,50,100):
        # Show achievement accessories only in the last example, independently of level.
        achieved=("A05","A14","A13") if level==100 else ()
        unlocked=unlock(rows,level,achieved)
        layout=default_layout(rows,unlocked)
        names="、".join(rows[key]["name"] for key in layout.values())
        parts.append(f'<article class="panel room-card" data-room-level="{level}"><h4>Lv.{level} · {len(unlocked)}/{len(rows)} 件已解锁'+("（含成就示例）" if achieved else "")+'</h4>')
        for theme in PALETTES:
            parts.append(f'<div class="room-{theme}">'+render_svg(rows,unlocked,level,theme)+'</div>')
        parts.append(f'<p>{esc(names)}</p></article>')
    parts.append('</div><p class="rpg-footnote">原创程序化等距 SVG；家具不消耗经验。下方可体验合成布置，不修改真实成长账本。</p></section>')
    return "".join(parts)+render_panel(rows,unlock(rows,5,("A05",)),5,preview=True)
