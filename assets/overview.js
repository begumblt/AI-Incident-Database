// Overview (scripts/overview_page.py). The page is complete without this script.
// With it: filter by theme and search, change the order, and keep the chosen themes
// in the URL (?tags=Agent%20safety,AI%20control). Old links to #i=<slug> open that incident.
(() => {
  const old = /^#i[=-]([a-z0-9-]+)$/.exec(location.hash);
  if (old) { location.replace(`cases/${old[1]}/`); return; }

  const items = Array.from(document.querySelectorAll(".inc"));
  if (!items.length) return;
  document.documentElement.classList.add("js");

  const spine = document.querySelector(".spine");
  const years = Array.from(document.querySelectorAll(".year"));
  const chips = Array.from(document.querySelectorAll(".chip"));
  const search = document.getElementById("q");
  const sort = document.getElementById("sort");
  const shown = document.getElementById("shown-count");
  const noMatch = document.getElementById("no-match");
  const known = new Set(chips.map(c => c.dataset.tag).filter(Boolean));
  const tags = new Set((new URLSearchParams(location.search).get("tags") || "")
    .split(",").filter(t => known.has(t)));
  let q = "";

  function writeUrl() {
    const query = tags.size ? "?tags=" + Array.from(tags).map(encodeURIComponent).join(",") : location.pathname;
    history.replaceState(null, "", query + location.hash);
  }

  function apply() {
    const needle = q.trim().toLowerCase();
    let count = 0;
    items.forEach(li => {
      const own = li.dataset.tags.split("|");
      const ok = (!tags.size || own.some(t => tags.has(t)))
        && (!needle || li.textContent.toLowerCase().includes(needle));
      li.hidden = !ok;
      if (ok) count++;
    });
    years.forEach(y => { y.hidden = !y.querySelector(".inc:not([hidden])"); });
    chips.forEach(chip => {
      const on = chip.dataset.tag ? tags.has(chip.dataset.tag) : !tags.size;
      chip.setAttribute("aria-pressed", String(on));
      chip.classList.toggle("is-on", on);  // a chosen theme stays visible when the rest are folded
    });
    shown.textContent = count;
    noMatch.hidden = count > 0;
    writeUrl();
  }

  chips.forEach(chip => chip.addEventListener("click", () => {
    const tag = chip.dataset.tag;
    if (!tag) tags.clear();
    else if (tags.has(tag)) tags.delete(tag);
    else tags.add(tag);
    apply();
  }));
  search.addEventListener("input", () => { q = search.value; apply(); });

  // Order: reverse the years and the incidents inside each year.
  sort.addEventListener("change", () => {
    const dir = sort.value === "old" ? 1 : -1;
    years.slice().sort((a, b) => dir * (a.dataset.year - b.dataset.year)).forEach(y => {
      const list = y.querySelector(".incs");
      Array.from(list.children).sort((a, b) => dir * a.dataset.sort.localeCompare(b.dataset.sort)
        || a.dataset.slug.localeCompare(b.dataset.slug)).forEach(li => list.append(li));
      spine.append(y);
    });
  });

  const more = document.getElementById("more-tags");
  if (more) {
    const label = more.textContent;
    more.addEventListener("click", () => {
      const open = more.getAttribute("aria-expanded") !== "true";
      more.setAttribute("aria-expanded", String(open));
      more.closest(".chips").classList.toggle("show-rare", open);
      more.textContent = open ? "Fewer themes" : label;
    });
  }
  apply();
})();
