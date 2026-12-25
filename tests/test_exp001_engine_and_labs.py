"""Automated unit tests for the EXP-001 simulation engine, Atlas search, and interactive labs."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXP001_PATH = ROOT / "experiments/swarmite-exp001/index.html"
ATLAS_JS_PATH = ROOT / "assets/atlas.js"
EVIDENCE_JS_PATH = ROOT / "labs/evidence.js"
SPEC_JS_PATH = ROOT / "labs/spec.js"
TERRAIN_JS_PATH = ROOT / "labs/terrain.js"
INTEGRITY_POLICY_PATH = ROOT / "INTEGRITY_POLICY.md"


def load_forbidden_terms() -> list[str]:
    terms: list[str] = []
    in_forbidden = False
    for raw_line in INTEGRITY_POLICY_PATH.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if line.startswith("## "):
            in_forbidden = line.lower().startswith("## forbidden terms")
            continue
        if in_forbidden and line.startswith("- "):
            term = line[2:].strip().lower()
            if term:
                terms.append(term)
    return terms


def extract_exp001_engine() -> str:
    html = EXP001_PATH.read_text(encoding="utf-8")
    start = "/* @exp001-engine-start */"
    end = "/* @exp001-engine-end */"
    return html.split(start, 1)[1].split(end, 1)[0]


class _Exp001MarkupParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.buttons: list[dict[str, str]] = []
        self.inputs: dict[str, dict[str, str]] = {}
        self.elements_by_id: dict[str, dict[str, str]] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k: (v if v is not None else "") for k, v in attrs}
        el_id = attr_map.get("id")
        if el_id:
            self.elements_by_id[el_id] = attr_map
        if tag == "button":
            self.buttons.append(attr_map)
        elif tag == "input" and el_id:
            self.inputs[el_id] = attr_map


class TestExp001AndLabsMarkupAndPolicy(unittest.TestCase):
    def test_touched_public_files_obey_integrity_policy(self) -> None:
        forbidden = load_forbidden_terms()
        files = [
            EXP001_PATH,
            ATLAS_JS_PATH,
            EVIDENCE_JS_PATH,
            SPEC_JS_PATH,
            ROOT / "labs/spec.css",
            TERRAIN_JS_PATH,
            ROOT / "labs/terrain.css",
        ]
        for path in files:
            content = path.read_text(encoding="utf-8").lower()
            for term in forbidden:
                self.assertNotIn(term, content, f"Forbidden term '{term}' found in {path}")
            self.assertNotIn("miketheestimator", content, f"Owner handle leaked in {path}")
            self.assertNotIn("github.com/", content, f"Repository URL leaked in {path}")

    def test_exp001_controls_aria_and_deferred_revoke(self) -> None:
        html = EXP001_PATH.read_text(encoding="utf-8")
        parser = _Exp001MarkupParser()
        parser.feed(html)
        parser.close()

        for btn in parser.buttons:
            self.assertEqual(btn.get("type"), "button", f"Button missing type='button': {btn}")

        for input_id in ("worlds", "budget", "vars", "seed"):
            self.assertEqual(parser.inputs[input_id].get("step"), "1", f"Missing step=1 on #{input_id}")

        for required_id in ("compareAll", "comparePanel", "compareSvg", "compareTable", "f1Sub", "brierSub", "precisionSub", "recallSub"):
            self.assertIn(required_id, parser.elements_by_id)

        bench_wrap = parser.elements_by_id["benchTableWrap"]
        self.assertEqual(bench_wrap.get("role"), "tabpanel")
        self.assertEqual(bench_wrap.get("aria-labelledby"), "benchTabV2")
        self.assertIn("setTimeout(() => URL.revokeObjectURL(url), 1000)", html)
        self.assertIn('marker-end="url(#arrow-tp)"', html)
        self.assertIn('marker-end="url(#arrow-fn)"', html)
        self.assertIn('marker-end="url(#arrow-fp)"', html)
        self.assertIn('<caption class="sr-only">', html)
        self.assertIn('scope="col"', html)
        self.assertIn('scope="row"', html)
        self.assertIn("paired_robust_minus_novel_f1_ci95", html)
        self.assertIn("paired_robust_minus_info_f1_ci95", html)

    def test_exp001_inline_script_syntax(self) -> None:
        if not shutil.which("node"):
            self.skipTest("Node is required for inline script syntax check")
        html = EXP001_PATH.read_text(encoding="utf-8")
        scripts = re.findall(r"<script(?![^>]*type=)(?![^>]*src=)[^>]*>(.*?)</script>", html, re.DOTALL)
        self.assertEqual(len(scripts), 1)
        proc = subprocess.run(
            ["node", "--check"],
            input=scripts[0],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)


@unittest.skipUnless(shutil.which("node"), "Node is required for JS engine tests")
class TestExp001EngineAndLabHelpers(unittest.TestCase):
    def test_exp001_engine_metrics_determinism_weights_and_compare(self) -> None:
        engine_js = extract_exp001_engine()
        node_script = engine_js + r"""
