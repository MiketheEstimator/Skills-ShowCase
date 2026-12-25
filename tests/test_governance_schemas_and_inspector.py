"""Unit tests for design/authoring/session/gate schemas, JS/Python parity, and validator UI helpers."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

from scripts import route_intent, validate_artifact
from scripts.validate_integrity import FORBIDDEN_TERMS, ROOT

NEW_SCHEMA_CASES = [
    (
        "json_schema.schema.json",
        "json-schema",
        "SKILL_SCHEMA_DESIGN",
        {
            "artifact_type": "json-schema",
            "schema_version": "1.0.0",
            "file_name": "record.schema.json",
            "draft": "2020-12",
            "title": "Record Contract",
            "schema_id": "https://showcase.local/schemas/record.schema.json",
            "root_type": "object",
            "required_count": 3,
            "property_count": 5,
            "additional_properties_allowed": False,
            "strict_contract": True,
            "examples_validated": True,
        },
        {
            "artifact_type": "json-schema",
            "schema_version": "1.0",
            "file_name": "record.json",
            "draft": "draft-99",
            "title": "   ",
            "schema_id": "ftp://invalid.local/record",
            "root_type": "tuple",
            "required_count": -1,
            "property_count": True,
            "additional_properties_allowed": "no",
            "strict_contract": False,
            "examples_validated": False,
            "extra": "disallowed",
        },
    ),
    (
        "openapi.schema.json",
        "openapi",
        "SKILL_SCHEMA_DESIGN",
        {
            "artifact_type": "openapi",
            "schema_version": "1.0.0",
            "file_name": "service.yaml",
            "openapi_version": "3.1.0",
            "title": "Artifact Validation API",
            "api_version": "1.2.0",
            "path_count": 4,
            "operation_count": 7,
            "schema_count": 6,
            "security_schemes_declared": True,
            "lint_checked": True,
            "server_urls": ["https://api.showcase.local/v1"],
        },
        {
            "artifact_type": "openapi",
            "schema_version": "1.0.0",
            "file_name": "service.txt",
            "openapi_version": "2.0",
            "title": "",
            "api_version": "v1",
            "path_count": 0,
            "operation_count": 0,
            "schema_count": -2,
            "security_schemes_declared": "yes",
            "lint_checked": False,
            "server_urls": ["https://dup.local", "https://dup.local"],
        },
    ),
    (
        "qa_gate.schema.json",
        "qa-gate",
        "SKILL_VALIDATION_QA",
        {
            "artifact_type": "qa-gate",
            "schema_version": "1.0.0",
            "qa_gate_id": "QA_GATE_SCHEMA_COMPLIANCE",
            "fail_closed": True,
            "checks": [
                {
                    "error_code": "ERR_SCHEMA_001",
                    "description": "Output fails schema validation.",
                    "resolution": "Validate against schema and remove non-contract fields.",
                }
            ],
            "applies_to_skills": ["SKILL_DATA_JSON", "SKILL_SCHEMA_DESIGN"],
            "policy_ref": "./INTEGRITY_POLICY.md",
        },
        {
            "artifact_type": "qa-gate",
            "schema_version": "1.0.0",
            "qa_gate_id": "gate_lowercase",
            "fail_closed": False,
            "checks": [],
            "applies_to_skills": ["INVALID", "INVALID"],
            "policy_ref": "",
        },
    ),
    (
        "skill_template.schema.json",
        "skill-template",
        "SKILL_SKILL_AUTHORING",
        {
            "artifact_type": "skill-template",
            "schema_version": "1.0.0",
            "skill_id": "SKILL_EXAMPLE_WORKFLOW",
            "canonical_name": "Example Artifact Workflow",
            "category": "schema_design",
            "description": "Reusable domain-neutral workflow template.",
            "artifact_types": ["json-schema"],
            "playbook_ref": "./spells/playbooks/SKILL_OPENAPI_SPEC.md",
            "qa_gate_id": "QA_GATE_SCHEMA_COMPLIANCE",
            "intent_profile": {
                "primary_intents": ["define schema"],
                "output_types": ["json-schema"],
                "transformation_types": ["author", "validate"],
                "fidelity_level": "strict",
            },
            "execution_steps": [
                "Resolve input intent.",
                "Apply transformation.",
                "Validate against schema and QA gate.",
            ],
            "fail_closed_on_schema_violation": True,
            "fail_closed_on_integrity_policy_violation": True,
        },
        {
            "artifact_type": "skill-template",
            "schema_version": "1.0.0",
            "skill_id": "skill-bad",
            "canonical_name": " ",
            "category": "BadCategory",
            "description": "",
            "artifact_types": ["dup", "dup"],
            "playbook_ref": "relative/path.txt",
            "qa_gate_id": "bad_gate",
            "intent_profile": {
                "primary_intents": [],
                "output_types": ["json-schema"],
                "transformation_types": ["validate"],
                "fidelity_level": "loose",
            },
            "execution_steps": ["Only one step"],
            "fail_closed_on_schema_violation": False,
            "fail_closed_on_integrity_policy_violation": False,
        },
    ),
    (
        "session_state.schema.json",
        "session-state",
        "SKILL_METACOGNITIVE_SUPPORT",
        {
            "artifact_type": "session-state",
            "schema_version": "1.0.0",
            "session_id": "session_2026_12_22",
            "checkpoint_at": "2026-12-22T06:00:00Z",
            "status": "active",
            "active_constraints": ["Preserve domain-neutral public vocabulary."],
            "open_questions": [],
            "verified_decisions": ["Registered six missing payload contracts."],
            "unresolved_contradictions": [],
            "missing_inputs": [],
            "rehydrated": True,
        },
        {
            "artifact_type": "session-state",
            "schema_version": "1.0.0",
            "session_id": "bad session id!",
            "checkpoint_at": "2026-12-22",
            "status": "unknown",
            "active_constraints": [""],
            "open_questions": "not-an-array",
            "verified_decisions": [],
            "unresolved_contradictions": [],
            "missing_inputs": [],
            "rehydrated": "true",
        },
    ),
    (
        "correction_log.schema.json",
        "correction-log",
        "SKILL_METACOGNITIVE_SUPPORT",
        {
            "artifact_type": "correction-log",
            "schema_version": "1.0.0",
            "session_id": "session_2026_12_22",
            "entries": [
                {
                    "entry_id": "corr-001",
                    "recorded_at": "2026-12-22T06:05:00+00:00",
                    "previous_assumption": "All registry outputs already had payload schemas.",
                    "correction": "Added six strict Draft 2020-12 payload schemas.",
                    "reason": "Cross-file audit identified uncovered artifact types.",
                    "verification_status": "verified",
                    "supersedes": "corr-000",
                }
            ],
            "audit_trail_preserved": True,
        },
        {
            "artifact_type": "correction-log",
            "schema_version": "1.0.0",
            "session_id": "bad/id",
            "entries": [
                {
                    "entry_id": "bad id",
                    "recorded_at": "not-a-timestamp",
                    "previous_assumption": " ",
                    "correction": "",
                    "reason": "",
                    "verification_status": "done",
                    "supersedes": "bad/ref",
                }
            ],
            "audit_trail_preserved": False,
        },
    ),
]


class GovernanceSchemasTests(unittest.TestCase):
    def test_new_schemas_validate_standalone_and_in_strict_envelopes(self) -> None:
        for schema_file, artifact_type, expected_skill_id, valid_doc, invalid_doc in NEW_SCHEMA_CASES:
            with self.subTest(schema_file=schema_file):
                self.assertEqual(validate_artifact.ARTIFACT_SCHEMA_MAP[artifact_type], schema_file)
                self.assertTrue((ROOT / "schemas" / schema_file).is_file())

                ok_errors, ok_checked = validate_artifact.validate_artifact_data(valid_doc, strict_registry=True)
                self.assertEqual(ok_errors, [])
                self.assertEqual(ok_checked, [schema_file])

                bad_errors, bad_checked = validate_artifact.validate_artifact_data(invalid_doc, strict_registry=True)
                self.assertTrue(bad_errors)
                self.assertEqual(bad_checked, [schema_file])

                routed = route_intent.route_intent("Generate artifact", output_type=artifact_type)
                self.assertEqual(routed["status"], "routed")
                self.assertEqual(routed["selected_skill"]["skill_id"], expected_skill_id)
                self.assertEqual(routed["schema_ref"], f"./schemas/{schema_file}")

                valid_env = route_intent.build_artifact_envelope(routed, payload=valid_doc)
                valid_env["validation"]["qa_gates_checked"] = [routed["qa_gate"]["qa_gate_id"]]
                valid_env["validation"]["status"] = "pass"
                env_errors, env_checked = validate_artifact.validate_artifact_data(valid_env, strict_registry=True)
                self.assertEqual(env_errors, [])
                self.assertEqual(env_checked, ["artifact_envelope.schema.json", schema_file])

                invalid_env = route_intent.build_artifact_envelope(routed, payload=invalid_doc)
                invalid_errors, invalid_checked = validate_artifact.validate_artifact_data(
                    invalid_env, strict_registry=True
                )
                self.assertTrue(invalid_errors)
                self.assertEqual(invalid_checked, ["artifact_envelope.schema.json", schema_file])

    @unittest.skipUnless(shutil.which("node"), "Node is required for JS contract parity tests")
    def test_python_and_js_validator_parity_for_new_schemas(self) -> None:
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        match = re.search(r'<script id="showcase-fallback" type="application/json">(.*?)</script>', html, re.S)
        self.assertIsNotNone(match)
        data = json.loads(match.group(1))

        cases = []
        for schema_file, artifact_type, _skill_id, valid_doc, invalid_doc in NEW_SCHEMA_CASES:
            routed = route_intent.route_intent("Generate artifact", output_type=artifact_type)
            good_env = route_intent.build_artifact_envelope(routed, payload=valid_doc)
            good_env["validation"]["qa_gates_checked"] = [routed["qa_gate"]["qa_gate_id"]]
            good_env["validation"]["status"] = "pass"

            bad_env = route_intent.build_artifact_envelope(routed, payload=invalid_doc)
            bad_env["validation"]["qa_gates_checked"] = [routed["qa_gate"]["qa_gate_id"]]
            bad_env["validation"]["status"] = "pass"

            cases.append({"name": schema_file, "good": good_env, "bad": bad_env})

        js = r"""
