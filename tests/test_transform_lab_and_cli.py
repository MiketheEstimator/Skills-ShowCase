"""Unit and Python/browser parity tests for the Data transform studio and CLI."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.transform_data import (
    build_csv_metadata,
    build_envelope,
    build_json_metadata,
    compute_sha256_hex,
    detect_delimiter,
    format_json_records,
    infer_value,
    inspect_table,
    main as transform_main,
    normalize_file_name,
    parse_delimited,
    serialize_delimited,
    to_json_records,
)
from scripts.validate_artifact import validate_artifact_data
from scripts.validate_integrity import FORBIDDEN_TERMS, ROOT


class TransformEngineAndParityTests(unittest.TestCase):
    def test_rfc4180_parsing_bom_newlines_and_type_inference(self) -> None:
        raw = (
            '\ufeffid,name,ratio,flag,note,big_id,padded,empty_col\r\n'
            '001,"Alpha, ""Beta""",1.0,true,"Line 1\r\nLine 2",9007199254740993,007,\r\n'
            '002,Gamma,-0,false,plain,42,0,text\r\n'
            '\r\n'
        )
        self.assertEqual(detect_delimiter(raw), ",")
        rows = parse_delimited(raw, ",")
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[1]["values"][1], 'Alpha, "Beta"')
        self.assertEqual(rows[1]["values"][4], "Line 1\nLine 2")

        table = inspect_table(raw, delimiter="auto", infer_types=True)
        self.assertTrue(table["valid"], table["issues"])
        self.assertTrue(table["uniform_row_width"])
        records = to_json_records(table, infer_types=True)
        self.assertEqual(
            records[0],
            {
                "id": "001",
                "name": 'Alpha, "Beta"',
                "ratio": 1,
                "flag": True,
                "note": "Line 1\nLine 2",
                "big_id": "9007199254740993",
                "padded": "007",
                "empty_col": None,
            },
        )
        self.assertEqual(records[1]["ratio"], "-0")
        self.assertEqual(records[1]["big_id"], 42)
        self.assertEqual(records[1]["padded"], 0)

        self.assertIs(infer_value("true"), True)
        self.assertIs(infer_value("True"), "True")
        self.assertEqual(infer_value("0"), 0)
        self.assertEqual(infer_value("-0.0"), 0)
        self.assertEqual(infer_value("1e2"), 100)
        self.assertEqual(infer_value("00.5"), "00.5")

        round_trip = serialize_delimited(table["headers"], table["rows"], ",")
        reparsed = inspect_table(round_trip, delimiter=",", infer_types=True)
        self.assertTrue(reparsed["valid"])
        self.assertEqual(to_json_records(reparsed, infer_types=True), records)

    def test_rejects_empty_duplicate_headers_jagged_rows_and_bad_quotes(self) -> None:
        empty = inspect_table("\n  \n")
        self.assertFalse(empty["valid"])
        self.assertIn("no header row", empty["issues"][0].lower())

        dup = inspect_table("id,Name,name,\n1,a,b,c\n")
        self.assertFalse(dup["valid"])
        self.assertTrue(any("empty" in msg.lower() for msg in dup["issues"]))
        self.assertTrue(any("duplicate header" in msg.lower() for msg in dup["issues"]))

        jagged = inspect_table("a,b,c\n1,2\n3,4,5,6\n")
        self.assertFalse(jagged["valid"])
        self.assertFalse(jagged["uniform_row_width"])
        self.assertIn("line 2 has 2 fields; expected 3", jagged["issues"][0].lower())
        self.assertIn("line 3 has 4 fields; expected 3", jagged["issues"][1].lower())

        unclosed = inspect_table('a,b\n1,"oops')
        self.assertFalse(unclosed["valid"])
        self.assertIn("unclosed quote", unclosed["issues"][0].lower())

        trailing_char = inspect_table('a,b\n"x"y,2\n')
        self.assertFalse(trailing_char["valid"])
        self.assertIn("unexpected character", trailing_char["issues"][0].lower())

        bad_inner_quote = inspect_table('a,b\nfoo"bar,2\n')
        self.assertFalse(bad_inner_quote["valid"])
        self.assertIn("unexpected quote", bad_inner_quote["issues"][0].lower())

    @unittest.skipUnless(shutil.which("node"), "Node is required for Python/browser parity tests")
    def test_python_and_browser_transform_and_sha256_parity(self) -> None:
        cases = [
            {
                "name": "utf8_csv",
                "file_name": "dir/catalog.csv",
                "delimiter": "auto",
                "infer_types": True,
                "text": (
                    '\ufeffid,title,price,ok,emoji\r\n'
                    '001,"Café — ""Special""",12.50,true,🚀\r\n'
                    '002,"日本語, line1\nline2",1.0,false,\r\n'
                ),
            },
            {
                "name": "tsv_raw",
                "file_name": "metrics.tsv",
                "delimiter": "auto",
                "infer_types": False,
                "text": "run_id\tpolicy\tscore\n1\tbaseline\t0.84\n2\tguarded\t0.91\n",
            },
            {
                "name": "semicolon",
                "file_name": "items.txt",
                "delimiter": "auto",
                "infer_types": True,
                "text": "k;v;big\n0;1e2;9007199254740993\n-0;007;42\n",
            },
        ]
        expected = []
        for case in cases:
            table = inspect_table(case["text"], delimiter=case["delimiter"], infer_types=case["infer_types"])
            self.assertTrue(table["valid"], table["issues"])
            records = to_json_records(table, infer_types=case["infer_types"])
            json_text = format_json_records(records)
            digest = compute_sha256_hex(json_text)
            self.assertEqual(digest, hashlib.sha256(json_text.encode("utf-8")).hexdigest())
            expected.append(
                {
                    **case,
                    "delimiter_detected": table["delimiter"],
                    "records": records,
                    "json_text": json_text,
                    "sha256": digest,
                    "csv_meta": build_csv_metadata(table, case["file_name"]),
                    "json_meta": build_json_metadata(records, case["file_name"], checksum_hex=digest),
                    "normalized_csv": serialize_delimited(table["headers"], table["rows"], ","),
                }
            )

        node_script = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const tx = require('./labs/transform.js');
