"""Automated unit tests for extended schemas, strict artifact validation, new skills, and UI contract parity."""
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

import route_intent  # noqa: E402
import validate_artifact as va  # noqa: E402
import validate_integrity as vi  # noqa: E402


class ExtendedSchemasAndValidatorTests(unittest.TestCase):
    NEW_SCHEMAS = [
        "config.schema.json",
        "container.schema.json",
        "notebook.schema.json",
    ]

    def test_new_schemas_have_metadata_and_no_forbidden_terms(self) -> None:
        for name in self.NEW_SCHEMAS:
            path = ROOT / "schemas" / name
            self.assertTrue(path.exists(), f"Missing schema {name}")
            raw = path.read_text(encoding="utf-8")
            lowered = raw.lower()
            for term in vi.FORBIDDEN_TERMS:
                self.assertNotIn(term, lowered, f"Forbidden term '{term}' in {name}")
            schema = json.loads(raw)
            self.assertEqual(schema.get("$schema"), "https://json-schema.org/draft/2020-12/schema")
            self.assertIn("$id", schema)
            self.assertIn("title", schema)
            self.assertEqual(schema.get("type"), "object")
            self.assertIs(schema.get("additionalProperties"), False)

    def test_validate_artifact_supports_all_artifact_types_and_pattern_properties(self) -> None:
        cases = [
            (
                {
                    "artifact_type": "yaml",
                    "schema_version": "1.0.0",
                    "file_name": "ci.yaml",
                    "mime_type": "application/yaml",
                    "syntax_validated": True,
                    "tabs_forbidden": True,
                    "secrets_redacted": True,
                },
                {
                    "artifact_type": "yaml",
                    "schema_version": "1.0.0",
                    "file_name": "ci.txt",
                    "mime_type": "application/yaml",
                    "syntax_validated": False,
                    "tabs_forbidden": True,
                    "secrets_redacted": True,
                },
            ),
            (
                {
                    "artifact_type": "toml",
                    "schema_version": "1.0.0",
                    "file_name": "pyproject.toml",
                    "mime_type": "application/toml",
                    "syntax_validated": True,
                    "tabs_forbidden": True,
                    "secrets_redacted": True,
                },
                {
                    "artifact_type": "toml",
                    "schema_version": "bad",
                    "file_name": "pyproject.toml",
                    "mime_type": "application/toml",
                    "syntax_validated": True,
                    "tabs_forbidden": False,
                    "secrets_redacted": True,
                },
            ),
            (
                {
                    "artifact_type": "docker",
                    "schema_version": "1.0.0",
                    "file_name": "container.spec",
                    "base_image_pinned": True,
                    "non_root_user": True,
                    "secrets_excluded": True,
                    "lint_checked": True,
                    "exposed_ports": [8000, 8443],
                },
                {
                    "artifact_type": "docker",
                    "schema_version": "1.0.0",
                    "file_name": "bad/container.spec",
                    "base_image_pinned": False,
                    "non_root_user": True,
                    "secrets_excluded": True,
                    "lint_checked": True,
                    "exposed_ports": [8000, 8000],
                },
            ),
            (
                {
                    "artifact_type": "ipynb",
                    "schema_version": "1.0.0",
                    "file_name": "analysis.ipynb",
                    "mime_type": "application/x-ipynb+json",
                    "nbformat": 4,
                    "kernel_name": "python3",
                    "cell_count": 5,
                    "execution_order_verified": True,
                    "outputs_sanitized": True,
                },
                {
                    "artifact_type": "ipynb",
                    "schema_version": "1.0.0",
                    "file_name": "analysis.py",
                    "mime_type": "application/x-ipynb+json",
                    "nbformat": 3,
                    "kernel_name": "",
                    "cell_count": 0,
                    "execution_order_verified": False,
                    "outputs_sanitized": True,
                },
            ),
            (
                {
                    "artifact_type": "gif",
                    "schema_version": "1.0.0",
                    "file_name": "spinner.gif",
                    "mime_type": "image/gif",
                    "width_px": 64,
                    "height_px": 64,
                    "optimized": True,
                    "frame_count": 12,
                    "loop_count": 0,
                },
                {
                    "artifact_type": "gif",
                    "schema_version": "1.0.0",
                    "file_name": "spinner.txt",
                    "mime_type": "image/gif",
                    "width_px": 0,
                    "height_px": 64,
                    "optimized": False,
                },
            ),
            (
                {
                    "artifact_type": "pptx",
                    "schema_version": "1.0.0",
                    "file_name": "deck.pptx",
                    "mime_type": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
                    "title": "Deck",
                    "author": "2IT Systems",
                    "aspect_ratio": "16:9",
                    "slide_count": 1,
                    "slides": [{"index": 1, "title": "Intro", "layout": "title"}],
                },
                {
                    "artifact_type": "pptx",
                    "schema_version": "1.0.0",
                    "file_name": "deck.pptx",
                    "mime_type": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
                    "title": "Deck",
                    "author": "2IT Systems",
                    "aspect_ratio": "21:9",
                    "slide_count": 0,
                    "slides": [],
                },
            ),
            (
                {
                    "artifact_type": "mmd",
                    "schema_version": "1.0.0",
                    "file_name": "flow.mmd",
                    "diagram_engine": "mermaid",
                    "diagram_type": "sequence",
                    "title": "Loop",
                    "node_count": 3,
                    "edge_count": 2,
                    "syntax_validated": True,
                },
                {
                    "artifact_type": "mmd",
                    "schema_version": "1.0.0",
                    "file_name": "flow.mmd",
                    "diagram_engine": "mermaid",
                    "diagram_type": "sequence",
                    "title": "",
                    "node_count": 0,
                    "edge_count": -1,
                    "syntax_validated": False,
                },
            ),
            (
                {
                    "artifact_type": "py",
                    "schema_version": "1.0.0",
                    "file_name": "tool.py",
                    "language": "python",
                    "entrypoint": "main",
                    "syntax_checked": True,
                    "unresolved_placeholders": False,
                    "dependencies": [],
                },
                {
                    "artifact_type": "py",
                    "schema_version": "1.0.0",
                    "file_name": "tool.rb",
                    "language": "python",
                    "entrypoint": "",
                    "syntax_checked": False,
                    "unresolved_placeholders": True,
                    "dependencies": ["a", "a"],
                },
            ),
            (
                {
                    "artifact_type": "prompt-contract",
                    "schema_version": "1.0.0",
                    "contract_id": "CONTRACT_99",
                    "role": "Validator",
                    "objectives": ["Check schemas"],
                    "constraints": ["Fail closed"],
                    "acceptance_criteria": ["Zero errors"],
                    "fail_closed": True,
                },
                {
                    "artifact_type": "prompt-contract",
                    "schema_version": "1.0.0",
                    "contract_id": "bad id",
                    "role": "",
                    "objectives": [],
                    "constraints": [],
                    "acceptance_criteria": [],
                    "fail_closed": False,
                },
            ),
        ]

        for valid_doc, invalid_doc in cases:
            errs, checked = va.validate_artifact_data(valid_doc)
            self.assertEqual(errs, [], f"Valid {valid_doc['artifact_type']} failed: {errs}")
            self.assertEqual(len(checked), 1)
            bad_errs, _ = va.validate_artifact_data(invalid_doc)
            self.assertNotEqual(bad_errs, [], f"Invalid {valid_doc['artifact_type']} passed unexpectedly")

        qa_data = va.load_json_file(ROOT / "ontology" / "qa_gates.json")
        qa_errs, qa_checked = va.validate_artifact_data(
            qa_data,
            schema_path=ROOT / "schemas" / "qa_gates.schema.json",
            strict_registry=True,
        )
        self.assertEqual(qa_errs, [])
        self.assertEqual(qa_checked, ["qa_gates.schema.json"])

    def test_strict_registry_validation_enforces_skill_gate_and_policy(self) -> None:
        routed = route_intent.route_intent("Validate YAML CI configuration", root=ROOT)
        self.assertEqual(routed["selected_skill"]["skill_id"], "SKILL_CONFIG_YAML")
        envelope = route_intent.build_artifact_envelope(
            routed,
            payload={
                "artifact_type": "yaml",
                "schema_version": "1.0.0",
                "file_name": "ci.yaml",
                "mime_type": "application/yaml",
                "syntax_validated": True,
                "tabs_forbidden": True,
                "secrets_redacted": True,
            },
        )
        errs, checked = va.validate_artifact_data(envelope, strict_registry=True, root=ROOT)
        self.assertEqual(errs, [])
        self.assertEqual(checked, ["artifact_envelope.schema.json", "config.schema.json"])

        bad_env = json.loads(json.dumps(envelope))
        bad_env["skill_id"] = "SKILL_DOES_NOT_EXIST"
        bad_env["validation"]["qa_gates_checked"].append("QA_GATE_FAKE")
        bad_errs, _ = va.validate_artifact_data(bad_env, strict_registry=True, root=ROOT)
        self.assertTrue(any("unregistered skill_id" in e for e in bad_errs))
        self.assertTrue(any("unknown QA gate" in e for e in bad_errs))

        contaminated_env = json.loads(json.dumps(envelope))
        contaminated_env["validation"]["notes"] = ["Leak " + "sub" + "contractor"]
        cont_errs, _ = va.validate_artifact_data(contaminated_env, strict_registry=True, root=ROOT)
        self.assertTrue(any("integrity policy violation" in e for e in cont_errs))

        with tempfile.TemporaryDirectory() as tmp:
            art_file = Path(tmp) / "env.json"
            art_file.write_text(json.dumps(envelope), encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "validate_artifact.py"), str(art_file), "--strict-registry", "--json"],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue(json.loads(proc.stdout)["valid"])


