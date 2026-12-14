#!/usr/bin/env python3
"""Build a standalone, allowlisted GitHub Pages site, with no third-party packages."""
from pathlib import Path
import argparse
import shutil
import re
import webbrowser
from threading import Timer
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from functools import partial
try:
    from .lumi_rig import render as render_lumi
    from .project_cards import render as render_projects
    from .compact_city import compact_city
    from .render_rpg import load_view, render_html
    from .sync_rpg import check_batch
except ImportError:  # direct script invocation
    from lumi_rig import render as render_lumi
    from project_cards import render as render_projects
    from compact_city import compact_city
    from render_rpg import load_view, render_html
    from sync_rpg import check_batch

ROOT = Path(__file__).resolve().parents[1]
FILES = {
    "site/index.html": "index.html",
    "site/styles.css": "styles.css",
    "site/app.js": "app.js",
    "site/lumi.js": "lumi.js",
    "site/projects.js": "projects.js",
    "site/chat.js": "chat.js",
    "assets/lumi/vocal.jpg": "assets/lumi/vocal.jpg",
    "assets/lumi/avatar.png": "assets/lumi/avatar.png",
    "assets/lumi/avatar.svg": "assets/lumi/avatar.svg",
    "assets/generated/developer-stats.svg": "assets/generated/developer-stats.svg",
    "assets/generated/contribution-city.svg": "assets/generated/contribution-city.svg",
}

def build(out, root=ROOT, rpg_preview=False, achievement_preview=False, room_preview=False):
    requested = Path(out).absolute()
    out = requested.resolve()
    root = Path(root).resolve()
    rpg_preview = rpg_preview or achievement_preview or room_preview
    if rpg_preview and (requested!=out or not out.is_relative_to(root / '.build' / 'rpg-preview' / 'site')):
        raise ValueError('Synthetic site must be built under .build/rpg-preview/site')
    if not rpg_preview:
        check_batch(root)
    if achievement_preview:
        try:
            from .render_achievements import render_preview
        except ImportError:
            from render_achievements import render_preview
        rpg=render_preview(root)
    else:
        view=load_view(root,preview=rpg_preview)
        rpg=render_html(view)
        if view["state"] and view["state"]["achievements"]:
            try:
                from .render_achievements import wall
            except ImportError:
                from render_achievements import wall
            rpg+=wall(view["state"]["achievements"],preview=False)
        if view["state"] and view["state"]["unlocked_furniture"]:
            try:
                from .render_pixel_room import render_panel, load_furniture
            except ImportError:
                from render_pixel_room import render_panel, load_furniture
            rpg+=render_panel(load_furniture(root),view["state"]["unlocked_furniture"],view["state"]["level"])
    if room_preview:
        try:
            from .render_pixel_room import render_preview as render_room
        except ImportError:
            from render_pixel_room import render_preview as render_room
        rpg+=render_room(root)
    if requested.is_relative_to(root) and not out.is_relative_to(root / ".build") and requested.is_relative_to(root / ".build"):
        raise ValueError("Build output escapes .build through a link")
    if out == root or out in root.parents or (out.is_relative_to(root) and not out.is_relative_to(root / ".build")):
        raise ValueError("Refusing to build over project sources; use .build or an external output")
    version = (root / "VERSION").read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError("Invalid site VERSION")
    cards, media = render_projects(root)
    files = {**FILES, **media}
    allowed = set(files.values()) | {".nojekyll"}
    if out.exists():
        unexpected = [p for p in out.rglob("*") if p.is_symlink() or (p.is_file() and p.relative_to(out).as_posix() not in allowed)]
        if unexpected:
            raise ValueError("Output contains unexpected files: " + ", ".join(str(p) for p in unexpected[:5]))
    for src in files:
        source = root / src
        if not source.is_file():
            raise FileNotFoundError(src)
        if source.resolve() != source or not source.resolve().is_relative_to(root):
            raise ValueError("Unsafe source path: " + src)
    for src, dest in files.items():
        target = out / dest
        target.parent.mkdir(parents=True, exist_ok=True)
        if src == "site/index.html":
            template = (root / src).read_text(encoding="utf-8")
            marker = "<!-- LUMI_RIG -->"
            if template.count(marker) != 1:
                raise ValueError("Expected one Lumi rig marker")
            if template.count("<!-- PROJECT_CARDS -->") != 1:
                raise ValueError("Expected one project cards marker")
            if template.count("<!-- SITE_VERSION -->") != 3:
                raise ValueError("Expected three version markers")
            if template.count("<!-- RPG_PANEL -->") != 1:
                raise ValueError("Expected one RPG panel marker")
            target.write_text(template.replace(marker, render_lumi()).replace("<!-- PROJECT_CARDS -->", cards).replace("<!-- SITE_VERSION -->", version).replace("<!-- RPG_PANEL -->", rpg), encoding="utf-8", newline="\n")
        elif src == "assets/generated/contribution-city.svg":
            target.write_text(compact_city((root / src).read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
        else:
            shutil.copyfile(root / src, target)
    (out / ".nojekyll").write_text("", encoding="utf-8")
    return out

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / ".build" / "site")
    parser.add_argument("--rpg-preview", action="store_true", help="Use marked synthetic data in isolated preview output")
    parser.add_argument("--achievement-preview", action="store_true", help="Preview achievement wall using synthetic data only")
    parser.add_argument("--room-preview", action="store_true", help="Preview synthetic room stages in isolated output")
    parser.add_argument("--serve", action="store_true", help="Serve the built site on localhost only")
    parser.add_argument("--open-browser", action="store_true", help="Open the local URL after binding")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if args.open_browser and not args.serve:
        parser.error("--open-browser requires --serve")
    out = build(args.out,rpg_preview=args.rpg_preview,achievement_preview=args.achievement_preview,room_preview=args.room_preview)
    print(f"Built {sum(p.is_file() for p in out.rglob('*'))} files: {out}", flush=True)
    if args.serve:
        handler = partial(SimpleHTTPRequestHandler, directory=str(out))
        with ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
            print(f"Preview: http://127.0.0.1:{server.server_port}/ (Ctrl+C to stop)", flush=True)
            if args.open_browser:
                opener = Timer(0.2, webbrowser.open, args=(f"http://127.0.0.1:{server.server_port}/",))
                opener.daemon = True
                opener.start()
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass

if __name__ == "__main__":
    main()
