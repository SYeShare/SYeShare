#!/usr/bin/env python3
"""Generate a growing, collision-free contribution snake from the original snk calendar."""
import argparse
from pathlib import Path
import xml.etree.ElementTree as ET
try:
    from .generate_profile import contribution_cells, download
except ImportError:
    from generate_profile import contribution_cells, download

ROOT = Path(__file__).resolve().parents[1]
INITIAL = 4
THEMES = {
    "light": dict(bg="#faf6ff", border="#d9c9ed", ink="#4a365f", empty="#eee8f5",
                  food=["#eee8f5","#ddd6fe","#a78bfa","#8b5cf6","#5b21b6"],
                  head="#7042c4", body=["#b59bf0","#ac96e9","#9371db","#8b5cf6","#7042c4"]),
    "dark": dict(bg="#17182d", border="#4b416a", ink="#c4b5fd", empty="#28263f",
                 food=["#28263f","#4c376c","#7c56b8","#a78bfa","#67e8f9"],
                 head="#67e8f9", body=["#a78bfa","#8d76d9","#a78bfa","#9dc6f5","#67e8f9"]),
}

def simulate(cells, max_length=32):
    """Return head-first bodies, first-eat steps, and immutable segment color levels.

    Traverse columns alternately from top to bottom and bottom to top. The path
    never revisits a cell. A staging row above the calendar holds the initial
    four segments, so even a completely full calendar is safe.
    """
    if not INITIAL <= max_length <= 378:
        raise ValueError("max_length must be between 4 and 378")
    if any(not (0 <= x < 54 and 0 <= y < 7 and 0 <= level <= 4)
           for (x,y),level in cells.items()):
        raise ValueError("Invalid contribution cell")
    food = {p:v for p,v in cells.items() if v > 0}
    first = min((x for x,y in food), default=0)
    last = max((x for x,y in food), default=first)
    body = tuple((first-i,-1) for i in range(INITIAL))
    frames, eaten, colors = [body], {}, [0]*INITIAL
    if not food:
        return frames, eaten, colors
    for x in range(first,last+1):
        rows = range(7) if (x-first)%2 == 0 else range(6,-1,-1)
        for y in rows:
            p = (x,y)
            grow = p in food and len(body) < max_length
            if p in food:
                eaten[p] = len(frames)
                if grow:
                    colors.append(food[p])
            tail = body if grow else body[:-1]
            if p in tail or abs(p[0]-body[0][0])+abs(p[1]-body[0][1]) != 1:
                raise RuntimeError("Invalid snake route")
            body = (p,) + tail
            frames.append(body)
            if len(eaten) == len(food):
                return frames, eaten, colors
    raise RuntimeError("Incomplete contribution route")

def xy(p):
    return 60+p[0]*15, 64+p[1]*15

def motion(name, values, times, duration, discrete=False, transform=None):
    # Compact constant runs while retaining the last equal value for linear motion.
    if len(set(values)) == 1:
        return ""
    keep = [i for i,v in enumerate(values)
            if i==0 or i==len(values)-1 or v!=values[i-1]
            or (not discrete and v!=values[i+1])]
    tag = "animateTransform" if transform else "animate"
    attr = f' type="{transform}"' if transform else ""
    vs = ";".join(values[i] for i in keep)
    ts = ";".join(f"{times[i]/duration:.8f}" for i in keep)
    return (f'<{tag} attributeName="{name}"{attr} values="{vs}" keyTimes="{ts}" '
            f'dur="{duration}ms" calcMode="{"discrete" if discrete else "linear"}" repeatCount="indefinite"/>')

