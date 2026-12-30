"""Automated tests for SKILL_CONFIG_INI, Skill Atlas/Studio UX polish, and hardened integrity checks."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import route_intent  # noqa: E402
import validate_artifact as va  # noqa: E402
import validate_integrity as vi  # noqa: E402
from tests.test_validate_integrity import build_minimal_repo  # noqa: E402


class IniSkillContractTests(unittest.TestCase):
    def test_ini_registry_sheet_and_policy_alignment(self) -> None:
        registry = json.loads((ROOT / "skill_registry.json").read_text(encoding="utf-8"))
        cards = json.loads((ROOT / "spells/skill_cards.json").read_text(encoding="utf-8"))
        self.assertEqual(registry["skills"], cards["skills"])

        skill = next(s for s in registry["skills"] if s["skill_id"] == "SKILL_CONFIG_INI")
        self.assertEqual(skill["category"], "data_serialization")
        self.assertEqual(skill["artifact_types"], ["ini"])
        self.assertEqual(skill["qa_gate_id"], "QA_GATE_SCHEMA_COMPLIANCE")
        self.assertTrue((ROOT / skill["playbook_ref"]).is_file())

        sheets_index = json.loads((ROOT / "spells/skill_sheets/index.json").read_text(encoding="utf-8"))
        sheet = next(sh for sh in sheets_index["skill_sheets"] if sh["sheet_id"] == "SKILL_SHEET_CONFIG_INI")
        self.assertEqual(sheet["track"], "data_serialization")
        self.assertEqual(sheet["primary_playbook_ref"], skill["playbook_ref"])
        self.assertEqual(sheet["focus_code"], "DATA-STRUCT-007")

        sheet_path = ROOT / sheet["sheet_ref"]
        sheet_text = sheet_path.read_text(encoding="utf-8")
        for heading in ("## Run", "## Verify", "## Deliver"):
            self.assertIn(heading, sheet_text)
        self.assertIn("QA_GATE_SCHEMA_COMPLIANCE", sheet_text)
        self.assertIn("ERR_SCHEMA_001", sheet_text)

        lowered = sheet_text.lower()
        for term in vi.FORBIDDEN_TERMS:
            self.assertNotIn(term, lowered)
        self.assertNotIn("mikethe" + "esti" + "mator", lowered)
        self.assertNotIn("github.com/", lowered)

        for rel_link in re.findall(r"\[[^\]]+\]\(([^)#]+)\)", sheet_text):
            target = (sheet_path.parent / rel_link).resolve()
            self.assertTrue(target.is_relative_to(ROOT) and target.is_file(), f"Broken link: {rel_link}")

    def test_ini_schema_and_envelope_validation(self) -> None:
        valid_ini = {
            "artifact_type": "ini",
            "schema_version": "1.0.0",
            "file_name": "app.ini",
            "mime_type": "text/plain",
            "syntax_validated": True,
            "tabs_forbidden": True,
            "secrets_redacted": True,
            "schema_validated": True,
            "top_level_keys": ["app", "database", "logging"],
        }
        errors, checked = va.validate_artifact_data(valid_ini, strict_registry=True)
        self.assertEqual(errors, [])
        self.assertEqual(checked, ["config.schema.json"])

        envelope = {
            "skill_id": "SKILL_CONFIG_INI",
            "artifact_type": "ini",
            "payload": valid_ini,
            "validation": {
                "qa_gates_checked": ["QA_GATE_SCHEMA_COMPLIANCE"],
                "status": "pass",
            },
            "trace": {
                "created_at": "2026-12-27T06:00:00Z",
                "manifest_version": "4.0.0",
            },
        }
        env_errors, env_checked = va.validate_artifact_data(envelope, strict_registry=True)
        self.assertEqual(env_errors, [])
        self.assertEqual(env_checked, ["artifact_envelope.schema.json", "config.schema.json"])

        bad_cases = [
            dict(valid_ini, tabs_forbidden=False),
            dict(valid_ini, secrets_redacted=False),
            dict(valid_ini, file_name="app.txt"),
            dict(valid_ini, top_level_keys=["app", "app"]),
            dict(valid_ini, unexpected=True),
        ]
        for case in bad_cases:
            bad_errors, _ = va.validate_artifact_data(case, strict_registry=True)
            self.assertTrue(bad_errors, f"Expected validation error for {case}")

    def test_ini_routing_prompts_resolve_to_skill_config_ini(self) -> None:
        prompts = [
            "Author an INI configuration file",
            "Validate setup.cfg",
            "Validate a cfg file",
            "Normalize configparser settings as ini",
        ]
        for prompt in prompts:
            with self.subTest(prompt=prompt):
                result = route_intent.route_intent(prompt)
                self.assertEqual(result["status"], "routed", result)
                self.assertEqual(result["route"]["node"], "TABULAR_AND_SERIALIZED_DATA")
                self.assertEqual(result["selected_skill"]["skill_id"], "SKILL_CONFIG_INI")
                self.assertEqual(result["selected_output_type"], "ini")
                self.assertEqual(result["skill_sheet"]["sheet_id"], "SKILL_SHEET_CONFIG_INI")
                self.assertEqual(result["schema_ref"], "./schemas/config.schema.json")


class AtlasAndStudioUxTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node is required to test assets/atlas.js")
    def test_atlas_copy_fallback_download_cleanup_and_disabled_state(self) -> None:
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
    this.rel = '';
    this.parentNode = null;
    this.removed = false;
    this.selected = false;
    this.clicked = false;
  }
  get lastChild() { return this.children[this.children.length - 1] || null; }
  set innerHTML(_val) {}
  append(...nodes) {
    for (const n of nodes) {
      if (n && typeof n === 'object') n.parentNode = this;
      this.children.push(n);
    }
  }
  replaceChildren(...nodes) { this.children = []; this.append(...nodes); }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return this.attrs[k]; }
  querySelector(sel) {
    if (sel === '.atlas-index') return this.children.find(c => c && c.className === 'atlas-index') || null;
    return null;
  }
  select() { this.selected = true; }
  focus() {}
  remove() { this.removed = true; }
  click() { this.clicked = true; if (this.onclick) this.onclick(); }
}

const bySelector = new Map();
const getEl = sel => {
  if (!bySelector.has(sel)) bySelector.set(sel, new FakeEl('div'));
  return bySelector.get(sel);
};
const rootEl = new FakeEl('div');
rootEl.querySelector = sel => getEl(sel);

const appended = [];
const createdAreas = [];
let execResult = true;
let execCalls = 0;
let lastBlob = null;
let revokedUrl = null;

global.window = {};
global.URL = {
  createObjectURL(blob) { lastBlob = blob; return 'blob:atlas-test'; },
  revokeObjectURL(url) { revokedUrl = url; },
};
global.setTimeout = fn => { fn(); return 0; };
global.document = {
  body: {
    append(node) { appended.push(node); },
  },
  getElementById: id => (id === 'atlas' ? rootEl : new FakeEl('div')),
  createElement: tag => {
    const node = new FakeEl(tag);
    if (tag === 'textarea') createdAreas.push(node);
    return node;
  },
  createElementNS: (_ns, tag) => new FakeEl(tag),
  execCommand(cmd) {
    assert.equal(cmd, 'copy');
    execCalls += 1;
    return execResult;
  },
};

const html = fs.readFileSync('index.html', 'utf8');
const snapshot = JSON.parse(
  html.split('<script id="showcase-fallback" type="application/json">')[1].split('</script>')[0]
);
require('./assets/atlas.js');
window.renderAtlas(snapshot);

const search = getEl('input');
const copyBtn = getEl('.atlas-copy');
const saveBtn = getEl('.atlas-export');
const announcement = getEl('.atlas-announcement');

(async () => {
  assert.equal(copyBtn.disabled, false);
  assert.equal(saveBtn.disabled, false);

  // Disabled state sync on empty filter results.
  search.value = 'no-such-skill-999';
  search.oninput();
  assert.equal(copyBtn.disabled, true);
  assert.equal(saveBtn.disabled, true);

  search.value = 'SKILL_CONFIG_INI';
  search.oninput();
  assert.equal(copyBtn.disabled, false);
  assert.equal(saveBtn.disabled, false);

  // 1) Primary clipboard path.
  const setNavigator = value => Object.defineProperty(globalThis, 'navigator', {
    value,
    configurable: true,
    writable: true,
  });
  let copiedText = '';
  setNavigator({
    clipboard: {
      writeText(text) { copiedText = text; return Promise.resolve(); },
    },
  });
  copyBtn.onclick();
  await new Promise(r => setImmediate(r));
  const parsed = JSON.parse(copiedText);
  assert.equal(parsed.skill.skill_id, 'SKILL_CONFIG_INI');
  assert.equal(announcement.textContent, 'SKILL_CONFIG_INI routing path copied to clipboard.');

  // 2) Fallback when clipboard write rejects.
  setNavigator({
    clipboard: { writeText: () => Promise.reject(new Error('denied')) },
  });
  copyBtn.onclick();
  await new Promise(r => setImmediate(r));
  assert.equal(execCalls, 1);
  assert.equal(createdAreas[0].selected, true);
  assert.equal(createdAreas[0].removed, true);
  assert.equal(JSON.parse(createdAreas[0].value).skill.skill_id, 'SKILL_CONFIG_INI');
  assert.equal(announcement.textContent, 'SKILL_CONFIG_INI routing path copied to clipboard.');

  // 3) Graceful message when execCommand returns false.
  execResult = false;
  setNavigator(undefined);
  copyBtn.onclick();
  assert.equal(execCalls, 2);
  assert.equal(announcement.textContent, 'Clipboard unavailable. Download the JSON file instead.');

  // 4) Download path attaches/removes anchor with rel="noopener" and announces.
  saveBtn.onclick();
  const anchor = appended.find(node => node.tagName === 'A');
  assert(anchor, 'Expected download anchor to be appended to document.body');
  assert.equal(anchor.rel, 'noopener');
  assert.equal(anchor.download, 'skill_config_ini_path.json');
  assert.equal(anchor.clicked, true);
  assert.equal(anchor.removed, true);
  assert.equal(revokedUrl, 'blob:atlas-test');
  assert.equal(announcement.textContent, 'Downloaded skill_config_ini_path.json.');
  assert.equal(JSON.parse(await lastBlob.text()).skill.skill_id, 'SKILL_CONFIG_INI');
})().catch(err => { console.error(err); process.exit(1); });
"""
        proc = subprocess.run(["node", "-e", node_script], cwd=ROOT, capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)

    @unittest.skipUnless(shutil.which("node"), "Node is required to test labs/skill-author.js")
    def test_skill_author_preset_keyboard_nav_and_clipboard_fallback(self) -> None:
        node_script = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');