class ExtendedSkillRoutingAndUiParityTests(unittest.TestCase):
    def test_new_skills_route_to_exact_sheets_and_schemas(self) -> None:
        expectations = [
            ("Validate YAML CI configuration", "SKILL_CONFIG_YAML", "yaml", "SKILL_SHEET_CONFIG_YAML", "./schemas/config.schema.json"),
            ("Generate a TOML config", "SKILL_CONFIG_TOML", "toml", "SKILL_SHEET_CONFIG_TOML", "./schemas/config.schema.json"),
            ("Containerize a Python app with Docker", "SKILL_CODE_DOCKER", "docker", "SKILL_SHEET_CODE_DOCKER", "./schemas/container.schema.json"),
            ("Create a Python notebook", "SKILL_CODE_NOTEBOOK", "ipynb", "SKILL_SHEET_CODE_NOTEBOOK", "./schemas/notebook.schema.json"),
            ("Optimize an animated GIF", "SKILL_MEDIA_GIF", "gif", "SKILL_SHEET_MEDIA_GIF", "./schemas/media.schema.json"),
        ]
        for prompt, exp_skill, exp_out, exp_sheet, exp_schema in expectations:
            res = route_intent.route_intent(prompt, root=ROOT)
            self.assertEqual(res["status"], "routed", f"Failed to route '{prompt}': {res}")
            self.assertEqual(res["selected_skill"]["skill_id"], exp_skill)
            self.assertEqual(res["selected_output_type"], exp_out)
            self.assertEqual(res["skill_sheet"]["sheet_id"], exp_sheet)
            self.assertEqual(res["schema_ref"], exp_schema)
            self.assertTrue((ROOT / res["skill_sheet"]["sheet_ref"]).exists())

    def test_index_html_pipeline_and_nested_schema_validator_in_node(self) -> None:
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        for marker in [
            'aria-controls="loop-panel"',
            'id="format-envelope-btn"',
            "resolveSkillForNode",
            "buildSamplePayloadForType",
            "validateJsonSchema",
        ]:
            self.assertIn(marker, html)

        if not shutil.which("node"):
            return

        script_blocks = re.findall(r"<script(?![^>]*type=)[^>]*>(.*?)</script>", html, re.DOTALL)
        self.assertEqual(len(script_blocks), 1)
        js = script_blocks[0]
        pure_helpers = js[js.index("function normalizeTokens"):js.index("function renderTelemetry")]
        schema_helpers = js[js.index("const ARTIFACT_TYPE_ALIASES"):js.index("function loadScaffoldedEnvelope")]
        validator_helpers = js[js.index("function matchesSchemaType"):js.index("function buildValidSampleEnvelope")]

        node_test = (
            pure_helpers
            + "\n"
            + schema_helpers
            + "\n"
            + validator_helpers
            + """
const fs = require('fs');
const registry = JSON.parse(fs.readFileSync('skill_registry.json', 'utf8'));
const router = JSON.parse(fs.readFileSync('maps/router_rules.json', 'utf8'));
const sheets_index = JSON.parse(fs.readFileSync('spells/skill_sheets/index.json', 'utf8'));
const schemas = {};
for (const name of fs.readdirSync('schemas')) {
  if (name.endsWith('.schema.json')) {
    schemas[name] = JSON.parse(fs.readFileSync('schemas/' + name, 'utf8'));
  }
}
const state = { data: { registry, router, sheets_index, schemas } };

const sampleTypes = ['json','csv','yaml','toml','xlsx','md','docx','pdf','html','pptx','mmd','puml','py','sh','docker','compose','ipynb','png','gif','mp4','prompt-contract'];
for (const t of sampleTypes) {
  const schemaFile = resolveSchemaNameForType(t);
  if (!schemas[schemaFile]) {
    console.error('Missing schema file for', t, schemaFile);
    process.exit(1);
  }
  const sample = buildSamplePayloadForType(t);
  const errs = validateJsonSchema(sample, schemas[schemaFile], '$.payload');
  if (errs.length) {
    console.error('Sample failed schema validation for', t, schemaFile, errs);
    process.exit(1);
  }
}

const routeCases = [
  ['Validate YAML CI configuration', 'SKILL_CONFIG_YAML', 'SKILL_SHEET_CONFIG_YAML'],
  ['Generate a TOML config', 'SKILL_CONFIG_TOML', 'SKILL_SHEET_CONFIG_TOML'],
  ['Package a Docker container with compose', 'SKILL_CODE_DOCKER', 'SKILL_SHEET_CODE_DOCKER'],
  ['Create a Python notebook', 'SKILL_CODE_NOTEBOOK', 'SKILL_SHEET_CODE_NOTEBOOK'],
  ['Optimize an animated GIF', 'SKILL_MEDIA_GIF', 'SKILL_SHEET_MEDIA_GIF']
];
for (const [prompt, expectedSkill, expectedSheet] of routeCases) {
  const top = router.routing_table.map(n => scoreRouterNode(prompt, n)).sort((a, b) => b.confidence - a.confidence)[0];
  if (!top || !top.passes) {
    console.error('Prompt failed threshold in UI router:', prompt);
    process.exit(1);
  }
  const resolved = resolveSkillForNode(top.node, prompt, top.outputs);
  const sheet = selectSkillSheet(resolved.selected);
  if (resolved.selected.skill_id !== expectedSkill || !sheet || sheet.sheet_id !== expectedSheet) {
    console.error('UI resolution mismatch for', prompt, resolved.selected.skill_id, sheet && sheet.sheet_id);
    process.exit(1);
  }
}
"""
        )
        proc = subprocess.run(
            ["node", "-e", node_test],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr or proc.stdout)

    def test_exp001_accessibility_and_showcase_link_updates(self) -> None:
        html = (ROOT / "experiments/swarmite-exp001/index.html").read_text(encoding="utf-8")
        lowered = html.lower()
        for term in vi.FORBIDDEN_TERMS:
            self.assertNotIn(term, lowered)
        self.assertIn('href="../../index.html"', html)
        self.assertIn('aria-controls="benchTableWrap"', html)
        self.assertIn('role="progressbar"', html)
        self.assertIn('URL.revokeObjectURL(url)', html)


if __name__ == "__main__":
    unittest.main()
