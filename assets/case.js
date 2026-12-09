// Case pages (scripts/case_page.py). The page is complete without this script.
// With it: the contents sidebar marks the section being read, and on narrow
// screens the contents start folded so the article comes first.
(() => {
  const box = document.querySelector(".toc-box");
  if (box && window.matchMedia("(max-width: 52rem)").matches) box.open = false;
  if (box) box.querySelector("summary").addEventListener("click", ev => {
    if (!window.matchMedia("(max-width: 52rem)").matches) ev.preventDefault();  // stays open on wide screens
  });

  const links = Array.from(document.querySelectorAll(".toc a[href^='#']"))
    .filter(a => a.getAttribute("href").length > 1);
  const targets = links
    .map(a => [a, document.getElementById(decodeURIComponent(a.getAttribute("href").slice(1)))])
    .filter(([, el]) => el);
  if (!targets.length) return;

  const tops = Array.from(document.querySelectorAll(".toc > details > ol > li"));
  document.querySelector(".toc").classList.add("is-live");

  // The current part is the last heading above a line near the top of the screen.
  let ticking = false;
  function mark() {
    ticking = false;
    const line = 120;
    let current = null;
    for (const [a, el] of targets) {
      if (el.getBoundingClientRect().top <= line) current = a;
    }
    links.forEach(a => a.classList.toggle("is-current", a === current));
    // Open the top-level entry that holds the current link, close the others.
    const open = current && current.closest(".toc > details > ol > li");
    tops.forEach(li => li.classList.toggle("is-open", li === open));
    if (current && box) {
      const r = current.getBoundingClientRect(), nav = box.closest(".toc").getBoundingClientRect();
      if (r.top < nav.top || r.bottom > nav.bottom) current.scrollIntoView({block: "nearest"});
    }
  }
  window.addEventListener("scroll", () => {
    if (!ticking) { ticking = true; requestAnimationFrame(mark); }
  }, {passive: true});
  mark();
})();
