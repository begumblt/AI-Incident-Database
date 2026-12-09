// Overview (scripts/overview_page.py). The page is complete without this script:
// every incident's detail panel is in the HTML, one after another. With it, the page
// becomes a list with one open panel, filtered by tag and search, and the selection
// lives in the URL: ?tags=Agent%20safety,AI%20control#i=<slug>
(() => {
  const rows = Array.from(document.querySelectorAll(".row"));
  if (!rows.length) return;
  document.documentElement.classList.add("js");

  const list = document.querySelector(".rows");
  const lanes = new Map(Array.from(document.querySelectorAll(".tl-lane"), el => [el.dataset.slug, el]));
  const details = new Map(Array.from(document.querySelectorAll(".detail"), el => [el.dataset.slug, el]));
  const chips = Array.from(document.querySelectorAll(".chip"));
  const search = document.getElementById("q");
  const sort = document.getElementById("sort");
  const shown = document.getElementById("shown-count");
  const noMatch = document.getElementById("no-match");
  const narrow = window.matchMedia("(max-width: 60rem)");

  const params = new URLSearchParams(location.search);
  const known = new Set(chips.map(c => c.dataset.tag).filter(Boolean));
  const state = {
    tags: new Set((params.get("tags") || "").split(",").filter(t => known.has(t))),
    q: "",
    slug: null,
    view: 0,
  };

  // ---- the five views of each panel as tabs; the chosen view carries over between incidents
  const tabsets = [];
  document.querySelectorAll(".views").forEach(root => {
    const panels = Array.from(root.children);
    const bar = document.createElement("div");
    bar.className = "tablist";
    bar.setAttribute("role", "tablist");
    bar.setAttribute("aria-label", root.dataset.views || "Views");
    const slug = root.closest(".detail").dataset.slug;
    const tabs = panels.map((panel, i) => {
      const tab = document.createElement("button");
      tab.type = "button";
      tab.id = `tab-${slug}-${i}`;
      tab.textContent = panel.dataset.view;
      tab.setAttribute("role", "tab");
      panel.id = `view-${slug}-${i}`;
      tab.setAttribute("aria-controls", panel.id);
      panel.setAttribute("role", "tabpanel");
      panel.setAttribute("aria-labelledby", tab.id);
      tab.addEventListener("click", () => setView(i));
      tab.addEventListener("keydown", ev => {
        const next = {ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: panels.length - 1}[ev.key];
        if (next === undefined) return;
        ev.preventDefault();
        setView((next + panels.length) % panels.length);
        tabs[state.view].focus();
      });
      bar.append(tab);
      return tab;
    });
    root.prepend(bar);
    root.classList.add("is-tabbed");
    tabsets.push({tabs, panels});
  });

  function setView(i) {
    state.view = i;
    tabsets.forEach(({tabs, panels}) => tabs.forEach((tab, j) => {
      const on = i === j;
      tab.setAttribute("aria-selected", String(on));
      tab.tabIndex = on ? 0 : -1;
      panels[j].hidden = !on;
    }));
  }

  // ---- selection
  function slugFromHash() {
    const m = /^#i[=-](.+)$/.exec(decodeURIComponent(location.hash));
    return m && details.has(m[1]) ? m[1] : null;
  }

  function writeUrl() {
    const query = state.tags.size
      ? "?tags=" + Array.from(state.tags).map(encodeURIComponent).join(",") : location.pathname;
    history.replaceState(null, "", query + (state.slug ? "#i=" + state.slug : ""));
  }

  function select(slug, {scroll = false} = {}) {
    state.slug = slug;
    rows.forEach(row => {
      const on = row.dataset.slug === slug;
      row.classList.toggle("is-current", on);
      const link = row.querySelector("a");
      on ? link.setAttribute("aria-current", "true") : link.removeAttribute("aria-current");
    });
    lanes.forEach((lane, key) => lane.classList.toggle("is-current", key === slug));
    details.forEach((panel, key) => panel.classList.toggle("is-current", key === slug));
    writeUrl();
    if (scroll && slug) {
      const panel = details.get(slug);
      const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      panel.scrollIntoView({block: "start", behavior: calm ? "auto" : "smooth"});
      panel.focus({preventScroll: true});
    }
  }

  // ---- filters
  function visibleRows() { return rows.filter(row => !row.hidden); }

  function apply() {
    const q = state.q.trim().toLowerCase();
    rows.forEach(row => {
      const tags = row.dataset.tags.split("|");
      const tagOk = !state.tags.size || tags.some(t => state.tags.has(t));
      const textOk = !q || row.textContent.toLowerCase().includes(q);
      row.hidden = !(tagOk && textOk);
      const lane = lanes.get(row.dataset.slug);
      if (lane) lane.hidden = row.hidden;
    });
    chips.forEach(chip => {
      const on = chip.dataset.tag ? state.tags.has(chip.dataset.tag) : !state.tags.size;
      chip.setAttribute("aria-pressed", String(on));
      chip.classList.toggle("is-on", on);  // a chosen tag stays visible when the rest are folded
    });
    const visible = visibleRows();
    shown.textContent = visible.length;
    noMatch.hidden = visible.length > 0;
    const keep = visible.some(row => row.dataset.slug === state.slug);
    select(keep ? state.slug : (visible[0] ? visible[0].dataset.slug : null));
  }

  function order() {
    const dir = sort.value === "old" ? 1 : -1;
    rows.slice().sort((a, b) => dir * a.dataset.sort.localeCompare(b.dataset.sort)
        || a.dataset.slug.localeCompare(b.dataset.slug))
      .forEach(row => {
        list.append(row);
        const lane = lanes.get(row.dataset.slug);
        if (lane) lane.parentNode.append(lane);  // the timeline keeps the list's order
      });
  }

  chips.forEach(chip => chip.addEventListener("click", () => {
    const tag = chip.dataset.tag;
    if (!tag) state.tags.clear();
    else if (state.tags.has(tag)) state.tags.delete(tag);
    else state.tags.add(tag);
    apply();
  }));
  search.addEventListener("input", () => { state.q = search.value; apply(); });
  sort.addEventListener("change", order);

  rows.forEach(row => row.querySelector("a").addEventListener("click", ev => {
    ev.preventDefault();
    // Scroll only when the panel's top is out of sight (always the case in one column).
    const top = document.querySelector(".detail-col").getBoundingClientRect().top;
    select(row.dataset.slug, {scroll: narrow.matches || top < 0 || top > innerHeight * 0.7});
  }));
  const more = document.getElementById("more-tags");
  if (more) {
    more.dataset.label = more.textContent;
    more.addEventListener("click", () => {
      const open = more.getAttribute("aria-expanded") !== "true";
      more.setAttribute("aria-expanded", String(open));
      more.closest(".chips").classList.toggle("show-rare", open);
      more.textContent = open ? "Fewer tags" : more.dataset.label;
    });
  }
  lanes.forEach((lane, slug) => lane.querySelector("a").addEventListener("click", ev => {
    ev.preventDefault();
    select(slug, {scroll: true});
  }));
  lanes.forEach((lane, slug) => lane.querySelector(".tl-track").addEventListener("click", () =>
    select(slug, {scroll: true})));
  window.addEventListener("hashchange", () => {
    const slug = slugFromHash();
    if (slug) select(slug, {scroll: true});
  });

  setView(0);
  state.slug = slugFromHash();
  apply();
})();
