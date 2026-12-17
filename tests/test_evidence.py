"""Exercise the evidence demo's state transitions and artifact contract."""

import json
from pathlib import Path
import shutil
import subprocess
import unittest

from scripts.validate_artifact import load_json_file, validate_instance

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = load_json_file(ROOT / "schemas" / "evidence_review.schema.json")


@unittest.skipUnless(shutil.which("node"), "node is required to exercise the browser model")
class EvidenceReviewTests(unittest.TestCase):
    def run_ledger(self, steps):
        script = """
            const assert = require('node:assert/strict');
            const Ledger = require('./labs/evidence.js');
            const review = new Ledger();
        """ + steps + """
            console.log(JSON.stringify(review.artifact()));
        """
        result = subprocess.run(
            ["node", "-e", script], cwd=ROOT, capture_output=True, text=True, check=False
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_revision_preserves_stale_excerpt_and_revokes_approval(self):
        payload = self.run_ledger("""
            assert.equal(review.artifact(), null);
            review.approve();
            assert.equal(review.artifact(), null);
            review.check();
            assert.equal(review.artifact(), null);
            review.approve();
            const original = review.artifact();
            assert.equal(original.source.revision, 'A');
            assert.deepEqual(original.tasks.map(t => t.quantity), [320, 13]);
            review.revise();
            assert.equal(review.artifact(), null);
            assert.equal(review.draft.quote, original.source.quote);
            review.check();
            review.approve();
            assert.equal(review.artifact(), null);
            review.restage();
            review.check();
            assert.equal(review.artifact(), null);
            review.approve();
        """)
        self.assertEqual(validate_instance(payload, SCHEMA), [])
        self.assertEqual(payload["source"]["revision"], "B")
        self.assertEqual(payload["claim"]["quantity"], 60)
        self.assertEqual([t["quantity"] for t in payload["tasks"]], [240, 10])
        self.assertEqual([t["depends_on"] for t in payload["tasks"]], ["claim", "tickets"])
        self.assertEqual(
            [event["event"] for event in payload["history"]],
            ["issued", "matched", "approved", "issued", "mismatch", "restaged", "matched", "approved"],
        )

    def test_any_edit_requires_new_check_and_review(self):
        payload = self.run_ledger("""
            const original = review.draft;
            for (const field of [
                {quote: original.quote + ' '}, {locator: '2.1'}, {limit: 79}, {limit: NaN}
            ]) {
                review.restage();
                review.check();
                review.approve();
                assert.ok(review.ready);
                review.update({...original, ...field});
                assert.equal(review.artifact(), null);
                review.check();
                review.approve();
                assert.equal(review.artifact(), null);
                review.update(original);
                review.approve();
                assert.equal(review.artifact(), null);
            }
            review.check();
            review.approve();
            review.reopen();
            assert.equal(review.artifact(), null);
            review.check();
            review.approve();
        """)
        self.assertEqual(validate_instance(payload, SCHEMA), [])
        for gate in ("human_approved", "exact_match"):
            self.assertTrue(validate_instance({**payload, gate: False}, SCHEMA))
        payload["tasks"][0]["quantity"] = 0
        self.assertTrue(validate_instance(payload, SCHEMA))