class FakeEl {
  constructor(tag) {
    this.tagName = tag.toUpperCase();
    this.children = [];
    this.attrs = {};
    this.listeners = {};
    this.style = {};
    this.className = '';
    this.textContent = '';
    this.value = '';
    this.id = '';
    this.disabled = false;
    this.focused = false;
    this.selected = false;
    this.removed = false;
  }
  append(...nodes) {
    for (const n of nodes) {
      if (n && typeof n === 'object') {
        n.parentNode = this;
        this.children.push(n);
      }
    }
  }
  setAttribute(k, v) {
    this.attrs[k] = String(v);
    if (k === 'id') this.id = String(v);
  }
  getAttribute(k) { return this.attrs[k]; }
  addEventListener(type, fn) {
    if (!this.listeners[type]) this.listeners[type] = [];
    this.listeners[type].push(fn);
  }
  dispatch(type, evt = {}) {
    for (const fn of this.listeners[type] || []) fn(evt);
  }
  click() { this.dispatch('click', {}); }
  focus() { this.focused = true; }
  select() { this.selected = true; }
  remove() { this.removed = true; }
  querySelectorAll(sel) {
    const out = [];
    const visit = node => {
      for (const child of node.children) {
        if (!child || typeof child !== 'object') continue;
        if (
          (sel.startsWith('.') && (child.className || '').split(/\s+/).includes(sel.slice(1))) ||
          (sel === '[id^="sa-input-"]' && (child.id || '').startsWith('sa-input-'))
        ) out.push(child);
        visit(child);
      }
    };
    visit(this);
    return out;
  }
}