const assert = require('node:assert/strict');
const Contracts = require('./assets/contracts.js');
const payload = JSON.parse(process.argv[1]);
for (const c of payload.cases) {
  const goodErrors = Contracts.validate(c.good, payload.data);
  assert.deepEqual(goodErrors, [], `${c.name} good should pass: ${goodErrors.join('; ')}`);
  const badErrors = Contracts.validate(c.bad, payload.data);
  assert.ok(badErrors.length > 0, `${c.name} bad should fail`);
}
"""
        proc = subprocess.run(
            ["node", "-e", js, json.dumps({"data": data, "cases": cases})],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)

    def test_new_schemas_and_modified_sheets_follow_integrity_policy(self) -> None:
        paths = [ROOT / "schemas" / case[0] for case in NEW_SCHEMA_CASES] + [
            ROOT / "schemas/README.md",
            ROOT / "spells/skill_sheets/SKILL_SHEET_SCHEMA_DESIGN.md",
            ROOT / "spells/skill_sheets/SKILL_SHEET_SKILL_AUTHORING.md",
            ROOT / "spells/skill_sheets/SKILL_SHEET_METACOGNITIVE_SUPPORT.md",
            ROOT / "spells/skill_sheets/SKILL_SHEET_VALIDATION_QA.md",
            ROOT / "spells/skill_sheets/SKILL_SHEET_EVIDENCE_REVIEW.md",
        ]
        for path in paths:
            lower = path.read_text(encoding="utf-8").lower()
            for term in FORBIDDEN_TERMS:
                self.assertNotIn(term, lower, f"{path.name} contains forbidden term {term!r}")
            self.assertNotIn("mikethe" + "esti" + "mator", lower, path.name)
            self.assertNotIn("github.com/", lower, path.name)

        evidence_text = (ROOT / "spells/skill_sheets/SKILL_SHEET_EVIDENCE_REVIEW.md").read_text(encoding="utf-8")
        self.assertIn("Return an `evidence-review` artifact", evidence_text)


class SchemaInspectorUiTests(unittest.TestCase):
    def test_validator_markup_includes_copy_and_status_accessibility(self) -> None:
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="copy-envelope-btn"', html)
        self.assertIn('aria-describedby="envelope-result"', html)
        self.assertIn('id="envelope-result" role="status" aria-live="polite"', html)

    @unittest.skipUnless(shutil.which("node"), "Node is required for index.html JS unit tests")
    def test_format_constraints_render_schema_details_and_escape_regex(self) -> None:
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        # Extract the inline showcase application script (skip external scripts and fallback JSON).
        scripts = re.findall(r"<script(?![^>]*\bsrc=)(?![^>]*showcase-fallback)[^>]*>(.*?)</script>", html, re.S)
        self.assertEqual(len(scripts), 1)
        inline_js = scripts[0]

        constraint_start = inline_js.index("function formatSchemaConstraints(")
        constraint_end = inline_js.index("function buildValidSampleEnvelope(")
        router_start = inline_js.index("function normalizeTokens(")
        router_end = inline_js.index("function renderTelemetry(")
        escape_start = inline_js.index("function escapeHtml(")
        escape_end = inline_js.index("\n", escape_start) + 1

        # Also pull full escapeHtml if multi-line.
        if "return " not in inline_js[escape_start:escape_end]:
            escape_end = inline_js.index("}", escape_start) + 1

        js = r"""