const assert = require('node:assert/strict');

// sanitizeWeights and clampWeight resilience
const bad = sanitizeWeights({ info: NaN, falsify: Infinity, cheap: -999, novel: 999 });
assert.deepEqual(bad, { info: 1, falsify: 1, cheap: -12, novel: 12 });
assert.deepEqual(sanitizeWeights(null), DEFAULT_WEIGHTS);
assert.deepEqual(sanitizeWeights([1, 2, 3, 4]), DEFAULT_WEIGHTS);

// Stabilized softmax never overflows or produces NaN at bounds
const sm = softmaxWeights({ info: 12, falsify: 12, cheap: -12, novel: 0 });
assert.ok(sm.every((v) => Number.isFinite(v) && v >= 0));
assert.equal(sm[0], 1);
assert.equal(sm[1], 1);

// evaluateGraph exact confusion matrix and Brier score
const world = { n: 3, edges: [[0, 1, 1.0], [1, 2, -0.8]] };
const beliefs = { '0>1': 0.8, '0>2': 0.6, '1>2': 0.4 }; // TP=1, FP=1, FN=1, TN=0
const ev = evaluateGraph(world, beliefs);
assert.equal(ev.tp, 1);
assert.equal(ev.fp, 1);
assert.equal(ev.fn, 1);
assert.equal(ev.tn, 0);
assert.ok(Math.abs(ev.accuracy - 1 / 3) < 1e-12);
assert.ok(Math.abs(ev.precision - 0.5) < 1e-12);
assert.ok(Math.abs(ev.recall - 0.5) < 1e-12);
assert.ok(Math.abs(ev.f1 - 0.5) < 1e-12);
const expectedBrier = ((0.8 - 1) ** 2 + (0.6 - 0) ** 2 + (0.4 - 1) ** 2) / 3;
assert.ok(Math.abs(ev.brier - expectedBrier) < 1e-12);

// Empty prediction / no true edges yields finite values
const emptyEv = evaluateGraph({ n: 3, edges: [] }, { '0>1': 0.1, '0>2': 0.2, '1>2': 0.0 });
assert.equal(emptyEv.accuracy, 1);
assert.equal(emptyEv.precision, 0);
assert.equal(emptyEv.recall, 0);
assert.equal(emptyEv.f1, 0);

// shortenEdge stops before circle perimeter
const seg = shortenEdge({ x: 0, y: 0 }, { x: 100, y: 0 }, 13);
assert.equal(seg.x1, 13);
assert.equal(seg.x2, 84.5);
assert.equal(seg.y1, 0);
assert.equal(seg.y2, 0);

// Deterministic replay across identical seeds and world isolation across policies
const wA = { ...DEFAULT_WEIGHTS };
const wB = { ...DEFAULT_WEIGHTS };
const run1 = runWorld(8, 12, 'adaptive', 4242, wA);
const run2 = runWorld(8, 12, 'adaptive', 4242, wB);
assert.deepEqual(run1.world, run2.world);
assert.deepEqual(run1.beliefs, run2.beliefs);
assert.deepEqual(wA, wB);
assert.equal(run1.f1, run2.f1);
assert.equal(run1.brier, run2.brier);

const runInfo = runWorld(8, 12, 'info', 4242, { ...DEFAULT_WEIGHTS });
assert.deepEqual(run1.world, runInfo.world);

