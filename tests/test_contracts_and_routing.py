from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import unittest
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from scripts.validate_integrity import FORBIDDEN_TERMS, ROOT, load_categories

TYPE_MAP = {
    "object": dict,
    "array": list,
    "string": str,
    "boolean": bool,
    "integer": int,
    "number": (int, float),
    "null": type(None),
}


def validate_against_schema(instance: Any, schema: dict[str, Any], path: str = "$") -> list[str]:
    """Minimal stdlib structural JSON Schema validator covering repo contracts."""
    errors: list[str] = []

    if "const" in schema and instance != schema["const"]:
        errors.append(f"{path}: expected const {schema['const']!r}, got {instance!r}")
        return errors

    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{path}: value {instance!r} not in enum {schema['enum']!r}")

    expected_type = schema.get("type")
    if expected_type is not None:
        types = expected_type if isinstance(expected_type, list) else [expected_type]
        matched = False
        for t in types:
            if t == "integer":
                if not isinstance(instance, bool) and (
                    isinstance(instance, int)
                    or (isinstance(instance, float) and math.isfinite(instance) and instance.is_integer())
                ):
                    matched = True
            elif t == "number":
                if not isinstance(instance, bool) and (
                    isinstance(instance, int)
                    or (isinstance(instance, float) and math.isfinite(instance))
                ):
                    matched = True
            elif isinstance(instance, TYPE_MAP[t]):
                matched = True
        if not matched:
            errors.append(f"{path}: expected type {expected_type}, got {type(instance).__name__}")
            return errors

    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errors.append(f"{path}: string shorter than minLength {schema['minLength']}")
        if "pattern" in schema and not re.search(schema["pattern"], instance):
            errors.append(f"{path}: string {instance!r} does not match pattern {schema['pattern']!r}")

    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append(f"{path}: {instance} < minimum {schema['minimum']}")
        if "maximum" in schema and instance > schema["maximum"]:
            errors.append(f"{path}: {instance} > maximum {schema['maximum']}")

    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errors.append(f"{path}: array length {len(instance)} < minItems {schema['minItems']}")
        if "items" in schema:
            for idx, item in enumerate(instance):
                errors.extend(validate_against_schema(item, schema["items"], f"{path}[{idx}]"))

    if isinstance(instance, dict):
        for req in schema.get("required", []):
            if req not in instance:
                errors.append(f"{path}: missing required key '{req}'")
        props = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            for key in instance:
                if key not in props:
                    errors.append(f"{path}: unexpected additional property '{key}'")
        for key, prop_schema in props.items():
            if key in instance:
                errors.extend(validate_against_schema(instance[key], prop_schema, f"{path}.{key}"))

    return errors


