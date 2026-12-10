// Incident pages (scripts/case_page.py). The page is complete without this script: both
// reading paths are listed on the right and every section is shown in one long page.
// With it, the paths become two tabs, General and Technical, and only the chosen section is
// shown. Links into the page (#general, #ref-3, #pathways ...) open the section that holds
// them, and the browser's Back button returns to the previous section.
(() => {
  const layout = document.querySelector(".case-layout");
  if (!layout) return;
  const tabs = layout.querySelector(".side-tabs");
  const groups = Array.from(layout.querySelectorAll(".side-group"));
  const body = layout.querySelector(".case-body");
  const secs = Array.from(layout.querySelectorAll(".case-body > .sec"));
  if (!tabs || !groups.length || !secs.length) return;

  // Which group lists each section, in order, and each section's short name.
  const order = {}, inGroups = {}, names = {};
  groups.forEach(g => {
    order[g.dataset.group] = [];
    g.querySelectorAll("a[href^='#']").forEach(a => {
      const id = a.getAttribute("href").slice(1);
      order[g.dataset.group].push(id);
      (inGroups[id] = inGroups[id] || []).push(g.dataset.group);
      names[id] = a.textContent;
    });
  });
  let group = groups[0].dataset.group, current = null, previous = null;

  layout.classList.add("tabs-on");
  tabs.hidden = false;
  groups.forEach(g => { g.id = "panel-" + g.dataset.group; g.setAttribute("role", "tabpanel"); g.setAttribute("aria-labelledby", "tab-" + g.dataset.group); });
  const buttons = Array.from(tabs.querySelectorAll("button"));
  buttons.forEach(b => b.setAttribute("aria-controls", "panel-" + b.dataset.group));

  const link = (id, text) => `<a href="#${id}">${text}</a>`;

  function show(id) {
    const homes = inGroups[id] || [group];
    if (!homes.includes(group)) group = homes[0];
    if (id !== current) { previous = current; current = id; }
    secs.forEach(s => { s.hidden = s.id !== id; });
    buttons.forEach(b => {
      const on = b.dataset.group === group;
      b.setAttribute("aria-selected", on ? "true" : "false");
      b.tabIndex = on ? 0 : -1;
    });
    groups.forEach(g => {
      g.hidden = g.dataset.group !== group;
      g.querySelectorAll("a").forEach(a => {
        a.getAttribute("href") === "#" + id ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current");
      });
    });
    // Keep the current link in view in the narrow bar.
    const on = layout.querySelector(".side-group:not([hidden]) a[aria-current]");
    const list = on && on.closest("ul");
    if (list && list.scrollWidth > list.clientWidth) list.scrollTo({ left: on.offsetLeft - 16 });

    // "Next" at the end of the section, and a way back from the sources.
    const sec = document.getElementById(id);
    sec.querySelectorAll(".sec-next, .sec-back").forEach(n => n.remove());
    const list2 = order[group], i = list2.indexOf(id);
    if (i >= 0 && i < list2.length - 1) {
      sec.insertAdjacentHTML("beforeend", `<p class="sec-next">Next: ${link(list2[i + 1], names[list2[i + 1]] + " →")}</p>`);
    }
    if (id === "sources" && previous && previous !== "sources" && names[previous]) {
      sec.querySelector("h2").insertAdjacentHTML("beforebegin", `<p class="sec-back">${link(previous, "← Back to " + names[previous])}</p>`);
    }
  }

  function offset() {
    const header = document.querySelector(".mh");
    let top = header ? header.getBoundingClientRect().height : 0;
    if (getComputedStyle(layout).gridTemplateColumns.split(" ").length < 2) {
      top += layout.querySelector(".case-side").getBoundingClientRect().height;
    }
    return top + 12;
  }

  function go(id, push, scroll = true) {
    const el = id && document.getElementById(id);
    const sec = el && (secs.includes(el) ? el : el.closest(".case-body > .sec"));
    if (!sec) return false;
    show(sec.id);
    if (push) history.pushState(null, "", "#" + id);
    layout.querySelectorAll(".refs li.is-target").forEach(li => li.classList.remove("is-target"));
    if (el.matches(".refs li")) el.classList.add("is-target");
    if (scroll) {
      // A section opens at its start, just under the header; deeper links go to the spot.
      const target = el === sec ? body : el;
      const y = target.getBoundingClientRect().top + window.scrollY - offset();
      window.scrollTo({ top: Math.max(0, y) });
    }
    return true;
  }

  buttons.forEach((b, i) => {
    b.addEventListener("click", () => {
      group = b.dataset.group;
      const first = order[group][0];
      if (first) { go(first, true); }
    });
    b.addEventListener("keydown", e => {
      const step = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
      if (!step) return;
      e.preventDefault();
      const next = buttons[(i + step + buttons.length) % buttons.length];
      next.focus(); next.click();
    });
  });

  document.addEventListener("click", e => {
    const a = e.target.closest("a[href^='#']");
    if (!a || e.defaultPrevented || e.metaKey || e.ctrlKey || e.shiftKey) return;
    if (go(a.getAttribute("href").slice(1), true)) e.preventDefault();
  });
  window.addEventListener("popstate", () => {
    if (!go(location.hash.slice(1), false)) show(order[groups[0].dataset.group][0]);
  });

  const start = location.hash.slice(1);
  if (!go(start, false, Boolean(start))) show(order[group][0]);
})();