const byId = new Map();
const root = new FakeEl('div');
root.id = 'skill-author';
byId.set('skill-author', root);
const status = new FakeEl('div');
status.id = 'download-status';
byId.set('download-status', status);

const textareas = [];
let execCalls = 0;
let clipboardCalls = 0;

function registerTree(node) {
  if (node && node.id) byId.set(node.id, node);
  for (const child of (node && node.children) || []) registerTree(child);
}

global.window = { location: { protocol: 'file:' } };
global.setTimeout = () => 0;
global.clearTimeout = () => {};
Object.defineProperty(globalThis, 'navigator', {
  value: {
    clipboard: {
      writeText: () => {
        clipboardCalls += 1;
        return Promise.reject(new Error('denied'));
      },
    },
  },
  configurable: true,
  writable: true,
});
global.document = {
  body: {
    append(node) { if (node.id) byId.set(node.id, node); },
  },
  getElementById(id) {
    if (!byId.has(id)) registerTree(root);
    return byId.get(id) || null;
  },
  createElement(tag) {
    const node = new FakeEl(tag);
    if (tag === 'textarea') textareas.push(node);
    return node;
  },
  createTextNode(text) { return { nodeType: 3, textContent: String(text), children: [] }; },
  addEventListener() {},
  execCommand(cmd) {
    assert.equal(cmd, 'copy');
    execCalls += 1;
    return true;
  },
};

