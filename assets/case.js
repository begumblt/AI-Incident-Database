const links = document.querySelectorAll('nav[aria-label="Case sections"] a');
function showSection() {
  const active = Array.from(links).find(link => link.hash === location.hash) || links[0];
  for (const link of links) {
    const section = document.getElementById(link.hash.slice(1));
    section.hidden = link !== active;
    if (link === active) link.setAttribute('aria-current', 'location');
    else link.removeAttribute('aria-current');
  }
  if (active.hash === location.hash) document.querySelector(active.hash).focus();
}
window.addEventListener('hashchange', showSection);
showSection();
