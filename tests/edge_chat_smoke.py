"""Independent Edge headless check; uses a disposable browser profile and localhost."""
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from functools import partial
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.build_site import build

CHECK = r"""
(async()=>{
 const $=id=>document.getElementById(id);
 const check=(ok,label)=>{if(!ok)throw Error(label);};
 const submit=(id)=>$(id).requestSubmit();
 const count=()=>document.querySelectorAll(".chat-message").length;
 const send=t=>{$("chat-input").value=t;submit("chat-form");};
 try{
  const initialTheme=document.documentElement.dataset.theme;
  const wait=ms=>new Promise(r=>setTimeout(r,ms));
  const root=document.documentElement;
  check(document.querySelector('meta[name="site-version"]').content===__EXPECTED_VERSION__,"version");
  check(document.querySelector('link[rel="icon"]').getAttribute("href").endsWith(".svg"),"svg favicon");
  if(root.dataset.motion==="off") $("motion-toggle").click();
  await wait(100);
  check(getComputedStyle(document.querySelector(".meteor")).animationName!=="none","motion enabled");
  root.dataset.heroVisible="false";
  check(getComputedStyle(document.querySelector(".meteor")).animationPlayState==="paused","offscreen background");
  root.dataset.pageHidden="true";
  check(getComputedStyle(document.querySelector(".character-button")).animationPlayState==="paused","background character");
  root.dataset.pageHidden="false";root.dataset.heroVisible="true";
  $("companion-stage").dataset.visible="false";
  check(getComputedStyle(document.querySelector(".character-button")).animationPlayState==="paused","offscreen character");
  $("companion-stage").dataset.visible="true";
  check(getComputedStyle(document.querySelector(".character-button")).animationPlayState==="running","resume");
  $("lumi-panel").open=true;
  for(const mood of ["normal","happy","surprised","focused","sleepy"]){
    document.querySelector('[data-lumi-mood="'+mood+'"]').click();
    check($("companion-stage").dataset.mood===mood,"mood "+mood);
  }
  $("lumi-reset").click();
  check($("companion-stage").dataset.mood==="normal","reset character");
  $("lumi-panel").open=false;

  $("theme-toggle").click();check(document.documentElement.dataset.theme!==initialTheme,"theme");
  if(document.documentElement.dataset.motion!=="off") $("motion-toggle").click();
  check(getComputedStyle(document.querySelector(".meteor")).animationName==="none","motion");
  $("project-search").value="dsh-typing";$("project-search").dispatchEvent(new Event("input"));
  check(document.querySelectorAll("[data-project]:not([hidden])").length===1,"search");
  $("project-reset").click();check(document.querySelectorAll("[data-project]:not([hidden])").length===3,"reset projects");
  $("character-button").click();check($("companion-stage").dataset.mood==="happy","character click");
  $("lumi-chat-open").click();check($("lumi-chat").open,"open");
  send("   ");check(count()===0,"blank");
  check(/早上好|下午好|晚上好|夜深了/.test($("chat-greeting").textContent),"time greeting");
  send("你好");check(count()===2,"reply");
  check(document.querySelector(".chat-message").textContent.includes("你好"),"initial message");
  check($("companion-stage").dataset.mood==="happy","mood");
  check(localStorage.getItem("sye-chat-history-v1")===null,"default private");
  $("chat-preferences").open=true;
  $("chat-nickname").value="Tester";$("chat-persona").value="focused";
  $("chat-welcome").value="Custom hello";$("chat-save").checked=true;submit("chat-settings");
  check($("chat-greeting").textContent==="Custom hello","welcome");
  send("<img src=x onerror=alert(1)>");
  check(count()===4&&!$("chat-log").querySelector("img"),"plain text");
  send("编译失败");check($("companion-stage").dataset.mood==="focused","focused");
  check(document.querySelector(".chat-message").textContent.includes("你好"),"retained history");
  check(JSON.parse(localStorage.getItem("sye-chat-history-v1")).length===6,"stored");
  let exportPromise, name;
  const make=URL.createObjectURL, click=HTMLAnchorElement.prototype.click;
  URL.createObjectURL=b=>{exportPromise=b.text();return "blob:test";};
  HTMLAnchorElement.prototype.click=function(){name=this.download;};
  $("chat-export").click();
  const data=JSON.parse(await exportPromise);
  URL.createObjectURL=make;HTMLAnchorElement.prototype.click=click;
  check(data.schema===1&&data.messages.length===6&&name.endsWith(".json"),"export blob");
  const retained=document.querySelector(".chat-message");
  send("hello");check(retained===document.querySelector(".chat-message"),"incremental nodes");
  for(let i=0;i<52;i++)send("测试 "+i+" "+("x".repeat(470)));
  check(count()===100 && JSON.parse(localStorage.getItem("sye-chat-history-v1")).length===100,"history bound");
  $("chat-close").click();
  // A fresh document on the same origin proves history and settings restoration.
  const frame=document.createElement("iframe");
  frame.width="390";frame.height="844";frame.style.position="absolute";frame.style.left="0";
  const loaded=new Promise((resolve,reject)=>{frame.onload=resolve;frame.onerror=reject;});
  frame.src="./index.html?child=1";document.body.append(frame);await loaded;
  const doc=frame.contentDocument, get=id=>doc.getElementById(id);
  get("lumi-chat-open").click();
  check(doc.querySelectorAll(".chat-message").length===100,"reload history");
  check(get("chat-greeting").textContent==="Custom hello","reload prefs");
  check(get("lumi-chat").scrollWidth<=get("lumi-chat").clientWidth,"mobile dialog");
  get("chat-clear").click();get("chat-clear-yes").click();await wait(100);
  check(count()===0,"other tab clear sync");
  get("chat-input").value="你好";get("chat-form").requestSubmit();await wait(100);
  check(count()===2,"other tab message sync");
  check(JSON.parse(localStorage.getItem("sye-chat-history-v1")).length===2,"no stale history resurrection");
  get("chat-save").checked=false;get("chat-settings").requestSubmit();
  check(localStorage.getItem("sye-chat-history-v1")===null,"disable persistence");
  check(doc.querySelectorAll(".chat-message").length===2,"retain current");
  await wait(100);send("hello");check(localStorage.getItem("sye-chat-history-v1")===null,"other tab opt-out");
  get("chat-clear").click();get("chat-clear-no").click();
  check(doc.querySelectorAll(".chat-message").length===2,"cancel clear");
  get("chat-clear").click();get("chat-clear-yes").click();
  check(doc.querySelectorAll(".chat-message").length===0,"clear");
  get("chat-reset-settings").click();check(get("chat-nickname").value==="旅人","reset");
  get("chat-close").click();check(!get("lumi-chat").open,"close");
  check(doc.documentElement.scrollWidth<=frame.contentWindow.innerWidth,"mobile page");
  check(doc.documentElement.dataset.theme!==initialTheme && doc.documentElement.dataset.motion==="off","theme and motion persistence");
  for(const width of [320,390,768,1440]){
    frame.width=String(width);await wait(100);
    check(doc.documentElement.scrollWidth<=frame.contentWindow.innerWidth,"layout "+width);
    get("lumi-chat-open").click();
    check(get("lumi-chat").scrollWidth<=get("lumi-chat").clientWidth,"dialog "+width);
    get("chat-close").click();
  }
  localStorage.setItem("sye-chat-settings-v1",JSON.stringify({save:true}));
  localStorage.setItem("sye-chat-history-v1",JSON.stringify([{role:"user",text:"bad",at:"invalid"},{role:"user",text:"valid",at:"2026-12-02T01:23:45Z"}]));
  await wait(100);get("lumi-chat-open").click();
  check(doc.querySelectorAll(".chat-message").length===1,"malformed history filter");
  check(doc.querySelector(".chat-message p").textContent==="valid","valid history kept");
  localStorage.setItem("sye-chat-history-v1","{invalid json");await wait(100);
  check(doc.querySelectorAll(".chat-message").length===0,"invalid JSON recovery");
  get("chat-reset-settings").click();get("chat-close").click();
  get("lumi-reset").click();
  await wait(26000);
  check(get("companion-stage").dataset.mood==="sleepy","25 second idle");
  get("character-button").click();
  check(get("companion-stage").dataset.mood==="happy","wake");

  document.body.dataset.testResult="CHAT_PASS";
 }catch(e){document.body.dataset.testResult="CHAT_FAIL:"+e.message;}
})();
"""
def main():
    edge=Path(os.environ.get("ProgramFiles(x86)",r"C:\Program Files (x86)"))/"Microsoft/Edge/Application/msedge.exe"
    if not edge.is_file(): raise SystemExit("Edge not installed")
    with TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        base=Path(tmp); out=build(base/"SYeShare")
        # A separate harness only in the temporary output; deployed source remains unchanged.
        html=(out/"index.html").read_text(encoding="utf-8")
        (out/"chat-check.html").write_text(html.replace("</head>",'<script src="./chat-check.js" defer></script></head>'),encoding="utf-8")
        import json
        version=(Path(__file__).resolve().parents[1]/"VERSION").read_text(encoding="utf-8").strip()
        (out/"chat-check.js").write_text(CHECK.replace("__EXPECTED_VERSION__",json.dumps(version)),encoding="utf-8")
        class Handler(SimpleHTTPRequestHandler):
            def log_message(self,*_): pass
        server=ThreadingHTTPServer(("127.0.0.1",0),partial(Handler,directory=str(base)))
        thread=Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            result=subprocess.run([str(edge),"--headless=new","--disable-gpu","--no-first-run","--no-default-browser-check",
               "--disable-background-networking","--user-data-dir="+str(base/"edge-profile"),"--dump-dom","--virtual-time-budget=42000",
               f"http://127.0.0.1:{server.server_port}/SYeShare/chat-check.html"],capture_output=True,timeout=25)
            data=result.stdout.decode("utf-8",errors="replace")
            if result.returncode or 'data-test-result="CHAT_PASS"' not in data:
                import re
                print(re.findall(r'data-test-result="[^"]*"',data))
                print(result.stderr.decode(errors="replace")[-1200:])
                raise SystemExit("Edge chat check failed")
            print("Edge regression PASS: chat, history limit, incremental DOM, export, 320/390/768/1440 layouts, visibility pause, themes, project filter, five moods, 25s idle/wake, cross-tab sync and malformed history")
        finally:
            server.shutdown();server.server_close();thread.join(timeout=2)
if __name__=="__main__":
    main()
