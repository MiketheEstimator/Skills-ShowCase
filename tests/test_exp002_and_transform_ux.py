"""Unit and DOM-level tests for EXP-002 policy comparison, Transform Studio UX, and CLI error handling."""
from __future__ import annotations

import contextlib
import io
import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts.transform_data import format_json_records, main as transform_main
from scripts.validate_integrity import FORBIDDEN_TERMS, ROOT

OWNER_HANDLE = "mike" + "the" + "est" + "imator"


class Exp002SimulatorComparisonTests(unittest.TestCase):
    def test_comparison_table_a11y_and_policy_hygiene(self) -> None:
        html = (ROOT / "experiments/swarmite-exp002/index.html").read_text(encoding="utf-8")
        lowered = html.lower()
        for term in FORBIDDEN_TERMS:
            self.assertNotIn(term, lowered, f"Forbidden term '{term}' in EXP-002 HTML")
        self.assertNotIn(OWNER_HANDLE, lowered)

        for marker in (
            'id="simCompareBtn"',
            'id="simCopyBtn"',
            'id="simBrier"',
            'id="simCompareWrap"',
            'id="simCompareBody"',
            'id="simCompareMeta"',
            ".atlas-row:focus-visible",
            "outline-offset: -3px;",
            'class="num">Brier',
            'rel = "noopener"',
            "30000",
        ):
            self.assertIn(marker, html)

        self.assertIn(".sim-compare-scroll", html)
        self.assertIn(".sim-load-btn", html)

    @unittest.skipUnless(shutil.which("node"), "Node is required to test EXP-002 inline script")
    def test_inline_script_brier_comparison_copy_download_and_atlas_keys(self) -> None:
        html = (ROOT / "experiments/swarmite-exp002/index.html").read_text(encoding="utf-8")
        fallback_match = re.search(
            r'<script id="queue-fallback" type="application/json">(.*?)</script>',
            html,
            flags=re.S,
        )
        self.assertIsNotNone(fallback_match)
        scripts = re.findall(r"<script>(.*?)</script>", html, flags=re.S)
        self.assertEqual(len(scripts), 1)

        node_script = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const payload = JSON.parse(fs.readFileSync(0, 'utf8'));

function makeEl(id = '', tagName = 'DIV') {
  const listeners = {};
  const attrs = {};
  const classes = new Set();
  const el = {
    id,
    tagName,
    value: '',
    valueAsNumber: NaN,
    textContent: '',
    innerHTML: '',
    hidden: false,
    disabled: false,
    style: {},
    children: [],
    rel: '',
    href: '',
    download: '',
    focused: false,
    clicked: false,
    removed: false,
    scrolled: false,
    classList: {
      add(c) { classes.add(c); },
      remove(c) { classes.delete(c); },
      toggle(c, force) {
        if (force === undefined) {
          if (classes.has(c)) classes.delete(c);
          else classes.add(c);
          return classes.has(c);
        }
        if (force) classes.add(c);
        else classes.delete(c);
        return Boolean(force);
      },
      contains(c) { return classes.has(c); },
    },
    setAttribute(k, v) { attrs[k] = String(v); },
    getAttribute(k) { return Object.hasOwn(attrs, k) ? attrs[k] : null; },
    addEventListener(type, fn) { (listeners[type] ||= []).push(fn); },
    dispatch(type, evt = {}) {
      const e = {
        key: '',
        altKey: false,
        ctrlKey: false,
        metaKey: false,
        currentTarget: el,
        preventDefault() {},
        ...evt,
      };
      for (const fn of listeners[type] || []) fn(e);
      return e;
    },
    click() { el.clicked = true; el.dispatch('click'); },
    focus() { el.focused = true; document.activeElement = el; },
    select() {},
    remove() { el.removed = true; },
    scrollIntoView() { el.scrolled = true; },
    appendChild(child) { el.children.push(child); return child; },
    contains(other) { return el === other || el.children.includes(other); },
    reportValidity() { return Number.isFinite(el.valueAsNumber); },
    querySelector(sel) {
      if (sel === '[aria-current="true"]') {
        return el._rows ? el._rows.find(r => r.getAttribute('aria-current') === 'true') || null : null;
      }
      return null;
    },
    querySelectorAll(sel) {
      if (sel === '.atlas-row') return el._rows || [];
      if (sel === '[data-load-policy]') return el._loadBtns || [];
      if (sel === 'tr[data-policy]') return el._policyRows || [];
      return [];
    },
  };
  return el;
}

const byId = new Map();
function ensure(id, tag = 'DIV') {
  if (!byId.has(id)) byId.set(id, makeEl(id, tag));
  return byId.get(id);
}

const fallback = ensure('queue-fallback', 'SCRIPT');
fallback.textContent = payload.fallback;