// comparePolicies covers all 6 policies and never mutates caller weights
const callerWeights = { info: 1.5, falsify: 0.5, cheap: 1.0, novel: 2.0 };
const snapshotBefore = { ...callerWeights };
const comp = comparePolicies(8, 10, 1001, 6, callerWeights);
assert.deepEqual(callerWeights, snapshotBefore);
assert.equal(comp.length, 6);
assert.deepEqual(comp.map((r) => r.policy), POLICY_ORDER);
for (const row of comp) {
  for (const k of ['accuracy', 'precision', 'recall', 'f1', 'brier']) {
    assert.ok(Number.isFinite(row[k]) && row[k] >= 0 && row[k] <= 1, `${row.policy}.${k}=${row[k]}`);
  }
  assert.ok(Number.isFinite(row.efficiency) && row.efficiency >= 0);
  assert.ok(Number.isFinite(row.experiments) && row.experiments >= 1 && row.experiments <= 10);
}
"""
        proc = subprocess.run(["node", "-e", node_script], cwd=ROOT, capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_evidence_diagnostics_and_terrain_helpers(self) -> None:
        node_script = r"""
const assert = require('node:assert/strict');
const Ledger = require('./labs/evidence.js');
const { simulate, formatPercentDelta } = require('./labs/terrain.js');

const ledger = new Ledger();
ledger.update({ locator: '2.2', quote: ledger.current.quote + ' ', limit: 80 });
assert.match(ledger.error(), /Extra text starts at character 42/);

ledger.update({ locator: '2.2', quote: ledger.current.quote.slice(0, -1), limit: 80 });
assert.match(ledger.error(), /Quote ends early at character 41/);

ledger.update({ locator: '2.2', quote: ledger.current.quote.replace('Admit', 'admit'), limit: 80 });
assert.match(ledger.error(), /First difference at character 1/);

ledger.update({ locator: '2.2', quote: ledger.current.quote, limit: NaN });
assert.match(ledger.error(), /whole number/i);

ledger.update({ locator: '2.2', quote: ledger.current.quote, limit: 79.5 });
assert.match(ledger.error(), /whole number/i);

ledger.update({ locator: '2.2', quote: ledger.current.quote, limit: 79 });
assert.match(ledger.error(), /differs from the number in the quote/i);

