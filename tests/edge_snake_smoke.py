"""Verify the SVG's actual SMIL timeline in Edge (no personal browser profile)."""
import os
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from functools import partial
from threading import Thread

ROOT=Path(__file__).resolve().parents[1]
CHECK=r"""
(async()=>{
 const svg=document.querySelector("svg");
 const fail=m=>{throw Error(m);};
 const check=(v,m)=>{if(!v)fail(m);};
 const food=[...svg.querySelectorAll(".moving [data-food]")];
 const segments=[...svg.querySelectorAll("[data-segment]")];
 const visible=n=>Number(getComputedStyle(n).opacity)>.5 && n.getClientRects().length>0 && !n.closest("[hidden]") && [...(function*(v){while(v){yield v;v=v.parentElement;}})(n)].every(v=>getComputedStyle(v).display!=="none"&&getComputedStyle(v).visibility!=="hidden");
 const length=()=>segments.filter(visible).length;
 const head=()=>svg.querySelector('[data-segment="0"]').transform.animVal.getItem(0).matrix;
 const counter=(k,l=Math.min(32,4+k),returning=false)=>{const labels=[...svg.querySelectorAll("[data-count]")].filter(visible);return labels.length===1&&labels[0].dataset.count===String(k)&&labels[0].dataset.length===String(l)&&labels[0].dataset.returning===String(Number(returning));};
 const seek=async t=>{svg.setCurrentTime(t);await new Promise(r=>setTimeout(r,40));};
 try{
  svg.pauseAnimations();await seek(0);
  check(length()===4,"initial length");
  check(Math.abs(head().e-60)<.02&&Math.abs(head().f-49)<.02,"fixed start");
  check(counter(0),"initial counter");
  check(food.every(visible),"initial food");
  const events=food.map(n=>{
   const a=n.querySelector("animate");
   const duration=parseFloat(a.getAttribute("dur"))/1000;
   const time=Number(a.getAttribute("keyTimes").split(";")[1])*duration;
   return {n,time,duration};
  }).sort((a,b)=>a.time-b.time);
  for(let i=0;i<events.length;i++){
   const {n,time}=events[i];
   await seek(time-.005);
   check(visible(n),"before food "+i);
   check(length()===Math.min(32,4+i),"before growth "+i);
   await seek(time+.005);
   check(!visible(n),"after food "+i+" opacity "+getComputedStyle(n).opacity+" time "+svg.getCurrentTime()+" target "+time);
   check(length()===Math.min(32,5+i),"after growth "+i);
   check(counter(i+1,Math.min(32,5+i),i===events.length-1),"counter after food "+i);
   await seek(time);
   const m=svg.querySelector('[data-segment="0"]').transform.animVal.getItem(0).matrix;
   check(Math.abs(m.e-Number(n.getAttribute("x")))<.02&&Math.abs(m.f-Number(n.getAttribute("y")))<.02,"head reaches food "+i);
  }
  if(events.length){
   const last=events[events.length-1].time,duration=events[0].duration;
   await seek(last+.005);const before=[head().e,head().f];
   await seek(last+.055);check(Math.abs(head().e-before[0])+Math.abs(head().f-before[1])>1,"no pause after last meal");
   await seek((last+duration)/2);
   check(food.every(n=>!visible(n)),"food stays eaten during return");
   check(counter(food.length,length(),true),"return counter");
   await seek(duration-.001);
   check(Math.abs(head().e-60)+Math.abs(head().f-49)<.2,"head arrives at start before loop");
   check(food.every(n=>!visible(n)),"no early reset");
   await seek(duration+.001);
   check(length()===4&&food.every(visible),"loop reset");
   check(counter(0)&&Math.abs(head().e-60)+Math.abs(head().f-49)<.2,"continuous loop boundary");
   for(let i=0;i<4;i++){
    const m=svg.querySelector('[data-segment="'+i+'"]').transform.animVal.getItem(0).matrix;
    check(Math.abs(m.e-(60-i*15))+Math.abs(m.f-49)<.2,"docked body "+i);
   }
  }
  const image=document.querySelector("img");
  if(!image.complete)await new Promise((resolve,reject)=>{image.onload=resolve;image.onerror=reject;});
  check(image.naturalWidth===900,"SVG image loads");
  const canvas=document.createElement("canvas");canvas.width=900;canvas.height=204;
  const ctx=canvas.getContext("2d",{willReadFrequently:true});ctx.drawImage(image,0,0);
  const pixels=ctx.getImageData(0,40,900,135).data;
  let eyes=0;for(let j=0;j<pixels.length;j+=4){if(pixels[j]===32&&pixels[j+1]===32&&pixels[j+2]===56&&pixels[j+3]===255)eyes++;}
  check(eyes>=2,"embedded SVG must show snake head, not just grid");
  const reduced=matchMedia("(prefers-reduced-motion: reduce)").matches;
  if(new URLSearchParams(location.search).get("reduce")==="1")check(reduced,"forced reduced motion");
  document.body.dataset.snakeResult="PASS:"+food.length+":"+String(reduced);
 }catch(e){document.body.dataset.snakeResult="FAIL:"+e.message;}
})();
"""
def main():
    edge=Path(os.environ.get("ProgramFiles(x86)",r"C:\Program Files (x86)"))/"Microsoft/Edge/Application/msedge.exe"
    if not edge.is_file():
        raise SystemExit("Edge not installed")
    with TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        base=Path(tmp)
        for theme in ("light","dark"):
            name=f"growing-snake-{theme}.svg"
            svg=(ROOT/"assets/generated"/name).read_text(encoding="utf-8")
            # Allow the same checks when many more calendar days become active.
            budget=3000+120*svg.count("data-food=")
            (base/name).write_text(svg,encoding="utf-8")
            html=base/f"{theme}.html"
            html.write_text('<!doctype html><meta charset="utf-8"><body>'+svg+
                f'<img src="{name}"><script>'+CHECK+'</script></body>',encoding="utf-8")
            class Handler(SimpleHTTPRequestHandler):
                def log_message(self,*_): pass
            server=ThreadingHTTPServer(("127.0.0.1",0),partial(Handler,directory=str(base)))
            thread=Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                for reduced in (False, True):
                    flags=["--force-prefers-reduced-motion"] if reduced else []
                    result=subprocess.run([str(edge),"--headless=new","--disable-gpu","--no-first-run",
                        "--no-default-browser-check","--disable-background-networking",
                        "--user-data-dir="+str(base/("edge-"+theme+str(reduced))),"--dump-dom",
                        f"--virtual-time-budget={budget}",*flags,
                        f"http://127.0.0.1:{server.server_port}/{theme}.html?reduce={int(reduced)}"],capture_output=True,timeout=60)
                    output=result.stdout.decode("utf-8",errors="replace")
                    match=re.search(r'data-snake-result="(PASS:[0-9]+:(?:true|false))"',output)
                    if result.returncode or not match:
                        print(re.findall(r'data-snake-result="[^"]*"',output))
                        print(result.stderr.decode(errors="replace")[-1500:])
                        raise SystemExit("SVG timeline/image test failed: "+theme+" reduced="+str(reduced))
                    print(theme+" force-reduced="+str(reduced)+": "+match.group(1)+" (days:actual-reduced), visible embedded snake, growth and reset")
            finally:
                server.shutdown();server.server_close();thread.join(timeout=2)
if __name__=="__main__":
    main()
