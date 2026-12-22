(() => {
  const nav = document.querySelector('[data-account-tabs]');
  if (!nav) return;
  const links = [...nav.querySelectorAll('a[href^="#"]')];
  const panels = links.map(link => document.getElementById(link.hash.slice(1)));
  if (panels.some(panel => !panel)) return;

  function showSection() {
    const requested = location.hash.slice(1);
    const selected = panels.some(panel => panel.id === requested) ? requested : nav.dataset.initial;
    panels.forEach((panel, index) => {
      const active = panel.id === selected;
      panel.hidden = !active;
      if (active) links[index].setAttribute('aria-current', 'location');
      else links[index].removeAttribute('aria-current');
    });
  }
  window.addEventListener('hashchange', showSection);
  showSection();
})();
