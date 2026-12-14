"""Edge smoke test for isolated pixel room preview."""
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
  const loaded=new Promise(resolve=>frame.onload=resolve);
  frame.src='./index.html';document.body.append(frame);await loaded;
  const doc=frame.contentDocument,win=frame.contentWindow;
  const cards=[...doc.querySelectorAll('[data-room-level]')];
  check(cards.length===6,"six scenes");
  for(const theme of ['dark','light']){
   doc.documentElement.dataset.theme=theme;
   for(const width of [320,390,768,1440]){
    frame.width=String(width);await new Promise(r=>setTimeout(r,100));
    check(doc.documentElement.scrollWidth<=win.innerWidth,"layout "+theme+" "+width);
    for(const c of cards){
     const svg=c.querySelector('.room-'+theme+' svg');
     check(svg.getBoundingClientRect().width>0,"visible room");
     check(svg.getBoundingClientRect().right<=c.getBoundingClientRect().right+1,"scene width");
     const bounds=svg.getBBox();
     check(bounds.x>=0&&bounds.y>=0&&bounds.x+bounds.width<=900.01&&bounds.y+bounds.height<=565.01,"svg bounds "+c.dataset.roomLevel);
    }
   }
  }
  const room=doc.getElementById('pixel-room'),stage=room.querySelector('.room-stage');
  const monitor=room.querySelector('[data-room-slot="monitor"]'),lamp=room.querySelector('[data-room-slot="lamp"]'),day=room.querySelector('#room-day');
  const choose=(node,value)=>{node.value=value;node.dispatchEvent(new win.Event('change'))};
  const shown=id=>[...stage.querySelectorAll('[data-room-item="'+id+'"]')].every(n=>n.getAttribute('display')!=='none');
  check(monitor.dataset.roomDefault==='dual-monitor'&&shown('dual-monitor')&&!shown('pc'),"default variant");
  check(!Array.from(monitor.options).some(x=>x.value==='server-rack'),"locked options");
  choose(monitor,'pc');choose(lamp,'none');choose(day,'night');
  check(shown('pc')&&!shown('dual-monitor')&&!shown('lamp')&&stage.dataset.day==='night',"selection");
  const saved=JSON.parse(win.localStorage.getItem('sye-room-preview-layout-v1'));
  check(saved.slots.monitor==='pc'&&saved.slots.lamp==='none'&&saved.day_mode==='night',"saved settings");
  win.localStorage.setItem('sye-room-layout-v1','unchanged');
  const again=document.createElement('iframe');const againLoaded=new Promise(resolve=>again.onload=resolve);again.src='./index.html';document.body.append(again);await againLoaded;
  check(again.contentDocument.querySelector('[data-room-slot="monitor"]').value==='pc',"refresh restores");
  again.contentDocument.querySelector('#room-reset').click();
  check(again.contentDocument.querySelector('[data-room-slot="monitor"]').value==='auto'&&win.localStorage.getItem('sye-room-preview-layout-v1')===null,"reset");
  check(win.localStorage.getItem('sye-room-layout-v1')==='unchanged',"isolated storage");
  win.localStorage.setItem('sye-room-preview-layout-v1',JSON.stringify({schema:1,slots:{monitor:'server-rack',lamp:'pc'},day_mode:'bad'}));
  const invalid=document.createElement('iframe');const invalidLoaded=new Promise(resolve=>invalid.onload=resolve);invalid.src='./index.html';document.body.append(invalid);await invalidLoaded;
  check(invalid.contentDocument.querySelector('[data-room-slot="monitor"]').value==='auto'&&invalid.contentDocument.querySelector('#room-day').value==='auto',"invalid restore");
  invalid.contentDocument.querySelector('#room-reset').click();
  for(const value of ['{broken',JSON.stringify({schema:99,slots:{monitor:'pc'},day_mode:'night'})]){
   win.localStorage.setItem('sye-room-preview-layout-v1',value);
   const f=document.createElement('iframe');const ready=new Promise(resolve=>f.onload=resolve);f.src='./index.html';document.body.append(f);await ready;
   check(f.contentDocument.querySelector('[data-room-slot="monitor"]').value==='auto'&&f.contentDocument.querySelector('#room-day').value==='auto',"bad JSON/schema fallback");
   f.remove();
  }
  win.localStorage.removeItem('sye-room-preview-layout-v1');
  const blocked=document.createElement('iframe');const blockedReady=new Promise(resolve=>blocked.onload=resolve);blocked.src='./blocked-storage.html';document.body.append(blocked);await blockedReady;
  const blockedRoom=blocked.contentDocument.getElementById('pixel-room'),blockedMonitor=blockedRoom.querySelector('[data-room-slot="monitor"]');
  blockedMonitor.value='pc';blockedMonitor.dispatchEvent(new blocked.contentWindow.Event('change'));
  check(blockedRoom.querySelector('#room-status').textContent.includes('临时')&&blockedRoom.querySelector('[data-room-item="pc"]').getAttribute('display')==='inline',"storage disabled fallback");
  blockedRoom.querySelector('#room-reset').click();
  check(blockedMonitor.value==='auto',"storage disabled reset");
  blocked.remove();
  const theme=doc.documentElement.dataset.theme;
  doc.querySelector('#theme-toggle').click();
  check(doc.documentElement.dataset.theme!==theme,"theme toggle");
  const plain=document.createElement('iframe');plain.setAttribute('sandbox','allow-same-origin');
  const staticLoaded=new Promise(resolve=>plain.onload=resolve);plain.src='./index.html';document.body.append(plain);await staticLoaded;
  check(plain.contentDocument.querySelectorAll('[data-room-level]').length===6,"static rooms");
  check(plain.contentDocument.querySelector('.room-dark svg').getBoundingClientRect().width>0,"static SVG");
  check(plain.contentDocument.querySelector("#pixel-room .room-settings").hidden,"static controls hidden");
  document.body.dataset.roomTest='PASS';
 }catch(e){document.body.dataset.roomTest='FAIL:'+e.message}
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
        out=build(root/".build/rpg-preview/site/room",root,room_preview=True)
        source=(out/"index.html").read_text(encoding="utf-8")
        blocked='<script>Object.defineProperty(window,"localStorage",{get(){throw Error("blocked storage")}});</script>'
        (out/"blocked-storage.html").write_text(source.replace("<head>","<head>"+blocked,1),encoding="utf-8")
        (out/"check.html").write_text('<!doctype html><meta charset="utf-8"><body><script src="check.js" defer></script></body>',encoding="utf-8")
        (out/"check.js").write_text(CHECK,encoding="utf-8")
        class Handler(SimpleHTTPRequestHandler):
            def log_message(self,*_): pass
        server=ThreadingHTTPServer(("127.0.0.1",0),partial(Handler,directory=str(out)))
        thread=Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            result=subprocess.run([str(edge),"--headless=new","--disable-gpu","--no-first-run","--no-default-browser-check","--disable-background-networking","--user-data-dir="+str(base/"profile"),"--dump-dom","--virtual-time-budget=8000",f"http://127.0.0.1:{server.server_port}/check.html"],capture_output=True,timeout=30)
            html=result.stdout.decode("utf-8",errors="replace")
            if result.returncode or 'data-room-test="PASS"' not in html:
                import re
                print(re.findall(r'data-room-test="[^"]*"',html))
                print(result.stderr.decode(errors="replace")[-1000:])
                raise SystemExit("Edge room check failed")
            print("Edge room PASS: six scenes, themes, bounds, four widths, layout choices, storage/fallback/reset, static fallback")
        finally:
            server.shutdown();server.server_close();thread.join(timeout=2)

if __name__=="__main__":
    main()