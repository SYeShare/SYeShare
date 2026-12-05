#!/usr/bin/env python3
"""Generate a growing, collision-free contribution snake from the original snk calendar."""
import argparse
from collections import deque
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

# The start is independent of contribution dates and the calendar density.
START = tuple((-i,-1) for i in range(INITIAL))
DIRECTIONS = ((1,0),(0,1),(-1,0),(0,-1))

def safety_cycle():
    """A Hamiltonian cycle on the calendar and its top/left staging margin.

    The eight rows form a closed loop. The initial body occupies consecutive
    positions on its top edge. Traversing this loop from START is a proven
    collision-free backup, independent of the dynamic BFS plan.
    """
    route = [(x,-1) for x in range(-3,54)]
    for y in range(7):
        xs = range(53,-3,-1) if y%2==0 else range(-2,54)
        route.extend((x,y) for x in xs)
    route.extend((-3,y) for y in range(6,-1,-1))
    return tuple(route)

CYCLE = safety_cycle()
INDEX = {p:i for i,p in enumerate(CYCLE)}
SIZE = len(CYCLE)
NEIGHBORS = {p:tuple((p[0]+dx,p[1]+dy) for dx,dy in DIRECTIONS
                     if (p[0]+dx,p[1]+dy) in INDEX) for p in CYCLE}

def distance(a,b):
    return (INDEX[b]-INDEX[a])%SIZE

def ordered(body):
    # From the head, the tail comes first, then the rest of the body.
    offsets = [distance(body[0],p) for p in reversed(body[1:])]
    return all(a<b for a,b in zip([0]+offsets,offsets))

def advance(body,p,remaining,max_length):
    grow = p in remaining and len(body)<max_length
    occupied = body if grow else body[:-1]
    if p not in NEIGHBORS[body[0]] or p in occupied:
        raise RuntimeError("Invalid snake move")
    return (p,)+occupied

def reconstruct(parents,current):
    path = []
    while parents[current] is not None:
        path.append(current)
        current = parents[current]
    return path[::-1]

def candidate_paths(body,targets,avoid_food=()):
    """Breadth-first paths, nearest target first; never cross an earlier target.

    The current tail may vacate on a non-growing step. Every candidate is
    subsequently simulated with the exact moving-body and growth rules.
    """
    head = body[0]
    blocked = set(body[1:-1]) | set(avoid_food)
    parents = {head:None}
    queue = deque([head])
    while queue:
        current = queue.popleft()
        if current!=head and current in targets:
            yield reconstruct(parents,current)
            continue
        for p in NEIGHBORS[current]:
            if p not in blocked and p not in parents:
                parents[p]=current
                queue.append(p)

def can_escape(body,remaining,max_length):
    if not remaining:
        return True
    # At least one legal next step, then a static route toward the movable
    # tail. This is a conservative heuristic, not a proof of future moves.
    if not any(p not in (body if p in remaining and len(body)<max_length else body[:-1])
               for p in NEIGHBORS[body[0]]):
        return False
    return next(candidate_paths(body,{body[-1]}),None) is not None

def checked_path(body,path,remaining,max_length):
    trial = body
    for p in path:
        try:
            trial=advance(trial,p,remaining,max_length)
        except RuntimeError:
            return None
        if p in remaining and p!=path[-1]:
            return None
    return trial

def nearest_safe_path(body,remaining,max_length):
    for path in candidate_paths(body,remaining):
        trial=checked_path(body,path,remaining,max_length)
        if trial is not None and can_escape(trial,remaining.keys()-{path[-1]},max_length):
            return path
    # No safe meal yet: follow the current tail through empty cells and replan.
    for path in candidate_paths(body,{body[-1]},remaining):
        if checked_path(body,path,remaining,max_length) is not None:
            return path
    return []

