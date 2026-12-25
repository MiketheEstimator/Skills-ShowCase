"""Regression coverage for the offline data and browser-specific contract checks."""
import json
from pathlib import Path
import shutil
import subprocess
import unittest

from scripts.route_intent import _requested_output, load_skillpack_context
from scripts.sync_showcase import LABS, snapshots
from scripts.validate_artifact import validate_artifact_data

ROOT = Path(__file__).resolve().parents[1]


class ShowcaseTests(unittest.TestCase):
    def test_offline_bundles_and_pages_match_registry(self):
        for path, expected in snapshots():
            self.assertEqual(path.read_text(encoding="utf-8"), expected, path.name)
        index = (ROOT / "index.html").read_text(encoding="utf-8")
        for key, name in LABS.items():
            self.assertIn(f'href="labs/{name}.html"', index)
            for suffix in ("html", "js", "css"):
                self.assertTrue((ROOT / "labs" / f"{name}.{suffix}").is_file(), key)

    @unittest.skipUnless(shutil.which("node"), "Node is required for browser contracts")
    def test_exports_round_trip_and_reject_mutations(self):
        # Use the models and the real download handler. Only URL creation and the DOM are mocked.
        source = r"""
const assert = require('node:assert/strict');
const Ledger = require('./labs/evidence.js');
const {examples,compile} = require('./labs/spec.js');
const {simulate,payload} = require('./labs/terrain.js');
const tx = require('./labs/transform.js');
global.window = {};
global.Contracts = require('./assets/contracts.js');
require('./labs/snapshot.js');
const status = {};
let blob;
global.document = {getElementById:()=>status, createElement:()=>({click(){}})};
global.setTimeout = ()=>{};
URL.createObjectURL = b => {blob=b; return 'download'};
require('./labs/lab.js');
const ledger = new Ledger();
ledger.check(); ledger.approve();
const run = speed => simulate({speed,smoothing:500,relief:100});
const sample = tx.SAMPLES[0];
const table = tx.inspectTable(sample.text, {delimiter: sample.delimiter, inferTypes: sample.inferTypes});
const records = tx.toJsonRecords(table, {inferTypes: sample.inferTypes});
(async () => {
  const exports = [];
  const candidates = [
    ledger.artifact(),
    compile(examples[0]).payload,
    payload(run(210),run(260)),
    tx.buildCsvMetadata(table, sample.fileName),
    tx.buildJsonMetadata(records, sample.fileName)
  ];
  for (const v of candidates) {
    blob=null;
    window.Lab.exportArtifact(v);
    assert(blob,status.textContent);
    const doc = JSON.parse(await blob.text());
    exports.push(doc);
    const validate = value => Contracts.validate(value,window.labContracts);
    assert.deepEqual(validate(doc),[]);
    for (const value of [null, 5, {}, [], {...doc,validation:null}, {...doc,validation:{qa_gates_checked:4}}]) {
      assert(validate(value).length);
    }
    const broken = {...doc,trace:17,validation:{...doc.validation,notes:42},payload:{...v,extra:1}};
    const failures = validate(broken).join(' ');
    for (const key of ['trace','validation.notes','payload']) assert(failures.includes(key), failures);
    for (const trace of [17,{model:42},{typo:'x'},{created_at:'2026-02-29T12:20:00Z'}]) {
      assert(validate({...doc,trace}).length);
    }
    for (const notes of [42,'text',[1],{}]) {
      assert(validate({...doc,validation:{...doc.validation,notes}}).length);
    }
    const wrongType = doc.artifact_type === 'csv' ? 'json' : 'csv';
    for (const changes of [{payload:{}},{skill_id:'UNKNOWN'},{artifact_type:wrongType},
      {payload:{...v,extra:1}},{payload:{...v,artifact_type:'unknown'}},
      {validation:{...doc.validation,qa_gates_checked:[]}}]) {
      assert(validate({...doc,...changes}).length);
    }
    blob=null;
    window.Lab.exportArtifact({...v,schema_version:'bad'});
    assert.equal(blob,null);
  }
  console.log(JSON.stringify(exports));
})().catch(err=>{console.error(err);process.exit(1)});
"""
        result = subprocess.run(["node", "-e", source], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        docs = json.loads(result.stdout)
        self.assertEqual({doc["artifact_type"] for doc in docs}, set(LABS))
        for doc in docs:
            errors, checked = validate_artifact_data(doc)
            self.assertEqual(errors, [])
            self.assertEqual(len(checked), 2)

    @unittest.skipUnless(shutil.which("node"), "Node is required for browser contracts")
    def test_python_and_browser_validator_integer_parity(self):
        cases = [
            ("12", True),
            ("12.0", True),
            ("1e2", True),
            ("0.0", True),
            ("12.5", False),
            ("-1.0", False),
            ("true", False),
            ("false", False),
            ('"12"', False),
        ]
        raw_envelopes = []
        for raw_num, should_pass in cases:
            raw = (
                '{"skill_id":"SKILL_DATA_JSON","artifact_type":"json","payload":{'
                '"artifact_type":"json","schema_version":"1.0.0","file_name":"export.json",'
                f'"mime_type":"application/json","record_count":{raw_num},"strict_contract":true}},'
                '"validation":{"qa_gates_checked":["QA_GATE_SCHEMA_COMPLIANCE"],"status":"pass"}}'
            )
            errors, checked = validate_artifact_data(json.loads(raw))
            self.assertEqual(checked, ["artifact_envelope.schema.json", "json.schema.json"])
            self.assertEqual(not errors, should_pass, f"Python mismatch for {raw_num}: {errors}")
            raw_envelopes.append({"raw_num": raw_num, "should_pass": should_pass, "raw": raw})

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
  const errs = Contracts.validate(JSON.parse(item.raw), snap);
  assert.equal(errs.length === 0, item.should_pass, `Browser mismatch for ${item.raw_num}: ${errs}`);
}
"""
        result = subprocess.run(
            ["node", "-e", node_script],
            cwd=ROOT,
            input=json.dumps(raw_envelopes),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    @unittest.skipUnless(shutil.which("node"), "Node is required for browser contracts")
    def test_python_and_browser_router_destination_parity(self):
        ctx = load_skillpack_context(ROOT)
        supported = sorted({out for node in ctx["router"]["routing_table"] for out in node["output_types"]})
        prompts = [
            "Convert CSV to JSON to use in Python",
            "Convert a PDF to Markdown as a document",
            "I want to convert CSV to JSON to use in Python",
            "Export JSON from CSV to use in Python",
            "Convert from CSV to JSON to use in Python",
            "CSV -> JSON to use in Python",
            "PDF to Markdown as a document",
            "Convert CSV to Parquet to use in Python",
            "Convert CSV to JSON or XLSX to use in Python",
            "Convert CSV to JSON and PDF",
            "Export JSON as a PDF",
            "Convert HTML to JSON",
            "Convert XML and HTML into a packaged zip bundle",
            "Checkpoint session state and correction loop",
            "Review project notes and suggest next steps",
        ]
        py_expected = {}
        for prompt in prompts:
            target, ambiguous = _requested_output(prompt.lower(), supported)
            py_expected[prompt] = None if ambiguous else (target or "")

        html = (ROOT / "index.html").read_text(encoding="utf-8")
        js = html.split("<script>")[1].split("</script>")[0]
        fn_code = js[js.index("function normalizeTokens"):js.index("function renderTelemetry")]
        node_script = (
            fn_code
            + """
const assert = require('node:assert/strict');
const fs = require('node:fs');
const { router, aliases } = JSON.parse(
  fs.readFileSync('index.html', 'utf8')
    .split('<script id="showcase-fallback" type="application/json">')[1]
    .split('</script>')[0]
);
const expected = JSON.parse(fs.readFileSync(0, 'utf8'));
for (const [prompt, pyVal] of Object.entries(expected)) {
  const jsVal = destination(prompt.toLowerCase(), router.routing_table, aliases);
  assert.equal(jsVal, pyVal, `Parity mismatch for "${prompt}": js=${JSON.stringify(jsVal)} vs py=${JSON.stringify(pyVal)}`);
}
"""
        )
        result = subprocess.run(
            ["node", "-e", node_script],
            cwd=ROOT,
            input=json.dumps(py_expected),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

