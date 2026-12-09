// Incident pages (scripts/case_page.py). The page is complete without this script: the tabs
// on the right are links into one long page. With it they become tabs that show one section
// at a time: General and Technical (each with its own sections, read in order with a "Next"
// link), then Timeline, Verification and Sources. Links into the page (#general, #ref-3,
// #pathways ...) open the section that holds them, footnotes open Sources with a link back,
// and the browser's Back button returns to the previous section.
(() => {
  const layout = document.querySelector(".case-layout");
  if (!layout) return;
  const side = layout.querySelector(".case-side");
  const body = layout.querySelector(".case-body");
  const paths = Array.from(layout.querySelectorAll(".path"));
  const secs = Array.from(layout.querySelectorAll(".case-body > .sec"));
  if (!side || !body || !paths.length || !secs.length) return;

  // Each tab's sections in reading order, the tab that holds each section, and short names.
  const order = {}, home = {}, names = {};
  paths.forEach(p => {
    const g = p.dataset.group, sub = p.querySelectorAll(".path-sub a");
    const links = sub.length ? Array.from(sub) : [p.querySelector(".path-tab")];
    order[g] = links.map(a => {
      const id = a.getAttribute("href").slice(1);
      if (!home[id]) home[id] = g;
      names[id] = sub.length ? a.textContent : p.querySelector(".path-name").textContent;
      return id;
    });
  });
  const first = order[paths[0].dataset.group][0];
  let current = null, previous = null;

  layout.classList.add("tabs-on");
  const subbar = document.createElement("div");
  subbar.className = "side-subbar";
  side.appendChild(subbar);

  const link = (id, text) => `<a href="#${id}">${text}</a>`;

  function show(id) {
    const group = home[id];
    if (id !== current) { previous = current; current = id; }
    secs.forEach(s => { s.hidden = s.id !== id; });
    paths.forEach(p => {
      const on = p.dataset.group === group, tab = p.querySelector(".path-tab");
      p.classList.toggle("is-active", on);
      on ? tab.setAttribute("aria-current", "true") : tab.removeAttribute("aria-current");
      p.querySelectorAll(".path-sub a").forEach(a => {
        a.getAttribute("href") === "#" + id ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current");
      });
    });
    // Narrow screens: the active tab's sections in a second row.
    const active = paths.find(p => p.dataset.group === group);
    const sub = active && active.querySelector(".path-sub");
    subbar.innerHTML = sub ? sub.innerHTML.replace(/<\/?li>/g, "") : "";
    [active && active.querySelector(".path-tab"), subbar.querySelector("[aria-current]")].forEach(el => {
      const row = el && el.closest(".path-list, .side-subbar");
      const item = el && (el.closest(".path") || el);
      if (row && row.scrollWidth > row.clientWidth) row.scrollTo({ left: item.offsetLeft - 16 });
    });

    // "Next" at the end of a section, and a way back from the sources.
    const sec = document.getElementById(id);
    sec.querySelectorAll(".sec-next, .sec-back").forEach(n => n.remove());
    const list = order[group], i = list.indexOf(id);
    if (i >= 0 && i < list.length - 1) {
      sec.insertAdjacentHTML("beforeend", `<p class="sec-next">Next: ${link(list[i + 1], names[list[i + 1]] + " →")}</p>`);
    }
    if (id === "sources" && previous && previous !== "sources" && names[previous]) {
      sec.querySelector("h2").insertAdjacentHTML("beforebegin", `<p class="sec-back">${link(previous, "← Back to " + names[previous])}</p>`);
    }
  }

  function offset() {
    const header = document.querySelector(".mh");
    let top = header ? header.getBoundingClientRect().height : 0;
    if (getComputedStyle(layout).gridTemplateColumns.split(" ").length < 2) top += side.getBoundingClientRect().height;
    return top + 12;
  }

  function go(id, push, scroll = true) {
    const el = id && document.getElementById(id);
    const sec = el && (secs.includes(el) ? el : el.closest(".case-body > .sec"));
    if (!sec || !home[sec.id]) return false;
    show(sec.id);
    if (push) history.pushState(null, "", "#" + id);
    layout.querySelectorAll(".refs li.is-target").forEach(li => li.classList.remove("is-target"));
    if (el.matches(".refs li")) el.classList.add("is-target");
    if (scroll) {
      // A section opens at its start, just under the header; deeper links go to the spot.
      const target = el === sec ? body : el;
      window.scrollTo({ top: Math.max(0, target.getBoundingClientRect().top + window.scrollY - offset()) });
    }
    return true;
  }

  document.addEventListener("click", e => {
    const a = e.target.closest("a[href^='#']");
    if (!a || e.defaultPrevented || e.metaKey || e.ctrlKey || e.shiftKey) return;
    if (go(a.getAttribute("href").slice(1), true)) e.preventDefault();
  });
  window.addEventListener("popstate", () => {
    if (!go(location.hash.slice(1), false)) show(first);
  });

  const start = location.hash.slice(1);
  if (!go(start, false, Boolean(start))) show(first);
})();
