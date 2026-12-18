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

    def test_strict_registry_guards_malformed_fields(self) -> None:
        import validate_artifact as va

        valid_payload = {
            "artifact_type": "json",
            "schema_version": "1.0.0",
            "data": {"ok": True},
        }
        malformed_cases = [
            {
                "skill_id": "SKILL_DATA_JSON",
                "artifact_type": "json",
                "payload": valid_payload,
                "validation": None,
            },
            {
                "skill_id": "SKILL_DATA_JSON",
                "artifact_type": "json",
                "payload": valid_payload,
                "validation": 42,
            },
            {
                "skill_id": ["SKILL_DATA_JSON"],
                "artifact_type": "json",
                "payload": valid_payload,
                "validation": {"qa_gates_checked": ["QA_GATE_JSON_SCHEMA"], "status": "pass"},
            },
            {
                "skill_id": "SKILL_DATA_JSON",
                "artifact_type": {"bad": 1},
                "payload": valid_payload,
                "validation": {"qa_gates_checked": ["QA_GATE_JSON_SCHEMA"], "status": "pass"},
            },
            {
                "skill_id": "SKILL_DATA_JSON",
                "artifact_type": "json",
                "payload": valid_payload,
                "validation": {"qa_gates_checked": [{"bad": 1}, "QA_GATE_FAKE"], "status": "pass"},
            },
        ]

        with tempfile.TemporaryDirectory() as tmp:
            for idx, doc in enumerate(malformed_cases):
                errors, _ = va.validate_artifact_data(doc, strict_registry=True, root=ROOT)
                self.assertTrue(errors, f"Expected errors for malformed case {idx}: {doc}")

                art_file = Path(tmp) / f"malformed_{idx}.json"
                art_file.write_text(json.dumps(doc), encoding="utf-8")
                proc = subprocess.run(
                    [sys.executable, str(SCRIPTS_DIR / "validate_artifact.py"), str(art_file), "--strict-registry", "--json"],
                    cwd=ROOT,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(proc.returncode, 1, f"Case {idx} should fail cleanly: {proc.stderr}")
                self.assertNotIn("Traceback", proc.stderr)
                parsed = json.loads(proc.stdout)
                self.assertFalse(parsed["valid"])
                self.assertTrue(parsed["errors"])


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
            'src="assets/contracts.js"',
            'src="assets/atlas.js"',
            'id="showcase-fallback"',
        ]:
            self.assertIn(marker, html)

        sync_proc = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "sync_showcase.py"), "--check"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(sync_proc.returncode, 0, sync_proc.stderr or sync_proc.stdout)

        if not shutil.which("node"):
            return

        script_blocks = re.findall(r"<script(?![^>]*type=)(?![^>]*src=)[^>]*>(.*?)</script>", html, re.DOTALL)
        self.assertEqual(len(script_blocks), 1)
        js = script_blocks[0]
        pure_helpers = js[js.index("function normalizeTokens"):js.index("function renderTelemetry")]

        fallback_match = re.search(
            r'<script id="showcase-fallback" type="application/json">(.*?)</script>',
            html,
            re.DOTALL,
        )
        self.assertIsNotNone(fallback_match)

        node_test = (
            pure_helpers
            + """
const fs = require('fs');
const html = fs.readFileSync('index.html', 'utf8');
const fallbackJson = html.match(/<script id="showcase-fallback" type="application\\/json">([\\s\\S]*?)<\\/script>/)[1];
const fallback = JSON.parse(fallbackJson);
const registry = JSON.parse(fs.readFileSync('skill_registry.json', 'utf8'));
const router = JSON.parse(fs.readFileSync('maps/router_rules.json', 'utf8'));
const qa_gates = JSON.parse(fs.readFileSync('ontology/qa_gates.json', 'utf8'));
const sheetsIndex = JSON.parse(fs.readFileSync('spells/skill_sheets/index.json', 'utf8'));
const Contracts = require('./assets/contracts.js');

const data = {
  schemas: fallback.schemas,
  formats: fallback.formats,
  registry,
  qa_gates,
};

const samples = [
  ['yaml', 'SKILL_CONFIG_YAML', {
    artifact_type: 'yaml',
    schema_version: '1.0.0',
    file_name: 'ci.yaml',
    mime_type: 'application/yaml',
    syntax_validated: true,
    tabs_forbidden: true,
    secrets_redacted: true,
  }],
  ['toml', 'SKILL_CONFIG_TOML', {
    artifact_type: 'toml',
    schema_version: '1.0.0',
    file_name: 'pyproject.toml',
    mime_type: 'application/toml',
    syntax_validated: true,
    tabs_forbidden: true,
    secrets_redacted: true,
  }],
  ['docker', 'SKILL_CODE_DOCKER', {
    artifact_type: 'docker',
    schema_version: '1.0.0',
    file_name: 'Dockerfile',
    base_image_pinned: true,
    non_root_user: true,
    secrets_excluded: true,
    lint_checked: true,
  }],
  ['ipynb', 'SKILL_CODE_NOTEBOOK', {
    artifact_type: 'ipynb',
    schema_version: '1.0.0',
    file_name: 'analysis.ipynb',
    mime_type: 'application/x-ipynb+json',
    nbformat: 4,
    kernel_name: 'python3',
    cell_count: 3,
    execution_order_verified: true,
    outputs_sanitized: true,
  }],
  ['gif', 'SKILL_MEDIA_GIF', {
    artifact_type: 'gif',
    schema_version: '1.0.0',
    file_name: 'demo.gif',
    mime_type: 'image/gif',
    width_px: 640,
    height_px: 360,
    optimized: true,
  }],
];

for (const [artifactType, skillId, payload] of samples) {
  const skill = registry.skills.find(s => s.skill_id === skillId);
  if (!skill) {
    console.error('Missing skill in registry:', skillId);
    process.exit(1);
  }
  const envelope = {
    skill_id: skillId,
    artifact_type: artifactType,
    payload,
    validation: {
      qa_gates_checked: [skill.qa_gate_id],
      status: 'pass',
    },
  };
  const res = Contracts.validate(envelope, data);
  const errors = Array.isArray(res) ? res : (res && res.errors ? res.errors : []);
  if ((res && res.valid === false) || errors.length) {
    console.error('Contracts.validate failed for', artifactType, res);
    process.exit(1);
  }
}

const badRes = Contracts.validate({ skill_id: 'SKILL_CONFIG_YAML', artifact_type: 'yaml', payload: { artifact_type: 'yaml' }, validation: { qa_gates_checked: [], status: 'pass' } }, data);
const badErrors = Array.isArray(badRes) ? badRes : (badRes && badRes.errors ? badRes.errors : []);
if ((!badRes || badRes.valid !== false) && !badErrors.length) {
  console.error('Expected Contracts.validate to reject incomplete yaml payload');
  process.exit(1);
}

const routeCases = [
  ['Validate YAML CI configuration', 'yaml', 'yaml', 'SKILL_CONFIG_YAML', 'SKILL_SHEET_CONFIG_YAML'],
  ['Generate a TOML config', 'toml', 'toml', 'SKILL_CONFIG_TOML', 'SKILL_SHEET_CONFIG_TOML'],
  ['Containerize a Python app with Docker', '', 'docker', 'SKILL_CODE_DOCKER', 'SKILL_SHEET_CODE_DOCKER'],
  ['Create a Python notebook', '', 'ipynb', 'SKILL_CODE_NOTEBOOK', 'SKILL_SHEET_CODE_NOTEBOOK'],
  ['Optimize an animated GIF', 'gif', 'gif', 'SKILL_MEDIA_GIF', 'SKILL_SHEET_MEDIA_GIF'],
];

for (const [prompt, expectedDest, expectedType, expectedSkillId, expectedSheetId] of routeCases) {
  const dest = destination(prompt, router.routing_table, fallback.aliases);
  if (dest !== expectedDest) {
    console.error('UI destination mismatch:', prompt, { dest, expectedDest });
    process.exit(1);
  }
  const scored = router.routing_table
    .map(n => scoreRouterNode(prompt, n, fallback.aliases, dest))
    .sort((a, b) => b.confidence - a.confidence);
  const top = scored[0];
  if (!top || !top.passes) {
    console.error('UI router failed threshold:', prompt, top);
    process.exit(1);
  }
  const outputs = (top.outputs || []).map(o => String(o).toLowerCase());
  const allowedIds = new Set(top.node.target_skill_ids || []);
  const candidates = registry.skills.filter(s => allowedIds.has(s.skill_id));
  const matchedSkill = candidates.find(s => (s.artifact_types || []).some(t => t.toLowerCase() === expectedType && outputs.includes(t.toLowerCase())));
  const matchedSheet = sheetsIndex.skill_sheets.find(sh => matchedSkill && sh.primary_playbook_ref === matchedSkill.playbook_ref && sh.track === matchedSkill.category);
  if (!matchedSkill || matchedSkill.skill_id !== expectedSkillId || !matchedSheet || matchedSheet.sheet_id !== expectedSheetId) {
    console.error('UI skill/sheet resolution mismatch:', prompt, { outputs, matchedSkill: matchedSkill && matchedSkill.skill_id, matchedSheet: matchedSheet && matchedSheet.sheet_id });
    process.exit(1);
  }
}

if (destination('Convert CSV to JSON to use in Python', router.routing_table, fallback.aliases) !== 'json') {
  console.error('Mixed-case conversion destination failed for JSON');
  process.exit(1);
}
if (destination('Convert a PDF to Markdown as a document', router.routing_table, fallback.aliases) !== 'md') {
  console.error('Mixed-case conversion destination failed for Markdown');
  process.exit(1);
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

    def test_validate_instance_enum_boolean_parity(self) -> None:
        self.assertTrue(va.validate_instance(True, {"enum": [1, 2]}))
        self.assertTrue(va.validate_instance(False, {"enum": [0, 1]}))
        self.assertEqual(va.validate_instance(1.0, {"enum": [1, 2]}), [])
        self.assertEqual(va.validate_instance(True, {"enum": [True, False]}), [])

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
