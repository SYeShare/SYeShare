#!/usr/bin/env python3
"""Build a standalone, allowlisted GitHub Pages site, with no third-party packages."""
from pathlib import Path
import argparse
import shutil
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from functools import partial
try:
    from .lumi_rig import render as render_lumi
    from .project_cards import render as render_projects
except ImportError:  # direct script invocation
    from lumi_rig import render as render_lumi
    from project_cards import render as render_projects

ROOT = Path(__file__).resolve().parents[1]
FILES = {
    "site/index.html": "index.html",
    "site/styles.css": "styles.css",
    "site/app.js": "app.js",
    "site/lumi.js": "lumi.js",
    "site/projects.js": "projects.js",
    "site/chat.js": "chat.js",
    "assets/lumi/avatar.png": "assets/lumi/avatar.png",
    "assets/generated/developer-stats.svg": "assets/generated/developer-stats.svg",
    "assets/generated/contribution-city.svg": "assets/generated/contribution-city.svg",
}

def build(out, root=ROOT):
    out = Path(out).resolve()
    root = Path(root).resolve()
    if out == root or out in root.parents or out == root / "site":
        raise ValueError("Refusing to build over project sources")
    cards, media = render_projects(root)
    files = {**FILES, **media}
    allowed = set(files.values()) | {".nojekyll"}
    if out.exists():
        unexpected = [p for p in out.rglob("*") if p.is_symlink() or (p.is_file() and p.relative_to(out).as_posix() not in allowed)]
        if unexpected:
            raise ValueError("Output contains unexpected files: " + ", ".join(str(p) for p in unexpected[:5]))
    for src in files:
        if not (root / src).is_file():
            raise FileNotFoundError(src)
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
            target.write_text(template.replace(marker, render_lumi()).replace("<!-- PROJECT_CARDS -->", cards), encoding="utf-8", newline="\n")
        else:
            shutil.copyfile(root / src, target)
    (out / ".nojekyll").write_text("", encoding="utf-8")
    return out

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / ".build" / "site")
    parser.add_argument("--serve", action="store_true", help="Serve the built site on localhost only")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    out = build(args.out)
    print(f"Built {sum(p.is_file() for p in out.rglob('*'))} files: {out}", flush=True)
    if args.serve:
        handler = partial(SimpleHTTPRequestHandler, directory=str(out))
        with ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
            print(f"Preview: http://127.0.0.1:{args.port}/ (Ctrl+C to stop)", flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass

if __name__ == "__main__":
    main()