def plan(cells,max_length,backup=False):
    remaining = {p:v for p,v in cells.items() if v>0}
    body = START
    frames,eaten,colors = [body],{},[0]*INITIAL
    while remaining:
        if backup:
            path=[CYCLE[(INDEX[body[0]]+1)%SIZE]]
        else:
            path=nearest_safe_path(body,remaining,max_length)
            if not path or len(frames)-1+len(path)>SIZE:
                return None
        for p in path:
            body_next=advance(body,p,remaining,max_length)
            if p in remaining:
                eaten[p]=len(frames)
                level=remaining.pop(p)
                if len(body_next)>len(body):
                    colors.append(level)
            body=body_next
            frames.append(body)
            if backup and (not ordered(body) or len(frames)-1>SIZE):
                raise RuntimeError("Invalid safety cycle")
    return frames,eaten,colors

def simulate(cells,max_length=32):
    """Compute the entire route before publication, using a safe backup if needed."""
    if not INITIAL<=max_length<=378:
        raise ValueError("max_length must be between 4 and 378")
    if any(not (0<=x<54 and 0<=y<7 and 0<=level<=4) for (x,y),level in cells.items()):
        raise ValueError("Invalid contribution cell")
    preferred=plan(cells,max_length)
    if preferred is not None:
        return preferred
    # Recompute from START, not from a trapped state. The Hamiltonian cycle
    # visits every food cell within one turn and never crosses the body.
    return plan(cells,max_length,backup=True)