def render(cells, theme, max_length=32, step_ms=100):
    if not 40 <= step_ms <= 1000:
        raise ValueError("step_ms must be between 40 and 1000")
    t = THEMES[theme]
    frames, eaten, colors = simulate(cells,max_length)
    # Brief initial and final holds, then reset all food and the initial body together.
    times = [0,600] + [600+i*step_ms for i in range(1,len(frames))]
    duration = times[-1]+1800
    times.append(duration)
    states = [frames[0]]+frames+[frames[-1]]
    clock = [0,0]+list(range(1,len(frames)))+[len(frames)-1]
    count = len(eaten)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="900" height="204" viewBox="0 0 900 204" role="img" aria-labelledby="title">',
             f'<title id="title">Growing contribution snake: {count} active days, length {INITIAL} to {len(frames[-1])}</title>',
             '<style>.still{display:none}@media(prefers-reduced-motion:reduce){.moving{display:none}.still{display:inline}}</style>',
             f'<rect width="900" height="204" rx="14" fill="{t["bg"]}"/>',
             f'<rect x="5" y="5" width="890" height="194" rx="10" fill="none" stroke="{t["border"]}"/>',
             '<g font-family="Consolas, monospace">',
             f'<text x="20" y="23" font-size="13" fill="{t["ink"]}" font-weight="bold">CONTRIBUTION SNAKE / GROWTH MODE</text>',
             f'<text x="880" y="23" text-anchor="end" font-size="11" fill="{t["ink"]}">{count} active days · {INITIAL} → {len(frames[-1])} segments</text>',
             '</g>',
             '<defs>']
    for level,color in enumerate(t["body"]):
        parts.append(f'<linearGradient id="body{level}" x2="100%" y2="100%"><stop stop-color="{t["head"]}"/><stop offset="1" stop-color="{color}"/></linearGradient>')
    parts.append('</defs>')
    for p,v in sorted(cells.items()):
        x,y=xy(p)
        parts.append(f'<rect x="{x}" y="{y}" width="12" height="12" rx="2" fill="{t["empty"]}"/>')
    def dot(p,level):
        x,y=xy(p)
        return f'<rect data-food="{p[0]},{p[1]}" x="{x}" y="{y}" width="12" height="12" rx="2" fill="{t["food"][level]}">'
    parts.append('<g class="still">')
    for p in eaten:
        parts.append(dot(p,cells[p])+'</rect>')
    parts.append('</g><g class="moving">')
    for p,step in eaten.items():
        parts.append(dot(p,cells[p])+motion("opacity",["1" if n<step else "0" for n in clock],times,duration,True)+'</rect>')
    # Draw tail first, head last. Each segment follows the previous segment.
    # Hidden segments remain invisible until the exact step on which they are born.
    for i in reversed(range(len(colors))):
        born = next(n for n,state in enumerate(frames) if len(state)>i)
        positions = [state[i] if len(state)>i else frames[born][i] for state in states]
        moves = ["%d %d"%xy(p) for p in positions]
        visibility = ["1" if len(state)>i else "0" for state in states]
        parts.append(f'<g data-segment="{i}" transform="translate({moves[0]})" opacity="{visibility[0]}">')
        parts.append(motion("transform",moves,times,duration,transform="translate"))
        parts.append(motion("opacity",visibility,times,duration,True))
        if i:
            parts.append(f'<rect x="-.5" y="-.5" width="13" height="13" rx="3.5" fill="url(#body{colors[i]})"/>')
        else:
            directions = []
            for n in clock:
                head=frames[n][0]
                neck=frames[n][1]
                directions.append(str({(1,0):0,(0,1):90,(-1,0):180,(0,-1):270}[(head[0]-neck[0],head[1]-neck[1])])+" 6 6")
            # animateTransform rotate uses fixed pivot for the eyes and head.
            parts.append(f'<g transform="rotate({directions[0]})">')
            parts.append(motion("transform",directions,times,duration,True,transform="rotate"))
            parts.append(f'<rect x="-.8" y="-.8" width="13.6" height="13.6" rx="4" fill="{t["head"]}"/>')
            parts.append('<circle cx="8.5" cy="3" r="1.35" fill="#202038"/><circle cx="8.5" cy="9" r="1.35" fill="#202038"/></g>')
        parts.append('</g>')
    parts.append('</g>')
    parts.append(f'<rect x="60" y="179" width="810" height="6" rx="3" fill="{t["empty"]}"/>')
    if count:
        progress = {step:i+1 for i,step in enumerate(sorted(eaten.values()))}
        value=0
        widths=[]
        for n in clock:
            value=max(value,progress.get(n,0))
            widths.append(f"{810*value/count:.3f}")
        parts.append(f'<rect class="moving" x="60" y="179" width="0" height="6" rx="3" fill="{t["head"]}">'+motion("width",widths,times,duration,True)+'</rect>')
    parts.append(f'<text x="60" y="195" font-size="9" font-family="Consolas,monospace" fill="{t["ink"]}">One active day = one growth segment · maximum {max_length} · loop resets after all food is eaten</text>')
    parts.append('</svg>')
    svg="\n".join(p for p in parts if p)+"\n"
    ET.fromstring(svg)
    return svg

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snake",type=Path,help="Original Platane/snk light SVG; defaults to public output")
    parser.add_argument("--out",type=Path,default=ROOT/"assets/generated")
    parser.add_argument("--max-length",type=int,default=32)
    parser.add_argument("--step-ms",type=int,default=100)
    args=parser.parse_args()
    source=args.snake.read_bytes() if args.snake else download("https://raw.githubusercontent.com/SYeShare/SYeShare/output/github-contribution-grid-snake.svg")
    cells=contribution_cells(source)
    rendered={theme:render(cells,theme,args.max_length,args.step_ms) for theme in THEMES}
    args.out.mkdir(parents=True,exist_ok=True)
    for theme,svg in rendered.items():
        (args.out/f"growing-snake-{theme}.svg").write_text(svg,encoding="utf-8",newline="\n")
    frames,eaten,_=simulate(cells,args.max_length)
    print(f"Growing snake: {len(eaten)} active days, {INITIAL} -> {len(frames[-1])} segments, {len(frames)-1} moves")

if __name__=="__main__":
    main()
