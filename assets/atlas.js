/* Linked views of the routing table, skill registry and assigned quality gates. */
window.renderAtlas = function renderAtlas(data) {
  'use strict';
  const root = document.getElementById('atlas');
  const skills = data.registry.skills;
  const rules = data.router.routing_table;
  const checks = data.qa_gates.qa_checks;
  const sheets = data.sheets_index.skill_sheets;
  const byId = new Map(skills.map(skill => [skill.skill_id, skill]));
  const unique = items => [...new Set(items)];
  const readable = key => key.toLowerCase().replaceAll('_', ' ').replace(/^./, c => c.toUpperCase())
    .replace(/\bpdf\b/i, 'PDF').replace(/\bqa\b/i, 'QA').replace(/^Spec compile$/, 'Spec compilation');
  const names = {
    TABULAR_AND_SERIALIZED_DATA: 'Tables & data',
    VISUAL_AND_PRESENTATION_ARTIFACTS: 'Visuals & slides',
    CODE_AND_WORKFLOW_AUTOMATION: 'Code & automation',
    TRANSFORMATION_PIPELINES: 'Transformations',
    GOVERNANCE_AND_METACOGNITION: 'Governance',
    QA_GATE_SPREADSHEET_RELIABILITY: 'Spreadsheet checks',
    QA_GATE_PRESENTATION_READINESS: 'Slide readiness',
    QA_GATE_SHOWCASE_CONTAMINATION: 'Public language',
    QA_GATE_TRANSFORMATION_INTEGRITY: 'Transform integrity',
    QA_GATE_METACOGNITIVE_STATE: 'Session state'
  };
  const ruleName = rule => names[rule.node] || readable(rule.node);
  const gateName = id => names[id] || readable(id.replace(/^QA_GATE_/, ''));
  const skillName = skill => skill.canonical_name.replace(/ Workflow$/, '')
    .replace('Artifact Transformation Pipeline', 'Transformation')
    .replace('Metacognitive Session', 'Session memory');

  // Group siblings for legibility. A skill targeted by two rules appears once, with two edges.
  const ordered = unique([...rules.flatMap(rule => rule.target_skill_ids), ...byId.keys()])
    .map(id => byId.get(id)).filter(Boolean);
  const gateOrder = unique(ordered.map(skill => skill.qa_gate_id));
  const routesFor = skill => rules.filter(rule => rule.target_skill_ids.includes(skill.skill_id));
  const sheetsFor = skill => sheets.filter(sheet => sheet.primary_playbook_ref === skill.playbook_ref);
  function matches(skill, query) {
    const terms = [
      skill.skill_id, skill.canonical_name, skillName(skill), skill.category, skill.description || '',
      skill.qa_gate_id, gateName(skill.qa_gate_id),
      ...(checks[skill.qa_gate_id] || []).flatMap(check => [check.error_code, check.description || '', check.resolution || '']),
      ...skill.artifact_types.flatMap(type => [type, ...(data.aliases?.[type] || [])]),
      ...routesFor(skill).flatMap(rule => [ruleName(rule), rule.node]),
      ...sheetsFor(skill).flatMap(sheet => [sheet.sheet_id || '', sheet.focus_code || '', sheet.canonical_name || ''])
    ];
    return terms.some(term => String(term).toLowerCase().includes(query));
  }
  const matchesRuleTrigger = (skill, query) => routesFor(skill).some(rule =>
    (rule.intent_triggers || []).some(trigger => String(trigger).toLowerCase().includes(query))
  );

  root.innerHTML = `
    <div class="atlas-tools">
      <label>
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">
          <circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/>
        </svg>
        <input type="search" placeholder="Find a skill, format, trigger or gate" aria-label="Find a skill, format, trigger or gate" autocomplete="off">
      </label>
      <span class="atlas-count" role="status"></span>
      <div class="atlas-actions">
        <button type="button" class="atlas-copy">
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>
          </svg>
          Copy path
        </button>
        <button type="button" class="atlas-export">
          <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5"/>
          </svg>
          Download path
        </button>
      </div>
    </div>
    <div class="atlas-empty" hidden>
      <p>No matching skills. Try a format like PDF or a gate like code quality.</p>
      <button type="button">Show all skills</button>
    </div>
    <div class="atlas-stage">
      <div class="atlas-map">
        <div class="atlas-heads" aria-hidden="true">
          <span>Rule</span><span>Skill</span><span>QA gate</span>
        </div>
        <div class="atlas-graph" role="group" aria-label="Routing paths. Choose a node or use the arrow keys to navigate."></div>
        <div class="atlas-legend"></div>
        <div class="atlas-hint">
          <span>Select a node <span class="atlas-keys">or use the arrow keys </span>to trace its path.</span>
          <button class="quiet" type="button">View path ↓</button>
        </div>
      </div>
      <span class="atlas-announcement" role="status"></span>
      <aside class="atlas-inspector" tabindex="-1" aria-label="Selected path"></aside>
    </div>`;

  const $ = selector => root.querySelector(selector);
  const search = $('input');
  const graph = $('.atlas-graph');
  const inspector = $('.atlas-inspector');
  const copy = $('.atlas-copy');
  const save = $('.atlas-export');
  const count = $('.atlas-count');
  let selected = byId.get('SKILL_DIAGRAM_MERMAID') || ordered[0];
  let rule, columns, edges, path;

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  }

  function link(label, href, style) {
    const a = element('a', style, label);
    a.href = href;
    return a;
  }

  // We use the same row weights for SVG and CSS Grid. This works even when the
  // page starts hidden, without layout measurements or resize listeners.
  function drawLinks(layer, pairs) {
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('viewBox', '0 0 100 100');
    svg.setAttribute('preserveAspectRatio', 'none');
    svg.setAttribute('aria-hidden', 'true');
    for (const [source, target] of pairs) {
      const line = document.createElementNS(svg.namespaceURI, 'path');
      const y1 = columns[layer].centers.get(source), y2 = columns[layer + 1].centers.get(target);
      line.setAttribute('d', `M0 ${y1} C46 ${y1} 54 ${y2} 100 ${y2}`);
      line.setAttribute('vector-effect', 'non-scaling-stroke');
      svg.append(line);
      edges.push({line, layer, source, target});
    }
    graph.append(svg);
  }

  function rebuild() {
    const query = search.value.trim().toLowerCase();
    const direct = ordered.filter(skill => !query || matches(skill, query));
    const visible = !query || direct.length ? direct : ordered.filter(skill => matchesRuleTrigger(skill, query));
    $('.atlas-stage').hidden = !visible.length;
    $('.atlas-stage').classList.toggle('atlas-compact', visible.length < 9);
    $('.atlas-empty').hidden = !!visible.length;
    copy.disabled = !visible.length;
    save.disabled = !visible.length;
    count.textContent = `${visible.length} of ${skills.length} skills`;
    if (!visible.length) return;
    const filteredRules = rules.filter(r => visible.some(skill => r.target_skill_ids.includes(skill.skill_id)));
    const gates = unique(visible.map(skill => skill.qa_gate_id));
    columns = [
      {name:'Routing rule', items:filteredRules, label:ruleName, full:r => readable(r.node)},
      {name:'Skill', items:visible, label:skillName, full:s => s.canonical_name},
      {name:'QA gate', items:gates, label:gateName, full:id => readable(id.replace(/^QA_GATE_/, ''))}
    ];
    edges = [];
    graph.replaceChildren();
    graph.style.setProperty('--rows', Math.max(...columns.map(col => col.items.length)));
    columns.forEach((column, index) => {
      const group = element('div', 'atlas-column');
      group.setAttribute('role', 'group');
      group.setAttribute('aria-label', column.name);
      // Give busy rules extra space for their outgoing paths.
      const spans = column.items.map(item => index === 0
        ? 1 + visible.filter(skill => item.target_skill_ids.includes(skill.skill_id)).length : 1);
      const total = spans.reduce((n, span) => n + span, 0);
      let offset = 0;
      column.centers = new Map();
      column.buttons = column.items.map((item, i) => {
        const button = element('button', 'atlas-node');
        button.type = 'button';
        button.style.gridRow = 'span ' + spans[i];
        column.centers.set(item, 100 * (offset + spans[i] / 2) / total);
        offset += spans[i];
        button.title = column.full(item);
        button.append(element('span', 'atlas-label', column.label(item)));
        if (index !== 1) {
          const list = index === 0 ? rules : gateOrder;
          button.append(element('span', 'atlas-index', String(list.indexOf(item) + 1).padStart(2, '0')));
        }
        button.setAttribute('aria-label', column.name + ' ' + column.label(item)
          + (index === 1 ? '' : ' ' + button.lastChild.textContent));
        button.onclick = () => {
          if (index === 1) return choose(item);
          const connected = visible.filter(skill => index === 0
            ? item.target_skill_ids.includes(skill.skill_id) : skill.qa_gate_id === item);
          choose(connected.includes(selected) ? selected : connected[0], index === 0 ? item : rule);
        };
        button.onkeydown = event => move(event, index, i);
        group.append(button);
        return button;
      });
      graph.append(group);
      if (index === 1) drawLinks(0, visible.flatMap(s => routesFor(s).map(r => [r, s])));
      if (index === 2) drawLinks(1, visible.map(s => [s, s.qa_gate_id]));
    });
    choose(visible.includes(selected) ? selected : visible[0]);
  }

  function move(event, index, row) {
    const buttons = columns[index].buttons;
    const last = buttons.length - 1;
    const next = {ArrowUp:row ? row - 1 : last, ArrowDown:row === last ? 0 : row + 1, Home:0, End:last};
    if (Object.hasOwn(next, event.key)) {
      event.preventDefault();
      const target = buttons[next[event.key]];
      target.click();
      target.focus();
    } else if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
      event.preventDefault();
      columns[index + (event.key === 'ArrowLeft' ? -1 : 1)]?.active?.focus();
    }
  }

  function choose(skill, preferred = rule) {
    selected = skill;
    const candidates = routesFor(skill);
    rule = candidates.includes(preferred) ? preferred : candidates[0];
    const active = [rule, skill, skill.qa_gate_id];
    columns.forEach((col, index) => {
      col.active = col.buttons[col.items.indexOf(active[index])];
      for (const button of col.buttons) {
        button.tabIndex = button === col.active ? 0 : -1;
        button.setAttribute('aria-pressed', String(button === col.active));
      }
    });
    for (const {line, layer, source, target} of edges) {
      const start = source === active[layer], end = target === active[layer + 1];
      line.classList.toggle('atlas-current', start && end);
      line.classList.toggle('atlas-related', start || end);
      if (start && end) line.parentNode.append(line);
    }
    inspect();
  }

  function inspect() {
    const skill = selected;
    const gate = skill.qa_gate_id;
    const related = sheets.filter(sheet => sheet.primary_playbook_ref === skill.playbook_ref);
    const sheet = related.find(s => s.track === skill.category) || related[0];
    const schemas = {};
    for (const format of skill.artifact_types) {
      const file = data.formats[format];
      schemas[format] = file && data.schemas[file] ? file : null;
    }
    path = {version:data.version, rule:rule || null, skill, sheet:sheet || null,
      payload_schemas:schemas, qa_gate:{id:gate, checks:checks[gate] || []}};
    const overview = element('div', 'atlas-overview');
    const title = element('h3', null, skill.canonical_name);
    overview.append(element('span', 'eyebrow', readable(skill.category)), title);
    const actions = element('div', 'actions');
    const lab = skill.artifact_types.map(type => data.labs[type]).find(Boolean);
    if (lab) actions.append(link('Open lab →', 'labs/' + encodeURIComponent(lab) + '.html', 'button primary'));
    actions.append(link('Inspect skill →', '#skill-explorer/' + encodeURIComponent(skill.skill_id), 'button'));
    overview.append(actions);

    const section = (name, title) => {
      const box = element('div', 'atlas-step');
      box.append(element('span', 'eyebrow', name), element('h4', null, title));
      return box;
    };
    const entry = section('Routing rule', rule ? readable(rule.node) : 'No assigned rule');
    if (rule) {
      entry.append(element('p', null, rule.intent_triggers.join(' · ')),
        element('span', 'atlas-threshold', Math.round(rule.confidence_threshold * 100) + '% confidence threshold'));
    }
    const output = section('Outputs', skill.artifact_types.join(' · '));
    const resources = element('div', 'atlas-resources');
    for (const file of unique(Object.values(schemas))) {
      if (file) resources.append(link(file, 'schemas/' + encodeURIComponent(file)));
    }
    const missing = skill.artifact_types.filter(type => !schemas[type]);
    if (missing.length) output.append(element('p', null, 'No payload schema for ' + missing.join(', ') + '.'));
    if (sheet && /^\.\/spells\/skill_sheets\/[\w-]+\.md$/.test(sheet.sheet_ref)) {
      resources.append(link('Skill sheet', sheet.sheet_ref));
    }
    output.append(resources);
    const quality = section('QA gate', readable(gate.replace(/^QA_GATE_/, '')));
    for (const check of path.qa_gate.checks) {
      const fix = element('p', 'atlas-fix');
      fix.append(element('strong', null, 'Fix '), check.resolution);
      quality.append(element('code', null, 'On failure · ' + check.error_code), element('p', null, check.description), fix);
    }
    inspector.replaceChildren(overview, entry, output, quality);
    $('.atlas-announcement').textContent = [
      rule ? ruleName(rule) : 'No assigned rule', skill.canonical_name, gateName(gate)
    ].join(' → ');
    const caption = (col, name) => element('span', null,
      (columns[col].active?.querySelector('.atlas-index')?.textContent ?? '') + '  ' + name);
    $('.atlas-legend').replaceChildren(
      rule ? caption(0, ruleName(rule)) : element('span', null, 'No assigned rule'),
      caption(2, gateName(gate))
    );
  }

  function reset() {
    search.value = '';
    rebuild();
    search.focus();
  }
  search.oninput = rebuild;
  search.onkeydown = event => {
    if (event.key === 'Enter' && !save.disabled) columns[1].active.focus();
    if (event.key === 'Escape' && search.value) {
      event.preventDefault();
      reset();
    }
  };
  $('.atlas-empty button').onclick = reset;
  $('.atlas-hint button').onclick = () => inspector.focus();
  function fallbackCopy(content, label) {
    const status = $('.atlas-announcement');
    if (
      typeof document.createElement !== 'function' ||
      !document.body ||
      typeof document.body.append !== 'function' ||
      typeof document.execCommand !== 'function'
    ) {
      status.textContent = 'Clipboard unavailable. Download the JSON file instead.';
      return false;
    }
    const area = document.createElement('textarea');
    area.value = content;
    area.setAttribute('readonly', '');
    area.style.position = 'fixed';
    area.style.opacity = '0';
    document.body.append(area);
    if (typeof area.select === 'function') area.select();
    let ok = false;
    try {
      ok = Boolean(document.execCommand('copy'));
    } catch {
      ok = false;
    }
    if (typeof area.remove === 'function') area.remove();
    status.textContent = ok
      ? label + ' copied to clipboard.'
      : 'Clipboard unavailable. Download the JSON file instead.';
    return ok;
  }

  copy.onclick = () => {
    if (!path) return;
    const text = JSON.stringify(path, null, 2) + '\n';
    const label = selected.skill_id + ' routing path';
    if (typeof navigator !== 'undefined' && navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
      Promise.resolve(navigator.clipboard.writeText(text)).then(
        () => { $('.atlas-announcement').textContent = label + ' copied to clipboard.'; },
        () => fallbackCopy(text, label)
      );
      return;
    }
    fallbackCopy(text, label);
  };
  save.onclick = () => {
    if (!path) return;
    const filename = selected.skill_id.toLowerCase() + '_path.json';
    const url = URL.createObjectURL(new Blob([JSON.stringify(path, null, 2) + '\n'], {type:'application/json'}));
    const a = link('', url);
    a.download = filename;
    a.rel = 'noopener';
    if (document.body && typeof document.body.append === 'function') {
      document.body.append(a);
      a.click();
      if (typeof a.remove === 'function') a.remove();
    } else {
      a.click();
    }
    $('.atlas-announcement').textContent = 'Downloaded ' + filename + '.';
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  };
  rebuild();
};
