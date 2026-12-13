"""Edge smoke test for the isolated achievement preview."""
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

CHECK=r"""
(async()=>{
 const check=(ok,label)=>{if(!ok)throw Error(label)};
 try{
  const frame=document.createElement('iframe');frame.width='320';frame.height='900';
  const loaded=new Promise((resolve,reject)=>{frame.onload=resolve;frame.onerror=reject});
  frame.src='./index.html';document.body.append(frame);await loaded;
  const doc=frame.contentDocument,win=frame.contentWindow;
  const cards=[...doc.querySelectorAll('[data-achievement]')];
  const visible=()=>cards.filter(c=>!c.hidden).length;
  const select=(id,value)=>{const e=doc.getElementById(id);e.value=value;e.dispatchEvent(new win.Event('change'))};
  check(cards.length===24&&visible()===24,"initial");
  select('achievement-status','unlocked');check(visible()===6,"unlocked");
  select('achievement-category','成长');check(visible()===0&&!doc.getElementById('achievement-empty').hidden,"empty");
  select('achievement-status','all');check(visible()===6,"category");
  select('achievement-category','all');check(visible()===24&&doc.getElementById('achievement-empty').hidden,"reset");
  for(const width of [320,390,768,1440]){
   frame.width=String(width);await new Promise(r=>setTimeout(r,100));
   check(doc.documentElement.scrollWidth<=win.innerWidth,"layout "+width);
  }
  doc.querySelector('.achievement-summary summary').click();
  check(doc.querySelector('.achievement-summary').open,"summary");
  const theme=doc.documentElement.dataset.theme;
  doc.querySelector('#theme-toggle').click();
  check(doc.documentElement.dataset.theme!==theme,"theme");
  const summaries=[...doc.querySelectorAll('.achievement-summary>div')];
  check(summaries.filter(x=>win.getComputedStyle(x).display!=='none').length===1,"themed summary");
  const plain=document.createElement('iframe');plain.setAttribute('sandbox','allow-same-origin');
  const staticLoaded=new Promise(resolve=>plain.onload=resolve);plain.src='./index.html';document.body.append(plain);await staticLoaded;
  check(plain.contentDocument.querySelectorAll('[data-achievement]:not([hidden])').length===24,"static cards");
  check(plain.contentDocument.querySelector('.achievement-filters').hidden,"static filter hidden");
  document.body.dataset.achievementTest='PASS';
 }catch(e){document.body.dataset.achievementTest='FAIL:'+e.message}
})();
"""

def main():
    edge=Path(os.environ.get("ProgramFiles(x86)",r"C:\Program Files (x86)"))/"Microsoft/Edge/Application/msedge.exe"
    if not edge.is_file():
        raise SystemExit("Edge not installed")
    with TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        base=Path(tmp).resolve()
        root=base/"source"
        shutil.copytree(ROOT,root,ignore=shutil.ignore_patterns(".git",".build","__pycache__"))
        out=build(root/".build/rpg-preview/site/achievements",root,achievement_preview=True)
        (out/"check.html").write_text('<!doctype html><meta charset="utf-8"><body><script src="check.js" defer></script></body>',encoding="utf-8")
        (out/"check.js").write_text(CHECK,encoding="utf-8")
        class Handler(SimpleHTTPRequestHandler):
            def log_message(self,*_): pass
        server=ThreadingHTTPServer(("127.0.0.1",0),partial(Handler,directory=str(out)))
        thread=Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            result=subprocess.run([str(edge),"--headless=new","--disable-gpu","--no-first-run","--no-default-browser-check","--disable-background-networking","--user-data-dir="+str(base/"profile"),"--dump-dom","--virtual-time-budget=8000",f"http://127.0.0.1:{server.server_port}/check.html"],capture_output=True,timeout=30)
            html=result.stdout.decode("utf-8",errors="replace")
            if result.returncode or 'data-achievement-test="PASS"' not in html:
                import re
                print(re.findall(r'data-achievement-test="[^"]*"',html))
                print(result.stderr.decode(errors="replace")[-1000:])
                raise SystemExit("Edge achievement check failed")
            print("Edge achievement PASS: filters, empty, themes, 320/390/768/1440, static fallback")
        finally:
            server.shutdown();server.server_close();thread.join(timeout=2)

if __name__=="__main__":
    main()
