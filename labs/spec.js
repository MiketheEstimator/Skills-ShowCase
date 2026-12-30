(() => {
  'use strict';

  const offline = 'Offline HTML file';
  const hosted = 'Hosted web app';
  const local = 'Local JSON file';
  const live = 'Live database';
  const guest = 'No sign-in';
  const sso = 'Online SSO';

  const examples = [
    {
      title: 'Trail log',
      objective: 'Help hikers record wildlife sightings and filter the log by habitat.',
      architecture: offline, storage: local, identity: guest, max_bundle_kb: 250,
      exclusion: 'GPS tracking',
      check: 'Add one forest and one wetland sighting. Select forest and confirm that only the forest entry remains.'
    },
    {
      title: 'Studio board',
      objective: 'Let artists move illustrations from draft to review and track the count in each stage.',
      architecture: hosted, storage: live, identity: sso, max_bundle_kb: 600,
      exclusion: 'File attachments',
      check: 'Move one draft to review. The draft count drops by one and the review count rises by one.'
    },
    {
      title: 'Library index',
      objective: 'Help librarians find titles by author and flag missing books.',
      architecture: offline, storage: live, identity: guest, max_bundle_kb: 320,
      exclusion: 'Loan reminders',
      check: 'Flag one of three books as missing. The missing list should show exactly that title.'
    }
  ];

  function compile(draft) {
    const { architecture, storage, identity } = draft;
    const isOffline = architecture === offline;
    const isLive = storage === live;
    const signIn = identity === sso;
    const limit = Number(draft.max_bundle_kb);
    const errors = {};
    const text = key => draft[key].trim().replace(/\s+/g, ' ');

    for (const key of ['title', 'objective', 'exclusion', 'check']) {
      if (!text(key)) errors[key] = 'Enter a value.';
    }
    if (!Number.isInteger(limit) || limit < 1 || limit > 100000) {
      errors.max_bundle_kb = 'Enter a whole number from 1 to 100,000.';
    }

    const conflicts = [];
    if (isOffline && isLive) {
      conflicts.push({
        reason: 'A live database needs a network connection. An offline file has none.',
        fix: 'Use local JSON', field: 'storage', value: local
      });
    }
    if (isOffline && signIn) {
      conflicts.push({
        reason: 'Online SSO must reach an identity provider, even on first use.',
        fix: 'Remove sign-in', field: 'identity', value: guest
      });
    }

    const stack = ['HTML', 'CSS', 'JavaScript'];
    if (isLive) stack.push('PostgreSQL via an HTTPS API');
    if (signIn) stack.push('OpenID Connect');
    const payload = {
      artifact_type: 'specification', schema_version: '1.0.0',
      title: text('title'), objective: text('objective'), stack: stack.join(', '),
      architecture, storage, identity, max_bundle_kb: limit,
      exclusions: [
        text('exclusion'),
        isOffline ? 'Network requests' : 'Local installation',
        isLive ? 'Database credentials in the browser' : 'Server copies of records',
        signIn ? 'Local password storage' : 'Account creation'
      ],
      acceptance_criteria: [
        text('check'),
        isOffline ? 'Disconnect the network and open the single HTML file. Check that all controls load.'
          : 'Open the HTTPS link in a clean browser. Check that the app loads without an install.',
        isLive ? 'Save a record through the API. Reload in a second session and verify the same record appears.'
          : 'Export one record to JSON. Import it in a fresh session and compare every field.',
        signIn ? 'Verify that signed-out users cannot read records. Sign in through SSO and retry.'
          : 'Open a private window and complete the main task without an account.',
        errors.max_bundle_kb ? '' : `Check that uncompressed assets on first load total at most ${(limit * 1000).toLocaleString('en-US')} bytes.`
      ]
    };
    return { payload, errors, conflicts, ready: !conflicts.length && !Object.keys(errors).length };
  }

  function markdown(payload) {
    // Keep the brief as literal text in Markdown and HTML renderers.
    const escape = value => value
      .replace(/[\\`*_{}[\]<>!|~&#]|^[+-]/g, '\\$&')
      .replace(/^(\d+)([.)]) /, '$1\\$2 ');
    return [
      '# ' + escape(payload.title), '', escape(payload.objective), '',
      '## Build requirements', '',
      '- Stack — ' + payload.stack,
      '- Delivery — ' + payload.architecture,
      '- Storage — ' + payload.storage,
      '- Identity — ' + payload.identity,
      '- First load — ' + payload.max_bundle_kb + ' kB uncompressed', '',
      '## Out of scope', '', ...payload.exclusions.map(item => '- ' + escape(item)), '',
      '## Acceptance checks', '', ...payload.acceptance_criteria.map(item => '- [ ] ' + escape(item)), ''
    ].join('\n');
  }

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = { examples, compile, markdown };
    return;
  }

  const root = document.getElementById('spec');
  const select = (key, label, options) => `
    <label>${label}<select name="${key}">${options.map(value => `<option>${value}</option>`).join('')}</select></label>`;
  const field = (key, label, element) => `
    <label>${label}
      <${element} name="${key}" required aria-describedby="error-${key}">${element.startsWith('textarea') ? '</textarea>' : ''}
      <span class="danger" id="error-${key}" hidden></span>
    </label>`;
  const icon = path => `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${path}"/></svg>`;
  const download = icon('M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5');
  root.innerHTML = `
    <div class="row examples" role="group" aria-label="Example briefs">
      <span class="eyebrow">Examples</span>
      <button type="button" data-example="0">Trail log</button>
      <button type="button" data-example="1">Studio board</button>
      <button type="button" data-example="2">${icon('M12 3 2 21h20L12 3Zm0 6v5m0 3v.1')} Conflict demo</button>
      <button type="button" class="quiet" id="spec-reset">${icon('M3 4v6h6M3 10a9 9 0 1 1 2 8')} Reset</button>
    </div>
    <div class="lab-grid">
      <form class="panel stack" aria-label="Product brief" autocomplete="off">
        <div class="row spec-heading">
          <h2>Product brief</h2>
          <a id="preview-link" href="#compiled"></a>
        </div>
        ${field('title', 'Project name', 'input maxlength="80"')}
        ${field('objective', 'Who is it for and what should they be able to do?', 'textarea rows="2" maxlength="300"')}
        <div class="choices">
          ${select('architecture', 'Delivery', [offline, hosted])}
          ${select('storage', 'Data source', [local, live])}
          ${select('identity', 'Access', [guest, sso])}
          ${field('max_bundle_kb', 'Size limit (kB)', 'input type="number" min="1" max="100000" step="1"')}
        </div>
        ${field('exclusion', 'Out of scope', 'input maxlength="120"')}
        ${field('check', 'How will you test the main task?', 'textarea rows="3" maxlength="300"')}
      </form>
      <section id="compiled" class="panel stack preview" aria-label="Compiled specification" tabindex="-1">
        <div class="row spec-heading">
          <span class="eyebrow">Live specification</span>
          <span class="tag" id="spec-status" role="status"></span>
        </div>
        <div id="conflicts" class="notice" aria-live="polite" hidden>
          <h3>Choose a compatible setup</h3>
          <div id="reasons"></div>
          <div id="fixes" class="actions"></div>
        </div>
        <div>
          <h2 id="spec-title"></h2>
          <p id="spec-objective" class="muted"></p>
        </div>
        <dl>
          <dt>Stack</dt><dd id="spec-stack"></dd>
          <dt>Delivery</dt><dd id="spec-delivery"></dd>
          <dt>Excludes</dt><dd id="spec-exclusions"></dd>
        </dl>
        <div>
          <h3>Acceptance checks</h3>
          <ol id="spec-tests"></ol>
        </div>
        <p class="muted">The compiler checks delivery, data and access. Review the written requirements before sharing.</p>
        <div class="actions">
          <button type="button" class="primary" id="spec-json">${download} Export JSON</button>
          <button type="button" id="spec-md">${download} Markdown</button>
        </div>
        <details class="spec-md-preview">
          <summary>Preview compiled outputs</summary>
          <div class="spec-md-tools">
            <div class="row" role="group" aria-label="Preview format">
              <button type="button" id="spec-preview-md" aria-pressed="true">Markdown</button>
              <button type="button" id="spec-preview-json" aria-pressed="false">JSON</button>
            </div>
            <button type="button" id="spec-copy-md">Copy Markdown</button>
            <button type="button" id="spec-copy-json">Copy JSON</button>
            <span id="spec-copy-status" class="muted" role="status" aria-live="polite"></span>
          </div>
          <pre><code id="spec-md-code"></code></pre>
        </details>
      </section>
    </div>`;

  const byId = id => document.getElementById(id);
  const form = root.querySelector('form');
  const presets = root.querySelectorAll('[data-example]');
  const jsonButton = byId('spec-json');
  const mdButton = byId('spec-md');
  const copyMdButton = byId('spec-copy-md');
  const copyJsonButton = byId('spec-copy-json');
  const previewMdButton = byId('spec-preview-md');
  const previewJsonButton = byId('spec-preview-json');
  const copyStatus = byId('spec-copy-status');
  const mdCode = byId('spec-md-code');
  let copyTimer = null;
  let example = 0;
  let previewMode = 'md';
  const current = () => compile(Object.fromEntries(new FormData(form)));

  function buildJsonText(payload) {
    const built = window.Lab && typeof window.Lab.buildEnvelope === 'function'
      ? window.Lab.buildEnvelope(payload)
      : { doc: payload, errors: [] };
    if (!built.doc) return JSON.stringify(payload, null, 2) + '\n';
    return JSON.stringify(built.doc, null, 2) + '\n';
  }

  function showCopyStatus(message) {
    copyStatus.textContent = message;
    clearTimeout(copyTimer);
    copyTimer = setTimeout(() => { copyStatus.textContent = ''; }, 3600);
  }

  async function copyOutput(text, label, fallbackHint) {
    if (window.Lab && typeof window.Lab.copyText === 'function') {
      const ok = await window.Lab.copyText(text, label);
      showCopyStatus(ok ? `Copied ${label}.` : fallbackHint);
      return;
    }
    try {
      if (!navigator.clipboard || !navigator.clipboard.writeText) throw new Error('Clipboard unavailable');
      await navigator.clipboard.writeText(text);
      showCopyStatus(`Copied ${label}.`);
    } catch (_err) {
      showCopyStatus(fallbackHint);
    }
  }

  function updatePreview(payload, ready) {
    previewMdButton.setAttribute('aria-pressed', String(previewMode === 'md'));
    previewJsonButton.setAttribute('aria-pressed', String(previewMode === 'json'));
    if (!ready) {
      mdCode.textContent = previewMode === 'json'
        ? 'Resolve conflicts and complete required fields to preview the JSON envelope.'
        : 'Resolve conflicts and complete required fields to preview compiled Markdown.';
      return;
    }
    mdCode.textContent = previewMode === 'json' ? buildJsonText(payload) : markdown(payload);
  }

  function render() {
    const { payload, errors, conflicts, ready } = current();
    for (const control of form.elements) {
      const message = byId('error-' + control.name);
      if (!message) continue;
      const error = errors[control.name];
      message.hidden = !error;
      message.textContent = error || '';
      control.setAttribute('aria-invalid', String(Boolean(error)));
    }

    const status = byId('spec-status');
    status.className = 'tag ' + (ready ? 'success' : 'warning');
    status.textContent = conflicts.length ? `${conflicts.length} conflict${conflicts.length > 1 ? 's' : ''}`
      : ready ? 'Ready to export' : 'Incomplete brief';
    byId('preview-link').textContent = conflicts.length ? 'Fix conflicts ↓' : 'Preview ↓';
    byId('preview-link').classList.toggle('warning', Boolean(conflicts.length));
    byId('conflicts').hidden = !conflicts.length;
    byId('reasons').replaceChildren();
    byId('fixes').replaceChildren();
    function addFix(label, fieldName, value) {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = label;
      button.onclick = () => {
        const control = form.elements.namedItem(fieldName);
        control.value = value;
        render();
        control.focus();
      };
      byId('fixes').append(button);
    }
    for (const conflict of conflicts) {
      const reason = document.createElement('p');
      reason.textContent = conflict.reason;
      byId('reasons').append(reason);
      addFix(conflict.fix, conflict.field, conflict.value);
    }
    if (conflicts.length) addFix('Switch to hosted', 'architecture', hosted);

    byId('spec-title').textContent = payload.title || 'Untitled project';
    byId('spec-objective').textContent = payload.objective || 'Describe the main task.';
    byId('spec-stack').textContent = payload.stack;
    byId('spec-delivery').textContent = [payload.architecture, payload.storage, payload.identity].join(' · ');
    byId('spec-exclusions').textContent = payload.exclusions.filter(Boolean).join(' · ');
    byId('spec-tests').replaceChildren(...payload.acceptance_criteria.map(item => {
      const li = document.createElement('li');
      li.textContent = item || 'Complete the brief to generate this check.';
      return li;
    }));
    updatePreview(payload, ready);
    jsonButton.disabled = mdButton.disabled = copyMdButton.disabled = copyJsonButton.disabled = !ready;
  }

  function load(index) {
    example = index;
    presets.forEach((button, i) => button.setAttribute('aria-pressed', String(example === i)));
    for (const [key, value] of Object.entries(examples[index])) {
      form.elements.namedItem(key).value = value;
    }
    render();
  }

  presets.forEach((button, index) => { button.onclick = () => load(index); });
  byId('spec-reset').onclick = () => load(example);
  previewMdButton.onclick = () => {
    previewMode = 'md';
    const { payload, ready } = current();
    updatePreview(payload, ready);
  };
  previewJsonButton.onclick = () => {
    previewMode = 'json';
    const { payload, ready } = current();
    updatePreview(payload, ready);
  };
  form.onsubmit = event => event.preventDefault();
  form.oninput = render;
  jsonButton.onclick = () => {
    const { payload, ready } = current();
    if (ready) window.Lab.exportArtifact(payload);
  };
  mdButton.onclick = () => {
    const { payload, ready } = current();
    if (!ready) return;
    window.Lab.download('specification.md', markdown(payload), 'text/markdown;charset=utf-8');
  };
  copyMdButton.onclick = () => {
    const { payload, ready } = current();
    if (!ready) return;
    copyOutput(markdown(payload), 'Markdown', 'Clipboard unavailable. Use the Markdown download button.');
  };
  copyJsonButton.onclick = () => {
    const { payload, ready } = current();
    if (!ready) return;
    copyOutput(buildJsonText(payload), 'JSON envelope', 'Clipboard unavailable. Use the Export JSON button.');
  };
  load(0);
})();
