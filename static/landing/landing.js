(() => {
  'use strict';
  const header = document.querySelector('header');
  const menu = document.querySelector('#menu');
  const nav = document.querySelector('#navigation');
  const links = [...nav.querySelectorAll('a')];
  const sections = links.map(link => document.querySelector(link.hash));
  const compact = matchMedia('(max-width: 1160px)');

  function toggleMenu(open) {
    menu.setAttribute('aria-expanded', String(open));
    nav.classList.toggle('open', open);
  }
  menu.hidden = false;
  header.classList.add('enhanced');
  menu.onclick = () => toggleMenu(!nav.classList.contains('open'));
  function arrangeNavigation() {
    toggleMenu(false);
    // Keep the first link immediately after its disclosure in the tab order.
    if (compact.matches) menu.after(nav);
    else header.querySelector('.login').before(nav);
  }
  arrangeNavigation();
  compact.addEventListener('change', arrangeNavigation);
  document.addEventListener('click', event => {
    if (!menu.contains(event.target)) toggleMenu(false);
  });
  document.addEventListener('focusin', event => {
    if (!header.contains(event.target)) toggleMenu(false);
  });
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && nav.classList.contains('open')) {
      toggleMenu(false);
      menu.focus();
    }
  });
  function markSection() {
    header.classList.toggle('solid', scrollY > 24);
    const index = sections.reduce((current, section, n) =>
      section.getBoundingClientRect().top <= 140 ? n : current, 0);
    links.forEach((link, n) => {
      if (n === index) link.setAttribute('aria-current', 'location');
      else link.removeAttribute('aria-current');
    });
  }
  addEventListener('scroll', markSection, {passive: true});
  addEventListener('resize', markSection);
  markSection();

  function tabs(root) {
    const list = root.querySelector('.tabs');
    const panels = [...root.querySelectorAll('[data-label]')];
    list.setAttribute('role', 'tablist');
    const buttons = panels.map((panel, index) => {
      const button = document.createElement('button');
      button.textContent = panel.dataset.label;
      panel.id = root.id + '-panel-' + index;
      button.id = panel.id + '-tab';
      button.setAttribute('role', 'tab');
      button.setAttribute('aria-controls', panel.id);
      panel.setAttribute('role', 'tabpanel');
      panel.setAttribute('aria-labelledby', button.id);
      panel.tabIndex = 0;
      button.onclick = () => activate(index);
      list.append(button);
      return button;
    });
    function activate(index) {
      panels.forEach((panel, n) => {
        panel.hidden = n !== index;
        buttons[n].tabIndex = n === index ? 0 : -1;
        buttons[n].setAttribute('aria-selected', String(n === index));
      });
    }
    list.onkeydown = event => {
      const n = buttons.indexOf(event.target);
      const next = {ArrowLeft:n - 1, ArrowRight:n + 1, Home:0, End:buttons.length - 1}[event.key];
      if (next === undefined) return;
      event.preventDefault();
      const index = (next + buttons.length) % buttons.length;
      activate(index);
      buttons[index].focus();
    };
    activate(0);
    list.hidden = false;
  }
  document.querySelectorAll('[data-tabs]').forEach(tabs);

  const tour = document.querySelector('#tour');
  const controls = tour.querySelector('.controls');
  const slides = [...tour.querySelectorAll('figure')];
  let current = 0;
  function show(n) {
    current = (n + slides.length) % slides.length;
    slides.forEach((slide, index) => slide.hidden = current !== index);
    controls.querySelector('output').textContent =
      (current + 1) + ' / ' + slides.length + '  ·  ' + slides[current].querySelector('strong').textContent;
  }
  controls.firstElementChild.onclick = () => show(current - 1);
  controls.lastElementChild.onclick = () => show(current + 1);
  tour.onkeydown = event => {
    if (!['ArrowLeft', 'ArrowRight'].includes(event.key)) return;
    event.preventDefault();
    const focused = event.target.closest('.screen');
    show(current + (event.key === 'ArrowRight' ? 1 : -1));
    if (focused) slides[current].querySelector('a').focus({preventScroll:true});
  };
  let start;
  tour.addEventListener('touchstart', event => {
    start = event.touches.length === 1 ? event.touches[0] : null;
  }, {passive:true});
  tour.addEventListener('touchend', event => {
    if (!start) return;
    const dx = event.changedTouches[0].clientX - start.clientX;
    const dy = event.changedTouches[0].clientY - start.clientY;
    if (Math.abs(dx) > Math.max(55, Math.abs(dy) * 2)) show(current + (dx < 0 ? 1 : -1));
    start = null;
  });
  show(0);
  controls.hidden = false;
})();