const author = require('./labs/skill-author.js');
assert.equal(Object.hasOwn(author.PRESETS, 'ini'), false, 'Promoted ini preset should be removed');
assert.equal(author.PRESETS.latex.skill_id, 'SKILL_DOC_LATEX');
assert.equal(author.PRESETS.latex.schema_filename, 'pdf.schema.json');
const pdfSchema = JSON.parse(require('node:fs').readFileSync('./schemas/pdf.schema.json', 'utf8'));
const latexBundle = author.generateBundle(author.PRESETS.latex, {});
assert.equal(latexBundle.validation.valid, true, 'LaTeX preset must pass draft validation');
assert.deepEqual(latexBundle.entries.registryEntry.artifact_types, [pdfSchema.properties.artifact_type.const]);
assert.ok(latexBundle.tabs.sheet.content.includes('ERR_PDF_001'));

registerTree(root);
const presetBtns = root.querySelectorAll('.sa-preset');
assert.equal(presetBtns.length, 3);
assert.equal(presetBtns[0].getAttribute('aria-pressed'), 'true');

// ArrowRight advances from sqlite -> latex.
let prevented = false;
presetBtns[0].dispatch('keydown', { key: 'ArrowRight', preventDefault() { prevented = true; } });
assert.equal(prevented, true);
assert.equal(presetBtns[1].getAttribute('aria-pressed'), 'true');
assert.equal(presetBtns[1].focused, true);

// End jumps to tsv, Home jumps back to sqlite.
presetBtns[1].dispatch('keydown', { key: 'End', preventDefault() {} });
assert.equal(presetBtns[2].getAttribute('aria-pressed'), 'true');
presetBtns[2].dispatch('keydown', { key: 'Home', preventDefault() {} });
assert.equal(presetBtns[0].getAttribute('aria-pressed'), 'true');

// Clipboard fallback when navigator.clipboard.writeText rejects.
const copyBtn = document.getElementById('sa-copy-btn');
(async () => {
  copyBtn.click();
  await new Promise(r => setImmediate(r));
  assert.equal(clipboardCalls, 1);
  assert.equal(execCalls, 1);
  const createdArea = textareas.find(t => t.selected);
  assert(createdArea, 'Expected fallback textarea to be selected');
  assert.equal(createdArea.removed, true);
  assert.match(status.textContent, /^Copied SKILL_DATABASE_SQLITE_GENERAL\.md to clipboard\.$/);
})().catch(err => { console.error(err); process.exit(1); });
"""
        proc = subprocess.run(["node", "-e", node_script], cwd=ROOT, capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)


class HardenedIntegrityValidatorTests(unittest.TestCase):
    def test_rejects_bad_ids_duplicate_artifacts_path_escape_and_invalid_qa(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build_minimal_repo(root)

            reg_path = root / "skill_registry.json"
            reg = json.loads(reg_path.read_text(encoding="utf-8"))
            reg["skills"][0]["skill_id"] = "bad_skill"
            reg["skills"][0]["artifact_types"] = ["md", "md"]
            reg["skills"][0]["playbook_ref"] = "../../etc/passwd"
            reg_path.write_text(json.dumps(reg), encoding="utf-8")
            (root / "spells" / "skill_cards.json").write_text(
                json.dumps({"skills": reg["skills"]}), encoding="utf-8"
            )

            qa_path = root / "ontology" / "qa_gates.json"
            qa = json.loads(qa_path.read_text(encoding="utf-8"))
            qa["qa_checks"]["BAD_GATE"] = []
            qa["qa_checks"]["QA_GATE_ALPHA"] = [{"error_code": "BAD_CODE", "description": "", "resolution": "   "}]
            qa_path.write_text(json.dumps(qa), encoding="utf-8")

            index_path = root / "spells" / "skill_sheets" / "index.json"
            index = json.loads(index_path.read_text(encoding="utf-8"))
            index["skill_sheets"][0]["sheet_id"] = "SKILL_SHEET_lower"
            index_path.write_text(json.dumps(index), encoding="utf-8")

            errors = vi.validate_integrity(root)
            joined = "\n".join(errors)
            self.assertIn("invalid skill_id format 'bad_skill'", joined)
            self.assertIn("duplicate entry in artifact_types", joined)
            self.assertIn("path escapes repository root '../../etc/passwd'", joined)
            self.assertIn("invalid gate ID format 'BAD_GATE'", joined)
            self.assertIn("qa_checks.BAD_GATE: must be a non-empty list", joined)
            self.assertIn("invalid error_code 'BAD_CODE'", joined)
            self.assertIn("missing or empty 'description'", joined)
            self.assertIn("missing or empty 'resolution'", joined)
            self.assertIn("invalid sheet_id format 'SKILL_SHEET_lower'", joined)


if __name__ == "__main__":
    unittest.main()