const assert = require('node:assert/strict');
const vm = require('node:vm');
const snippet = JSON.parse(process.argv[1]);
const elements = {
  'schema-details': { innerHTML: '' },
};
const state = {
  selectedSchema: 'qa_gates.schema.json',
  data: {
    schemas: {
      'qa_gates.schema.json': {
        $id: 'https://showcase.local/schemas/qa_gates.schema.json',
        title: 'QA Gates <script>',
        description: 'Governance checks for <b>gates</b>.',
        additionalProperties: false,
        required: ['qa_checks'],
        properties: {
          qa_checks: {
            type: 'object',
            patternProperties: {
              '^QA_GATE_[A-Z0-9_]+$': { type: 'array', minItems: 1 },
            },
          },
          draft: {
            type: 'string',
            enum: ['2020-12', 'draft-07'],
            minLength: 1,
            maxLength: 12,
            default: '2020-12',
          },
        },
        patternProperties: {
          '^x-meta-[a-z]+$': { type: 'string', pattern: '^[a-z]+$' },
        },
      },
    },
  },
};
const context = {
  state,
  $: id => elements[id],
  escapeHtml: null,
};
vm.createContext(context);
vm.runInContext(
  snippet.escape + '\n' + snippet.constraints + '\n' + snippet.router +
  '\nrenderSchemaDetails();\n' +
  'globalThis.__score = scoreRouterNode("c++ build", {node:"N", intent_triggers:["c++ build"], transformation_types:[], output_types:[], confidence_threshold:0.5}, {}, "");',
  context
);
const out = elements['schema-details'].innerHTML;
assert.ok(out.includes('QA Gates &lt;script&gt;'), 'title must be HTML-escaped');
assert.ok(out.includes('Governance checks for &lt;b&gt;gates&lt;/b&gt;.'), 'description must be HTML-escaped');
assert.ok(out.includes('2 named, 1 pattern'), 'patternProperties count must be summarized');
assert.ok(out.includes('^QA_GATE_[A-Z0-9_]+$'), 'nested patternProperties must be rendered');
assert.ok(out.includes('enum: &quot;2020-12&quot; | &quot;draft-07&quot;'), 'enum constraint missing');
assert.ok(out.includes('minLength: 1') && out.includes('maxLength: 12'), 'length constraints missing');
assert.ok(out.includes('default: &quot;2020-12&quot;'), 'default constraint missing');
assert.equal(context.__score.triggers.length, 1, 'regex metacharacters in trigger must match literally');
"""
        payload = {
            "escape": inline_js[escape_start:escape_end],
            "constraints": inline_js[constraint_start:constraint_end],
            "router": inline_js[router_start:router_end],
        }
        proc = subprocess.run(
            ["node", "-e", js, json.dumps(payload)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)


if __name__ == "__main__":
    unittest.main()
