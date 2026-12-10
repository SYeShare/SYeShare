(() => {
  "use strict";
  const stage = document.getElementById("companion-stage");
  const root = document.documentElement;
  const message = document.getElementById("lumi-message");
  const status = document.getElementById("lumi-state");
  const follow = document.getElementById("lumi-follow");
  const rest = document.getElementById("lumi-rest");
  const pupils = [...stage.querySelectorAll(".lumi-pupil")];
  const moods = [...stage.querySelectorAll("[data-lumi-mood]")];
  const rig = stage.querySelector(".lumi-rig");
  const skin = document.getElementById("lumi-skin");
  try {
    if (localStorage.getItem("sye-lumi-skin") === "lumi-classic") skin.value = "lumi-classic";
  } catch (_) {}
  stage.dataset.skin = skin.value;
  skin.addEventListener("change", () => {
    stage.dataset.skin = skin.value;
    save("sye-lumi-skin", skin.value);
  });
  const effects = document.getElementById("lumi-effects");
  const labels = {normal:"待机",happy:"开心",surprised:"惊喜",focused:"专注",sleepy:"休息"};
  const sayings = [
    ["愿今天的编译一次通过 ✧","happy"],
    ["写代码也别忘了偶尔休息一下。","focused"],
    ["每一次小小的进步，都是新的星光。","happy"],
    ["新的任务已解锁：保持好奇心！","surprised"],
    ["また会いましょう。期待下一次冒险。","normal"]
  ];
  const reactions = {
    happy:"收到一颗星光！今天也要开心呀。",
    surprised:"咦？有什么新发现吗？",
    focused:"专注模式启动。一起完成下一个任务吧。",
    sleepy:"稍微休息一下……需要我时再叫醒我。",
    normal:"你好，旅人！今天想创造什么？"
  };
  function read(key, fallback) {
    try { const value = localStorage.getItem(key); return value === null ? fallback : value === "true"; }
    catch (_) { return fallback; }
  }
  function save(key, value) { try { localStorage.setItem(key,String(value)); } catch (_) {} }
  follow.checked = read("sye-lumi-follow",true);
  rest.checked = read("sye-lumi-rest",true);
  let mood = "normal", manualSleep = false, cursor = 0, timer = 0, frame = 0, point = null;
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)");
  function motionAllowed() { return root.dataset.motion === "on" || (root.dataset.motion !== "off" && !reduce.matches); }
  function resetEyes() {
    if (frame) cancelAnimationFrame(frame);
    frame = 0; point = null;
    pupils.forEach(p => p.removeAttribute("transform"));
  }
  function setMood(value, text) {
    mood = Object.prototype.hasOwnProperty.call(labels,value) ? value : "normal";
    stage.dataset.mood = mood;
    status.textContent = labels[mood];
    moods.forEach(b => b.setAttribute("aria-pressed", String(b.dataset.lumiMood === mood)));
    if (text) message.textContent = text;
    if (mood === "sleepy") resetEyes();
  }
  function schedule() {
    clearTimeout(timer);
    if (rest.checked && !manualSleep && !document.hidden && mood !== "sleepy") {
      timer = setTimeout(() => setMood("sleepy", reactions.sleepy), 25000);
    }
  }
  function wake() {
    if (mood === "sleepy" && !manualSleep) setMood("normal",reactions.normal);
    schedule();
  }
  function sparkle() {
    if (!motionAllowed()) return;
    effects.classList.remove("burst");
    // Restart a bounded CSS animation, no dynamically accumulated nodes.
    void effects.offsetWidth;
    effects.classList.add("burst");
  }
  function greet() {
    const wasAsleep = mood === "sleepy";
    manualSleep = false;
    if (wasAsleep) setMood("happy","醒啦！又见到你了，旅人。");
    else {
      const [text, next] = sayings[cursor++ % sayings.length];
      setMood(next,text);
    }
    sparkle(); schedule();
  }
  document.getElementById("character-button").addEventListener("click",greet);
  document.getElementById("greet-button").addEventListener("click",greet);
  moods.forEach(b => b.addEventListener("click", () => {
    manualSleep = b.dataset.lumiMood === "sleepy";
    setMood(b.dataset.lumiMood,reactions[b.dataset.lumiMood]);
    sparkle(); schedule();
  }));
  follow.addEventListener("change", () => {
    save("sye-lumi-follow",follow.checked);
    if (!follow.checked) resetEyes();
    wake();
  });
  rest.addEventListener("change", () => {
    save("sye-lumi-rest",rest.checked);
    if (!rest.checked && mood === "sleepy" && !manualSleep) setMood("normal",reactions.normal);
    schedule();
  });
  document.getElementById("lumi-reset").addEventListener("click", () => {
    follow.checked = rest.checked = true;
    save("sye-lumi-follow",true); save("sye-lumi-rest",true);
    manualSleep = false; cursor = 0;
    resetEyes(); setMood("normal",reactions.normal); schedule();
  });
  document.addEventListener("lumi:chat-reply",e=>{
    const result=e.detail;
    if (!result || !Object.prototype.hasOwnProperty.call(labels,result.mood) || typeof result.text!=="string") return;
    manualSleep=false;setMood(result.mood,result.text);sparkle();schedule();
  });
  function canTrack() { return follow.checked && motionAllowed() && mood !== "sleepy" && !document.hidden && stage.dataset.visible !== "false" && !document.getElementById("lumi-chat").open; }
  function look() {
    frame = 0;
    if (!point || !canTrack()) return;
    const r = rig.getBoundingClientRect();
    if (!r.width || r.bottom < 0 || r.top > innerHeight) { resetEyes(); return; }
    const clamp = n => Math.max(-3,Math.min(3,n));
    const x = clamp((point.x - r.left - r.width/2)/(r.width/2)*3);
    const y = clamp((point.y - r.top - r.height*.42)/(r.height/2)*2);
    pupils.forEach(p => p.setAttribute("transform","translate("+x.toFixed(2)+" "+y.toFixed(2)+")"));
  }
  document.addEventListener("pointermove",e => {
    if (e.pointerType !== "mouse" || !canTrack()) return;
    point = {x:e.clientX,y:e.clientY};
    if (!frame) frame = requestAnimationFrame(look);
  },{passive:true});
  document.documentElement.addEventListener("pointerleave",resetEyes);
  stage.addEventListener("pointerenter",wake);
  stage.addEventListener("focusin",wake);
  window.addEventListener("blur",resetEyes);
  document.addEventListener("visibilitychange",() => {
    if (document.hidden) { resetEyes(); clearTimeout(timer); }
    else schedule();
  });
  new MutationObserver(() => {
    if (!motionAllowed()) { resetEyes(); effects.classList.remove("burst"); }
  }).observe(root,{attributes:true,attributeFilter:["data-motion"]});
  const onReduce=()=>{if(!motionAllowed())resetEyes();};
  if(reduce.addEventListener)reduce.addEventListener("change",onReduce);
  else if(reduce.addListener)reduce.addListener(onReduce);
  if ("IntersectionObserver" in window) new IntersectionObserver(entries => {
    stage.dataset.visible=String(entries[0].isIntersecting);
    if (!entries[0].isIntersecting) resetEyes();
  }).observe(rig);
  document.getElementById("lumi-chat").addEventListener("close",resetEyes);
  document.getElementById("lumi-chat-open").addEventListener("click",resetEyes);
  setMood("normal",reactions.normal); schedule();
})();
