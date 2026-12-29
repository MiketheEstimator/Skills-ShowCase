"""Unit tests for hardened browser Contracts validation, shared Lab envelope builder, and lab UX/a11y enhancements."""
from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from pathlib import Path

from scripts import validate_artifact, validate_integrity

ROOT = Path(__file__).resolve().parents[1]
MODIFIED_PUBLIC_FILES = [
    ROOT / "assets/contracts.js",
    ROOT / "labs/lab.js",
    ROOT / "labs/evidence.js",
    ROOT / "labs/evidence.css",
    ROOT / "labs/spec.js",
    ROOT / "labs/terrain.js",
]


@unittest.skipUnless(shutil.which("node"), "Node is required to test browser modules")
class TestContractsHardeningAndParity(unittest.TestCase):
    def _run_node(self, script: str, stdin: str = "") -> str:
        proc = subprocess.run(
            ["node", "-e", script],
            cwd=ROOT,
            input=stdin,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, f"{proc.stdout}\n{proc.stderr}")
        return proc.stdout

    def test_public_files_obey_policy_and_js_syntax(self) -> None:
        for path in MODIFIED_PUBLIC_FILES:
            text = path.read_text(encoding="utf-8")
            lowered = text.lower()
            for term in validate_integrity.FORBIDDEN_TERMS:
                self.assertNotIn(term, lowered, f"Forbidden term '{term}' found in {path}")
            self.assertNotIn("miketheestimator", lowered, f"Owner handle leaked in {path}")
            self.assertNotIn("github.com/", lowered, f"Repository URL leaked in {path}")
            if path.suffix == ".js":
                proc = subprocess.run(
                    ["node", "--check", str(path)],
                    cwd=ROOT,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(proc.returncode, 0, f"Syntax error in {path}: {proc.stderr}")
                self.assertNotRegex(text, r"<button(?![^>]*type=\"button\")")

    def test_contracts_deep_const_enum_and_prototype_guards(self) -> None:
        schema = {
            "type": "object",
            "properties": {
                "meta": {"const": {"a": 1, "b": 2}},
                "choice": {"enum": [True, 0, {"k": "v", "n": 2}]},
                "mystery": {"type": "nonexistent_type"},
            },
            "additionalProperties": False,
        }
        cases = [
            ({"meta": {"b": 2, "a": 1}, "choice": True}, True),
            ({"meta": {"a": 1, "b": 2}, "choice": {"n": 2, "k": "v"}}, True),
            ({"meta": {"a": 1, "b": 2}, "choice": 1}, False),
            ({"meta": {"a": 1, "b": 2}, "choice": False}, False),
            ({"meta": {"a": 1, "b": 3}, "choice": 0}, False),
            ({"mystery": "x"}, False),
        ]
        # Verify Python parity for the well-typed const/enum cases.
        for doc, should_pass in cases[:-1]:
            py_errors = validate_artifact.validate_instance(doc, schema)
            self.assertEqual(not py_errors, should_pass, f"Python mismatch for {doc}: {py_errors}")

        node_script = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const Contracts = require('./assets/contracts.js');
const { schema, cases } = JSON.parse(fs.readFileSync(0, 'utf8'));

for (const { doc, shouldPass } of cases) {
  const errs = Contracts.validate(doc, {
    schemas: { 'artifact_envelope.schema.json': schema },
    registry: { skills: [] },
    qa_gates: { qa_checks: {} },
    formats: {},
  });
  // Filter envelope-only registry lookup noise when validating standalone schema behavior.
  const schemaErrs = errs.filter(e => e.startsWith('$'));
  assert.equal(schemaErrs.length === 0, shouldPass, `Mismatch for ${JSON.stringify(doc)}: ${schemaErrs}`);
}

// Prototype-key artifact_type and gate lookups must fail closed without throwing.
const snap = JSON.parse(
  fs.readFileSync('index.html', 'utf8')
    .split('<script id="showcase-fallback" type="application/json">')[1]
    .split('</script>')[0]
);
for (const protoKey of ['toString', 'constructor', '__proto__', 'hasOwnProperty']) {
  const errs = Contracts.validate(
    {
      skill_id: 'SKILL_EVIDENCE_REVIEW',
      artifact_type: protoKey,
      payload: { artifact_type: protoKey },
      validation: { qa_gates_checked: [protoKey], status: 'pass' },
    },
    snap
  );
  assert.ok(errs.some(e => e.includes('No registered payload schema.')), `Missing schema error for ${protoKey}: ${errs}`);
  assert.ok(errs.some(e => e.includes('Unknown QA gate.')), `Missing gate error for ${protoKey}: ${errs}`);
}

// Missing data subtrees must fail closed rather than throw TypeError.
const missingErrs = Contracts.validate({ skill_id: 'X', artifact_type: 'json' }, {});
assert.ok(missingErrs.some(e => e.includes('Missing schema.')));
assert.ok(missingErrs.some(e => e.includes('Unknown skill ID.')));
"""
        self._run_node(
            node_script,
            stdin=json.dumps({"schema": schema, "cases": [{"doc": d, "shouldPass": ok} for d, ok in cases]}),
        )


@unittest.skipUnless(shutil.which("node"), "Node is required to test lab browser modules")
class TestLabHelpersAndUx(unittest.TestCase):
    def _run_node(self, script: str) -> None:
        proc = subprocess.run(
            ["node", "-e", script],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, f"{proc.stdout}\n{proc.stderr}")

    def test_lab_build_envelope_export_and_copy_fallback(self) -> None:
        node_script = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const Contracts = require('./assets/contracts.js');
const { examples, compile } = require('./labs/spec.js');

const snapText = fs.readFileSync('labs/snapshot.js', 'utf8');
const labJs = fs.readFileSync('labs/lab.js', 'utf8');
const statusEl = { textContent: '' };
const appended = [];
let clickedDownload = null;
let copiedViaExec = false;

const doc = {
  getElementById: id => (id === 'download-status' ? statusEl : null),
  addEventListener: () => {},
  createElement: tag => {
    const el = {
      tagName: tag.toUpperCase(),
      style: {},
      setAttribute() {},
      select() {},
      remove() {},
      click() {
        if (this.tagName === 'A') clickedDownload = { filename: this.download, href: this.href };
      },
    };
    return el;
  },
  body: { append: el => appended.push(el) },
  execCommand: cmd => {
    copiedViaExec = cmd === 'copy';
    return copiedViaExec;
  },
};
const ctx = {
  window: {},
  document: doc,
  Contracts,
  navigator: { clipboard: { writeText: () => Promise.reject(new Error('denied')) } },
  Blob: class FakeBlob { constructor(parts, opts) { this.parts = parts; this.opts = opts; } },
  URL: { createObjectURL: () => 'blob:mock', revokeObjectURL: () => {} },
  setTimeout: () => 1,
  clearTimeout: () => {},
};
ctx.window = ctx;
vm.runInNewContext(snapText, ctx, { filename: 'snapshot.js' });
vm.runInNewContext(labJs, ctx, { filename: 'lab.js' });

const bad = ctx.window.Lab.buildEnvelope({ artifact_type: 'unknown-type' });
assert.equal(bad.doc, null);
assert.match(bad.errors[0], /Unknown artifact type/);

const badPayload = ctx.window.Lab.buildEnvelope({ artifact_type: 'specification', title: '' });
assert.equal(badPayload.doc, null);
assert.ok(badPayload.errors.length > 0);

const validPayload = compile(examples[0]).payload;
const built = ctx.window.Lab.buildEnvelope(validPayload);
assert.equal(built.errors.length, 0);
assert.equal(built.doc.skill_id, 'SKILL_SPEC_COMPILE');
assert.equal(built.doc.validation.status, 'pass');
assert.deepEqual(built.doc.payload, validPayload);

ctx.window.Lab.exportArtifact(validPayload);
assert.equal(clickedDownload.filename, 'specification.json');
assert.equal(statusEl.textContent, 'Envelope and payload checked. JSON export ready.');

(async () => {
  const ok = await ctx.window.Lab.copyText('hello', 'JSON envelope');
  assert.equal(ok, true);
  assert.equal(copiedViaExec, true);
  assert.equal(statusEl.textContent, 'JSON envelope copied to clipboard.');
})().catch(err => {
  console.error(err);
  process.exit(1);
});
"""
        self._run_node(node_script)

    def test_evidence_field_errors_and_dom_preview_copy_lifecycle(self) -> None:
        node_script = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const Ledger = require('./labs/evidence.js');

const ledger = new Ledger();
assert.deepEqual(ledger.fieldErrors(), { stale: false, locator: false, quote: false, limit: false });

ledger.update({ locator: '2.1', quote: ledger.current.quote, limit: 80 });
assert.deepEqual(ledger.fieldErrors(), { stale: false, locator: true, quote: false, limit: false });

ledger.update({ locator: '2.2', quote: ledger.current.quote + '!', limit: 80 });
assert.deepEqual(ledger.fieldErrors(), { stale: false, locator: false, quote: true, limit: false });

ledger.update({ locator: '2.2', quote: ledger.current.quote, limit: 79 });
assert.deepEqual(ledger.fieldErrors(), { stale: false, locator: false, quote: false, limit: true });

ledger.restage();
ledger.revise();
assert.deepEqual(ledger.fieldErrors(), { stale: true, locator: true, quote: true, limit: true });

// Minimal DOM smoke test verifying ARIA flags, preview disclosure, Ctrl+Enter check, and Copy JSON.
const elements = new Map();
const makeEl = id => ({
  id,
  value: '',
  textContent: '',
  innerHTML: '',
  className: '',
  disabled: false,
  hidden: false,
  attrs: {},
  listeners: {},
  classList: {
    _s: new Set(),
    toggle(k, force) { force ? this._s.add(k) : this._s.delete(k); },
    contains(k) { return this._s.has(k); },
  },
  setAttribute(k, v) { this.attrs[k] = String(v); },
  getAttribute(k) { return this.attrs[k]; },
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); },
  focus() {},
  click() { if (!this.disabled && this.onclick) this.onclick(); },
  get valueAsNumber() { return Number(this.value); },
});
const ids = [
  'ev-original', 'ev-status', 'ev-version', 'ev-revise', 'ev-changed',
  'ev-limit', 'ev-section', 'ev-quote', 'ev-quote-meta', 'ev-restage',
  'ev-feedback', 'ev-check', 'ev-approve', 'ev-ready', 'ev-reset',
  'ev-copy', 'ev-export', 'ev-chain', 'ev-json-code', 'ev-count', 'ev-history',
];
for (const id of ids) elements.set('#' + id, makeEl(id));
const root = makeEl('evidence');
root.querySelector = sel => elements.get(sel) || null;
const copied = [];
const exported = [];
const ctx = {
  window: {
    Lab: {
      buildEnvelope: payload => ({ doc: { skill_id: 'SKILL_EVIDENCE_REVIEW', artifact_type: payload.artifact_type, payload }, errors: [] }),
      copyText: (text, label) => { copied.push({ text, label }); return Promise.resolve(true); },
      exportArtifact: payload => exported.push(payload),
    },
  },
  document: { getElementById: id => (id === 'evidence' ? root : null) },
};
vm.runInNewContext(fs.readFileSync('labs/evidence.js', 'utf8'), ctx, { filename: 'evidence.js' });

