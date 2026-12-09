// Incident pages (scripts/case_page.py). The page is complete without this script.
// With it, the section bar marks the section being read and keeps that link in view.
(() => {
  const bar = document.querySelector(".viewbar .wrap");
  if (!bar) return;
  const links = Array.from(bar.querySelectorAll("a[href^='#']"));
  const targets = links
    .map(a => [a, document.getElementById(a.getAttribute("href").slice(1))])
    .filter(([, el]) => el);
  if (!targets.length) return;

  let ticking = false, last = null;
  function mark() {
    ticking = false;
    const line = 160;  // below the header and the bar
    let current = null;
    for (const [a, el] of targets) if (el.getBoundingClientRect().top <= line) current = a;
    if (current === last) return;
    last = current;
    links.forEach(a => {
      const on = a === current;
      a.classList.toggle("is-current", on);
      on ? a.setAttribute("aria-current", "location") : a.removeAttribute("aria-current");
    });
    if (current) {
      const r = current.getBoundingClientRect(), b = bar.getBoundingClientRect();
      if (r.left < b.left || r.right > b.right) bar.scrollTo({left: current.offsetLeft - 24});
    }
  }
  window.addEventListener("scroll", () => {
    if (!ticking) { ticking = true; requestAnimationFrame(mark); }
  }, {passive: true});
  mark();
})();
