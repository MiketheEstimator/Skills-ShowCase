"""Regression coverage for the offline data and browser-specific contract checks."""
import json
from pathlib import Path
import shutil
import subprocess
import unittest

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
(async () => {
  const exports = [];
  for (const v of [ledger.artifact(), compile(examples[0]).payload, payload(run(210),run(260))]) {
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
    for (const changes of [{payload:{}},{skill_id:'UNKNOWN'},{artifact_type:'csv'},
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