const fast = simulate({ speed: 240, smoothing: 500, relief: 100 });
const slow = simulate({ speed: 120, smoothing: 500, relief: 100 });
assert.equal(formatPercentDelta(slow.peakAcceleration, fast.peakAcceleration), '−75%');
assert.equal(formatPercentDelta(fast.peakAcceleration, slow.peakAcceleration), '+300%');
assert.equal(formatPercentDelta(10, 0), '');
assert.equal(formatPercentDelta(100, 100), '');
"""
        proc = subprocess.run(["node", "-e", node_script], cwd=ROOT, capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_spec_lab_preview_and_button_types(self) -> None:
        spec_js = SPEC_JS_PATH.read_text(encoding="utf-8")
        self.assertIn('id="spec-copy-md"', spec_js)
        self.assertIn('id="spec-md-code"', spec_js)
        self.assertIn('id="spec-copy-status"', spec_js)
        self.assertIn('aria-live="polite"', spec_js)
        self.assertIn("button.type = 'button'", spec_js)
        self.assertNotRegex(spec_js, r"<button(?![^>]*type=\"button\")")

        evidence_js = EVIDENCE_JS_PATH.read_text(encoding="utf-8")
        self.assertNotRegex(evidence_js, r"<button(?![^>]*type=\"button\")")

        terrain_js = TERRAIN_JS_PATH.read_text(encoding="utf-8")
        self.assertIn("if (w < 80 || h < 80) return;", terrain_js)
        self.assertIn('<caption class="sr-only">', terrain_js)
        self.assertIn("formatPercentDelta(", terrain_js)

    def test_atlas_search_matches_triggers_descriptions_and_focus_codes(self) -> None:
        node_script = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');

class FakeEl {
  constructor(tag) {
    this.tagName = tag.toUpperCase();
    this.children = [];
    this.attrs = {};
    this.style = { setProperty() {} };
    this.classList = {
      _set: new Set(),
      toggle(k, force) {
        if (force === undefined) this._set.has(k) ? this._set.delete(k) : this._set.add(k);
        else force ? this._set.add(k) : this._set.delete(k);
      },
      contains(k) { return this._set.has(k); },
    };
    this.textContent = '';
    this.value = '';
    this.disabled = false;
    this.hidden = false;
    this.title = '';
    this.href = '';
    this.download = '';
    this.parentNode = null;
  }
  get lastChild() {
    return this.children[this.children.length - 1] || null;
  }
  set innerHTML(_val) {}
  append(...nodes) {
    for (const n of nodes) {
      if (n && typeof n === 'object') n.parentNode = this;
      this.children.push(n);
    }
  }
  replaceChildren(...nodes) {
    this.children = [];
    this.append(...nodes);
  }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return this.attrs[k]; }
  querySelector(sel) {
    if (sel === '.atlas-index') {
      return this.children.find((c) => c && c.className === 'atlas-index') || null;
    }
    return null;
  }
  focus() {}
  click() { if (this.onclick) this.onclick(); }
}

const bySelector = new Map();
const getEl = (sel) => {
  if (!bySelector.has(sel)) bySelector.set(sel, new FakeEl('div'));
  return bySelector.get(sel);
};
const rootEl = new FakeEl('div');
rootEl.querySelector = (sel) => getEl(sel);

global.window = {};
global.document = {
  getElementById: (id) => (id === 'atlas' ? rootEl : new FakeEl('div')),
  createElement: (tag) => new FakeEl(tag),
  createElementNS: (_ns, tag) => new FakeEl(tag),
};

const html = fs.readFileSync('index.html', 'utf8');
const snapshot = JSON.parse(
  html.split('<script id="showcase-fallback" type="application/json">')[1].split('</script>')[0]
);
require('./assets/atlas.js');
window.renderAtlas(snapshot);

const search = getEl('input');
const count = getEl('.atlas-count');
const empty = getEl('.atlas-empty');
const stage = getEl('.atlas-stage');

const queryCount = (q) => {
  search.value = q;
  search.oninput();
  return count.textContent;
};

assert.equal(queryCount(''), `${snapshot.registry.skills.length} of ${snapshot.registry.skills.length} skills`);
assert.equal(queryCount('META-PIPE-001'), `1 of ${snapshot.registry.skills.length} skills`);
assert.equal(queryCount('ERR_EVIDENCE_001'), `1 of ${snapshot.registry.skills.length} skills`);
assert.equal(queryCount('reproducible builds'), `1 of ${snapshot.registry.skills.length} skills`);
assert.equal(queryCount('verify a claim'), `1 of ${snapshot.registry.skills.length} skills`);
assert.equal(queryCount('xlsx'), `1 of ${snapshot.registry.skills.length} skills`);
assert.equal(queryCount('pdf'), `1 of ${snapshot.registry.skills.length} skills`);
assert.equal(queryCount('docker'), `1 of ${snapshot.registry.skills.length} skills`);
assert.equal(queryCount('spreadsheet'), `1 of ${snapshot.registry.skills.length} skills`);
assert.equal(queryCount('cross-format'), `2 of ${snapshot.registry.skills.length} skills`);

assert.equal(queryCount('zzz-nonexistent-term'), `0 of ${snapshot.registry.skills.length} skills`);
assert.equal(empty.hidden, false);
assert.equal(stage.hidden, true);

let prevented = false;
search.onkeydown({ key: 'Escape', preventDefault() { prevented = true; } });
assert.equal(prevented, true);
assert.equal(search.value, '');
assert.equal(count.textContent, `${snapshot.registry.skills.length} of ${snapshot.registry.skills.length} skills`);

// Escape on an already empty search is a no-op
prevented = false;
search.onkeydown({ key: 'Escape', preventDefault() { prevented = true; } });
assert.equal(prevented, false);
"""
        proc = subprocess.run(["node", "-e", node_script], cwd=ROOT, capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)


    def test_exp001_comparison_invalidated_when_initial_weights_change(self) -> None:
        html = (ROOT / "experiments/swarmite-exp001/index.html").read_text(encoding="utf-8")
        self.assertIn("sameInitialWeights", html)
        self.assertIn("lastResults.config.initial_weights[r] === startW[r]", html)
        self.assertIn("&& sameInitialWeights;", html)


if __name__ == "__main__":
    unittest.main()
