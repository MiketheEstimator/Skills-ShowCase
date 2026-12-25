"""Tests for scripts/audit_showcase.py and the interactive Skill Authoring Studio."""
from __future__ import annotations

import contextlib
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts import audit_showcase as audit
from scripts.validate_artifact import validate_instance
from scripts.validate_integrity import FORBIDDEN_TERMS, ROOT


def _write_minimal_audit_repo(root: Path) -> None:
    (root / "labs").mkdir(parents=True, exist_ok=True)
    (root / "assets").mkdir(parents=True, exist_ok=True)
    (root / "maps").mkdir(parents=True, exist_ok=True)
    (root / "ontology").mkdir(parents=True, exist_ok=True)
    (root / "spells" / "playbooks").mkdir(parents=True, exist_ok=True)
    (root / "spells" / "skill_sheets").mkdir(parents=True, exist_ok=True)
    (root / "experiments" / "swarmite-queue").mkdir(parents=True, exist_ok=True)
    (root / "experiments" / "exp-demo").mkdir(parents=True, exist_ok=True)
    (root / "external" / "google_drive").mkdir(parents=True, exist_ok=True)

    (root / "CATEGORY_MAP.md").write_text("# Category Map\n\ndocuments: text artifacts.\n", encoding="utf-8")
    (root / "README.md").write_text("# Demo\n\nSee [Guide](labs/demo.html).\n", encoding="utf-8")
    (root / "index.html").write_text(
        '<!doctype html><html lang="en"><body><main id="main"><a href="labs/demo.html">Demo</a></main></body></html>',
        encoding="utf-8",
    )
    (root / "labs" / "demo.html").write_text(
        '<!doctype html><html lang="en"><body><a href="#sec">Jump</a><section id="sec"></section></body></html>',
        encoding="utf-8",
    )
    (root / "spells" / "playbooks" / "SKILL_DOC_DEMO.md").write_text("# Demo Playbook\n", encoding="utf-8")
    (root / "spells" / "skill_sheets" / "SKILL_SHEET_DOC_DEMO.md").write_text(
        "# Doc Demo\n\nSee [playbook](../playbooks/SKILL_DOC_DEMO.md).\n",
        encoding="utf-8",
    )
    (root / "spells" / "skill_sheets" / "index.json").write_text(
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
    (root / "maps" / "router_rules.json").write_text(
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
    (root / "ontology" / "qa_gates.json").write_text(
        json.dumps(
            {
                "qa_checks": {
                    "QA_GATE_DEMO": [{"error_code": "ERR_1", "description": "d", "resolution": "r"}]
                }
            }
        ),
        encoding="utf-8",
    )
    (root / "experiments" / "exp-demo" / "protocol.md").write_text("# Protocol\n", encoding="utf-8")
    (root / "experiments" / "swarmite-queue" / "QUEUE.json").write_text(
        json.dumps({"queue": [{"id": "EXP-1", "protocol": "experiments/exp-demo/protocol.md"}]}),
        encoding="utf-8",
    )
    (root / "external" / "google_drive" / "catalog.json").write_text(
        json.dumps({"items": [{"id": "item-1", "source_path": "docs/a.md", "checksum": "abc123"}]}),
        encoding="utf-8",
    )


class AuditShowcaseTests(unittest.TestCase):
    def test_real_repository_passes_strict_audit(self) -> None:
        report = audit.audit_showcase(ROOT)
        self.assertEqual(report["status"], "pass", report["errors"])
        self.assertEqual(report["errors"], [])
        self.assertGreaterEqual(report["metrics"]["public_files_scanned"], 40)
        self.assertGreaterEqual(report["metrics"]["html_refs_checked"], 30)
        self.assertGreaterEqual(report["metrics"]["markdown_links_checked"], 50)
        self.assertGreaterEqual(report["metrics"]["queue_refs_checked"], 50)

        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts/audit_showcase.py"), "--strict", "--json"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        parsed = json.loads(proc.stdout)
        self.assertEqual(parsed["status"], "pass")

    def test_minimal_fixture_passes_without_warnings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_minimal_audit_repo(root)
            report = audit.audit_showcase(root, owner_handle="sampleowner")
            self.assertEqual(report["errors"], [])
            self.assertEqual(report["warnings"], [])
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(
                    audit.main(["--root", str(root), "--owner-handle", "sampleowner", "--strict", "--fail-on-warnings"]),
                    0,
                )

    def test_detects_leaks_broken_links_queue_refs_coverage_and_catalog_errors(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_minimal_audit_repo(root)

            # Inject URL and owner-handle leaks in public scope.
            (root / "README.md").write_text(
                "# Demo\n\nSee [Broken](labs/missing.html) and https://github.com/org/repo and sampleowner.\n"
                "```md\n[ignored](does-not-exist.md)\n```\n",
                encoding="utf-8",
            )
            # Inject broken HTML fragment and path traversal.
            (root / "labs" / "demo.html").write_text(
                '<!doctype html><html lang="en"><body><a href="#missing">Bad</a><a href="../../etc/passwd">Esc</a></body></html>',
                encoding="utf-8",
            )
            # Inject missing queue reference.
            (root / "experiments" / "swarmite-queue" / "QUEUE.json").write_text(
                json.dumps({"queue": [{"id": "EXP-BAD", "protocol": "experiments/exp-demo/nope.md"}]}),
                encoding="utf-8",
            )
            # Inject unrouted skill, unused category, and unused QA gate.
            (root / "CATEGORY_MAP.md").write_text(
                "# Category Map\n\ndocuments: text artifacts.\nunused_cat: empty.\n",
                encoding="utf-8",
            )
            reg_path = root / "skill_registry.json"
            reg = json.loads(reg_path.read_text(encoding="utf-8"))
            reg["skills"].append(
                {
                    "skill_id": "SKILL_ORPHAN",
                    "canonical_name": "Orphan",
                    "category": "documents",
                    "description": "Not routed.",
                    "playbook_ref": "./spells/playbooks/SKILL_DOC_DEMO.md",
                    "artifact_types": ["txt"],
                    "qa_gate_id": "QA_GATE_DEMO",
                }
            )
            reg_path.write_text(json.dumps(reg), encoding="utf-8")
            qa_path = root / "ontology" / "qa_gates.json"
            qa = json.loads(qa_path.read_text(encoding="utf-8"))
            qa["qa_checks"]["QA_GATE_UNUSED"] = []
            qa_path.write_text(json.dumps(qa), encoding="utf-8")
            # Inject duplicate Drive catalog id and empty checksum.
            (root / "external" / "google_drive" / "catalog.json").write_text(
                json.dumps(
                    {
                        "items": [
                            {"id": "dup", "checksum": ""},
                            {"id": "dup"},
                        ]
                    }
                ),
                encoding="utf-8",
            )

            report = audit.audit_showcase(root, owner_handle="sampleowner")
            self.assertEqual(report["status"], "fail")
            joined_errors = "\n".join(report["errors"])
            joined_warnings = "\n".join(report["warnings"])

            self.assertIn("github.com/ URL", joined_errors)
            self.assertIn("repository owner handle", joined_errors)
            self.assertIn("labs/missing.html", joined_errors)
            self.assertNotIn("does-not-exist.md", joined_errors)
            self.assertIn("missing id 'missing'", joined_errors)
            self.assertIn("escapes repository root", joined_errors)
            self.assertIn("EXP-BAD.protocol", joined_errors)
            self.assertIn("SKILL_ORPHAN", joined_errors)
            self.assertIn("duplicate item id 'dup'", joined_errors)
            self.assertIn("checksum must be a non-empty string", joined_errors)
            self.assertIn("QA_GATE_UNUSED", joined_warnings)
            self.assertIn("unused_cat", joined_warnings)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(audit.main(["--root", str(root), "--strict"]), 1)

    def test_fail_on_warnings_flag(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_minimal_audit_repo(root)
            (root / "CATEGORY_MAP.md").write_text(
                "# Category Map\n\ndocuments: text artifacts.\nspare_cat: unused.\n",
                encoding="utf-8",
            )
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(audit.main(["--root", str(root), "--strict"]), 0)
                self.assertEqual(audit.main(["--root", str(root), "--fail-on-warnings"]), 1)


class SkillAuthorStudioTests(unittest.TestCase):
    def test_html_css_accessibility_seo_and_policy_compliance(self) -> None:
        html = (ROOT / "labs/skill-author.html").read_text(encoding="utf-8")
        css = (ROOT / "labs/skill-author.css").read_text(encoding="utf-8")
        js = (ROOT / "labs/skill-author.js").read_text(encoding="utf-8")

        for token in (
            'lang="en"',
            'name="description"',
            'name="theme-color"',
            'property="og:title"',
            'property="og:description"',
            'class="skip-link"',
            "<header",
            "<main",
            "<footer",
            'role="status"',
            'aria-live="polite"',
        ):
            self.assertIn(token, html)

        for css_token in (
            "prefers-reduced-motion",
            "forced-colors",
            "@media print",
            "@media (max-width: 960px)",
            "@media (max-width: 600px)",
            '[aria-invalid="true"]',
        ):
            self.assertIn(css_token, css)

        owner_needle = "mikethe" + "esti" + "mator"
        for name, content in (("html", html), ("css", css), ("js", js)):
            lower = content.lower()
            for term in FORBIDDEN_TERMS:
                self.assertNotIn(term, lower, f"{name} contains forbidden term {term}")
            self.assertNotIn(owner_needle, lower, f"{name} contains owner handle")
            self.assertNotIn("github.com/", lower, f"{name} contains github.com/")

    @unittest.skipUnless(shutil.which("node"), "Node is required to test labs/skill-author.js")
    def test_js_engine_validation_presets_and_schema_compliance(self) -> None:
        node_script = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const author = require('./labs/skill-author.js');

const categories = author.parseCategoryMap(fs.readFileSync('CATEGORY_MAP.md', 'utf8'));
const policyTerms = author.parsePolicyTerms(fs.readFileSync('INTEGRITY_POLICY.md', 'utf8'));
const registry = JSON.parse(fs.readFileSync('skill_registry.json', 'utf8'));
const router = JSON.parse(fs.readFileSync('maps/router_rules.json', 'utf8'));
const qaGates = JSON.parse(fs.readFileSync('ontology/qa_gates.json', 'utf8'));
const sheetsIndex = JSON.parse(fs.readFileSync('spells/skill_sheets/index.json', 'utf8'));

assert(categories.length >= 10);
assert(policyTerms.forbidden.length >= 5);
assert(policyTerms.required.length >= 8);

const ctx = {
  categories,
  policyTerms,
  qaChecks: qaGates.qa_checks,
  routingNodes: router.routing_table.map(n => n.node),
  routingTable: router.routing_table,
  existingSkillIds: registry.skills.map(s => s.skill_id),
  existingSheetIds: sheetsIndex.skill_sheets.map(s => s.sheet_id),
};

const generated = [];
for (const [key, preset] of Object.entries(author.PRESETS)) {
  const bundle = author.generateBundle(preset, ctx);
  assert.equal(bundle.validation.valid, true, `Preset ${key} failed: ${JSON.stringify(bundle.validation.errors)}`);
  assert.equal(bundle.validation.policyLoaded, true);
  assert.equal(bundle.validation.policyViolations.length, 0);
  const existingNode = router.routing_table.find(n => n.node === preset.router_node);
  if (existingNode) {
    for (const sid of existingNode.target_skill_ids) {
      assert(bundle.entries.routerNodeEntry.target_skill_ids.includes(sid), `Preset ${key} dropped existing target ${sid}`);
    }
    assert(bundle.entries.routerNodeEntry.target_skill_ids.includes(preset.skill_id));
    for (const trigger of existingNode.intent_triggers) {
      assert(bundle.entries.routerNodeEntry.intent_triggers.includes(trigger), `Preset ${key} dropped trigger ${trigger}`);
    }
    assert.equal(bundle.entries.routerNodeEntry.playbook_ref, existingNode.playbook_ref);
    assert.equal(bundle.entries.routerNodeEntry.confidence_threshold, existingNode.confidence_threshold);
    assert(bundle.tabs.router.path.includes('merged replacement'));
  }
  assert(fs.existsSync(path.join('spells/playbooks', preset.playbook_filename)), `Missing preset playbook ${preset.playbook_filename}`);
  assert(fs.existsSync(path.join('schemas', preset.schema_filename)), `Missing preset schema ${preset.schema_filename}`);
  for (const section of ['## Metadata', '## Intent Profile', '## Execution Contract', '## Failure Policy']) {
    assert(bundle.tabs.playbook.content.includes(section), `Missing ${section}`);
  }
  for (const section of ['## Run', '## Verify', '## Deliver']) {
    assert(bundle.tabs.sheet.content.includes(section), `Missing ${section}`);
  }
  generated.push({ key, entries: bundle.entries, sheetMd: bundle.tabs.sheet.content });
}

// Negative checks: naming normalization, duplicates, invalid threshold, and policy scan.
const badDraft = {
  ...author.PRESETS.sqlite,
  skill_id: registry.skills[0].skill_id,
  sheet_id: 'SKILL_SHEET_001',
  category: 'nonexistent_category',
  focus_code: 'bad-code',
  confidence_threshold: '1.5',
  description: `Demo mentioning ${policyTerms.forbidden[0]} and https://git` + 'hub.com/a/b',
};
const badRes = author.validateDraft(badDraft, ctx);
assert.equal(badRes.valid, false);
assert(badRes.fieldErrors.skill_id.includes('already exists'));
assert(badRes.fieldErrors.sheet_id.includes('forbidden'));
assert(badRes.fieldErrors.category.includes('not declared'));
assert(badRes.fieldErrors.focus_code);
assert(badRes.fieldErrors.confidence_threshold);
assert(badRes.fieldErrors.policy);
assert(badRes.policyViolations.length >= 2);

const badSchemaPolicy = author.validateDraft(
  { ...author.PRESETS.sqlite, schema_filename: `${policyTerms.forbidden[1]}.schema.json` },
  ctx
);
assert.equal(badSchemaPolicy.valid, false);
assert(badSchemaPolicy.fieldErrors.policy);
assert(badSchemaPolicy.policyViolations.includes(policyTerms.forbidden[1]));

const noTableRes = author.validateDraft(author.PRESETS.sqlite, { ...ctx, routingTable: [] });
assert(noTableRes.warnings.some(w => w.includes('load maps/router_rules.json')));

console.log(JSON.stringify(generated));
"""
        proc = subprocess.run(
            ["node", "-e", node_script],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        generated = json.loads(proc.stdout)

        reg_schema = json.loads((ROOT / "schemas/skill_registry.schema.json").read_text(encoding="utf-8"))
        sheet_schema = json.loads((ROOT / "schemas/skill_sheets_index.schema.json").read_text(encoding="utf-8"))
        router_schema = json.loads((ROOT / "schemas/router_rules.schema.json").read_text(encoding="utf-8"))
        base_sheets = json.loads((ROOT / "spells/skill_sheets/index.json").read_text(encoding="utf-8"))["skill_sheets"]

        for item in generated:
            entries = item["entries"]
            reg_doc = {"version": "4.0.0", "showcase": "2IT_SKILLS", "skills": [entries["registryEntry"]]}
            sheet_doc = {"skill_sheets": [*base_sheets[:12], entries["sheetEntry"]]}
            router_doc = {
                "routing_table": [entries["routerNodeEntry"]],
                "fallback_action": "REQUEST_CLARIFICATION_WITH_EXPECTED_OUTPUT_TYPE",
            }
            self.assertEqual(validate_instance(reg_doc, reg_schema), [], item["key"])
            self.assertEqual(validate_instance(sheet_doc, sheet_schema), [], item["key"])
            self.assertEqual(validate_instance(router_doc, router_schema), [], item["key"])

            # Verify every relative Markdown link inside the generated skill sheet resolves inside repo root.
            sheet_dir = ROOT / "spells/skill_sheets"
            for rel_link in re.findall(r"\[[^\]]+\]\(([^)#]+)\)", item["sheetMd"]):
                target = (sheet_dir / rel_link).resolve()
                self.assertTrue(target.is_relative_to(ROOT) and target.is_file(), f"Broken generated link: {rel_link}")


if __name__ == "__main__":
    unittest.main()
