(() => {
  'use strict';

  const limits = { A: 80, B: 60 };
  const sessions = 4;
  const perSheet = 25;
  const section = '2.2';

  function source(revision) {
    const limit = limits[revision];
    return { revision, limit, quote: `Admit no more than ${limit} guests per session.` };
  }

  function quoteDiffHint(actual, expected) {
    const a = String(actual ?? '');
    const b = String(expected ?? '');
    const minLen = Math.min(a.length, b.length);
    let idx = 0;
    while (idx < minLen && a[idx] === b[idx]) idx++;
    if (idx === minLen) {
      return a.length > b.length
        ? `Extra text starts at character ${idx + 1} (${a.length - b.length} extra character${a.length - b.length === 1 ? '' : 's'}).`
        : `Quote ends early at character ${idx + 1} (missing ${b.length - a.length} character${b.length - a.length === 1 ? '' : 's'}).`;
    }
    return `First difference at character ${idx + 1}. Check every character, including spaces and punctuation.`;
  }

  function tasks(limit) {
    const tickets = limit * sessions;
    return [
      {
        id: 'tickets', depends_on: 'claim', owner: 'Box office',
        quantity: tickets, unit: 'tickets', calculation: `${limit} guests × ${sessions} sessions`
      },
      {
        id: 'printing', depends_on: 'tickets', owner: 'Print desk',
        quantity: Math.ceil(tickets / perSheet), unit: 'sheets',
        calculation: `${tickets} tickets ÷ ${perSheet} per sheet, rounded up`
      }
    ];
  }

  class Ledger {
    constructor() {
      this.current = source('A');
      this.draft = { ...this.current, locator: section };
      this.history = [];
      this.record('issued');
    }

    record(event) {
      if (event === 'edited' && this.state === 'edited') return;
      this.state = event;
      this.history.push({ revision: this.current.revision, event });
    }

    revise() {
      if (this.current.revision === 'B') return;
      this.current = source('B');
      // Preserve the old excerpt to make the invalidation visible.
      this.record('issued');
    }

    update(fields) {
      this.draft = { ...fields, revision: this.current.revision };
      this.record('edited');
    }

    restage() {
      this.draft = { ...this.current, locator: section };
      this.record('restaged');
    }

    error() {
      if (this.draft.revision !== this.current.revision)
        return 'Revision B replaced A. Update the citation and guest limit before checking again.';
      if (this.draft.locator !== section)
        return 'The selected section does not set a guest limit. Check §2.2.';
      if (this.draft.quote !== this.current.quote)
        return 'Quote differs from §2.2. ' + quoteDiffHint(this.draft.quote, this.current.quote);
      if (!Number.isInteger(this.draft.limit) || this.draft.limit < 1)
        return 'Enter a whole number of at least 1 for the guest limit.';
      if (this.draft.limit !== this.current.limit)
        return 'The guest limit differs from the number in the quote. Correct the claim.';
      return '';
    }

    fieldErrors() {
      const stale = this.draft.revision !== this.current.revision;
      const locator = stale || this.draft.locator !== section;
      const quote = stale || this.draft.quote !== this.current.quote;
      const limitInvalid = !Number.isInteger(this.draft.limit) || this.draft.limit < 1;
      const limit = stale || limitInvalid || this.draft.limit !== this.current.limit;
      return { stale, locator, quote, limit };
    }

    check() {
      this.record(this.error() ? 'mismatch' : 'matched');
    }

    approve() {
      if (this.state === 'matched' && !this.error()) this.record('approved');
    }

    reopen() {
      if (this.ready) this.record('reopened');
    }

    get ready() {
      return this.state === 'approved' && !this.error();
    }

    artifact() {
      if (!this.ready) return null;
      const { revision, limit, quote, locator } = this.draft;
      return {
        artifact_type: 'evidence-review', schema_version: '1.0.0',
        source: { id: 'NG-04', revision, locator, quote },
        claim: {
          text: `Each session has a capacity of ${limit} guests.`,
          quantity: limit, unit: 'guests per session'
        },
        exact_match: true, human_approved: true, tasks: tasks(limit),
        history: this.history.slice()
      };
    }
  }

  if (typeof document === 'undefined') {
    module.exports = Ledger;
    return;
  }

  const root = document.getElementById('evidence');
  const get = id => root.querySelector('#ev-' + id);
  const historyLabels = {
    issued: 'Bulletin issued', edited: 'Claim or citation edited', restaged: 'Current values copied',
    mismatch: 'Check failed', matched: 'Quote, section and limit matched',
    approved: 'Meaning approved by reviewer', reopened: 'Approval withdrawn'
  };
  const arrow = '<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M2 12h19m-6-6 6 6-6 6"/></svg>';

  // Draw the exhibition's night-blooming flower as a line engraving.
  const flower = Array.from({ length: 24 }, (_, i) =>
    `<ellipse rx="24" ry="63" cy="-44" transform="rotate(${i * 15})"/>`
  ).join('');

  root.innerHTML = `
    <div class="lab-grid">
      <section class="panel stack" aria-labelledby="ev-source">
        <div class="row ev-title">
          <h2 id="ev-source">Source bulletin</h2>
          <span id="ev-status" class="tag success"></span>
        </div>
        <div class="ev-doc">
          <div class="ev-cover">
            <svg aria-hidden="true" viewBox="-110 -110 220 220" stroke="currentColor" fill="none">${flower}</svg>
            <span class="eyebrow">NG-04 &nbsp; / &nbsp; Visitor services</span>
            <h3>Night Garden</h3>
          </div>
          <dl>
            <div><dt>§2.1</dt><dd>Run ${sessions} evening sessions.</dd></div>
            <div class="ev-highlight"><dt>§2.2</dt><dd id="ev-original"></dd></div>
            <div><dt>§2.3</dt><dd>Print one badge per ticket, ${perSheet} badges per sheet.</dd></div>
          </dl>
        </div>
        <div class="row ev-change">
          <button type="button" id="ev-revise">Issue revision B</button>
          <p class="muted" id="ev-changed"></p>
        </div>
      </section>
      <section class="panel stack" aria-labelledby="ev-review">
        <div class="row ev-title">
          <h2 id="ev-review">Claim review</h2>
          <span class="tag" id="ev-version"></span>
        </div>
        <div class="ev-fields">
          <div>
            <label for="ev-limit">Guests per session</label>
            <input type="number" min="1" step="1" id="ev-limit" inputmode="numeric" aria-describedby="ev-feedback" />
          </div>
          <div>
            <label for="ev-section">Source section</label>
            <select id="ev-section" aria-describedby="ev-feedback">
              <option value="2.1">§2.1</option>
              <option value="2.2">§2.2</option>
              <option value="2.3">§2.3</option>
            </select>
          </div>
        </div>
        <div>
          <div class="row ev-title">
            <label for="ev-quote">Exact quote</label>
            <button type="button" id="ev-restage" class="quiet">Use current values</button>
          </div>
          <textarea id="ev-quote" rows="2" spellcheck="false" aria-describedby="ev-quote-meta ev-feedback"></textarea>
          <span id="ev-quote-meta" class="muted"></span>
        </div>
        <p id="ev-feedback" role="status" aria-live="polite"></p>
        <div class="actions">
          <button type="button" id="ev-check">Check quote</button>
          <button type="button" id="ev-approve">Approve meaning</button>
        </div>
      </section>
    </div>
    <section class="panel stack" aria-labelledby="ev-release">
      <div class="row ev-title">
        <div class="row"><h2 id="ev-release">Release plan</h2><span id="ev-ready" class="tag"></span></div>
        <div class="actions">
          <button type="button" id="ev-reset" class="quiet">Reset</button>
          <button type="button" id="ev-copy" disabled>Copy JSON</button>
          <button type="button" class="primary" id="ev-export" disabled>Export JSON</button>
        </div>
      </div>
      <div id="ev-chain"></div>
      <details class="ev-preview">
        <summary>Preview approved JSON envelope</summary>
        <pre><code id="ev-json-code"></code></pre>
      </details>
      <details>
        <summary>Review history <span id="ev-count"></span></summary>
        <ol id="ev-history"></ol>
      </details>
    </section>`;

  let ledger = new Ledger();
  let cachedEnvelope = null;

  function resolveEnvelopeText() {
    const payload = ledger.artifact();
    if (!payload) {
      cachedEnvelope = null;
      return '';
    }
    if (cachedEnvelope && cachedEnvelope.revision === ledger.current.revision && cachedEnvelope.historyLength === ledger.history.length) {
      return cachedEnvelope.text;
    }
    const built = window.Lab && typeof window.Lab.buildEnvelope === 'function'
      ? window.Lab.buildEnvelope(payload)
      : { doc: payload, errors: [] };
    if (!built.doc) {
      cachedEnvelope = null;
      return '';
    }
    const text = JSON.stringify(built.doc, null, 2) + '\n';
    cachedEnvelope = { revision: ledger.current.revision, historyLength: ledger.history.length, text };
    return text;
  }

  function showDraft() {
    get('section').value = ledger.draft.locator;
    get('quote').value = ledger.draft.quote;
    get('limit').value = ledger.draft.limit;
    render();
  }

  function showChain() {
    // Always preview the issued source. A draft cannot change release quantities.
    const plan = revision => {
      const limit = limits[revision];
      return [
        { quantity: limit, unit: 'guests', owner: 'Session limit', calculation: 'Per session · §2.2' },
        ...tasks(limit)
      ];
    };
    const old = plan('A');
    const current = plan(ledger.current.revision);
    get('chain').innerHTML = current.map((item, i) => `
      <div class="ev-item">
        <span class="eyebrow">${item.owner}</span>
        <strong>${old[i].quantity === item.quantity ? '' :
          `<del aria-label="Previous value">${old[i].quantity}</del> `}${item.quantity} ${item.unit}</strong>
        <span class="muted">${item.calculation}</span>
      </div>`).join(arrow);
  }

  function render() {
    const { current, draft, history, state, ready } = ledger;
    const revised = current.revision === 'B';
    const stale = draft.revision !== current.revision;
    const checked = state === 'matched';
    const failed = stale || state === 'mismatch';
    const fieldFlags = ledger.fieldErrors();
    get('original').textContent = current.quote;
    get('status').textContent = 'Issued · Rev ' + current.revision;
    get('version').textContent = (stale ? 'Stale' : 'Citing') + ' · Rev ' + draft.revision;
    get('version').classList.toggle('danger', stale);
    get('revise').hidden = revised;
    get('changed').textContent = revised
      ? `Revision B replaces A. The limit fell from ${limits.A} to ${limits.B} guests.`
      : 'Simulate a change to the guest limit.';

    get('limit').setAttribute('aria-invalid', String(failed && fieldFlags.limit));
    get('section').setAttribute('aria-invalid', String(failed && fieldFlags.locator));
    get('quote').setAttribute('aria-invalid', String(failed && fieldFlags.quote));

    const quoteMeta = get('quote-meta');
    const quoteChars = Array.from(String(draft.quote ?? '')).length;
    const sourceChars = Array.from(current.quote).length;
    if (draft.quote === current.quote && !stale) {
      quoteMeta.className = 'success';
      quoteMeta.textContent = `${quoteChars} / ${sourceChars} chars · Matches §${section} verbatim`;
    } else if (stale) {
      quoteMeta.className = 'danger';
      quoteMeta.textContent = `${quoteChars} / ${sourceChars} chars · Stale draft from Rev ${draft.revision}`;
    } else {
      quoteMeta.className = 'muted';
      quoteMeta.textContent = `${quoteChars} / ${sourceChars} chars · ${quoteDiffHint(draft.quote, current.quote)}`;
    }

    get('feedback').className = failed ? 'danger' : checked || ready ? 'success' : 'muted';
    get('feedback').textContent = failed ? ledger.error()
      : checked ? 'Exact match. Do you agree that this is the guest limit for each session?'
      : ready ? 'You approved this interpretation. Editing the claim or source will reopen review.'
      : 'Check the quote, then decide whether it supports the claim.';

    get('check').disabled = checked || ready;
    get('check').className = checked || ready ? '' : 'primary';
    get('check').textContent = checked || ready ? 'Quote matched' : 'Check quote';
    get('approve').disabled = !checked && !ready;
    get('approve').className = checked ? 'primary' : '';
    get('approve').textContent = ready ? 'Withdraw approval' : 'Approve meaning';
    get('ready').textContent = ready ? 'Approved' : 'Preview · 2 tasks on hold';
    get('ready').className = 'tag ' + (ready ? 'success' : 'warning');

    const envelopeText = ready ? resolveEnvelopeText() : '';
    get('copy').disabled = !envelopeText;
    get('export').disabled = !ready;
    get('json-code').textContent = envelopeText || 'Check the quote and approve meaning to preview the validated JSON envelope.';

    get('count').textContent = '(' + history.length + ')';
    get('history').innerHTML = history.map(({ revision, event }) => {
      const detail = event === 'issued' ? ` · §${section} “${source(revision).quote}”` : '';
      return `<li><span class="mono">Rev ${revision}</span> ${historyLabels[event]}${detail}</li>`;
    }).join('');
    showChain();
  }

  for (const name of ['section', 'quote', 'limit']) {
    get(name).addEventListener('input', () => {
      ledger.update({
        locator: get('section').value, quote: get('quote').value,
        limit: get('limit').valueAsNumber
      });
      render();
    });
  }
  for (const name of ['quote', 'limit']) {
    get(name).addEventListener('keydown', e => {
      if ((e.ctrlKey || e.metaKey) && e.key === 'Enter' && !get('check').disabled) {
        e.preventDefault();
        get('check').click();
      }
    });
  }

  get('revise').onclick = () => {
    ledger.revise();
    render();
    get('restage').focus();
  };
  get('restage').onclick = () => {
    ledger.restage();
    showDraft();
    get('check').focus();
  };
  get('check').onclick = () => {
    ledger.check();
    render();
    if (ledger.state === 'matched') get('approve').focus();
  };
  get('approve').onclick = () => {
    if (ledger.ready) ledger.reopen();
    else ledger.approve();
    render();
    get(ledger.ready ? 'export' : 'check').focus();
  };
  get('reset').onclick = () => {
    ledger = new Ledger();
    cachedEnvelope = null;
    showDraft();
    get('revise').focus();
  };
  get('copy').onclick = () => {
    const text = resolveEnvelopeText();
    if (text && window.Lab && typeof window.Lab.copyText === 'function') {
      window.Lab.copyText(text, 'JSON envelope');
    }
  };
  get('export').onclick = () => {
    const payload = ledger.artifact();
    if (payload) window.Lab.exportArtifact(payload);
  };
  showDraft();
})();
