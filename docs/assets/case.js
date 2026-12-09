// Case page tabs (scripts/case_page.py): turns <div data-case-tabs="Label"> with child <div data-tab="Tab name">
// panels into an accessible tab list (WAI-ARIA tabs pattern, automatic activation).
// Without JavaScript the panels stay plain stacked sections.
// Links to anything inside a panel (#technical, #research, #governance, …) open its tab
// and scroll to the target; choosing a tab puts the panel's first section in the URL.
(() => {
  const root = document.querySelector("[data-case-tabs]");
  if (!root) return;
  const panels = Array.from(root.children).filter(el => el.hasAttribute("data-tab"));
  if (!panels.length) return;

  const list = document.createElement("div");
  list.className = "tablist";
  list.setAttribute("role", "tablist");
  list.setAttribute("aria-label", root.dataset.caseTabs || "Sections");

  const tabs = panels.map((panel, i) => {
    const tab = document.createElement("button");
    tab.type = "button";
    tab.id = "tab-" + panel.id;
    tab.textContent = panel.dataset.tab;
    tab.setAttribute("role", "tab");
    tab.setAttribute("aria-controls", panel.id);
    panel.setAttribute("role", "tabpanel");
    panel.setAttribute("aria-labelledby", tab.id);
    panel.tabIndex = 0;
    tab.addEventListener("click", () => select(i, {updateUrl: true}));
    tab.addEventListener("keydown", ev => {
      const last = panels.length - 1;
      const next = {ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: last}[ev.key];
      if (next === undefined) return;
      ev.preventDefault();
      select((next + panels.length) % panels.length, {updateUrl: true, focus: true});
    });
    list.append(tab);
    return tab;
  });
  root.prepend(list);
  root.classList.add("is-tabbed");

  function select(i, {updateUrl = false, focus = false} = {}) {
    tabs.forEach((tab, j) => {
      const on = i === j;
      tab.setAttribute("aria-selected", String(on));
      tab.tabIndex = on ? 0 : -1;
      panels[j].hidden = !on;
    });
    if (focus) tabs[i].focus();
    if (updateUrl) {
      const first = panels[i].querySelector("[id]");
      if (first) history.replaceState(null, "", "#" + first.id);
    }
  }

  // Open the tab holding the URL's target, if any; true when it did.
  function fromHash() {
    const id = decodeURIComponent(location.hash.slice(1));
    const target = id && document.getElementById(id);
    const i = target ? panels.findIndex(p => p.contains(target)) : -1;
    if (i < 0) return false;
    select(i);
    if (target.hasAttribute("tabindex")) target.focus();  // sections are focusable
    else target.scrollIntoView();
    return true;
  }

  // In-page links to a target that is already in the URL fire no hashchange.
  document.addEventListener("click", ev => {
    const a = ev.target.closest('a[href^="#"]');
    if (a && a.getAttribute("href") === location.hash) {
      ev.preventDefault();
      fromHash();
    }
  });
  window.addEventListener("hashchange", fromHash);
  if (!fromHash()) select(0);
})();
