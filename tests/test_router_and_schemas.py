"""Automated unit tests for schemas, deterministic intent router, and EXP-002 observatory."""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import route_intent  # noqa: E402
import validate_integrity  # noqa: E402


def validate_json_schema(instance: Any, schema: dict[str, Any], path: str = "$") -> list[str]:
    """Minimal deterministic JSON Schema Draft 2020-12 validator for repository contracts."""
    errors: list[str] = []
    type_map = {
        "object": lambda v: isinstance(v, dict),
        "array": lambda v: isinstance(v, list),
        "string": lambda v: isinstance(v, str),
        "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
        "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
        "boolean": lambda v: isinstance(v, bool),
        "null": lambda v: v is None,
    }

    expected_type = schema.get("type")
    if expected_type is not None:
        allowed = expected_type if isinstance(expected_type, list) else [expected_type]
        if not any(type_map[t](instance) for t in allowed if t in type_map):
            errors.append(f"{path}: expected type {expected_type!r}, got {type(instance).__name__}")
            return errors

    if "const" in schema and instance != schema["const"]:
        errors.append(f"{path}: expected const {schema['const']!r}, got {instance!r}")

    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{path}: {instance!r} not in enum {schema['enum']!r}")

    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errors.append(f"{path}: string length {len(instance)} < {schema['minLength']}")
        if "pattern" in schema and not re.search(schema["pattern"], instance):
            errors.append(f"{path}: {instance!r} failed pattern {schema['pattern']!r}")
        if schema.get("format") == "date-time":
            candidate = instance[:-1] + "+00:00" if instance.endswith("Z") else instance
            try:
                datetime.fromisoformat(candidate)
            except ValueError:
                errors.append(f"{path}: invalid date-time {instance!r}")

    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append(f"{path}: {instance} < minimum {schema['minimum']}")

    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errors.append(f"{path}: length {len(instance)} < minItems {schema['minItems']}")
        if schema.get("uniqueItems"):
            encoded = [json.dumps(x, sort_keys=True) for x in instance]
            if len(encoded) != len(set(encoded)):
                errors.append(f"{path}: array items must be unique")
        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            for idx, item in enumerate(instance):
                errors.extend(validate_json_schema(item, item_schema, f"{path}[{idx}]"))

    if isinstance(instance, dict):
        for req in schema.get("required", []):
            if req not in instance:
                errors.append(f"{path}: missing required key '{req}'")
        props = schema.get("properties", {})
        pattern_props = schema.get("patternProperties", {})
        for key, value in instance.items():
            matched_prop = False
            if key in props and isinstance(props[key], dict):
                errors.extend(validate_json_schema(value, props[key], f"{path}.{key}"))
                matched_prop = True
            for pat, subschema in pattern_props.items():
                if re.search(pat, key):
                    errors.extend(validate_json_schema(value, subschema, f"{path}.{key}"))
                    matched_prop = True
            if not matched_prop and schema.get("additionalProperties") is False:
                errors.append(f"{path}: unexpected additional property '{key}'")

    return errors


class _HtmlInspector(HTMLParser):
    VOID_TAGS = {
        "area", "base", "br", "col", "embed", "hr", "img", "input",
        "link", "meta", "param", "source", "track", "wbr",
    }

    def __init__(self) -> None:
        super().__init__()
        self.stack: list[str] = []
        self.balance_errors: list[str] = []
        self.tags: list[str] = []
        self.ids: set[str] = set()
        self.label_fors: list[str] = []
        self.aria_live_values: list[str] = []
        self.scripts: list[tuple[str, str]] = []
        self._in_script_id: str | None = None
        self._script_buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        self.tags.append(tag)
        if tag not in self.VOID_TAGS:
            self.stack.append(tag)
        if attr_map.get("id"):
            self.ids.add(attr_map["id"])
        if tag == "label" and "for" in attr_map and attr_map["for"]:
            self.label_fors.append(attr_map["for"])
        if "aria-live" in attr_map and attr_map["aria-live"]:
            self.aria_live_values.append(attr_map["aria-live"])
        if tag == "script":
            self._in_script_id = attr_map.get("id") or ""
            self._script_buf = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self._in_script_id is not None:
            self.scripts.append((self._in_script_id, "".join(self._script_buf)))
            self._in_script_id = None
            self._script_buf = []
        if tag in self.VOID_TAGS:
            return
        if not self.stack or self.stack[-1] != tag:
            self.balance_errors.append(f"Mismatched closing </{tag}>; stack={self.stack[-3:]}")
        else:
            self.stack.pop()

    def handle_data(self, data: str) -> None:
        if self._in_script_id is not None:
            self._script_buf.append(data)


