(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const modal = $("lumi-chat"), open = $("lumi-chat-open"), log = $("chat-log"), input = $("chat-input");
  const SETTINGS = "sye-chat-settings-v1", HISTORY = "sye-chat-history-v1", LIMIT = 100;
  const defaults = {nickname:"旅人", persona:"warm", welcome:"", time:true, save:false};
  const personas = ["warm","energetic","focused"];
  const moodNames={normal:"待机",happy:"开心",focused:"专注",sleepy:"休息",surprised:"惊喜"};
  function read(key) { try { return JSON.parse(localStorage.getItem(key)); } catch (_) { return null; } }
  function write(key,value) { try { localStorage.setItem(key,JSON.stringify(value)); return true; } catch (_) { return false; } }
  function remove(key) { try { localStorage.removeItem(key); return true; } catch (_) { return false; } }
  const short = (v,n) => typeof v === "string" ? v.trim().slice(0,n) : "";
  function normalize(raw) {
    const o = raw && typeof raw === "object" ? raw : {};
    return {nickname:short(o.nickname,24)||defaults.nickname,
      persona:personas.includes(o.persona)?o.persona:defaults.persona, welcome:short(o.welcome,80),
      time:typeof o.time==="boolean"?o.time:true, save:o.save===true};
  }
  let prefs=normalize(read(SETTINGS));
  function history(raw) {
    return Array.isArray(raw) ? raw.slice(-LIMIT).filter(m=>m && ["user","lumi"].includes(m.role) &&
      typeof m.text==="string" && typeof m.at==="string" && !Number.isNaN(Date.parse(m.at)))
      .map(m=>({role:m.role,text:m.text.slice(0,600),at:new Date(m.at).toISOString()})) : [];
  }
  let messages = prefs.save ? history(read(HISTORY)) : [];
  if (!prefs.save) remove(HISTORY);
  function greeting(hour=new Date().getHours()) {
    const time = hour<6?"夜深了":hour<12?"早上好":hour<18?"下午好":"晚上好";
    return prefs.welcome || (prefs.time?time:"你好") + "，" + prefs.nickname + "！今天想聊点什么？";
  }
  function reply(text) {
    const q=text.toLowerCase();
    const rules=[
      [/项目|作品|github|仓库|project/i,"focused",["可以到项目空间看看桌面工具、Web 应用和学习实验；那里有真实公开仓库数据。","项目探索启动！去项目空间筛选感兴趣的作品吧。","建议在项目空间查看技术栈、最近更新和公开版本记录。"]],
      [/累|困|休息|晚安|sleep|tired/i,"sleepy",["可以先休息一会儿，喝点水、活动一下，再继续。","休息任务已解锁！给自己留一点充电时间。","建议暂时离开屏幕，休息后再安排下一项任务。"]],
      [/失败|报错|bug|error|编译|代码|开发|qt|c\+\+|python/i,"focused",["开发时遇到问题很正常。可以从最小复现和日志开始排查。","Debug 时间！先缩小问题范围，再逐项验证。","建议先记录错误、复现步骤和环境，逐个排除变量。"]],
      [/开心|成功|完成|谢谢|thank/i,"happy",["真不错，记下这次进展吧。","好耶！收获一颗新的星光 ✧","完成一项任务后，可以记录结果和下一步计划。"]],
      [/你好|早安|早上好|下午好|晚上好|hello|^hi$/i,"happy",["很高兴见到你，今天想做些什么？","你好呀！新的一天，新的任务！","你好，今天有什么计划？"]]
    ];
    const match=rules.find(r=>r[0].test(q));
    const idx=personas.indexOf(prefs.persona);
    if(match) return {mood:match[1],text:prefs.nickname+"，"+match[2][idx]};
    return {mood:"normal",text:prefs.nickname+"，"+[
      "我目前只能识别一些预设话题。可以试试聊开发、项目或休息。",
      "这个话题还没解锁！试试开发、项目或休息吧。",
      "本地规则暂未匹配该话题，请选择开发、项目或休息。"][idx]};
  }
  function status(text) { $("chat-status").textContent=text; }
  function persist() {
    if(prefs.save) status(write(HISTORY,messages)?"记录已保存至当前浏览器":"保存失败；记录仅在本次页面有效");
    else status(remove(HISTORY)?"记录仅保留在本次页面":"无法确认旧记录已删除，请检查浏览器站点数据");
  }
  const timeFormat = new Intl.DateTimeFormat(undefined,{hour:"2-digit",minute:"2-digit"});
  function rowFor(m) {
    const row=document.createElement("article"); row.className="chat-message chat-"+m.role;
    const meta=document.createElement("small"); meta.textContent=(m.role==="lumi"?"Lumi":prefs.nickname)+" · "+timeFormat.format(new Date(m.at));
    const text=document.createElement("p"); text.textContent=m.text;
    row.append(meta,text); return row;
  }
  function updateControls() {
    log.scrollTop=log.scrollHeight;
    $("chat-export").disabled=$("chat-clear").disabled=!messages.length;
  }
  function render() {
    const fragment=document.createDocumentFragment();
    if (!messages.length) {
      const empty=document.createElement("p"); empty.className="chat-empty";empty.textContent="还没有聊天记录，发送消息开始吧。";fragment.append(empty);
    } else messages.forEach(m=>fragment.append(rowFor(m)));
    log.replaceChildren(fragment);
    updateControls();
  }
  function appendMessages(pair) {
    const placeholder=log.querySelector(".chat-empty"); if(placeholder)placeholder.remove();
    const fragment=document.createDocumentFragment();
    pair.forEach(m=>fragment.append(rowFor(m)));
    log.append(fragment);
    while(log.childElementCount>LIMIT)log.firstElementChild.remove();
    updateControls();
  }
  function add(text) {
    text=short(text,500);if(!text)return;
    const result=reply(text), at=new Date().toISOString();
    const pair=[{role:"user",text,at},{role:"lumi",text:result.text,at}];
    messages.push(...pair);
    messages=messages.slice(-LIMIT); appendMessages(pair); persist();
    document.dispatchEvent(new CustomEvent("lumi:chat-reply",{detail:result}));
    $("chat-mood").textContent="角色状态："+moodNames[result.mood];
    input.value="";input.focus();
  }
  function fill() {
    $("chat-nickname").value=prefs.nickname;$("chat-persona").value=prefs.persona;
    $("chat-welcome").value=prefs.welcome;$("chat-time").checked=prefs.time;$("chat-save").checked=prefs.save;
    $("chat-greeting").textContent=greeting();
  }
  function saveSettings(next) {
    prefs=normalize(next);fill();render();
    const saved=write(SETTINGS,prefs);
    persist();
    if(!saved)status("设置未能保存，当前页面仍可使用");
  }
  $("chat-settings").addEventListener("submit",e=>{
    e.preventDefault();saveSettings({nickname:$("chat-nickname").value,persona:$("chat-persona").value,welcome:$("chat-welcome").value,time:$("chat-time").checked,save:$("chat-save").checked});
  });
  $("chat-reset-settings").addEventListener("click",()=>saveSettings(defaults));
  $("chat-form").addEventListener("submit",e=>{e.preventDefault();add(input.value);});
  modal.querySelectorAll("[data-chat-quick]").forEach(b=>b.addEventListener("click",()=>add(b.dataset.chatQuick)));
  open.addEventListener("click",()=>{
    $("chat-greeting").textContent=greeting();
    $("chat-mood").textContent="角色状态："+(moodNames[$("companion-stage").dataset.mood]||moodNames.normal);
    if(modal.open)return;
    if(typeof modal.showModal!=="function"){status("浏览器不支持聊天弹窗，请升级浏览器");return;}
    modal.showModal();render();input.focus();
  });
  $("chat-close").addEventListener("click",()=>modal.close());
  modal.addEventListener("close",()=>{$("chat-confirm").hidden=true;open.focus();});
  $("chat-clear").addEventListener("click",()=>{$("chat-confirm").hidden=false;$("chat-clear-no").focus();});
  $("chat-clear-no").addEventListener("click",()=>{$("chat-confirm").hidden=true;$("chat-clear").focus();});
  $("chat-clear-yes").addEventListener("click",()=>{
    messages=[];$("chat-confirm").hidden=true;render();
    status(remove(HISTORY)?"聊天记录已清空":"无法确认本地记录已删除，请检查站点数据");input.focus();
  });
  $("chat-export").addEventListener("click",()=>{
    if(!messages.length)return;
    const blob=new Blob([JSON.stringify({schema:1,exportedAt:new Date().toISOString(),messages},null,2)],{type:"application/json"});
    const url=URL.createObjectURL(blob), a=document.createElement("a");
    a.href=url;a.download="lumi-chat-"+new Date().toISOString().slice(0,10)+".json";
    document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
    status("已发起本地导出");
  });
  const stage = $("companion-stage");
  new MutationObserver(()=>{ $("chat-mood").textContent="角色状态："+(moodNames[stage.dataset.mood]||moodNames.normal); }).observe(stage,{attributes:true,attributeFilter:["data-mood"]});
  // Synchronize saved state between tabs. Do not write in response to storage events.
  window.addEventListener("storage",e=>{
    if(e.key!==null && e.key!==SETTINGS && e.key!==HISTORY)return;
    const previous=prefs.save;
    prefs=normalize(read(SETTINGS));
    if(prefs.save) messages=history(read(HISTORY));
    else if(previous && e.key===null) messages=[];
    if(e.key!==HISTORY)fill();
    render();
    status(prefs.save?"已同步此浏览器中的聊天记录":"记录仅保留在本次页面");
  });
  fill();render();
  if(prefs.save)status("已读取此浏览器中的聊天记录");
  else status("记录仅保留在本次页面");
  if(typeof modal.showModal==="function")open.hidden=false;
})();