from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import validate_artifact as va  # noqa: E402

VOID_ELEMENTS = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "param",
    "source",
    "track",
    "wbr",
}


class Exp001HtmlInspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[str] = []
        self.unbalanced: list[str] = []
        self.tags: list[str] = []
        self.ids: set[str] = set()
        self.meta: dict[str, str] = {}
        self.links: list[dict[str, str]] = []
        self.h1_count = 0
        self.title_text = ""
        self._in_title = False
        self._in_bench_script = False
        self.bench_json_text = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k: (v or "") for k, v in attrs}
        self.tags.append(tag)
        if "id" in attr_map and attr_map["id"]:
            self.ids.add(attr_map["id"])
        if tag == "h1":
            self.h1_count += 1
        elif tag == "title":
            self._in_title = True
        elif tag == "meta" and "name" in attr_map:
            self.meta[attr_map["name"]] = attr_map.get("content", "")
        elif tag == "a":
            self.links.append(attr_map)
        elif tag == "script" and attr_map.get("id") == "exp001-benchmarks-fallback":
            self._in_bench_script = True

        if tag not in VOID_ELEMENTS:
            self.stack.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False
        elif tag == "script" and self._in_bench_script:
            self._in_bench_script = False

        if tag in VOID_ELEMENTS:
            return
        if not self.stack or self.stack[-1] != tag:
            self.unbalanced.append(f"unexpected </{tag}> with stack={self.stack[-3:]}")
        else:
            self.stack.pop()

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title_text += data
        if self._in_bench_script:
            self.bench_json_text += data


