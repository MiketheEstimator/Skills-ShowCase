(() => {
  'use strict';
  const select = s => document.querySelector(s);
  const all = s => Array.from(document.querySelectorAll(s));
  const buttons = all('#steps button');
  const projects = all('a.project');
  const featured = select('#featured');
  const featureText = select('#feature-text p');
  const feature = [
    ['terrain', 'SCENARIO_MODEL', featureText ? featureText.textContent : ''],
    ['evidence', 'EVIDENCE_REVIEW', 'Check a quote and approve the claim it supports. Issue a revision to see what changes downstream.'],
    ['spec', 'SPEC_COMPILE', 'Build a product brief, resolve competing constraints and export a set of testable acceptance criteria.']
  ];
  const art = select('#hero-art');
  const hero = art ? document.createElement('canvas') : null;
  const context = hero ? hero.getContext('2d') : null;
  if (art && hero) art.append(hero);
  let slide = 0;

  function moveFocus(list, index) {
    if (list[index] && typeof list[index].focus === 'function') list[index].focus();
  }

  function show(index, focusStep = false) {
    if (!buttons.length || !feature.length) return;
    slide = (index + feature.length) % feature.length;
    const [name, id, summary] = feature[slide];
    const src = select('canvas[data-art="' + name + '"]');
    if (src && hero && context) {
      hero.width = src.width;
      hero.height = src.height;
      context.drawImage(src, 0, 0);
    }
    if (art) art.classList.toggle('alt', slide !== 0);
    buttons.forEach((b, i) => b.setAttribute('aria-pressed', String(i === slide)));
    const heading = select('h1');
    if (heading) heading.textContent = buttons[slide].getAttribute('aria-label') || '';
    if (featureText) featureText.textContent = summary;
    const openLink = select('#feature-open');
    const anchor = src && typeof src.closest === 'function' ? src.closest('a') : null;
    if (openLink && anchor) openLink.href = anchor.href;
    const skillLink = select('#feature-skill');
    if (skillLink) skillLink.href = '#skill-explorer/SKILL_' + id;
    if (focusStep) moveFocus(buttons, slide);
  }

  show(0);
  buttons.forEach((b, i) => {
    b.onclick = () => show(i);
  });
  all('.pager > button').forEach((b, i) => {
    b.onclick = () => show(slide + (i ? 1 : -1));
  });

  function bindGroupKeys(list, onSelect) {
    if (!list.length) return;
    list.forEach((button, index) => {
      button.addEventListener('keydown', e => {
        if (e.altKey || e.ctrlKey || e.metaKey) return;
        let next = null;
        if (e.key === 'ArrowRight' || e.key === 'ArrowDown') next = (index + 1) % list.length;
        else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') next = (index - 1 + list.length) % list.length;
        else if (e.key === 'Home') next = 0;
        else if (e.key === 'End') next = list.length - 1;
        if (next === null) return;
        e.preventDefault();
        onSelect(next, true);
      });
    });
  }

  bindGroupKeys(buttons, (next, focus) => show(next, focus));

  if (featured) {
    featured.addEventListener('keydown', e => {
      if (e.altKey || e.ctrlKey || e.metaKey) return;
      const target = e.target;
      if (target && (target.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName || ''))) return;
      if (target && buttons.includes(target)) return;
      if (e.key === 'ArrowRight') {
        e.preventDefault();
        show(slide + 1);
      } else if (e.key === 'ArrowLeft') {
        e.preventDefault();
        show(slide - 1);
      }
    });
  }

  const libraryHead = select('.library-head');
  let liveStatus = select('#library-status');
  if (!liveStatus && libraryHead && typeof document.createElement === 'function') {
    liveStatus = document.createElement('span');
    liveStatus.id = 'library-status';
    liveStatus.className = 'sr-only';
    liveStatus.setAttribute('aria-live', 'polite');
    libraryHead.append(liveStatus);
  }

  function group(selector, change) {
    const list = all(selector);
    const activate = (index, focus = false) => {
      const button = list[index];
      if (!button) return;
      list.forEach(b => b.setAttribute('aria-pressed', String(b === button)));
      change((button.textContent || '').trim(), index);
      if (focus) moveFocus(list, index);
    };
    list.forEach((button, i) => {
      button.onclick = () => activate(i, false);
    });
    bindGroupKeys(list, activate);
  }

  group('.filters button', (label, index) => {
    for (const card of projects) card.hidden = index !== 0 && card.dataset.group !== label;
    const shown = projects.filter(a => !a.hidden).length;
    const badge = select('.library-head h2 span');
    if (badge) badge.textContent = String(shown);
    if (liveStatus) {
      if (index === 0) {
        liveStatus.textContent = 'Showing all ' + shown + ' projects';
      } else if (shown === 0) {
        liveStatus.textContent = 'No projects match ' + label;
      } else {
        liveStatus.textContent = 'Showing ' + shown + ' of ' + projects.length + ' projects in ' + label;
      }
    }
  });

  group('.views button', (_, i) => {
    const grid = select('#projects');
    if (grid) grid.classList.toggle('compact', i === 1);
    if (liveStatus) liveStatus.textContent = i === 1 ? 'List view enabled' : 'Grid view enabled';
  });

  const guide = select('#guide');
  const guideBtn = select('#guide-btn');
  if (guideBtn && guide && typeof guide.showModal === 'function') {
    guideBtn.onclick = () => guide.showModal();
  }
  if (guide) {
    guide.addEventListener('click', e => {
      const target = e.target;
      if (target && typeof target.closest === 'function' && target.closest('a')) {
        guide.close();
        return;
      }
      if (target === guide && typeof guide.getBoundingClientRect === 'function') {
        const rect = guide.getBoundingClientRect();
        const outside = e.clientX < rect.left || e.clientX > rect.right || e.clientY < rect.top || e.clientY > rect.bottom;
        if (outside) guide.close();
      }
    });
  }
})();
