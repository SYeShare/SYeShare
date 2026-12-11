"""Edge checks for public pending and isolated synthetic RPG views."""
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from functools import partial
import sys
import shutil
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scripts.build_site import build, ROOT
from scripts import sync_rpg, render_rpg

CHECK=r"""
(async()=>{
 const check=(ok,label)=>{if(!ok)throw Error(label)};
 const wait=ms=>new Promise(r=>setTimeout(r,ms));
 try{
  const panel=document.querySelector('[data-rpg-mode]');
  check(panel.dataset.rpgMode==='pending',"public mode");
  check(document.querySelector('#rpg-level').textContent==='Lv. —',"no fabricated level");
  check(document.querySelectorAll('[data-skill]').length===6,"six skills");
  const skill=document.querySelector('[data-skill] summary');
  skill.focus();skill.click();check(skill.parentElement.open,"native skill details");
  document.querySelector('.rpg-rules summary').click();
  check(document.querySelector('.rpg-rules').open,"native rules");
  const theme=document.documentElement.dataset.theme;
  document.querySelector('#theme-toggle').click();
  check(document.documentElement.dataset.theme!==theme,"theme");
  const frame=document.createElement('iframe');
  frame.width='390';frame.height='900';
  const loaded=new Promise((resolve,reject)=>{frame.onload=resolve;frame.onerror=reject});
  frame.src='./preview/index.html';document.body.append(frame);await loaded;
  const doc=frame.contentDocument;
  check(doc.querySelector('[data-rpg-mode]').dataset.rpgMode==='preview',"synthetic mode");
  check(doc.querySelector('#rpg-level').textContent==='Lv. 3',"preview level");
  check(doc.querySelector('#rpg-xp').textContent==='220',"preview xp");
  check(doc.querySelector('#rpg-progress').value===20,"preview progress");
  check(doc.querySelector('#rpg-notice').textContent.includes('非真实'),"preview label");
  for(const width of [320,390,768,1440]){
   frame.width=String(width);await wait(100);
   check(doc.documentElement.scrollWidth<=frame.contentWindow.innerWidth,"layout "+width);
   const grid=doc.querySelector('.rpg-grid');
   check(grid.scrollWidth<=grid.clientWidth,"rpg grid "+width);
  }
  frame.remove();
  document.body.dataset.rpgTest='PASS';
 }catch(e){document.body.dataset.rpgTest='FAIL:'+e.message}
})();
"""
def main():
    edge=Path(os.environ.get("ProgramFiles(x86)",r"C:\Program Files (x86)"))/"Microsoft/Edge/Application/msedge.exe"
    if not edge.is_file(): raise SystemExit("Edge not installed")
    with TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        base=Path(tmp).resolve()
        root=base/"source"
        shutil.copytree(ROOT,root,ignore=shutil.ignore_patterns(".git",".build","__pycache__"))
        # This is a deliberately pending fixture even after real initialization.
        for name in (sync_rpg.LEDGER,sync_rpg.STATE,sync_rpg.MANIFEST):
            (root/name).unlink(missing_ok=True)
        view=render_rpg.load_view(root)
        for theme,name in sync_rpg.CARDS.items():
            (root/name).write_bytes(render_rpg.render_svg(view,theme).encode("utf-8"))
        out=build(base/"site",root)
        preview=build(root/".build/rpg-preview/site",root,rpg_preview=True)
        shutil.copytree(preview,out/"preview")
        page=(out/"index.html").read_text(encoding="utf-8")
        (out/"check.html").write_text(page.replace("</body>",'<script src="./check.js" defer></script></body>'),encoding="utf-8")
        (out/"check.js").write_text(CHECK,encoding="utf-8")
        class Handler(SimpleHTTPRequestHandler):
            def log_message(self,*_): pass
        server=ThreadingHTTPServer(("127.0.0.1",0),partial(Handler,directory=str(out)))
        thread=Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            result=subprocess.run([str(edge),"--headless=new","--disable-gpu","--no-first-run","--no-default-browser-check","--disable-background-networking","--user-data-dir="+str(base/"profile"),"--dump-dom","--virtual-time-budget=8000",f"http://127.0.0.1:{server.server_port}/check.html"],capture_output=True,timeout=30)
            html=result.stdout.decode("utf-8",errors="replace")
            if result.returncode or 'data-rpg-test="PASS"' not in html:
                import re
                print(re.findall(r'data-rpg-test="[^"]*"',html))
                print(result.stderr.decode(errors="replace")[-1000:])
                raise SystemExit("Edge RPG check failed")
            print("Edge RPG PASS: pending and preview, native details, theme, 320/390/768/1440 layouts")
        finally:
            server.shutdown();server.server_close();thread.join(timeout=2)
if __name__=="__main__":
    main()