assert.equal(elements.get('#ev-copy').disabled, true);
assert.match(elements.get('#ev-quote-meta').textContent, /Matches §2.2 verbatim/);
assert.match(root.innerHTML, /aria-describedby="ev-quote-meta ev-feedback"/);

// Trigger Ctrl+Enter check shortcut on #ev-quote.
let prevented = false;
elements.get('#ev-quote').listeners.keydown[0]({ ctrlKey: true, key: 'Enter', preventDefault() { prevented = true; } });
assert.equal(prevented, true);
assert.equal(elements.get('#ev-check').disabled, true);

// Approve and confirm JSON preview + Copy JSON match.
elements.get('#ev-approve').click();
assert.equal(elements.get('#ev-copy').disabled, false);
assert.match(elements.get('#ev-json-code').textContent, /"skill_id": "SKILL_EVIDENCE_REVIEW"/);
elements.get('#ev-copy').click();
assert.equal(copied.length, 1);
assert.equal(copied[0].label, 'JSON envelope');
assert.equal(copied[0].text, elements.get('#ev-json-code').textContent);

// Issuing revision B marks quote/limit/section aria-invalid and clears preview/copy.
elements.get('#ev-revise').click();
assert.equal(elements.get('#ev-copy').disabled, true);
assert.equal(elements.get('#ev-quote').getAttribute('aria-invalid'), 'true');
assert.equal(elements.get('#ev-limit').getAttribute('aria-invalid'), 'true');
assert.equal(elements.get('#ev-section').getAttribute('aria-invalid'), 'true');
assert.match(elements.get('#ev-quote-meta').textContent, /Stale draft from Rev A/);
"""
        self._run_node(node_script)

    def test_spec_edge_escaping_and_preview_toggle_copy(self) -> None:
        node_script = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const { examples, compile, markdown } = require('./labs/spec.js');

const [trail] = examples;
for (const badLimit of [NaN, Infinity, -Infinity]) {
  assert.equal(compile({ ...trail, max_bundle_kb: badLimit }).ready, false);
}
const tricky = compile({
  ...trail,
  title: '+ Leading plus',
  objective: '1. Numbered line',
  exclusion: '- Dash item',
});
assert.equal(tricky.ready, true);
const md = markdown(tricky.payload);
assert.match(md, /^# \\\+ Leading plus/m);
assert.match(md, /^1\\\. Numbered line/m);
assert.match(md, /^- \\- Dash item/m);

// Minimal DOM smoke test for Markdown/JSON preview toggle and Lab.copyText reuse.
const byId = new Map();
const makeEl = id => ({
  id,
  name: '',
  value: '',
  textContent: '',
  disabled: false,
  hidden: false,
  attrs: {},
  children: [],
  classList: { toggle() {} },
  setAttribute(k, v) { this.attrs[k] = String(v); },
  getAttribute(k) { return this.attrs[k]; },
  append(...nodes) { this.children.push(...nodes); },
  replaceChildren(...nodes) { this.children = nodes; },
  focus() {},
});
const formControls = ['title', 'objective', 'architecture', 'storage', 'identity', 'max_bundle_kb', 'exclusion', 'check']
  .map(name => {
    const el = makeEl('ctrl-' + name);
    el.name = name;
    byId.set('error-' + name, makeEl('error-' + name));
    return el;
  });
const controlMap = Object.fromEntries(formControls.map(el => [el.name, el]));
const form = {
  elements: Object.assign(formControls, { namedItem: name => controlMap[name] }),
};
for (const id of [
  'spec-json', 'spec-md', 'spec-copy-md', 'spec-copy-json',
  'spec-preview-md', 'spec-preview-json', 'spec-copy-status', 'spec-md-code',
  'spec-status', 'preview-link', 'conflicts', 'reasons', 'fixes',
  'spec-title', 'spec-objective', 'spec-stack', 'spec-delivery', 'spec-exclusions',
  'spec-tests', 'spec-reset',
]) byId.set(id, makeEl(id));
const presets = [makeEl('p0'), makeEl('p1'), makeEl('p2')];
const root = {
  innerHTML: '',
  querySelector: sel => (sel === 'form' ? form : null),
  querySelectorAll: sel => (sel === '[data-example]' ? presets : []),
};
const copied = [];
const ctx = {
  window: {
    Lab: {
      buildEnvelope: payload => ({ doc: { skill_id: 'SKILL_SPEC_COMPILE', artifact_type: 'specification', payload }, errors: [] }),
      copyText: (text, label) => { copied.push({ text, label }); return Promise.resolve(true); },
      download: () => {},
      exportArtifact: () => {},
    },
  },
  document: {
    getElementById: id => (id === 'spec' ? root : byId.get(id) || null),
    createElement: tag => makeEl(tag),
  },
  FormData: function () {
    return formControls.map(el => [el.name, String(el.value)]);
  },
  setTimeout: () => 1,
  clearTimeout: () => {},
};
vm.runInNewContext(fs.readFileSync('labs/spec.js', 'utf8'), ctx, { filename: 'spec.js' });

assert.match(byId.get('spec-md-code').textContent, /^# Trail log/);
assert.equal(byId.get('spec-preview-md').getAttribute('aria-pressed'), 'true');
assert.equal(byId.get('spec-preview-json').getAttribute('aria-pressed'), 'false');

byId.get('spec-preview-json').onclick();
assert.equal(byId.get('spec-preview-json').getAttribute('aria-pressed'), 'true');
assert.match(byId.get('spec-md-code').textContent, /"skill_id": "SKILL_SPEC_COMPILE"/);

byId.get('spec-copy-json').onclick();
assert.equal(copied.length, 1);
assert.equal(copied[0].label, 'JSON envelope');

// Conflict disables Copy Markdown and Copy JSON.
presets[2].onclick();
assert.equal(byId.get('spec-copy-md').disabled, true);
assert.equal(byId.get('spec-copy-json').disabled, true);
assert.match(byId.get('spec-md-code').textContent, /Resolve conflicts/);
"""
        self._run_node(node_script)

    def test_terrain_summary_and_non_finite_guards(self) -> None:
        node_script = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const { simulate, summarizeComparison } = require('./labs/terrain.js');

