"""Verify the SVG's actual SMIL timeline in Edge (no personal browser profile)."""
import os
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1]
CHECK=r"""
(async()=>{
 const svg=document.querySelector("svg");
 const fail=m=>{throw Error(m);};
 const check=(v,m)=>{if(!v)fail(m);};
 const food=[...svg.querySelectorAll(".moving [data-food]")];
 const segments=[...svg.querySelectorAll("[data-segment]")];
 const visible=n=>Number(getComputedStyle(n).opacity)>.5;
 const length=()=>segments.filter(visible).length;
 const seek=async t=>{svg.setCurrentTime(t);await new Promise(r=>setTimeout(r,40));};
 try{
  svg.pauseAnimations();await seek(0);
  check(length()===4,"initial length");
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
   await seek(time);
   const m=svg.querySelector('[data-segment="0"]').transform.animVal.getItem(0).matrix;
   check(Math.abs(m.e-Number(n.getAttribute("x")))<.02&&Math.abs(m.f-Number(n.getAttribute("y")))<.02,"head reaches food "+i);
  }
  if(events.length){
   await seek(events[0].duration-.1);
   check(food.every(n=>!visible(n)),"all food consumed");
   check(length()===Math.min(32,4+food.length),"final length");
   await seek(events[0].duration+.05);
   check(length()===4&&food.every(visible),"loop reset");
  }
  const image=document.querySelector("img");
  if(!image.complete)await new Promise((resolve,reject)=>{image.onload=resolve;image.onerror=reject;});
  check(image.naturalWidth===900,"SVG image loads");
  document.body.dataset.snakeResult="PASS:"+food.length;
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
            budget=3000+120*(svg.count("data-food=")//2)
            (base/name).write_text(svg,encoding="utf-8")
            html=base/f"{theme}.html"
            html.write_text('<!doctype html><meta charset="utf-8"><body>'+svg+
                f'<img src="{name}"><script>'+CHECK+'</script></body>',encoding="utf-8")
            result=subprocess.run([str(edge),"--headless=new","--disable-gpu","--no-first-run",
                "--no-default-browser-check","--disable-background-networking",
                "--user-data-dir="+str(base/("edge-"+theme)),"--dump-dom",
                f"--virtual-time-budget={budget}",html.as_uri()],capture_output=True,timeout=60)
            output=result.stdout.decode("utf-8",errors="replace")
            match=re.search(r'data-snake-result="(PASS:[0-9]+)"',output)
            if result.returncode or not match:
                print(re.findall(r'data-snake-result="[^"]*"',output))
                print(result.stderr.decode(errors="replace")[-1500:])
                raise SystemExit("SVG timeline test failed: "+theme)
            print(theme+": "+match.group(1)+" active days, per-food growth, head alignment and loop reset")
if __name__=="__main__":
    main()
