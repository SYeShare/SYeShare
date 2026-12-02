(() => {
  "use strict";
  const grid = document.getElementById("project-grid");
  const cards = [...grid.querySelectorAll("[data-project]")];
  const toolbar = document.getElementById("project-toolbar");
  const search = document.getElementById("project-search");
  const category = document.getElementById("project-category");
  const sort = document.getElementById("project-sort");
  const count = document.getElementById("project-count");
  const empty = document.getElementById("project-empty");
  function apply() {
    const terms = search.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
    const ordered = [...cards];
    if (sort.value === "updated") ordered.sort((a,b) => b.dataset.updated.localeCompare(a.dataset.updated) || a.dataset.name.localeCompare(b.dataset.name));
    else if (sort.value === "stars") ordered.sort((a,b) => Number(b.dataset.stars)-Number(a.dataset.stars) || a.dataset.name.localeCompare(b.dataset.name));
    else if (sort.value === "name") ordered.sort((a,b) => a.dataset.name.localeCompare(b.dataset.name));
    let visible = 0;
    ordered.forEach(card => {
      card.hidden = (category.value !== "all" && category.value !== card.dataset.category) || !terms.every(term => card.dataset.search.includes(term));
      if (!card.hidden) visible++;
      grid.appendChild(card);
    });
    count.textContent = "显示 " + visible + " / " + cards.length + " 个公开项目";
    empty.hidden = visible !== 0;
  }
  search.addEventListener("input",apply);
  category.addEventListener("change",apply);
  sort.addEventListener("change",apply);
  document.getElementById("project-reset").addEventListener("click",() => { search.value=""; category.value="all"; sort.value="featured"; apply(); });
  toolbar.hidden = false;
  apply();
})();