class SchemaContractsTests(unittest.TestCase):
    NEW_SCHEMAS = [
        "pptx.schema.json",
        "diagram.schema.json",
        "code.schema.json",
        "media.schema.json",
        "prompt_contract.schema.json",
        "qa_gates.schema.json",
        "skill_sheets_index.schema.json",
    ]

    def test_new_schemas_metadata_and_policy_clean(self) -> None:
        forbidden = route_intent.load_forbidden_terms(ROOT)
        self.assertGreaterEqual(len(forbidden), 7)
        for name in self.NEW_SCHEMAS:
            path = ROOT / "schemas" / name
            self.assertTrue(path.exists(), f"Missing schema: {path}")
            raw = path.read_text(encoding="utf-8")
            lowered = raw.lower()
            for term in forbidden:
                self.assertNotIn(term, lowered, f"Forbidden term '{term}' in {name}")
            schema = json.loads(raw)
            self.assertEqual(schema.get("$schema"), "https://json-schema.org/draft/2020-12/schema")
            self.assertIn("$id", schema)
            self.assertIn("title", schema)
            self.assertEqual(schema.get("type"), "object")
            self.assertIs(schema.get("additionalProperties"), False)

    def test_governance_files_match_schemas(self) -> None:
        qa_schema = json.loads((ROOT / "schemas/qa_gates.schema.json").read_text(encoding="utf-8"))
        qa_data = json.loads((ROOT / "ontology/qa_gates.json").read_text(encoding="utf-8"))
        self.assertEqual(validate_json_schema(qa_data, qa_schema), [])

        # Negative check: missing QA_GATE_SHOWCASE_CONTAMINATION fails
        bad_qa = {"qa_checks": {"QA_GATE_FORMATTING_CORE": qa_data["qa_checks"]["QA_GATE_FORMATTING_CORE"]}}
        self.assertTrue(validate_json_schema(bad_qa, qa_schema))

        sheets_schema = json.loads((ROOT / "schemas/skill_sheets_index.schema.json").read_text(encoding="utf-8"))
        sheets_data = json.loads((ROOT / "spells/skill_sheets/index.json").read_text(encoding="utf-8"))
        self.assertEqual(validate_json_schema(sheets_data, sheets_schema), [])

        # Negative check: numeric sheet filename fails pattern
        bad_sheets = {"skill_sheets": [dict(sheets_data["skill_sheets"][0], sheet_id="SKILL_SHEET_001")] * 12}
        self.assertTrue(validate_json_schema(bad_sheets, sheets_schema))

    def test_artifact_schemas_positive_and_negative(self) -> None:
        cases = [
            (
                "pptx.schema.json",
                {
                    "artifact_type": "pptx",
                    "schema_version": "1.0.0",
                    "file_name": "overview.pptx",
                    "mime_type": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
                    "title": "Architecture Overview",
                    "author": "2IT Systems",
                    "aspect_ratio": "16:9",
                    "slide_count": 2,
                    "slides": [
                        {"index": 1, "title": "Title", "layout": "title", "has_notes": True},
                        {"index": 2, "title": "Pipeline", "layout": "two_column"},
                    ],
                },
                {"artifact_type": "pptx", "schema_version": "bad"},
            ),
            (
                "diagram.schema.json",
                {
                    "artifact_type": "mmd",
                    "schema_version": "1.0.0",
                    "file_name": "routing.mmd",
                    "diagram_engine": "mermaid",
                    "diagram_type": "sequence",
                    "title": "Intent Loop",
                    "node_count": 4,
                    "edge_count": 5,
                    "syntax_validated": True,
                },
                {
                    "artifact_type": "mmd",
                    "schema_version": "1.0.0",
                    "file_name": "routing.mmd",
                    "diagram_engine": "mermaid",
                    "diagram_type": "sequence",
                    "title": "Intent Loop",
                    "node_count": 0,
                    "edge_count": 0,
                    "syntax_validated": False,
                },
            ),
            (
                "code.schema.json",
                {
                    "artifact_type": "py",
                    "schema_version": "1.0.0",
                    "file_name": "pipeline.py",
                    "language": "python",
                    "entrypoint": "main",
                    "syntax_checked": True,
                    "unresolved_placeholders": False,
                    "dependencies": ["jsonschema"],
                },
                {
                    "artifact_type": "py",
                    "schema_version": "1.0.0",
                    "file_name": "pipeline.py",
                    "language": "python",
                    "entrypoint": "main",
                    "syntax_checked": True,
                    "unresolved_placeholders": True,
                    "dependencies": ["dup", "dup"],
                },
            ),
            (
                "media.schema.json",
                {
                    "artifact_type": "png",
                    "schema_version": "1.0.0",
                    "file_name": "figure.png",
                    "mime_type": "image/png",
                    "width_px": 1280,
                    "height_px": 720,
                    "optimized": True,
                },
                {
                    "artifact_type": "png",
                    "schema_version": "1.0.0",
                    "file_name": "figure.txt",
                    "mime_type": "image/png",
                    "width_px": 0,
                    "height_px": 720,
                    "optimized": False,
                },
            ),
            (
                "prompt_contract.schema.json",
                {
                    "artifact_type": "prompt-contract",
                    "schema_version": "1.0.0",
                    "contract_id": "CONTRACT_01",
                    "role": "Deterministic Validator",
                    "objectives": ["Verify artifact contracts"],
                    "constraints": ["Fail closed on violations"],
                    "acceptance_criteria": ["Schema errors == 0"],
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
        for schema_file, good_doc, bad_doc in cases:
            schema = json.loads((ROOT / "schemas" / schema_file).read_text(encoding="utf-8"))
            self.assertEqual(validate_json_schema(good_doc, schema), [], f"Failed positive for {schema_file}")
            self.assertTrue(validate_json_schema(bad_doc, schema), f"Failed negative for {schema_file}")


class IntentRouterTests(unittest.TestCase):
    def test_routes_summary_and_known_intents(self) -> None:
        summary = route_intent.list_routes_summary(ROOT)
        self.assertEqual(summary["skillpack_name"], "2IT_SKILLS_Showcase")
        self.assertGreaterEqual(summary["skill_count"], 16)

        expectations = [
            ("Convert quarterly report to PDF", None, None, "SKILL_DOC_PDF", "./schemas/pdf.schema.json"),
            ("Design a JSON schema", None, None, "SKILL_SCHEMA_DESIGN", "./schemas/artifact_envelope.schema.json"),
            ("Export tabular data to JSON", None, None, "SKILL_DATA_JSON", "./schemas/json.schema.json"),
            ("Generate a 16:9 presentation slides deck", None, None, "SKILL_PRESENTATION_PPTX", "./schemas/pptx.schema.json"),
            ("Render a Mermaid sequence diagram", None, None, "SKILL_DIAGRAM_MERMAID", "./schemas/diagram.schema.json"),
            ("Write a prompt contract for validation", None, None, "SKILL_PROMPT_CONTRACT", "./schemas/prompt_contract.schema.json"),
            ("Write a Bash automation script", None, None, "SKILL_CODE_BASH", "./schemas/code.schema.json"),
            ("Summarize quarterly findings", "xlsx", "export", "SKILL_DATA_XLSX", "./schemas/xlsx.schema.json"),
        ]
        for prompt, out_t, tr, expected_skill, expected_schema in expectations:
            res = route_intent.route_intent(prompt, output_type=out_t, transform=tr, root=ROOT)
            self.assertEqual(res["status"], "routed", f"Prompt failed to route: {prompt} -> {res}")
            self.assertEqual(res["selected_skill"]["skill_id"], expected_skill)
            self.assertEqual(res["schema_ref"], expected_schema)
            self.assertIsNotNone(res["skill_sheet"])
            self.assertTrue((ROOT / res["skill_sheet"]["sheet_ref"]).exists())

    def test_ambiguous_prompt_requests_clarification(self) -> None:
        res = route_intent.route_intent("hello world", root=ROOT)
        self.assertEqual(res["status"], "clarification_required")
        self.assertEqual(res["fallback_action"], "REQUEST_CLARIFICATION_WITH_EXPECTED_OUTPUT_TYPE")

        res_vague_doc = route_intent.route_intent("Write a document", root=ROOT)
        self.assertEqual(res_vague_doc["status"], "clarification_required")

    def test_fail_closed_policy_guardrail_and_envelope(self) -> None:
        contaminated = "Generate a " + "sub" + "contractor" + " workflow summary"
        blocked = route_intent.route_intent(contaminated, root=ROOT)
        self.assertEqual(blocked["status"], "blocked_policy_violation")
        self.assertEqual(blocked["error_code"], "ERR_POLICY_001")
        self.assertEqual(blocked["qa_gate_id"], "QA_GATE_SHOWCASE_CONTAMINATION")

        routed = route_intent.route_intent("Render a Mermaid diagram", root=ROOT)
        envelope = route_intent.build_artifact_envelope(
            routed,
            payload={
                "artifact_type": "mmd",
                "schema_version": "1.0.0",
                "file_name": "flow.mmd",
                "diagram_engine": "mermaid",
                "diagram_type": "flowchart",
                "title": "Flow",
                "node_count": 3,
                "edge_count": 2,
                "syntax_validated": True,
            },
        )
        env_schema = json.loads((ROOT / "schemas/artifact_envelope.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(validate_json_schema(envelope, env_schema), [])

    def test_cli_exit_codes_and_json_output(self) -> None:
        proc_ok = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "route_intent.py"), "--prompt", "Create a PDF report", "--json", "--emit-envelope"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc_ok.returncode, 0, proc_ok.stderr)
        data = json.loads(proc_ok.stdout)
        self.assertEqual(data["status"], "routed")
        self.assertIn("artifact_envelope", data)

        proc_clarify = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "route_intent.py"), "--prompt", "general assistance", "--json"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc_clarify.returncode, 1)

        contaminated = "Analyze " + "master" + "format" + " package"
        proc_blocked = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "route_intent.py"), "--prompt", contaminated, "--json"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc_blocked.returncode, 2)

    def test_synthetic_custom_node_extensibility(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            troot = Path(tmp)
            for d in ["maps", "ontology", "schemas", "spells/skill_sheets", "spells/playbooks"]:
                (troot / d).mkdir(parents=True, exist_ok=True)
            (troot / "INTEGRITY_POLICY.md").write_text((ROOT / "INTEGRITY_POLICY.md").read_text(encoding="utf-8"), encoding="utf-8")
            (troot / "spells/playbooks/CUSTOM.md").write_text("# Custom", encoding="utf-8")
            (troot / "spells/skill_sheets/SKILL_SHEET_CUSTOM.md").write_text("# Sheet", encoding="utf-8")
            (troot / "schemas/artifact_envelope.schema.json").write_text((ROOT / "schemas/artifact_envelope.schema.json").read_text(encoding="utf-8"), encoding="utf-8")
            (troot / "skillpack_manifest.json").write_text(json.dumps({
                "version": "4.1.0",
                "manifest_index": {
                    "router": "./maps/router_rules.json",
                    "skills_registry": "./skill_registry.json",
                    "skill_sheets_index": "./spells/skill_sheets/index.json",
                    "qa_gates": "./ontology/qa_gates.json",
                    "schemas": "./schemas/",
                },
            }), encoding="utf-8")
            (troot / "skill_registry.json").write_text(json.dumps({
                "skills": [{
                    "skill_id": "SKILL_CUSTOM_QA",
                    "canonical_name": "Custom QA",
                    "category": "validation_qa",
                    "description": "Custom",
                    "playbook_ref": "./spells/playbooks/CUSTOM.md",
                    "artifact_types": ["json"],
                    "qa_gate_id": "QA_GATE_CUSTOM",
                }]
            }), encoding="utf-8")
            (troot / "maps/router_rules.json").write_text(json.dumps({
                "routing_table": [{
                    "node": "CUSTOM_NODE",
                    "intent_triggers": ["audit", "compliance"],
                    "output_types": ["json"],
                    "transformation_types": ["validate"],
                    "target_skill_ids": ["SKILL_CUSTOM_QA"],
                    "playbook_ref": "./spells/playbooks/CUSTOM.md",
                    "confidence_threshold": 0.80,
                }],
                "fallback_action": "REQUEST_CLARIFICATION_WITH_EXPECTED_OUTPUT_TYPE",
            }), encoding="utf-8")
            (troot / "ontology/qa_gates.json").write_text(json.dumps({
                "qa_checks": {
                    "QA_GATE_CUSTOM": [{"error_code": "ERR_C_1", "description": "d", "resolution": "r"}],
                    "QA_GATE_SHOWCASE_CONTAMINATION": [{"error_code": "ERR_POLICY_001", "description": "d", "resolution": "r"}],
                }
            }), encoding="utf-8")
            (troot / "spells/skill_sheets/index.json").write_text(json.dumps({
                "skill_sheets": [{
                    "sheet_id": "SKILL_SHEET_CUSTOM",
                    "canonical_name": "Custom",
                    "track": "validation_qa",
                    "sheet_ref": "./spells/skill_sheets/SKILL_SHEET_CUSTOM.md",
                    "primary_playbook_ref": "./spells/playbooks/CUSTOM.md",
                    "focus_code": "VAL-001",
                }]
            }), encoding="utf-8")

            res = route_intent.route_intent("Run compliance audit to json", root=troot)
            self.assertEqual(res["status"], "routed")
            self.assertEqual(res["selected_skill"]["skill_id"], "SKILL_CUSTOM_QA")


class Exp002ObservatoryTests(unittest.TestCase):
    def test_html_semantics_accessibility_and_policy(self) -> None:
        html_path = ROOT / "experiments/swarmite-exp002/index.html"
        self.assertTrue(html_path.exists())
        raw = html_path.read_text(encoding="utf-8")
        lowered = raw.lower()

        # Policy checks: zero forbidden terms & zero owner handle leaks
        for term in validate_integrity.FORBIDDEN_TERMS:
            self.assertNotIn(term, lowered, f"Forbidden term '{term}' in EXP-002 HTML")
        self.assertNotIn("mike" + "the" + "est" + "imator", lowered)

        inspector = _HtmlInspector()
        inspector.feed(raw)
        self.assertEqual(inspector.balance_errors, [])
        self.assertEqual(inspector.stack, [])

        for landmark in ["header", "nav", "main", "section", "aside", "footer"]:
            self.assertIn(landmark, inspector.tags, f"Missing semantic landmark <{landmark}>")
        self.assertEqual(inspector.tags.count("h1"), 1)
        self.assertIn("polite", inspector.aria_live_values)
        self.assertIn("prefers-reduced-motion", raw)
        self.assertIn('name="description"', raw)
        self.assertIn('property="og:title"', raw)

        for target_id in inspector.label_fors:
            self.assertIn(target_id, inspector.ids, f"Orphan <label for='{target_id}'>")

    def test_embedded_snapshot_and_readme_parity(self) -> None:
        html_path = ROOT / "experiments/swarmite-exp002/index.html"
        raw = html_path.read_text(encoding="utf-8")
        inspector = _HtmlInspector()
        inspector.feed(raw)

        fallback_blobs = [body for sid, body in inspector.scripts if sid == "queue-fallback"]
        self.assertEqual(len(fallback_blobs), 1)
        snapshot = json.loads(fallback_blobs[0])
        live_queue = json.loads((ROOT / "experiments/swarmite-queue/QUEUE.json").read_text(encoding="utf-8"))

        self.assertEqual(snapshot["queue_count"], len(live_queue["queue"]))
        self.assertEqual(snapshot["findings_count"], len(live_queue.get("established_findings", [])))
        self.assertEqual(
            [(x["id"], x["status"]) for x in snapshot["queue"]],
            [(x["id"], x["status"]) for x in live_queue["queue"]],
        )

        # Verify README.md 24-world benchmark figures are faithfully preserved
        for expected in ["0.9870", "0.9851", "0.9780", "0.9704", "0.9497", "29,281"]:
            self.assertIn(expected, raw)


if __name__ == "__main__":
    unittest.main()
