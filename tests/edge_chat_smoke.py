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
  check($("companion-stage").dataset.mood==="happy","mood");
  check(localStorage.getItem("sye-chat-history-v1")===null,"default private");
  $("chat-preferences").open=true;
  $("chat-nickname").value="Tester";$("chat-persona").value="focused";
  $("chat-welcome").value="Custom hello";$("chat-save").checked=true;submit("chat-settings");
  check($("chat-greeting").textContent==="Custom hello","welcome");
  send("<img src=x onerror=alert(1)>");
  check(count()===4&&!$("chat-log").querySelector("img"),"plain text");
  send("编译失败");check($("companion-stage").dataset.mood==="focused","focused");
  check(JSON.parse(localStorage.getItem("sye-chat-history-v1")).length===6,"stored");
  let exportPromise, name;
  const make=URL.createObjectURL, click=HTMLAnchorElement.prototype.click;
  URL.createObjectURL=b=>{exportPromise=b.text();return "blob:test";};
  HTMLAnchorElement.prototype.click=function(){name=this.download;};
  $("chat-export").click();
  const data=JSON.parse(await exportPromise);
  URL.createObjectURL=make;HTMLAnchorElement.prototype.click=click;
  check(data.schema===1&&data.messages.length===6&&name.endsWith(".json"),"export blob");
  $("chat-close").click();
  // A fresh document on the same origin proves history and settings restoration.
  const frame=document.createElement("iframe");
  frame.width="390";frame.height="844";frame.style.position="absolute";frame.style.left="0";
  const loaded=new Promise((resolve,reject)=>{frame.onload=resolve;frame.onerror=reject;});
  frame.src="./index.html?child=1";document.body.append(frame);await loaded;
  const doc=frame.contentDocument, get=id=>doc.getElementById(id);
  get("lumi-chat-open").click();
  check(doc.querySelectorAll(".chat-message").length===6,"reload history");
  check(get("chat-greeting").textContent==="Custom hello","reload prefs");
  check(get("lumi-chat").scrollWidth<=get("lumi-chat").clientWidth,"mobile dialog");
  get("chat-save").checked=false;get("chat-settings").requestSubmit();
  check(localStorage.getItem("sye-chat-history-v1")===null,"disable persistence");
  check(doc.querySelectorAll(".chat-message").length===6,"retain current");
  get("chat-clear").click();get("chat-clear-no").click();
  check(doc.querySelectorAll(".chat-message").length===6,"cancel clear");
  get("chat-clear").click();get("chat-clear-yes").click();
  check(doc.querySelectorAll(".chat-message").length===0,"clear");
  get("chat-reset-settings").click();check(get("chat-nickname").value==="旅人","reset");
  get("chat-close").click();check(!get("lumi-chat").open,"close");
  check(doc.documentElement.scrollWidth<=frame.contentWindow.innerWidth,"mobile page");
  check(doc.documentElement.dataset.theme!==initialTheme && doc.documentElement.dataset.motion==="off","theme and motion persistence");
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
        (out/"chat-check.js").write_text(CHECK,encoding="utf-8")
        class Handler(SimpleHTTPRequestHandler):
            def log_message(self,*_): pass
        server=ThreadingHTTPServer(("127.0.0.1",0),partial(Handler,directory=str(base)))
        thread=Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            result=subprocess.run([str(edge),"--headless=new","--disable-gpu","--no-first-run","--no-default-browser-check",
               "--disable-background-networking","--user-data-dir="+str(base/"edge-profile"),"--dump-dom","--virtual-time-budget=8000",
               f"http://127.0.0.1:{server.server_port}/SYeShare/chat-check.html"],capture_output=True,timeout=25)
            data=result.stdout.decode("utf-8",errors="replace")
            if result.returncode or 'data-test-result="CHAT_PASS"' not in data:
                import re
                print(re.findall(r'data-test-result="[^"]*"',data))
                print(result.stderr.decode(errors="replace")[-1200:])
                raise SystemExit("Edge chat check failed")
            print("Edge chat PASS: reply, mood, greeting, opt-in storage, export payload, fresh document, 390px dialog, clear, reset")
        finally:
            server.shutdown();server.server_close();thread.join(timeout=2)
if __name__=="__main__":
    main()