def return_home(body, backup=False):
    """Move continuously to the exact START pose, shortening the tail en route.

    Reserve the four docking cells for the final approach from below.
    If a direct path cannot be certified, a complete precomputed safety
    cycle is used instead (the caller starts over before publishing).
    """
    if body == START:
        return []
    frames = []
    if backup:
        # The safety cycle already orders this body. Keep moving until the
        # head reaches START and all excess segments have been released.
        for _ in range(2*SIZE):
            p = CYCLE[(INDEX[body[0]]+1)%SIZE]
            body = advance(body,p,{},INITIAL)
            if len(body)>INITIAL:
                body=body[:-1]
            frames.append(body)
            if body==START:
                return frames
        raise RuntimeError("Safety return did not reach the initial pose")
    dock=(-3,0)
    # A fixed final approach guarantees that all four surviving segments
    # match the original pose, not merely that the head reaches the origin.
    paths=candidate_paths(body,{dock},START) if body[0]!=dock else iter([[]])
    path=next(paths,None)
    if path is None:
        return None
    path=path+list(reversed(START))
    excess=len(body)-INITIAL
    total=len(path)
    for i,p in enumerate(path,1):
        try:
            body=advance(body,p,{},INITIAL)
        except RuntimeError:
            return None
        target=INITIAL+excess-(excess*i//total)
        body=body[:target]
        frames.append(body)
    return frames if body==START else None

def cycle_frames(cells,max_length=32):
    """Plan feeding plus a continuous return, before rendering any frame."""
    frames,eaten,colors=simulate(cells,max_length)
    if not eaten:
        return frames,eaten,colors
    home=return_home(frames[-1])
    if home is None:
        # Do not jump from a dead end: rebuild the entire animation from
        # the same start using the collision-free cycle.
        frames,eaten,colors=plan(cells,max_length,backup=True)
        home=return_home(frames[-1],backup=True)
    return frames+home,eaten,colors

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
    frames, eaten, colors = cycle_frames(cells,max_length)
    # A closed timeline with no hold or position jump at either boundary.
    if len(frames)==1:
        frames=frames*2
    times = [i*step_ms for i in range(len(frames))]
    duration = times[-1]
    states = frames
    clock = list(range(len(frames)))
    last_meal=max(eaten.values(),default=0)
    loop_end=len(frames)-1
    count = len(eaten)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="900" height="204" viewBox="0 0 900 204" role="img" aria-labelledby="title">',
             f'<title id="title">Growing contribution snake: {count} active days, length {INITIAL} to {len(colors)}</title>',
             f'<rect width="900" height="204" rx="14" fill="{t["bg"]}"/>',
             f'<rect x="5" y="5" width="890" height="194" rx="10" fill="none" stroke="{t["border"]}"/>',
             '<g font-family="Consolas, monospace">',
             f'<text x="20" y="23" font-size="13" fill="{t["ink"]}" font-weight="bold">CONTRIBUTION SNAKE / SMART ROUTE</text>',
             '</g>']
    # Animate whole counter labels rather than unsupported SMIL textContent.
    progress = {step:i+1 for i,step in enumerate(sorted(eaten.values()))}
    value = 0
    counts = []
    for n in clock:
        value = max(value,progress.get(n,0))
        counts.append(0 if n==loop_end else value)
    labels=[(v,len(frames[n]),bool(count and last_meal<=n<loop_end)) for n,v in enumerate(counts)]
    for k,length,returning in dict.fromkeys(labels):
        visibility = ["1" if label==(k,length,returning) else "0" for label in labels]
        suffix=" · Returning" if returning else ""
        parts.append(f'<text data-count="{k}" data-length="{length}" data-returning="{int(returning)}" x="880" y="23" text-anchor="end" font-family="Consolas, monospace" font-size="11" fill="{t["ink"]}" opacity="{visibility[0]}">Eaten {k}/{count} · Length {length}/{max_length}{suffix}'+motion("opacity",visibility,times,duration,True)+'</text>')
    parts.append('<defs>')
    for level,color in enumerate(t["body"]):
        parts.append(f'<linearGradient id="body{level}" x2="100%" y2="100%"><stop stop-color="{t["head"]}"/><stop offset="1" stop-color="{color}"/></linearGradient>')
    parts.append('</defs>')
    for p,v in sorted(cells.items()):
        x,y=xy(p)
        parts.append(f'<rect x="{x}" y="{y}" width="12" height="12" rx="2" fill="{t["empty"]}"/>')
    def dot(p,level):
        x,y=xy(p)
        return f'<rect data-food="{p[0]},{p[1]}" x="{x}" y="{y}" width="12" height="12" rx="2" fill="{t["food"][level]}">'
    # Keep the base frame visible even when an image viewer cannot animate SMIL.
    # Do not hide the entire snake based on the embedding page's motion preference.
    parts.append('<g class="moving">')
    for p,step in eaten.items():
        parts.append(dot(p,cells[p])+motion("opacity",["1" if n<step or n==loop_end else "0" for n in clock],times,duration,True)+'</rect>')
    # Draw tail first, head last. Each segment follows the previous segment.
    # Hidden segments remain invisible until the exact step on which they are born.
    for i in reversed(range(len(colors))):
        born = next(n for n,state in enumerate(frames) if len(state)>i)
        # Hidden tail segments keep their last position after disappearing;
        # they never interpolate back to their birth location while visible.
        last=frames[born][i]
        positions=[]
        for state in states:
            if len(state)>i:
                last=state[i]
            positions.append(last)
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
        widths=[f"{810*v/count:.3f}" for v in counts]
        parts.append(f'<rect class="moving" x="60" y="179" width="0" height="6" rx="3" fill="{t["head"]}">'+motion("width",widths,times,duration,True)+'</rect>')
    parts.append(f'<text x="60" y="195" font-size="9" font-family="Consolas,monospace" fill="{t["ink"]}">One active day = one growth segment · maximum {max_length} · returns home after all food is eaten</text>')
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
    frames,eaten,colors=cycle_frames(cells,args.max_length)
    last_meal=max(eaten.values(),default=0)
    print(f"Growing snake: {len(eaten)} active days, {INITIAL} -> {len(colors)} -> {INITIAL} segments, {last_meal} feeding moves, {len(frames)-1-last_meal} return moves")

if __name__=="__main__":
    main()
