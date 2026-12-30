"""Unit tests for uniqueItems parity, audit_showcase hardening, database lab safety, and UI/a11y polish."""
from __future__ import annotations

import ast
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

import audit_showcase as audit  # noqa: E402
import validate_artifact as va  # noqa: E402
import validate_integrity as vi  # noqa: E402


def _write_minimal_audit_tree(root: Path) -> None:
    for rel in (
        "assets",
        "labs",
        "maps",
        "ontology",
        "spells/playbooks",
        "spells/skill_sheets",
        "experiments/swarmite-queue",
    ):
        (root / rel).mkdir(parents=True, exist_ok=True)

    (root / "CATEGORY_MAP.md").write_text("# Category Map\n\ndocuments: text artifacts.\n", encoding="utf-8")
    (root / "README.md").write_text("# Demo\n\nSee [Lab](labs/demo.html).\n", encoding="utf-8")
    (root / "index.html").write_text(
        '<!doctype html><html lang="en"><body>'
        '<main id="main"><section id="skill-explorer"></section>'
        '<a href="labs/demo.html#panel">Open</a></main></body></html>',
        encoding="utf-8",
    )
    (root / "labs/demo.html").write_text(
        '<!doctype html><html lang="en"><body>'
        '<section id="panel"><a href="../index.html#skill-explorer/SKILL_DOC_DEMO">Back</a></section>'
        "</body></html>",
        encoding="utf-8",
    )
    (root / "spells/playbooks/SKILL_DOC_DEMO.md").write_text("# Demo\n", encoding="utf-8")
    (root / "spells/skill_sheets/SKILL_SHEET_DOC_DEMO.md").write_text(
        "# Demo\n\n[Playbook](../playbooks/SKILL_DOC_DEMO.md)\n", encoding="utf-8"
    )
    (root / "spells/skill_sheets/index.json").write_text(
        json.dumps(
            {
                "skill_sheets": [
                    {
                        "sheet_id": "SKILL_SHEET_DOC_DEMO",
                        "canonical_name": "Doc Demo",
                        "track": "documents",
                        "sheet_ref": "./spells/skill_sheets/SKILL_SHEET_DOC_DEMO.md",
                        "primary_playbook_ref": "./spells/playbooks/SKILL_DOC_DEMO.md",
                        "focus_code": "DOC-001",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    (root / "skill_registry.json").write_text(
        json.dumps(
            {
                "skills": [
                    {
                        "skill_id": "SKILL_DOC_DEMO",
                        "canonical_name": "Doc Demo",
                        "category": "documents",
                        "description": "Reusable demo workflow.",
                        "playbook_ref": "./spells/playbooks/SKILL_DOC_DEMO.md",
                        "artifact_types": ["md"],
                        "qa_gate_id": "QA_GATE_DEMO",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    (root / "maps/router_rules.json").write_text(
        json.dumps(
            {
                "routing_table": [
                    {
                        "node": "DOC_NODE",
                        "intent_triggers": ["doc"],
                        "output_types": ["md"],
                        "transformation_types": ["author"],
                        "target_skill_ids": ["SKILL_DOC_DEMO"],
                        "playbook_ref": "./spells/playbooks/SKILL_DOC_DEMO.md",
                        "confidence_threshold": 0.8,
                    }
                ],
                "fallback_action": "REQUEST_CLARIFICATION",
            }
        ),
        encoding="utf-8",
    )
    (root / "ontology/qa_gates.json").write_text(
        json.dumps(
            {"qa_checks": {"QA_GATE_DEMO": [{"error_code": "ERR_1", "description": "d", "resolution": "r"}]}}
        ),
        encoding="utf-8",
    )
    (root / "experiments/swarmite-queue/QUEUE.json").write_text(json.dumps({"queue": []}), encoding="utf-8")


class UniqueItemsParityTests(unittest.TestCase):
    def test_python_unique_items_normalizes_numbers_and_preserves_booleans(self) -> None:
        schema = {"type": "array", "uniqueItems": True}
        cases = [
            ([1, 1.0], False),
            ([0, -0.0], False),
            ([{"a": 1}, {"a": 1.0}], False),
            ([[1, 2], [1.0, 2.0]], False),
            ([True, 1], True),
            ([False, 0], True),
            ([True, False], True),
            ([1, 2, 3], True),
            ([{"a": 1, "b": 2}, {"b": 2.0, "a": 1.0}], False),
        ]
        for instance, expected_valid in cases:
            errors = va.validate_instance(instance, schema)
            self.assertEqual(
                len(errors) == 0,
                expected_valid,
                f"Python uniqueItems mismatch for {instance!r}: errors={errors}",
            )

    def test_python_const_and_enum_nested_boolean_parity(self) -> None:
        const_schema = {"const": {"flag": 1, "items": [0]}}
        self.assertEqual(va.validate_instance({"flag": 1.0, "items": [-0.0]}, const_schema), [])
        self.assertTrue(va.validate_instance({"flag": True, "items": [0]}, const_schema))
        self.assertTrue(va.validate_instance({"flag": 1, "items": [False]}, const_schema))

        enum_schema = {"enum": [{"ok": True}, [1]]}
        self.assertEqual(va.validate_instance({"ok": True}, enum_schema), [])
        self.assertEqual(va.validate_instance([1.0], enum_schema), [])
        self.assertTrue(va.validate_instance({"ok": 1}, enum_schema))
        self.assertTrue(va.validate_instance([True], enum_schema))

    @unittest.skipUnless(shutil.which("node"), "Node is required for JS validator parity tests")
    def test_python_and_js_unique_items_parity(self) -> None:
        cases = [
            ([1, 1.0], False),
            ([0, -0.0], False),
            ([{"a": 1}, {"a": 1.0}], False),
            ([[1, 2], [1.0, 2.0]], False),
            ([True, 1], True),
            ([False, 0], True),
            ([1, 2, 3], True),
        ]
        # Drive assets/contracts.js validate() through a schema with uniqueItems on payload.items.
        node_script = r"""
const assert = require('node:assert/strict');
const Contracts = require('./assets/contracts.js');

const cases = JSON.parse(process.argv[1]);
const bundle = {
  version: '1.0.0',
  formats: { json: 'test.schema.json' },
  registry: { skills: [{ skill_id: 'SKILL_TEST', artifact_types: ['json'], qa_gate_id: 'QA_TEST' }] },
  qa_gates: { qa_checks: { QA_TEST: [] } },
  schemas: {
    'artifact_envelope.schema.json': {
      type: 'object',
      required: ['skill_id', 'artifact_type', 'payload', 'validation'],
      properties: {
        skill_id: { type: 'string' },
        artifact_type: { type: 'string' },
        payload: { type: 'object' },
        validation: {
          type: 'object',
          required: ['qa_gates_checked', 'status'],
          properties: {
            qa_gates_checked: { type: 'array', items: { type: 'string' } },
            status: { type: 'string', enum: ['pass', 'warn', 'fail'] }
          }
        }
      }
    },
    'test.schema.json': {
      type: 'object',
      required: ['artifact_type', 'items'],
      properties: {
        artifact_type: { type: 'string', const: 'json' },
        items: { type: 'array', uniqueItems: true }
      }
    }
  }
};

for (const [items, expectedValid] of cases) {
  const doc = {
    skill_id: 'SKILL_TEST',
    artifact_type: 'json',
    payload: { artifact_type: 'json', items },
    validation: { qa_gates_checked: ['QA_TEST'], status: 'pass' }
  };
  const errors = Contracts.validate(doc, bundle);
  assert.equal(errors.length === 0, expectedValid, `JS mismatch for ${JSON.stringify(items)}: ${errors}`);
}
console.log('OK');
"""
        proc = subprocess.run(
            ["node", "-e", node_script, json.dumps(cases)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.strip(), "OK")


class AuditShowcaseHardeningTests(unittest.TestCase):
    def test_detects_nested_leaks_duplicate_ids_and_broken_cross_page_fragments(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_minimal_audit_tree(root)

            # Nested assets/ and labs/ files must be scanned recursively.
            nested_asset = root / "assets" / "nested" / "leak.js"
            nested_asset.parent.mkdir(parents=True, exist_ok=True)
            nested_asset.write_text("const owner = 'sampleowner';\n", encoding="utf-8")

            nested_lab = root / "labs" / "nested" / "leak.html"
            nested_lab.parent.mkdir(parents=True, exist_ok=True)
            nested_lab.write_text("<a href='https://github.com/org/repo'>ref</a>\n", encoding="utf-8")

            # Duplicate IDs and broken cross-page fragment.
            (root / "labs" / "demo.html").write_text(
                '<!doctype html><html lang="en"><body>'
                '<section id="panel"></section><div id="panel"></div>'
                '<a href="../index.html#missing-anchor">Broken</a>'
                "</body></html>",
                encoding="utf-8",
            )

            report = audit.audit_showcase(root, owner_handle="sampleowner")
            self.assertEqual(report["status"], "fail")
            joined = "\n".join(report["errors"])
            self.assertIn("public_leak: assets/nested/leak.js contains repository owner handle", joined)
            self.assertIn("public_leak: labs/nested/leak.html contains a github.com/ URL", joined)
            self.assertIn("html_dup_id: labs/demo.html contains duplicate id='panel'", joined)
            self.assertIn("html_link: labs/demo.html href='../index.html#missing-anchor' targets missing id 'missing-anchor' in index.html", joined)

    def test_valid_cross_page_client_route_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_minimal_audit_tree(root)
            report = audit.audit_showcase(root, owner_handle="sampleowner")
            self.assertEqual(report["status"], "pass", report["errors"])
            self.assertEqual(report["errors"], [])


@unittest.skipUnless(shutil.which("node"), "Node is required for database lab JS tests")
class DatabaseLabSafetyAndCopyTests(unittest.TestCase):
    def test_normalize_filename_and_python_helper_resist_quote_injection(self) -> None:
        adversarial = 'evil"; import os; #\n\'test\\dir/file.sql'
        node_script = r"""
const DatabaseLab = require('./labs/database.js');
const raw = process.argv[1];
console.log(JSON.stringify({
  normalized: DatabaseLab.normalizeFileName(raw, 'sqlite'),
  sqlitePy: DatabaseLab.buildPythonHelper(raw, 'sqlite'),
  pgPy: DatabaseLab.buildPythonHelper(raw, 'postgresql')
}));
"""
        proc = subprocess.run(
            ["node", "-e", node_script, adversarial],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        for ch in ('"', "'", "\\", "/", "\n", "\r", "\t"):
            self.assertNotIn(ch, data["normalized"])
        ast.parse(data["sqlitePy"])
        ast.parse(data["pgPy"])

    def test_copy_output_button_copies_active_tab_via_lab_copy_text(self) -> None:
        node_script = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

function makeNode(tag) {
  const attrs = {};
  const listeners = {};
  const children = [];
  let text = '';
  return {
    tagName: tag.toUpperCase(),
    className: '',
    value: '',
    type: '',
    disabled: false,
    id: '',
    get textContent() { return text; },
    set textContent(v) { text = String(v); children.length = 0; },
    get children() { return children; },
    setAttribute(k, v) { attrs[k] = String(v); if (k === 'id') this.id = String(v); },
    getAttribute(k) { return attrs[k]; },
    addEventListener(type, fn) { (listeners[type] ||= []).push(fn); },
    append(...nodes) { children.push(...nodes); },
    click() { (listeners.click || []).forEach(fn => fn()); },
    findButtonByText(label) {
      if (this.tagName === 'BUTTON' && this.textContent === label) return this;
      for (const child of children) {
        if (child && typeof child.findButtonByText === 'function') {
          const hit = child.findButtonByText(label);
          if (hit) return hit;
        }
      }
      return null;
    }
  };
}

const copied = [];
const root = makeNode('div');
root.id = 'database-lab';
const status = makeNode('div');
status.id = 'download-status';

const windowObj = {
  labContracts: null,
  Lab: {
    copyText(text, label) { copied.push({ text, label }); return Promise.resolve(true); },
    download() {},
    message() {}
  }
};
const context = {
  window: windowObj,
  document: {
    getElementById(id) {
      if (id === 'database-lab') return root;
      if (id === 'download-status') return status;
      return null;
    },
    createElement: makeNode,
    createTextNode(t) { return { textContent: String(t) }; }
  },
  console,
  setTimeout,
  clearTimeout
};
vm.createContext(context);
vm.runInContext(fs.readFileSync('./labs/database.js', 'utf8'), context);

const copyBtn = root.findButtonByText('Copy output');
assert.ok(copyBtn, 'Copy output button missing');

copyBtn.click();
assert.equal(copied.at(-1).label, 'QA checks summary');
assert.ok(copied.at(-1).text.includes('[PASS]'));

root.findButtonByText('Python helper').click();
copyBtn.click();
assert.equal(copied.at(-1).label, 'Python helper');
assert.ok(copied.at(-1).text.includes('import sqlite3'));

root.findButtonByText('Metadata JSON').click();
copyBtn.click();
assert.equal(copied.at(-1).label, 'Metadata JSON');
assert.equal(JSON.parse(copied.at(-1).text).artifact_type, 'sqlite');

root.findButtonByText('Envelope').click();
copyBtn.click();
assert.equal(copied.at(-1).label, 'Artifact envelope');
assert.equal(JSON.parse(copied.at(-1).text).skill_id, 'SKILL_DATA_SQL');

console.log('OK');
"""
        proc = subprocess.run(["node", "-e", node_script], cwd=ROOT, capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.strip(), "OK")


class LabsAndExp001PolishTests(unittest.TestCase):
    def test_all_labs_share_metadata_live_regions_print_and_forced_colors(self) -> None:
        lab_names = ("database", "evidence", "skill-author", "spec", "terrain", "transform")
        for name in lab_names:
            html = (ROOT / "labs" / f"{name}.html").read_text(encoding="utf-8")
            css = (ROOT / "labs" / f"{name}.css").read_text(encoding="utf-8")
            self.assertIn('meta name="theme-color"', html, f"{name}.html missing theme-color")
            self.assertIn('aria-live="polite"', html, f"{name}.html missing aria-live='polite'")
            self.assertIn("forced-colors", css, f"{name}.css missing forced-colors")
            self.assertIn("@media print", css, f"{name}.css missing @media print")

    def test_exp001_print_forced_colors_copy_button_and_policy_clean(self) -> None:
        html = (ROOT / "experiments/swarmite-exp001/index.html").read_text(encoding="utf-8")
        self.assertIn("@media (forced-colors: active)", html)
        self.assertIn("@media print", html)
        self.assertIn('id="copyJson"', html)
        self.assertIn('id="actionStatus"', html)
        self.assertIn('aria-live="polite"', html)

        if shutil.which("node"):
            scripts = re.findall(r"<script(?![^>]*type=)(?![^>]*src=)[^>]*>(.*?)</script>", html, re.DOTALL)
            self.assertEqual(len(scripts), 1)
            proc = subprocess.run(["node", "--check"], input=scripts[0], text=True, capture_output=True, check=False)
            self.assertEqual(proc.returncode, 0, proc.stderr)

        owner_handle = "mikethe" + "esti" + "mator"
        for rel in (
            "labs/database.html",
            "labs/database.js",
            "labs/evidence.html",
            "labs/spec.html",
            "labs/spec.css",
            "labs/terrain.html",
            "labs/terrain.css",
            "experiments/swarmite-exp001/index.html",
        ):
            lowered = (ROOT / rel).read_text(encoding="utf-8").lower()
            for term in vi.FORBIDDEN_TERMS:
                self.assertNotIn(term, lowered, f"Forbidden term '{term}' in {rel}")
            self.assertNotIn(owner_handle, lowered, f"Owner handle leaked in {rel}")
            self.assertNotIn("github.com/", lowered, f"Repo URL leaked in {rel}")


if __name__ == "__main__":
    unittest.main()
