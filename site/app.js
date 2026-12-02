(() => {
  "use strict";
  const root = document.documentElement;
  const themeButton = document.getElementById("theme-toggle");
  const motionButton = document.getElementById("motion-toggle");
  const themeQuery = window.matchMedia("(prefers-color-scheme: light)");
  const motionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
  const store = {
    get(key) { try { return localStorage.getItem(key); } catch (_) { return null; } },
    set(key, value) { try { localStorage.setItem(key, value); } catch (_) {} }
  };
  let savedTheme = store.get("sye-theme");
  let savedMotion = store.get("sye-motion");
  function setTheme(theme) {
    root.dataset.theme = theme;
    const light = theme === "light";
    themeButton.textContent = light ? "☾" : "☀";
    themeButton.setAttribute("aria-label", light ? "切换深色主题" : "切换浅色主题");
    themeButton.title = themeButton.getAttribute("aria-label");
  }
  function setMotion(off) {
    root.dataset.motion = off ? "off" : "on";
    motionButton.setAttribute("aria-pressed", String(off));
    motionButton.setAttribute("aria-label", off ? "恢复动画" : "暂停动画");
    motionButton.textContent = off ? "▷" : "Ⅱ";
    motionButton.title = motionButton.getAttribute("aria-label");
  }
  setTheme(savedTheme === "light" || savedTheme === "dark" ? savedTheme : themeQuery.matches ? "light" : "dark");
  setMotion(savedMotion === "off" || (savedMotion !== "on" && motionQuery.matches));
  themeButton.addEventListener("click", () => {
    savedTheme = root.dataset.theme === "dark" ? "light" : "dark";
    store.set("sye-theme", savedTheme); setTheme(savedTheme);
  });
  motionButton.addEventListener("click", () => {
    savedMotion = root.dataset.motion === "off" ? "on" : "off";
    store.set("sye-motion", savedMotion); setMotion(savedMotion === "off");
  });
  themeQuery.addEventListener("change", e => { if (!savedTheme) setTheme(e.matches ? "light" : "dark"); });
  motionQuery.addEventListener("change", e => { if (!savedMotion) setMotion(e.matches); });
  const messages = [
    "你好，旅人！今天想创造什么？",
    "愿今天的编译一次通过 ✧",
    "写代码也别忘了偶尔休息一下。",
    "每一次小小的进步，都是新的星光。",
    "新的任务已解锁：保持好奇心！",
    "また会いましょう。期待下一次冒险。"
  ];
  let index = 0;
  function greet() {
    index = (index + 1) % messages.length;
    document.getElementById("lumi-message").textContent = messages[index];
  }
  document.getElementById("character-button").addEventListener("click", greet);
  document.getElementById("greet-button").addEventListener("click", greet);
})();
