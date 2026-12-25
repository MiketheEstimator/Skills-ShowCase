"""Tests for xml/archive/validation_report contracts, uniqueItems parity, and transform sheet linkage."""
from __future__ import annotations

import json
import shutil
import subprocess
import unittest
from pathlib import Path

from scripts import route_intent
from scripts import validate_artifact

ROOT = Path(__file__).resolve().parents[1]


def make_envelope(skill_id: str, artifact_type: str, qa_gate_id: str, payload: dict) -> dict:
    return {
        "skill_id": skill_id,
        "artifact_type": artifact_type,
        "payload": payload,
        "validation": {
            "qa_gates_checked": [qa_gate_id],
            "status": "pass",
        },
    }


class TestNewContractsAndParity(unittest.TestCase):
    def _validate_both(self, envelopes: list[tuple[dict, bool, str]]) -> None:
        for env, should_pass, expected_schema in envelopes:
            errors, checked = validate_artifact.validate_artifact_data(env, strict_registry=True)
            self.assertEqual(checked, ["artifact_envelope.schema.json", expected_schema])
            self.assertEqual(not errors, should_pass, f"Python mismatch for {expected_schema}: {errors}")

        if not shutil.which("node"):
            return

        node_script = """
const assert = require('node:assert/strict');
const fs = require('node:fs');
const Contracts = require('./assets/contracts.js');
const snap = JSON.parse(
  fs.readFileSync('index.html', 'utf8')
    .split('<script id="showcase-fallback" type="application/json">')[1]
    .split('</script>')[0]
);
const items = JSON.parse(fs.readFileSync(0, 'utf8'));
for (const item of items) {
  const errs = Contracts.validate(item.env, snap);
  assert.equal(errs.length === 0, item.should_pass, `Browser mismatch for ${item.schema}: ${errs}`);
}
"""
        payload = [
            {"env": env, "should_pass": should_pass, "schema": expected_schema}
            for env, should_pass, expected_schema in envelopes
        ]
        result = subprocess.run(
            ["node", "-e", node_script],
            cwd=ROOT,
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_xml_archive_and_validation_report_contracts(self) -> None:
        valid_xml = make_envelope(
            "SKILL_TRANSFORM_PIPELINE",
            "xml",
            "QA_GATE_TRANSFORMATION_INTEGRITY",
            {
                "artifact_type": "xml",
                "schema_version": "1.0.0",
                "file_name": "export.xml",
                "mime_type": "application/xml",
                "encoding": "UTF-8",
                "root_element": "catalog",
                "well_formed": True,
                "schema_validated": True,
                "element_count": 12,
            },
        )
        bad_xml = make_envelope(
            "SKILL_TRANSFORM_PIPELINE",
            "xml",
            "QA_GATE_TRANSFORMATION_INTEGRITY",
            {
                **valid_xml["payload"],
                "file_name": "nested/export.xml",
                "root_element": "1invalid",
            },
        )
        valid_zip = make_envelope(
            "SKILL_TRANSFORM_PIPELINE",
            "zip",
            "QA_GATE_TRANSFORMATION_INTEGRITY",
            {
                "artifact_type": "zip",
                "schema_version": "1.0.0",
                "file_name": "bundle.zip",
                "mime_type": "application/zip",
                "entry_count": 4,
                "checksum_algorithm": "sha256",
                "manifest_included": True,
                "path_traversal_checked": True,
                "compressed_bytes": 1024,
                "uncompressed_bytes": 2048,
            },
        )
        bad_zip = make_envelope(
            "SKILL_TRANSFORM_PIPELINE",
            "zip",
            "QA_GATE_TRANSFORMATION_INTEGRITY",
            {
                **valid_zip["payload"],
                "path_traversal_checked": False,
                "checksum_algorithm": "md5",
            },
        )
        valid_report = make_envelope(
            "SKILL_VALIDATION_QA",
            "validation-report",
            "QA_GATE_SHOWCASE_CONTAMINATION",
            {
                "artifact_type": "validation-report",
                "schema_version": "1.0.0",
                "report_id": "REPORT_001",
                "qa_gate_id": "QA_GATE_SHOWCASE_CONTAMINATION",
                "status": "pass",
                "policy_checked": True,
                "error_count": 0,
                "checked_artifacts": ["export.xml", "bundle.zip"],
                "findings": [
                    {
                        "code": "CHECK_OK",
                        "severity": "info",
                        "message": "No policy issues detected.",
                        "path": "$.payload",
                    }
                ],
            },
        )
        valid_gate = make_envelope(
            "SKILL_VALIDATION_QA",
            "qa-gate",
            "QA_GATE_SHOWCASE_CONTAMINATION",
            {
                "artifact_type": "qa-gate",
                "schema_version": "1.0.0",
                "qa_gate_id": "QA_GATE_SHOWCASE_CONTAMINATION",
                "fail_closed": True,
                "checks": [
                    {
                        "error_code": "ERR_POLICY_001",
                        "description": "Public-facing output passed policy scan.",
                        "resolution": "Remove forbidden terminology and rerun scan.",
                    }
                ],
            },
        )
        bad_report = make_envelope(
            "SKILL_VALIDATION_QA",
            "validation-report",
            "QA_GATE_SHOWCASE_CONTAMINATION",
            {
                **valid_report["payload"],
                "checked_artifacts": ["dup.xml", "dup.xml"],
                "findings": [{"code": "bad", "severity": "fatal", "message": "Invalid"}],
            },
        )

        self._validate_both(
            [
                (valid_xml, True, "xml.schema.json"),
                (bad_xml, False, "xml.schema.json"),
                (valid_zip, True, "archive.schema.json"),
                (bad_zip, False, "archive.schema.json"),
                (valid_report, True, "validation_report.schema.json"),
                (valid_gate, True, "qa_gate.schema.json"),
                (bad_report, False, "validation_report.schema.json"),
            ]
        )

    @unittest.skipUnless(shutil.which("node"), "Node is required for browser contracts")
    def test_unique_items_object_key_order_parity(self) -> None:
        schema = {
            "type": "object",
            "properties": {
                "items": {
                    "type": "array",
                    "uniqueItems": True,
                    "items": {"type": "object"},
                }
            },
        }
        doc = {"items": [{"a": 1, "b": {"y": 2, "x": 3}}, {"b": {"x": 3, "y": 2}, "a": 1}]}
        py_errors = validate_artifact.validate_instance(doc, schema)
        self.assertTrue(py_errors, "Expected Python validator to reject reordered duplicate objects")

        node_script = """
const assert = require('node:assert/strict');
const fs = require('node:fs');
const Contracts = require('./assets/contracts.js');
const { schema, doc } = JSON.parse(fs.readFileSync(0, 'utf8'));
const data = {
  schemas: { 'artifact_envelope.schema.json': schema },
  registry: { skills: [] },
  qa_gates: { qa_checks: {} },
  formats: {},
};
const errs = Contracts.validate(doc, data);
assert(errs.some(e => e.includes('Duplicate items')), `Expected Duplicate items error, got: ${errs}`);
"""
        result = subprocess.run(
            ["node", "-e", node_script],
            cwd=ROOT,
            input=json.dumps({"schema": schema, "doc": doc}),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_transform_pipeline_resolves_exact_skill_sheet_and_aliases(self) -> None:
        ctx = route_intent.load_skillpack_context(ROOT)
        sheets = ctx["sheets_index"]["skill_sheets"]
        for skill in ctx["registry"]["skills"]:
            exact = [
                sh
                for sh in sheets
                if sh.get("primary_playbook_ref") == skill["playbook_ref"]
                and sh.get("track") == skill["category"]
            ]
            self.assertTrue(exact, f"Skill {skill['skill_id']} lacks an exact matching skill sheet")

        for prompt, expected_output, expected_schema in [
            ("Convert JSON to XML", "xml", "./schemas/xml.schema.json"),
            ("Package HTML and XML into a zip archive", "zip", "./schemas/archive.schema.json"),
            ("Create a zip bundle from CSV", "zip", "./schemas/archive.schema.json"),
            ("Generate a validation report", "validation-report", "./schemas/validation_report.schema.json"),
        ]:
            with self.subTest(prompt=prompt):
                res = route_intent.route_intent(prompt, root=ROOT)
                self.assertEqual(res["status"], "routed")
                self.assertEqual(res["selected_output_type"], expected_output)
                self.assertEqual(res["schema_ref"], expected_schema)
                if expected_output in {"xml", "zip"}:
                    self.assertEqual(res["skill_sheet"]["sheet_id"], "SKILL_SHEET_TRANSFORM_PIPELINE")


if __name__ == "__main__":
    unittest.main()