const simSeed = ensure('simSeed', 'INPUT');
simSeed.value = '2026';
simSeed.valueAsNumber = 2026;

const simBudget = ensure('simBudget', 'INPUT');
simBudget.value = '15';
simBudget.valueAsNumber = 15;

const simRegime = ensure('simRegime', 'SELECT');
simRegime.value = 'linear';

const simPolicy = ensure('simPolicy', 'SELECT');
simPolicy.value = 'infogain';

const simCompareWrap = ensure('simCompareWrap');
simCompareWrap.hidden = true;

const simCompareBody = ensure('simCompareBody', 'TBODY');
const atlasList = ensure('atlasList');
atlasList._rows = ['EXP-002E', 'EXP-002F', 'EXP-002K'].map((id, i) => {
  const row = makeEl('', 'BUTTON');
  row.setAttribute('data-id', id);
  row.setAttribute('aria-current', i === 2 ? 'true' : 'false');
  return row;
});
const atlasInspector = ensure('atlasInspector', 'ASIDE');

let copiedText = '';
const appendedBodyNodes = [];
const revokedUrls = [];
const createdTimers = [];

const document = {
  activeElement: null,
  body: {
    appendChild(node) { appendedBodyNodes.push(node); return node; },
  },
  getElementById(id) { return ensure(id); },
  querySelectorAll() { return []; },
  createElement(tag) { return makeEl('', tag.toUpperCase()); },
  addEventListener() {},
  execCommand() { return true; },
};

const context = {
  document,
  window: {
    location: { protocol: 'file:' },
    matchMedia() { return { matches: true }; },
  },
  navigator: {
    clipboard: {
      async writeText(text) { copiedText = text; },
    },
  },
  URL: {
    createObjectURL() { return 'blob:test-trace'; },
    revokeObjectURL(url) { revokedUrls.push(url); },
  },
  Blob: class Blob {
    constructor(parts, opts) { this.parts = parts; this.opts = opts; }
  },
  setTimeout(fn, delay) { createdTimers.push(delay); return 1; },
  Math,
  JSON,
  Object,
  Array,
  Number,
  String,
  Boolean,
  RegExp,
  Date,
  Infinity,
  NaN,
  isFinite,
  parseInt,
  parseFloat,
  console,
};

vm.runInNewContext(payload.script, context);

// 1. Initial Brier score for uniform 0.5 edge beliefs is always 0.250
assert.equal(ensure('simBrier').textContent, '0.250');

