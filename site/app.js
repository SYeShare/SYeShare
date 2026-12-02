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
  if (!["light","dark"].includes(savedTheme)) savedTheme=null;
  if (!["on","off"].includes(savedMotion)) savedMotion=null;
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
  function updateVisibility() { root.dataset.pageHidden = String(document.hidden); }
  document.addEventListener("visibilitychange",updateVisibility);
  updateVisibility();
  if ("IntersectionObserver" in window) {
    new IntersectionObserver(entries => { root.dataset.heroVisible=String(entries[0].isIntersecting); }).observe(document.getElementById("home"));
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
  function watch(query,handler) {
    if (query.addEventListener) query.addEventListener("change",handler);
    else if (query.addListener) query.addListener(handler);
  }
  watch(themeQuery,e=>{ if(!savedTheme)setTheme(e.matches?"light":"dark"); });
  watch(motionQuery,e=>{ if(!savedMotion)setMotion(e.matches); });

})();