const cases = JSON.parse(fs.readFileSync(0, 'utf8'));
for (const c of cases) {
  const table = tx.inspectTable(c.text, { delimiter: c.delimiter, inferTypes: c.infer_types });
  assert.equal(table.valid, true, c.name + ': ' + table.issues.join('; '));
  assert.equal(table.delimiter, c.delimiter_detected, c.name + ' delimiter');
  const records = tx.toJsonRecords(table, { inferTypes: c.infer_types });
  assert.deepEqual(records, c.records, c.name + ' records');
  const jsonText = JSON.stringify(records, null, 2) + '\n';
  assert.equal(jsonText, c.json_text, c.name + ' json formatting');
  const digest = tx.computeSha256Hex(jsonText);
  assert.equal(digest, c.sha256, c.name + ' sha256');
  assert.deepEqual(tx.buildCsvMetadata(table, c.file_name), c.csv_meta, c.name + ' csv_meta');
  assert.deepEqual(tx.buildJsonMetadata(records, c.file_name, digest), c.json_meta, c.name + ' json_meta');
  assert.equal(tx.serializeDelimited(table.headers, table.rows, ','), c.normalized_csv, c.name + ' csv export');
}
assert.equal(tx.computeSha256Hex(''), 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855');
"""
        result = subprocess.run(
            ["node", "-e", node_script],
            cwd=ROOT,
            input=json.dumps(expected),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_cli_emits_strict_envelopes_and_fails_closed_on_policy_or_jagged(self) -> None:
        self.assertEqual(normalize_file_name("folder/metrics.tsv", "csv"), "metrics.csv")
        self.assertEqual(normalize_file_name("folder/metrics.tsv", "json"), "metrics.json")

        with tempfile.TemporaryDirectory() as tmp:
            sample = Path(tmp) / "metrics.tsv"
            sample.write_text("id\tname\tcount\n1\tAlpha\t3\n2\tBeta\t5\n", encoding="utf-8")

            for kind in ("csv", "json"):
                proc = subprocess.run(
                    [
                        sys.executable,
                        "scripts/transform_data.py",
                        str(sample),
                        "--infer-types",
                        "--emit-envelope",
                        kind,
                    ],
                    cwd=ROOT,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(proc.returncode, 0, proc.stderr)
                envelope = json.loads(proc.stdout)
                errors, checked = validate_artifact_data(envelope, root=ROOT)
                self.assertEqual(errors, [])
                self.assertEqual(checked, ["artifact_envelope.schema.json", f"{kind}.schema.json"])
                if kind == "csv":
                    self.assertEqual(envelope["payload"]["file_name"], "metrics.csv")
                    self.assertEqual(envelope["payload"]["delimiter"], "\t")
                else:
                    self.assertEqual(envelope["payload"]["record_count"], 2)

            check_proc = subprocess.run(
                [sys.executable, "scripts/transform_data.py", "-", "--check-only", "--infer-types"],
                cwd=ROOT,
                input="a,b\n1,true\n",
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(check_proc.returncode, 0, check_proc.stderr)
            summary = json.loads(check_proc.stdout)
            self.assertEqual(summary["status"], "pass")
            self.assertEqual(summary["row_count"], 1)

            bad_term = "est" + "imator"
            policy_proc = subprocess.run(
                [sys.executable, "scripts/transform_data.py", "-", "--check-only"],
                cwd=ROOT,
                input=f"id,role\n1,{bad_term}\n",
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(policy_proc.returncode, 1)
            self.assertIn("Policy violation", policy_proc.stderr)

            jagged_proc = subprocess.run(
                [sys.executable, "scripts/transform_data.py", "-", "--to", "json"],
                cwd=ROOT,
                input="a,b\n1\n",
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(jagged_proc.returncode, 1)
            self.assertIn("expected 2", jagged_proc.stderr)

        table = inspect_table("id,val\n1,ok\n")
        env = build_envelope("csv", build_csv_metadata(table, "ok.csv"))
        self.assertEqual(env["skill_id"], "SKILL_DATA_CSV")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(transform_main([str(ROOT / "nonexistent-file.csv")]), 1)


class TransformLabUiAndAccessibilityTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node is required for lab helper tests")
    def test_lab_js_guards_missing_contracts_and_supports_copy_fallback(self) -> None:
        script = r"""
const assert = require('node:assert/strict');
const status = { textContent: '' };
const appended = [];
let copied = false;
global.window = { labContracts: { version: '4.0.0', registry: { skills: [{ skill_id: 'SKILL_DATA_JSON', artifact_types: ['json'], qa_gate_id: 'QA_GATE_SCHEMA_COMPLIANCE' }] } } };
global.document = {
  body: { append(node) { appended.push(node); } },
  getElementById: () => status,
  createElement: () => ({
    style: {},
    setAttribute() {},
    select() {},
    remove() {},
    click() {}
  }),
  execCommand(cmd) { assert.equal(cmd, 'copy'); copied = true; return true; },
  addEventListener() {}
};
global.setTimeout = () => {};
delete global.Contracts;
require('./labs/lab.js');
window.Lab.exportArtifact({ artifact_type: 'json' });
assert.equal(status.textContent, 'Export blocked. Contract validator unavailable.');
(async () => {
  const ok = await window.Lab.copyText('hello', 'JSON');
  assert.equal(ok, true);
  assert.equal(copied, true);
  assert.equal(status.textContent, 'JSON copied to clipboard.');
  assert.equal(appended.length, 1);
})();
"""
        proc = subprocess.run(["node", "-e", script], cwd=ROOT, capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_transform_html_css_atlas_and_evidence_accessibility_and_policy(self) -> None:
        html = (ROOT / "labs/transform.html").read_text(encoding="utf-8")
        css = (ROOT / "labs/transform.css").read_text(encoding="utf-8")
        js = (ROOT / "labs/transform.js").read_text(encoding="utf-8")
        atlas_css = (ROOT / "assets/atlas.css").read_text(encoding="utf-8")
        evidence_css = (ROOT / "labs/evidence.css").read_text(encoding="utf-8")

        for token in (
            'class="skip-link"',
            "<header",
            '<main id="main"',
            "<footer",
            '<nav class="row" aria-label="Skill tools">',
            'aria-live="polite"',
            'meta name="description"',
            'meta name="theme-color"',
            'property="og:title"',
            'href="../index.html#skill-explorer/SKILL_DATA_CSV"',
            'href="../index.html#skill-explorer/SKILL_DATA_JSON"',
        ):
            self.assertIn(token, html)

        self.assertIn("@media (forced-colors: active)", css)
        self.assertIn("@media print", css)
        self.assertIn("aria-invalid", css)
        self.assertIn("@media (prefers-reduced-motion: reduce)", atlas_css)
        self.assertIn("@media print", atlas_css)
        self.assertIn("@media (forced-colors: active)", evidence_css)
        self.assertIn("@media print", evidence_css)

        for label, content in (("transform.html", html), ("transform.css", css), ("transform.js", js)):
            lower = content.lower()
            for term in FORBIDDEN_TERMS:
                self.assertNotIn(term, lower, f"{label}: forbidden term {term}")
            self.assertNotIn("mikethe" + "esti" + "mator", lower, label)
            self.assertNotIn("github.com/", lower, label)

        index_html = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('href="labs/transform.html"', index_html)
        self.assertIn('data-art="transform"', index_html)
        self.assertIsNotNone(re.search(r"<h2>Project library <span>9</span></h2>", index_html))