// 2. Compare all 5 policies renders deterministic 5-row comparison with Best tags
ensure('simCompareBtn').click();
assert.equal(simCompareWrap.hidden, false);
const firstHtml = simCompareBody.innerHTML;
assert.equal((firstHtml.match(/data-policy="/g) || []).length, 5);
assert.ok(firstHtml.includes('sim-best-tag'));
assert.ok(ensure('simStatusLine').textContent.includes('Compared all 5 policies'));

// Second run with same seed/regime/budget must be byte-identical
ensure('simCompareBtn').click();
assert.equal(simCompareBody.innerHTML, firstHtml);

// Changing seed to an invalid value hides comparison table and disables actions
simSeed.valueAsNumber = NaN;
simSeed.dispatch('change');
assert.equal(simCompareWrap.hidden, true);
assert.equal(ensure('simCompareBtn').disabled, true);
assert.equal(ensure('simCopyBtn').disabled, true);
assert.equal(ensure('simDownloadBtn').disabled, true);

// Restore valid seed and run full episode
simSeed.value = '2026';
simSeed.valueAsNumber = 2026;
ensure('simRunBtn').click();
assert.equal(ensure('simCompareBtn').disabled, false);
assert.equal(ensure('simDownloadBtn').disabled, false);

// 3. Download appends anchor with rel="noopener", removes it, and uses 30s revoke delay
ensure('simDownloadBtn').click();
const anchor = appendedBodyNodes.find(n => n.tagName === 'A');
assert.ok(anchor, 'Download link should be appended to document.body');
assert.equal(anchor.rel, 'noopener');
assert.equal(anchor.removed, true);
assert.equal(anchor.download, 'swarmite-exp002-seed-2026-infogain.json');
assert.ok(createdTimers.includes(30000));
assert.ok(ensure('simStatusLine').textContent.includes('Exported swarmite-exp002-seed-2026-infogain.json'));

// 4. Atlas Arrow/Home/End keeps focus on row and does not hijack inspector on mobile
atlasList._rows[0].focus();
atlasList.dispatch('keydown', { key: 'ArrowDown' });
assert.equal(document.activeElement, atlasList._rows[1]);
assert.equal(atlasList._rows[1].getAttribute('aria-current'), 'true');
assert.equal(atlasInspector.focused, false);
atlasList.dispatch('keydown', { key: 'End' });
assert.equal(document.activeElement, atlasList._rows[2]);
atlasList.dispatch('keydown', { key: 'Home' });
assert.equal(document.activeElement, atlasList._rows[0]);

// 5. Copy trace JSON copies valid JSON containing visits and Brier metric
ensure('simCopyBtn').click();
setImmediate(() => {
  const parsed = JSON.parse(copiedText);
  assert.equal(parsed.experiment, 'SWARMITE-EXP002-SIM');
  assert.equal(parsed.visits.length, 5);
  assert.equal(typeof parsed.metrics.brier, 'number');
  assert.ok(ensure('simStatusLine').textContent.includes('Copied simulation trace JSON'));
});
"""
        proc = subprocess.run(
            ["node", "-e", node_script],
            cwd=ROOT,
            input=json.dumps({"fallback": fallback_match.group(1), "script": scripts[0]}),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)


class TransformStudioUxAndCliTests(unittest.TestCase):
    def test_transform_studio_accessibility_markers_and_policy_hygiene(self) -> None:
        js = (ROOT / "labs/transform.js").read_text(encoding="utf-8")
        css = (ROOT / "labs/transform.css").read_text(encoding="utf-8")
        for text, label in ((js, "labs/transform.js"), (css, "labs/transform.css")):
            lowered = text.lower()
            for term in FORBIDDEN_TERMS:
                self.assertNotIn(term, lowered, f"Forbidden term '{term}' in {label}")
            self.assertNotIn(OWNER_HANDLE, lowered)

        for marker in (
            'id="tx-source-panel"',
            'id="tx-row-filter"',
            'id="tx-row-filter-clear"',
            'id="tx-row-filter-status"',
            'id="tx-copy-sha"',
            '<th scope="col">',
            '<caption class="sr-only">',
            'aria-label="CSV metadata contract JSON"',
            'aria-label="JSON metadata contract JSON"',
            "MAX_FILE_BYTES",
            "is-dragover",
        ):
            self.assertIn(marker, js)

        for css_marker in (".tx-dropzone.is-dragover", ".tx-filter-bar", ".tx-sha-row", ".tx-mini-btn"):
            self.assertIn(css_marker, css)

    @unittest.skipUnless(shutil.which("node"), "Node is required to test filterTableRows")
    def test_filter_table_rows_handles_raw_and_inferred_values(self) -> None:
        node_script = r"""
const assert = require('node:assert/strict');
const tx = require('./labs/transform.js');

assert.equal(tx.MAX_FILE_BYTES, 5 * 1024 * 1024);

const table = tx.inspectTable([
  'id,name,active,notes',
  '1,Widget,true,',
  '2,Sensor,false,Restock soon',
  '3,Cable,true,19.50'
].join('\n'));
assert.equal(table.valid, true);
assert.equal(tx.filterTableRows(table.rows, '').length, 3);
assert.equal(tx.filterTableRows(table.rows, '   ').length, 3);
assert.equal(tx.filterTableRows(table.rows, 'WIDGET').length, 1);
assert.equal(tx.filterTableRows(table.rows, 'false').length, 1);
assert.equal(tx.filterTableRows(table.rows, 'null', true).length, 1);
assert.equal(tx.filterTableRows(table.rows, 'null', false).length, 0);
assert.equal(tx.filterTableRows(table.rows, '19.5', true).length, 1);
assert.equal(tx.filterTableRows(table.rows, 'does-not-exist').length, 0);
"""
        proc = subprocess.run(
            ["node", "-e", node_script],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_transform_cli_returns_json_error_for_missing_and_non_utf8_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "missing.csv"
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                code = transform_main([str(missing)])
            self.assertEqual(code, 1)
            parsed_missing = json.loads(err.getvalue())
            self.assertEqual(parsed_missing["status"], "fail")
            self.assertIn("not found", parsed_missing["errors"][0].lower())

            bad_utf8 = Path(tmp) / "latin1.csv"
            bad_utf8.write_bytes(b"id,name\n1,Caf\xe9\n")
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                code = transform_main([str(bad_utf8)])
            self.assertEqual(code, 1)
            parsed_utf8 = json.loads(err.getvalue())
            self.assertEqual(parsed_utf8["status"], "fail")
            self.assertIn("utf-8", parsed_utf8["errors"][0].lower())

    def test_format_json_records_rejects_non_finite_numbers(self) -> None:
        with self.assertRaises(ValueError):
            format_json_records([{"x": float("nan")}])
        with self.assertRaises(ValueError):
            format_json_records([{"x": float("inf")}])


if __name__ == "__main__":
    unittest.main()