class TestArtifactValidator(unittest.TestCase):
    def test_all_schema_files_have_required_metadata(self) -> None:
        schema_files = sorted((ROOT / "schemas").glob("*.schema.json"))
        self.assertGreaterEqual(len(schema_files), 8)
        for path in schema_files:
            schema = va.load_json_file(path)
            self.assertIn("$schema", schema, path.name)
            self.assertIn("title", schema, path.name)
            self.assertIn("type", schema, path.name)

    def test_validates_all_artifact_contracts_positive_and_negative(self) -> None:
        cases = {
            "html": (
                {
                    "artifact_type": "html",
                    "schema_version": "1.0.0",
                    "file_name": "index.html",
                    "mime_type": "text/html",
                    "title": "Showcase",
                    "lang": "en",
                    "has_semantic_landmarks": True,
                    "reduced_motion_supported": True,
                    "wcag_aa_contrast_verified": True,
                },
                {
                    "artifact_type": "html",
                    "schema_version": "1.0.0",
                    "file_name": "bad/index.htm",
                    "mime_type": "text/html",
                    "title": "",
                    "lang": "english",
                    "has_semantic_landmarks": False,
                    "reduced_motion_supported": True,
                    "wcag_aa_contrast_verified": True,
                },
            ),
            "md": (
                {
                    "artifact_type": "md",
                    "schema_version": "1.0.0",
                    "file_name": "GUIDE.md",
                    "mime_type": "text/markdown",
                    "title": "Guide",
                    "single_h1": True,
                    "code_fences_labeled": True,
                    "links_verified": True,
                },
                {
                    "artifact_type": "md",
                    "schema_version": "1.0",
                    "file_name": "GUIDE.txt",
                    "mime_type": "text/plain",
                    "title": "",
                    "single_h1": False,
                    "code_fences_labeled": True,
                    "links_verified": True,
                },
            ),
            "csv": (
                {
                    "artifact_type": "csv",
                    "schema_version": "1.0.0",
                    "file_name": "metrics.csv",
                    "mime_type": "text/csv",
                    "encoding": "utf-8",
                    "delimiter": ",",
                    "has_header_row": True,
                    "column_count": 4,
                    "row_count": 120,
                    "uniform_row_width": True,
                },
                {
                    "artifact_type": "csv",
                    "schema_version": "1.0.0",
                    "file_name": "metrics.tsv",
                    "mime_type": "text/csv",
                    "encoding": "latin-1",
                    "delimiter": "|",
                    "has_header_row": False,
                    "column_count": 0,
                    "row_count": -3,
                    "uniform_row_width": False,
                },
            ),
            "json": (
                {
                    "artifact_type": "json",
                    "schema_version": "1.0.0",
                    "file_name": "export.json",
                    "mime_type": "application/json",
                    "record_count": 3,
                    "strict_contract": True,
                },
                {
                    "artifact_type": "json",
                    "schema_version": "1.0.0",
                    "file_name": "export.txt",
                    "mime_type": "application/json",
                    "record_count": -1,
                    "strict_contract": False,
                },
            ),
            "docx": (
                {
                    "artifact_type": "docx",
                    "schema_version": "1.0.0",
                    "file_name": "brief.docx",
                    "mime_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    "author": "2IT Systems",
                    "title": "Brief",
                    "smart_quotes_encoded": True,
                    "sections": [{"heading": "Summary", "paragraph_count": 2}],
                },
                {
                    "artifact_type": "docx",
                    "schema_version": "1.0.0",
                    "file_name": "brief.docx",
                    "mime_type": "text/plain",
                    "author": "",
                    "title": "Brief",
                    "smart_quotes_encoded": False,
                    "sections": [],
                },
            ),
            "pdf": (
                {
                    "artifact_type": "pdf",
                    "schema_version": "1.0.0",
                    "file_name": "report.pdf",
                    "mime_type": "application/pdf",
                    "title": "Report",
                    "author": "2IT Systems",
                    "page_count": 5,
                    "text_selectable": True,
                },
                {
                    "artifact_type": "pdf",
                    "schema_version": "1.0.0",
                    "file_name": "report.pdf",
                    "mime_type": "application/pdf",
                    "title": "Report",
                    "author": "2IT Systems",
                    "page_count": 0,
                    "text_selectable": "yes",
                },
            ),
            "xlsx": (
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
                {
                    "artifact_type": "xlsx",
                    "schema_version": "1.0.0",
                    "file_name": "model.xlsx",
                    "mime_type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    "sheet_names": [],
                    "input_color_rgb": "111111",
                    "formula_color_rgb": "000000",
                    "contains_formula_errors": True,
                },
            ),
        }
        for kind, (valid_doc, invalid_doc) in cases.items():
            errs, checked = va.validate_artifact_data(valid_doc)
            self.assertEqual(errs, [], f"{kind} valid doc errors: {errs}")
            self.assertEqual(len(checked), 1)
            bad_errs, _ = va.validate_artifact_data(invalid_doc)
            self.assertNotEqual(bad_errs, [], f"{kind} invalid doc unexpectedly passed")

    def test_envelope_and_nested_payload_validation_and_cli(self) -> None:
        envelope = {
            "skill_id": "SKILL_DATA_CSV",
            "artifact_type": "csv",
            "payload": {
                "artifact_type": "csv",
                "schema_version": "1.0.0",
                "file_name": "rows.csv",
                "mime_type": "text/csv",
                "encoding": "utf-8",
                "has_header_row": True,
                "column_count": 3,
                "row_count": 10,
                "uniform_row_width": True,
            },
            "validation": {
                "qa_gates_checked": ["QA_GATE_STRUCTURE_CONSISTENCY"],
                "status": "pass",
            },
            "trace": {
                "created_at": "2026-12-17T05:00:00Z",
                "model": "test-model",
                "manifest_version": "4.0.0",
            },
        }
        errs, checked = va.validate_artifact_data(envelope)
        self.assertEqual(errs, [])
        self.assertEqual(checked, ["artifact_envelope.schema.json", "csv.schema.json"])

        bad_envelope = json.loads(json.dumps(envelope))
        bad_envelope["trace"]["created_at"] = "not-a-timestamp"
        bad_envelope["payload"]["column_count"] = 0
        bad_errs, _ = va.validate_artifact_data(bad_envelope)
        self.assertEqual(len(bad_errs), 2)

        with tempfile.TemporaryDirectory() as tmp:
            art_file = Path(tmp) / "artifact.json"
            art_file.write_text(json.dumps(envelope), encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = va.main([str(art_file), "--json"])
            self.assertEqual(rc, 0)
            out = json.loads(buf.getvalue())
            self.assertTrue(out["valid"])

            art_file.write_text(json.dumps(bad_envelope), encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = va.main([str(art_file), "--json"])
            self.assertEqual(rc, 1)
            out = json.loads(buf.getvalue())
            self.assertFalse(out["valid"])

    def test_trace_requires_a_complete_timestamp_with_zone(self) -> None:
        envelope = {
            "skill_id": "SKILL_DATA_JSON",
            "artifact_type": "json",
            "payload": {"records": []},
            "validation": {"status": "warn", "qa_gates_checked": []},
        }
        for stamp in ("2026-12-17T05:00:00Z", "2026-12-17t05:00:00.012z", "2026-12-17T05:00:00-05:30"):
            with self.subTest(stamp=stamp):
                errors, checked = va.validate_artifact_data(dict(envelope, trace={"created_at": stamp}))
                self.assertEqual(errors, [])
                self.assertEqual(checked, ["artifact_envelope.schema.json"])
        for stamp in (
            "2026-12-17", "2026-12-17T05:00:00", "2026-12-17T05:00Z",
            "2026-02-29T05:00:00Z", "2026-12-17T05:00:00+01:60",
            "2026-12-17T05:00:00+0100", "2026-12-17T05:00:00+24:00",
        ):
            with self.subTest(stamp=stamp):
                errors, _ = va.validate_artifact_data(dict(envelope, trace={"created_at": stamp}))
                self.assertTrue(any("$.trace.created_at" in error for error in errors), errors)

    def test_scalar_constraints_and_schema_errors(self) -> None:
        schema = va.load_json_file(va.DEFAULT_SCHEMAS_DIR / "specification.schema.json")
        title = schema["properties"]["title"]
        self.assertEqual(va.validate_instance("x" * 80, title), [])
        self.assertTrue(va.validate_instance("x" * 81, title))
        self.assertTrue(va.validate_instance("  ", title))
        self.assertTrue(va.validate_instance(0, {"const": False}))
        self.assertTrue(va.validate_instance(float("inf"), {"type": "number"}))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "artifact.json"
            missing = Path(tmp) / "missing.schema.json"
            for raw, message in (('{"count":NaN}', "invalid JSON numeric constant"), ('{}', missing.name)):
                path.write_text(raw, encoding="utf-8")
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = va.main([str(path), "--schema", str(missing), "--json"])
                self.assertEqual(rc, 1)
                result = json.loads(buf.getvalue())
                self.assertFalse(result["valid"])
                self.assertIn(message, result["errors"][0])

    def test_unresolved_or_mismatched_typed_payload_fails(self) -> None:
        envelope = {
            "skill_id": "SKILL_DATA_CSV",
            "artifact_type": "csv",
            "payload": {"artifact_type": "csb", "column_count": 0},
            "validation": {"status": "pass", "qa_gates_checked": []},
        }
        env_schema = va.DEFAULT_SCHEMAS_DIR / "artifact_envelope.schema.json"
        for explicit in (None, env_schema):
            errors, checked = va.validate_artifact_data(envelope, schema_path=explicit)
            self.assertEqual(checked, [env_schema.name])
            self.assertTrue(any("$.payload: cannot resolve schema" in e for e in errors), errors)
        with tempfile.TemporaryDirectory() as tmp:
            schemas = Path(tmp)
            (schemas / env_schema.name).write_bytes(env_schema.read_bytes())
            envelope["payload"]["artifact_type"] = "csv"
            art_file = schemas / "artifact.json"
            art_file.write_text(json.dumps(envelope), encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = va.main([str(art_file), "--schemas-dir", str(schemas), "--json"])
            self.assertEqual(rc, 1)
            out = json.loads(buf.getvalue())
            self.assertFalse(out["valid"])
            self.assertEqual(out["schemas_checked"], [env_schema.name])
            self.assertIn("$.payload: cannot resolve schema", out["errors"][0])

        envelope["payload"] = {
            "artifact_type": "json", "schema_version": "1.0.0",
            "file_name": "data.json", "mime_type": "application/json",
            "record_count": 0, "strict_contract": True,
        }
        errors, checked = va.validate_artifact_data(envelope)
        self.assertEqual(checked, [env_schema.name, "json.schema.json"])
        self.assertTrue(any("$.payload.artifact_type" in e for e in errors), errors)

    def test_integral_json_numbers_accepted_for_integer_fields(self) -> None:
        for raw_num in ("12", "12.0", "1e2", "0.0", "-0.0"):
            raw = (
                '{"artifact_type":"json","schema_version":"1.0.0","file_name":"export.json",'
                f'"mime_type":"application/json","record_count":{raw_num},"strict_contract":true}}'
            )
            doc = json.loads(raw)
            errors, checked = va.validate_artifact_data(doc)
            self.assertEqual(errors, [], f"Expected {raw_num} to pass: {errors}")
            self.assertEqual(checked, ["json.schema.json"])

        for bad_raw in ("12.5", "-1.0", "true", "false", '"12"'):
            raw = (
                '{"artifact_type":"json","schema_version":"1.0.0","file_name":"export.json",'
                f'"mime_type":"application/json","record_count":{bad_raw},"strict_contract":true}}'
            )
            doc = json.loads(raw)
            errors, _ = va.validate_artifact_data(doc)
            self.assertTrue(errors, f"Expected {bad_raw} to fail")

        self.assertEqual(va.validate_instance(12.0, {"type": "integer"}), [])
        self.assertTrue(va.validate_instance(12.5, {"type": "integer"}))
        self.assertTrue(va.validate_instance(True, {"type": "integer"}))
        self.assertTrue(va.validate_instance(False, {"type": "integer"}))
        self.assertTrue(va.validate_instance(float("inf"), {"type": "integer"}))
        self.assertTrue(va.validate_instance(float("-inf"), {"type": "integer"}))
        self.assertTrue(va.validate_instance(float("nan"), {"type": "integer"}))


class TestExp001Workbench(unittest.TestCase):
    def test_exp001_html_semantics_accessibility_and_benchmark_parity(self) -> None:
        exp_dir = ROOT / "experiments/swarmite-exp001"
        raw = (exp_dir / "index.html").read_text(encoding="utf-8")
        inspector = Exp001HtmlInspector()
        inspector.feed(raw)
        inspector.close()

        self.assertEqual(inspector.unbalanced, [])
        self.assertEqual(inspector.stack, [])
        self.assertEqual(inspector.h1_count, 1)
        self.assertTrue(inspector.title_text.strip())
        self.assertTrue(inspector.meta.get("description", "").strip())
        for landmark in ("header", "nav", "main", "footer"):
            self.assertIn(landmark, inspector.tags)
        self.assertTrue(any(link.get("href") == "#main-content" for link in inspector.links))
        self.assertIn("prefers-reduced-motion", raw)

        required_ids = {
            "worlds",
            "budget",
            "vars",
            "seed",
            "policy",
            "run",
            "reset",
            "download",
            "accuracy",
            "efficiency",
            "used",
            "improve",
            "policyBars",
            "dagSvg",
            "benchTable",
            "log",
        }
        self.assertEqual(required_ids - inspector.ids, set())

        fallback = json.loads(inspector.bench_json_text)
        self.assertEqual(fallback["v2"], json.loads((exp_dir / "pilot_results_v2.json").read_text(encoding="utf-8")))
        self.assertEqual(
            fallback["v7"],
            json.loads((exp_dir / "ensemble_planner_v7_results.json").read_text(encoding="utf-8")),
        )
        self.assertEqual(
            fallback["v8"],
            json.loads((exp_dir / "model_aware_controller_v8_results.json").read_text(encoding="utf-8")),
        )


if __name__ == "__main__":
    unittest.main()