class TestContractsAndRouting(unittest.TestCase):
    def setUp(self) -> None:
        self.registry = json.loads((ROOT / "skill_registry.json").read_text(encoding="utf-8"))
        self.cards = json.loads((ROOT / "spells" / "skill_cards.json").read_text(encoding="utf-8"))
        self.router = json.loads((ROOT / "maps" / "router_rules.json").read_text(encoding="utf-8"))
        self.qa = json.loads((ROOT / "ontology" / "qa_gates.json").read_text(encoding="utf-8"))
        self.sheets = json.loads((ROOT / "spells" / "skill_sheets" / "index.json").read_text(encoding="utf-8"))
        self.categories = load_categories(ROOT)

    def test_category_map_full_coverage_in_registry_and_sheets(self) -> None:
        registry_categories = {s["category"] for s in self.registry["skills"]}
        sheet_tracks = {sh["track"] for sh in self.sheets["skill_sheets"]}
        self.assertEqual(self.categories - registry_categories, set())
        self.assertEqual(self.categories - sheet_tracks, set())

    def test_every_skill_is_routable_and_every_qa_gate_is_used(self) -> None:
        skill_ids = {s["skill_id"] for s in self.registry["skills"]}
        routed_ids = {
            sid
            for node in self.router["routing_table"]
            for sid in node["target_skill_ids"]
        }
        self.assertEqual(skill_ids - routed_ids, set())

        used_gates = {s["qa_gate_id"] for s in self.registry["skills"]}
        defined_gates = set(self.qa["qa_checks"].keys())
        self.assertEqual(defined_gates - used_gates, set())

    def test_registry_and_router_match_strict_schemas(self) -> None:
        reg_schema = json.loads((ROOT / "schemas" / "skill_registry.schema.json").read_text(encoding="utf-8"))
        router_schema = json.loads((ROOT / "schemas" / "router_rules.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(validate_against_schema(self.registry, reg_schema), [])
        self.assertEqual(validate_against_schema(self.router, router_schema), [])
        self.assertEqual(self.registry["skills"], self.cards["skills"])

    def test_artifact_schemas_validate_positive_and_negative_samples(self) -> None:
        env_schema = json.loads((ROOT / "schemas" / "artifact_envelope.schema.json").read_text(encoding="utf-8"))
        valid_env = {
            "skill_id": "SKILL_DATA_JSON",
            "artifact_type": "json",
            "payload": {"ok": True},
            "validation": {"qa_gates_checked": ["QA_GATE_SCHEMA_COMPLIANCE"], "status": "pass"},
            "trace": {"created_at": "2026-12-17T00:00:00Z", "manifest_version": "4.0.0"},
        }
        self.assertEqual(validate_against_schema(valid_env, env_schema), [])

        bad_env = dict(valid_env, extra="nope", validation={"qa_gates_checked": [], "status": "invalid"})
        env_errors = validate_against_schema(bad_env, env_schema)
        self.assertTrue(any("unexpected additional property 'extra'" in e for e in env_errors))
        self.assertTrue(any("not in enum" in e for e in env_errors))

        json_schema = json.loads((ROOT / "schemas" / "json.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(
            validate_against_schema(
                {
                    "artifact_type": "json",
                    "schema_version": "1.0.0",
                    "file_name": "export.json",
                    "mime_type": "application/json",
                    "record_count": 3,
                    "strict_contract": True,
                },
                json_schema,
            ),
            [],
        )

        docx_schema = json.loads((ROOT / "schemas" / "docx.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(
            validate_against_schema(
                {
                    "artifact_type": "docx",
                    "schema_version": "1.0.0",
                    "file_name": "report.docx",
                    "mime_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    "author": "Showcase Engine",
                    "title": "Artifact Summary",
                    "smart_quotes_encoded": True,
                    "sections": [{"heading": "Overview", "paragraph_count": 2}],
                },
                docx_schema,
            ),
            [],
        )

        pdf_schema = json.loads((ROOT / "schemas" / "pdf.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(
            validate_against_schema(
                {
                    "artifact_type": "pdf",
                    "schema_version": "1.0.0",
                    "file_name": "brief.pdf",
                    "mime_type": "application/pdf",
                    "title": "Brief",
                    "author": "Showcase Engine",
                    "page_count": 4,
                    "text_selectable": True,
                },
                pdf_schema,
            ),
            [],
        )

        xlsx_schema = json.loads((ROOT / "schemas" / "xlsx.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(
            validate_against_schema(
                {
                    "artifact_type": "xlsx",
                    "schema_version": "1.0.0",
                    "file_name": "model.xlsx",
                    "mime_type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    "sheet_names": ["Summary"],
                    "input_color_rgb": "0000FF",
                    "formula_color_rgb": "000000",
                    "contains_formula_errors": False,
                },
                xlsx_schema,
            ),
            [],
        )

    def test_index_html_accessibility_policy_and_snapshot_parity(self) -> None:
        html_path = ROOT / "index.html"
        html = html_path.read_text(encoding="utf-8")
        lower = html.lower()

        for term in FORBIDDEN_TERMS:
            self.assertNotIn(term, lower)
        self.assertNotIn("mikethe" + "esti" + "mator", lower)
        self.assertNotIn("github.com/", lower)

        for marker in [
            "<header",
            "<nav",
            "<main",
            "<aside",
            "<footer",
            "skip-link",
            'meta name="description"',
            'aria-live="polite"',
            "prefers-reduced-motion",
        ]:
            self.assertIn(marker, html)
        self.assertEqual(len(re.findall(r"<h1\b", html)), 1)

        match = re.search(
            r'<script id="showcase-fallback" type="application/json">(.*?)</script>',
            html,
            re.DOTALL,
        )
        self.assertIsNotNone(match)
        snapshot = json.loads(match.group(1))
        self.assertEqual(snapshot["categories_md"], (ROOT / "CATEGORY_MAP.md").read_text(encoding="utf-8"))
        self.assertEqual(snapshot["registry"], self.registry)
        self.assertEqual(snapshot["router"], self.router)
        self.assertEqual(snapshot["qa_gates"], self.qa)
        self.assertEqual(snapshot["sheets_index"], self.sheets)
        expected_schemas = {
            p.name: json.loads(p.read_text(encoding="utf-8"))
            for p in sorted((ROOT / "schemas").glob("*.schema.json"))
        }
        self.assertEqual(snapshot["schemas"], expected_schemas)

        class StructuralHTMLCheck(HTMLParser):
            def __init__(self) -> None:
                super().__init__()
                self.h1_count = 0

            def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
                if tag == "h1":
                    self.h1_count += 1

        parser = StructuralHTMLCheck()
        parser.feed(html)
        self.assertEqual(parser.h1_count, 1)

        script_blocks = re.findall(r"<script(?![^>]*type=)[^>]*>(.*?)</script>", html, re.DOTALL)
        self.assertEqual(len(script_blocks), 1)
        if shutil.which("node"):
            proc = subprocess.run(
                ["node", "-e", "const vm = require('vm'); new vm.Script(require('fs').readFileSync(0, 'utf8'));"],
                input=script_blocks[0],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=f"Inline JS syntax error: {proc.stderr}")

            js = script_blocks[0]
            fn_code = js[js.index("function normalizeTokens"):js.index("function renderTelemetry")]
            harness = (
                fn_code
                + """
const fs = require('fs');
const {router, aliases} = JSON.parse(fs.readFileSync('index.html','utf8')
  .split('<script id="showcase-fallback" type="application/json">')[1].split('</script>')[0]);
const cases = [
  ['Validate JSON schema contract export', 'TABULAR_AND_SERIALIZED_DATA'],
  ['Convert XML and HTML into a packaged zip bundle', 'TRANSFORMATION_PIPELINES'],
  ['Author a new skill sheet from template', 'GOVERNANCE_AND_METACOGNITION'],
  ['Checkpoint session state and correction loop', 'GOVERNANCE_AND_METACOGNITION'],
  ['Generate a Mermaid architecture diagram', 'VISUAL_AND_PRESENTATION_ARTIFACTS'],
  ['Write a markdown summary report', 'DOCUMENT_OUTPUTS'],
  ['Refactor python automation script', 'CODE_AND_WORKFLOW_AUTOMATION'],
  ['Compare terrain scenarios', 'SCENARIO_MODEL'],
  ['Check citations', 'EVIDENCE_REVIEW'],
  ['Compile a product spec', 'SPEC_COMPILE'],
  ['Export JSON as a PDF', 'DOCUMENT_OUTPUTS', 'pdf'],
  ['Convert HTML to JSON', 'TABULAR_AND_SERIALIZED_DATA', 'json'],
  ['Convert CSV to JSON to use in Python', 'TABULAR_AND_SERIALIZED_DATA', 'json'],
  ['Convert a PDF to Markdown as a document', 'DOCUMENT_OUTPUTS', 'md'],
  ['I want to convert CSV to JSON to use in Python', 'TABULAR_AND_SERIALIZED_DATA', 'json'],
  ['Export JSON from CSV to use in Python', 'TABULAR_AND_SERIALIZED_DATA', 'json'],
  ['Convert from CSV to JSON to use in Python', 'TABULAR_AND_SERIALIZED_DATA', 'json'],
  ['CSV -> JSON to use in Python', 'TABULAR_AND_SERIALIZED_DATA', 'json'],
  ['PDF to Markdown as a document', 'DOCUMENT_OUTPUTS', 'md'],
  ['Convert CSV to Parquet to use in Python', 'FALLBACK', null],
  ['Convert CSV to JSON or XLSX to use in Python', 'FALLBACK', null],
  ['Convert CSV to JSON and PDF', 'FALLBACK', null],
  ['Review project notes and suggest next steps', 'FALLBACK', '']
];
for (const [prompt, expected, expectedTarget] of cases) {
  const target = destination(prompt.toLowerCase(),router.routing_table,aliases);
  if (expectedTarget !== undefined && target !== expectedTarget) {
    console.error('Destination mismatch for:', prompt, 'got', target, 'expected', expectedTarget);
    process.exit(1);
  }
  const top = router.routing_table.map(n => scoreRouterNode(prompt, n,aliases,target)).sort((a, b) => b.confidence - a.confidence)[0];
  const actual = top.passes ? top.node.node : 'FALLBACK';
  if (actual !== expected) {
    console.error('Routing mismatch for:', prompt, 'got', actual, 'expected', expected, 'score', top.confidence);
    process.exit(1);
  }
}
"""
            )
            route_proc = subprocess.run(
                ["node", "-e", harness],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(route_proc.returncode, 0, msg=route_proc.stderr)


if __name__ == "__main__":
    unittest.main()
