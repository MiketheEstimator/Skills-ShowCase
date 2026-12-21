"""Unit tests for sync_showcase guardrails, skill sheet contracts, and showcase/lab UI helpers."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts.sync_showcase import LABS, MARKER, encode, main as sync_main, snapshots
from scripts.validate_integrity import FORBIDDEN_TERMS, ROOT


def _luminance(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    channels = []
    for i in (0, 2, 4):
        v = int(h[i : i + 2], 16) / 255.0
        channels.append(v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def _contrast_ratio(fg: str, bg: str) -> float:
    lighter, darker = sorted((_luminance(fg), _luminance(bg)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def _copy_sync_fixture(target: Path) -> None:
    for rel in (
        "CATEGORY_MAP.md",
        "index.html",
        "skillpack_manifest.json",
        "skill_registry.json",
        "maps/router_rules.json",
        "ontology/qa_gates.json",
        "spells/skill_sheets/index.json",
    ):
        dest = target / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / rel, dest)
    (target / "labs").mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "labs/snapshot.js", target / "labs/snapshot.js")
    shutil.copytree(ROOT / "schemas", target / "schemas")


class SyncShowcaseTests(unittest.TestCase):
    def test_real_repo_snapshots_match_disk_and_escape_html_lt(self) -> None:
        outputs = list(snapshots(ROOT))
        self.assertEqual(len(outputs), 2)
        for path, content in outputs:
            self.assertEqual(path.read_text(encoding="utf-8"), content, path.name)
        self.assertEqual(encode({"tag": "</script>"}), r'{"tag":"\u003c/script>"}')
        self.assertEqual(sync_main(["--check"], root=ROOT), 0)

    def test_check_detects_stale_snapshot_and_missing_marker(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixture = Path(tmp)
            _copy_sync_fixture(fixture)

            snap = fixture / "labs/snapshot.js"
            snap.write_text("// stale\n", encoding="utf-8")
            with self.assertRaises(SystemExit) as ctx:
                sync_main(["--check"], root=fixture)
            self.assertIn("snapshot.js is stale", str(ctx.exception))

            self.assertEqual(sync_main([], root=fixture), 0)
            self.assertEqual(sync_main(["--check"], root=fixture), 0)

            index = fixture / "index.html"
            index.write_text("<html><body>no marker</body></html>", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "expected exactly 1"):
                list(snapshots(fixture))

            index.write_text(f"{MARKER}{{}}</script>{MARKER}{{}}</script>", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "found 2"):
                list(snapshots(fixture))

            index.write_text(f"{MARKER}{{}}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "missing closing </script>"):
                list(snapshots(fixture))

    def test_rejects_missing_manifest_version_schema_skill_or_gate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fixture = Path(tmp)
            _copy_sync_fixture(fixture)

            manifest_path = fixture / "skillpack_manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["version"] = ""
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "missing non-empty string 'version'"):
                list(snapshots(fixture))

            manifest["version"] = "4.0.0"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

            (fixture / "schemas/json.schema.json").unlink()
            with self.assertRaisesRegex(ValueError, "json.schema.json"):
                list(snapshots(fixture))

            shutil.copy2(ROOT / "schemas/json.schema.json", fixture / "schemas/json.schema.json")

            reg_path = fixture / "skill_registry.json"
            reg = json.loads(reg_path.read_text(encoding="utf-8"))
            reg["skills"] = [s for s in reg["skills"] if "evidence-review" not in s["artifact_types"]]
            reg_path.write_text(json.dumps(reg), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "evidence-review"):
                list(snapshots(fixture))

            shutil.copy2(ROOT / "skill_registry.json", reg_path)
            qa_path = fixture / "ontology/qa_gates.json"
            qa = json.loads(qa_path.read_text(encoding="utf-8"))
            del qa["qa_checks"]["QA_GATE_SPEC_COMPILE"]
            qa_path.write_text(json.dumps(qa), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "QA_GATE_SPEC_COMPILE"):
                list(snapshots(fixture))

            self.assertIn("evidence-review", LABS)


class SkillSheetContractsTests(unittest.TestCase):
    def test_all_skill_sheets_have_actionable_sections_valid_links_and_policy_compliance(self) -> None:
        index = json.loads((ROOT / "spells/skill_sheets/index.json").read_text(encoding="utf-8"))
        qa_checks = json.loads((ROOT / "ontology/qa_gates.json").read_text(encoding="utf-8"))["qa_checks"]
        valid_gates = set(qa_checks.keys())
        error_by_gate = {
            gate_id: {entry["error_code"] for entry in entries}
            for gate_id, entries in qa_checks.items()
        }

        for sheet in index["skill_sheets"]:
            path = ROOT / sheet["sheet_ref"]
            text = path.read_text(encoding="utf-8")
            lower = text.lower()
            with self.subTest(sheet_id=sheet["sheet_id"]):
                self.assertIn(sheet["sheet_id"], text)
                self.assertIn(sheet["focus_code"], text)
                self.assertIn(sheet["track"], text)
                self.assertNotIn("reusable showcase workflow for", lower)
                for section in ("## Run", "## Verify", "## Deliver"):
                    self.assertIn(section, text)

                for term in FORBIDDEN_TERMS:
                    self.assertNotIn(term, lower)
                self.assertNotIn("mikethe" + "esti" + "mator", lower)
                self.assertNotIn("github.com/", lower)

                links = re.findall(r"\[[^\]]+\]\(([^)#]+)\)", text)
                self.assertGreaterEqual(len(links), 2, f"{path.name}: expected playbook and schema links")
                for rel_link in links:
                    target = (path.parent / rel_link).resolve()
                    self.assertTrue(
                        target.is_relative_to(ROOT) and target.is_file(),
                        f"{path.name}: broken link {rel_link}",
                    )

                gate_matches = re.findall(r"`(QA_GATE_[A-Z0-9_]+)`", text)
                self.assertGreaterEqual(len(gate_matches), 1, f"{path.name}: missing QA gate reference")
                gate_id = gate_matches[0]
                self.assertIn(gate_id, valid_gates)
                code_matches = re.findall(r"`(ERR_[A-Z0-9_]+)`", text)
                self.assertTrue(
                    any(code in error_by_gate[gate_id] for code in code_matches),
                    f"{path.name}: missing matching error code for {gate_id}",
                )


class ShowcaseUiAndCssTests(unittest.TestCase):
    def test_css_accessibility_contrast_and_media_polish(self) -> None:
        showcase_css = (ROOT / "assets/showcase.css").read_text(encoding="utf-8")
        atlas_css = (ROOT / "assets/atlas.css").read_text(encoding="utf-8")
        lab_css = (ROOT / "labs/lab.css").read_text(encoding="utf-8")

        self.assertEqual(len(re.findall(r"@media\(max-width:740px\)", showcase_css)), 1)
        for css in (showcase_css, atlas_css, lab_css):
            self.assertIn(":focus-visible", css)
            self.assertIn("forced-colors", css)
        self.assertIn(".sr-only", lab_css)
        self.assertIn("@media print", showcase_css)
        self.assertIn("@media print", lab_css)
        self.assertIn(".project:hover,.project:focus-visible", showcase_css)
        self.assertIn("#atlas .atlas-node:hover, #atlas .atlas-node:focus-visible", atlas_css)

        step_fg = re.search(r"#steps button::before\{[^}]*background:(#[0-9a-fA-F]{6})", showcase_css)
        mobile_step_fg = re.search(
            r"@media\(max-width:740px\)\{[\s\S]*?#steps button::before\{background:(#[0-9a-fA-F]{6})",
            showcase_css,
        )
        below_fg = re.search(r"\.meter-fill\.below\{background:(#[0-9a-fA-F]{6})", showcase_css)
        self.assertIsNotNone(step_fg)
        self.assertIsNotNone(mobile_step_fg)
        self.assertIsNotNone(below_fg)
        self.assertGreaterEqual(_contrast_ratio(step_fg.group(1), "#0b1013"), 3.0)
        self.assertGreaterEqual(_contrast_ratio(mobile_step_fg.group(1), "#0b1013"), 3.0)
        self.assertGreaterEqual(_contrast_ratio(below_fg.group(1), "#2b333d"), 4.5)

    @unittest.skipUnless(shutil.which("node"), "Node is required for showcase and lab JS tests")
    def test_showcase_js_keyboard_live_status_and_dialog_backdrop(self) -> None:
        source = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

function makeClassList() {
  const set = new Set();
  return {
    toggle(name, force) {
      if (force === undefined) {
        if (set.has(name)) { set.delete(name); return false; }
        set.add(name); return true;
      }
      if (force) set.add(name); else set.delete(name);
      return force;
    },
    contains(name) { return set.has(name); },
  };
}

function makeEl(tag, attrs = {}) {
  const listeners = {};
  const attrMap = { ...attrs };
  const el = {
    tagName: tag.toUpperCase(),
    textContent: attrs.textContent || '',
    href: attrs.href || '',
    hidden: false,
    dataset: attrs.dataset || {},
    children: [],
    className: '',
    classList: makeClassList(),
    width: 100,
    height: 60,
    focused: false,
    style: {},
    setAttribute(k, v) { attrMap[k] = String(v); },
    getAttribute(k) { return attrMap[k] ?? null; },
    append(...nodes) { this.children.push(...nodes); },
    addEventListener(type, fn) { (listeners[type] ||= []).push(fn); },
    dispatch(type, event = {}) {
      const e = { target: this, preventDefault() { this.defaultPrevented = true; }, ...event };
      for (const fn of listeners[type] || []) fn(e);
      return e;
    },
    focus() { this.focused = true; },
    getContext() { return { drawImage() {} }; },
    closest(sel) { return sel === 'a' ? el._anchor || null : null; },
  };
  return el;
}

const steps = [
  makeEl('button', { 'aria-label': 'Rail–Terrain Studio', 'aria-pressed': 'true' }),
  makeEl('button', { 'aria-label': 'Evidence ledger', 'aria-pressed': 'false' }),
  makeEl('button', { 'aria-label': 'Spec compiler', 'aria-pressed': 'false' }),
];
const pagers = [makeEl('button'), makeEl('button')];
const filters = [
  makeEl('button', { textContent: 'All', 'aria-pressed': 'true' }),
  makeEl('button', { textContent: 'Workflows', 'aria-pressed': 'false' }),
  makeEl('button', { textContent: 'Simulations', 'aria-pressed': 'false' }),
];
const views = [
  makeEl('button', { 'aria-pressed': 'true' }),
  makeEl('button', { 'aria-pressed': 'false' }),
];
const projects = [
  makeEl('a', { dataset: { group: 'Workflows' } }),
  makeEl('a', { dataset: { group: 'Simulations' } }),
  makeEl('a', { dataset: { group: 'Simulations' } }),
];
const canvases = {
  terrain: Object.assign(makeEl('canvas'), { _anchor: { href: 'labs/terrain.html' } }),
  evidence: Object.assign(makeEl('canvas'), { _anchor: { href: 'labs/evidence.html' } }),
  spec: Object.assign(makeEl('canvas'), { _anchor: { href: 'labs/spec.html' } }),
};
const featured = makeEl('section');
const heroArt = makeEl('div');
const heading = makeEl('h1');
const featureP = makeEl('p', { textContent: 'Initial summary' });
const openLink = makeEl('a');
const skillLink = makeEl('a');
const libraryHead = makeEl('div');
const badge = makeEl('span', { textContent: '3' });
const grid = makeEl('div');
const guideBtn = makeEl('button');
let guideOpen = false;
const guide = Object.assign(makeEl('dialog'), {
  showModal() { guideOpen = true; },
  close() { guideOpen = false; },
  getBoundingClientRect() { return { left: 100, right: 400, top: 100, bottom: 300 }; },
});

const single = {
  '#featured': featured,
  '#feature-text p': featureP,
  '#hero-art': heroArt,
  'h1': heading,
  '#feature-open': openLink,
  '#feature-skill': skillLink,
  '.library-head': libraryHead,
  '.library-head h2 span': badge,
  '#projects': grid,
  '#guide': guide,
  '#guide-btn': guideBtn,
  'canvas[data-art="terrain"]': canvases.terrain,
  'canvas[data-art="evidence"]': canvases.evidence,
  'canvas[data-art="spec"]': canvases.spec,
};
const multi = {
  '#steps button': steps,
  'a.project': projects,
  '.pager > button': pagers,
  '.filters button': filters,
  '.views button': views,
};

let createdLive = null;
const document = {
  querySelector(sel) {
    if (sel === '#library-status') return createdLive;
    return single[sel] || null;
  },
  querySelectorAll(sel) { return multi[sel] || []; },
  createElement(tag) {
    const el = makeEl(tag);
    if (tag === 'span') createdLive = el;
    return el;
  },
};

vm.runInNewContext(fs.readFileSync('./assets/showcase.js', 'utf8'), { document });

assert.equal(heading.textContent, 'Rail–Terrain Studio');
assert.equal(openLink.href, 'labs/terrain.html');
assert.equal(skillLink.href, '#skill-explorer/SKILL_SCENARIO_MODEL');
assert.equal(createdLive.getAttribute('aria-live'), 'polite');

// Carousel ArrowRight, End, Home, and featured ArrowLeft (skipping inputs)
steps[0].dispatch('keydown', { key: 'ArrowRight' });
assert.equal(heading.textContent, 'Evidence ledger');
assert.equal(steps[1].focused, true);
assert.equal(steps[1].getAttribute('aria-pressed'), 'true');
steps[1].dispatch('keydown', { key: 'End' });
assert.equal(heading.textContent, 'Spec compiler');
steps[2].dispatch('keydown', { key: 'Home' });
assert.equal(heading.textContent, 'Rail–Terrain Studio');

featured.dispatch('keydown', { key: 'ArrowLeft' });
assert.equal(heading.textContent, 'Spec compiler');
featured.dispatch('keydown', { key: 'ArrowRight', target: { tagName: 'INPUT' } });
assert.equal(heading.textContent, 'Spec compiler');

// Filter keyboard nav + live announcement
filters[0].dispatch('keydown', { key: 'ArrowRight' });
assert.equal(badge.textContent, '1');
assert.equal(filters[1].focused, true);
assert.equal(createdLive.textContent, 'Showing 1 of 3 projects in Workflows');
filters[1].dispatch('keydown', { key: 'End' });
assert.equal(badge.textContent, '2');
assert.equal(createdLive.textContent, 'Showing 2 of 3 projects in Simulations');

// View toggle
views[0].dispatch('keydown', { key: 'ArrowRight' });
assert.equal(grid.classList.contains('compact'), true);
assert.equal(createdLive.textContent, 'List view enabled');

// Guide modal backdrop dismiss
guideBtn.onclick();
assert.equal(guideOpen, true);
guide.dispatch('click', { target: guide, clientX: 200, clientY: 200 });
assert.equal(guideOpen, true);
guide.dispatch('click', { target: guide, clientX: 10, clientY: 10 });
assert.equal(guideOpen, false);
"""
        proc = subprocess.run(["node", "-e", source], cwd=ROOT, capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)

    @unittest.skipUnless(shutil.which("node"), "Node is required for showcase and lab JS tests")
    def test_lab_js_guards_malformed_payloads_attaches_link_and_dismisses_on_escape(self) -> None:
        source = r"""
const assert = require('node:assert/strict');
const status = { textContent: '' };
const keyHandlers = [];
let appended = 0, removed = 0, clicked = 0, blob = null;
const document = {
  getElementById: () => status,
  addEventListener: (ev, fn) => { if (ev === 'keydown') keyHandlers.push(fn); },
  body: { append() { appended++; } },
  createElement: () => ({ click() { clicked++; }, remove() { removed++; } }),
};
global.document = document;
global.window = {};
global.Contracts = require('./assets/contracts.js');
require('./labs/snapshot.js');
const { examples, compile } = require('./labs/spec.js');
global.setTimeout = () => 1;
global.clearTimeout = () => {};
URL.createObjectURL = b => { blob = b; return 'blob:test'; };
require('./labs/lab.js');

for (const bad of [null, undefined, 42, [], {}, { artifact_type: '' }]) {
  window.Lab.exportArtifact(bad);
  assert.equal(status.textContent, 'Export blocked. Invalid payload.');
  assert.equal(blob, null);
}
window.Lab.exportArtifact({ artifact_type: 'unknown' });
assert.equal(status.textContent, 'Export blocked. Unknown artifact type.');

window.Lab.exportArtifact(compile(examples[0]).payload);
assert.equal(status.textContent, 'Envelope and payload checked. JSON export ready.');
assert.equal(appended, 1);
assert.equal(clicked, 1);
assert.equal(removed, 1);
assert.ok(blob);

for (const fn of keyHandlers) fn({ key: 'Escape' });
assert.equal(status.textContent, '');
"""
        proc = subprocess.run(["node", "-e", source], cwd=ROOT, capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)


if __name__ == "__main__":
    unittest.main()