const fast = simulate({ speed: 240, smoothing: 500, relief: 100 });
const slow = simulate({ speed: 120, smoothing: 500, relief: 100 });
const text = summarizeComparison(slow, fast);
assert.match(text, /harmonic-rail-v1/);
assert.match(text, /−75%/);
assert.match(text, /120 km\/h/);
assert.match(text, /240 km\/h/);

const sameText = summarizeComparison(fast, fast);
assert.doesNotMatch(sameText, /\([+−]\d/);

// Verify zero-width pointer events and reduced-motion playback guard don't throw.
const byId = new Map();
const makeEl = id => ({
  id,
  value: '',
  textContent: '',
  innerHTML: '',
  title: '',
  clientWidth: 0,
  clientHeight: 0,
  attrs: {},
  listeners: {},
  setAttribute(k, v) { this.attrs[k] = String(v); },
  getAttribute(k) { return this.attrs[k]; },
  addEventListener(type, fn) { (this.listeners[type] ||= []).push(fn); },
  getBoundingClientRect: () => ({ left: 0, top: 0 }),
  get valueAsNumber() { return Number(this.value); },
});
const terrainRoot = makeEl('terrain');
const ctx = {
  window: {
    matchMedia: () => ({ matches: true }),
    Lab: { copyText: () => Promise.resolve(true), exportArtifact: () => {}, download: () => {} },
  },
  document: {
    getElementById: id => {
      if (id === 'terrain') return terrainRoot;
      if (!byId.has(id)) byId.set(id, makeEl(id));
      return byId.get(id);
    },
  },
  ResizeObserver: class { observe() {} },
  requestAnimationFrame: () => { throw new Error('Should not animate under reduced motion'); },
  cancelAnimationFrame: () => {},
  setInterval: () => 42,
  clearInterval: () => {},
  performance: { now: () => 0 },
};
vm.runInNewContext(fs.readFileSync('labs/terrain.js', 'utf8'), ctx, { filename: 'terrain.js' });

// Zero-width pointerdown must be ignored safely without throwing NaN access error.
byId.get('rail-chart').listeners.pointerdown[0]({ clientX: 50, pointerId: 1 });
// Reduced-motion play should use discrete interval stepping, never requestAnimationFrame.
byId.get('rail-play').listeners.click[0]();
assert.equal(byId.get('rail-play').getAttribute('aria-label'), 'Pause route preview');
// Clicking again pauses cleanly.
byId.get('rail-play').listeners.click[0]();
assert.equal(byId.get('rail-play').getAttribute('aria-label'), 'Play route preview');
"""
        self._run_node(node_script)


if __name__ == "__main__":
    unittest.main()
