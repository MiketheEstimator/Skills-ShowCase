"""Exercise the compiler used by the interactive specification lab."""

import json
from pathlib import Path
import shutil
import subprocess
import unittest

from scripts.validate_artifact import load_json_file, validate_instance

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = load_json_file(ROOT / "schemas" / "specification.schema.json")


@unittest.skipUnless(shutil.which("node"), "node is required to run the compiler")
class SpecificationTests(unittest.TestCase):
    def compile_examples(self, script):
        setup = """
          const assert = require('node:assert/strict');
          const { examples, compile, markdown } = require('./labs/spec.js');
          const [trail, studio, conflict] = examples;
        """
        result = subprocess.run(
            ["node", "-e", setup + script], cwd=ROOT, capture_output=True, text=True
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_delivery_storage_and_access_combinations(self):
        payloads = self.compile_examples("""
          const valid = [];
          for (const {architecture} of [trail, studio]) {
            for (const {storage} of [trail, studio]) {
              for (const {identity} of [trail, studio]) {
                const state = compile({...trail, architecture, storage, identity});
                const count = architecture === trail.architecture
                    ? Number(storage === studio.storage) + Number(identity === studio.identity)
                    : 0;
                assert.equal(state.conflicts.length, count);
                assert.equal(state.ready, count === 0);
                if (state.ready) valid.push(state.payload);
              }
            }
          }
          console.log(JSON.stringify(valid));
        """)
        self.assertEqual(len(payloads), 5)
        for payload in payloads:
            self.assertEqual(validate_instance(payload, SCHEMA), [])
            self.assertIn("250,000 bytes", payload["acceptance_criteria"][-1])
            self.assertEqual("PostgreSQL" in payload["stack"], payload["storage"] == "Live database")
            self.assertEqual("OpenID Connect" in payload["stack"], payload["identity"] == "Online SSO")

    def test_conflict_targeted_fix_and_strict_contract(self):
        payload = self.compile_examples("""
          const blocked = compile(conflict);
          assert.equal(blocked.ready, false);
          const {field, value} = blocked.conflicts[0];
          const fixed = compile({...conflict, [field]: value});
          assert.equal(fixed.ready, true);
          assert.equal(fixed.payload.storage, trail.storage);
          assert.equal(fixed.payload.objective, conflict.objective);
          console.log(JSON.stringify(fixed.payload));
        """)
        self.assertEqual(validate_instance(payload, SCHEMA), [])
        for change in (
            {"extra": "unchecked"}, {"title": " "}, {"max_bundle_kb": 0},
            {"storage": "other"}, {"acceptance_criteria": ["just one"]},
        ):
            self.assertTrue(validate_instance({**payload, **change}, SCHEMA))

    def test_block_incomplete_brief_and_keep_markdown_literal(self):
        output = self.compile_examples(r"""
          for (const key of ['title', 'objective', 'exclusion', 'check']) {
            assert.equal(compile({...trail, [key]: '  '}).ready, false);
          }
          for (const max_bundle_kb of ['', 0, -1, '1.5', 100001]) {
            assert.equal(compile({...trail, max_bundle_kb}).ready, false);
          }
          const result = compile({...trail, title: 'Field *guide*', max_bundle_kb: '125',
            objective: 'Compare <species>\n# Record habitat.'});
          assert.equal(result.ready, true);
          console.log(JSON.stringify(markdown(result.payload)));
        """)
        self.assertIn(r"# Field \*guide\*", output)
        self.assertIn(r"Compare \<species\> \# Record habitat.", output)
        self.assertIn("125,000 bytes", output)
        self.assertEqual(output.count("- [ ] "), 5)
