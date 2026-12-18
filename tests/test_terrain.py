"""Model invariants and public export contracts for Rail–Terrain Studio."""
import csv
import io
import json
import shutil
import subprocess
import unittest
from pathlib import Path

from scripts.validate_artifact import validate_artifact_data


ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("node"), "Node is required for the browser model")
class TerrainModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        script = """
          const {simulate, payload, csv} = require('./labs/terrain.js');
          const run = (speed = 240, smoothing = 500, relief = 100) =>
            simulate({speed, smoothing, relief});
          const current = run(), baseline = run(240, 150);
          const summarize = ({samples, ...output}) => output;
          console.log(JSON.stringify({
            data: payload(current, baseline), csv: csv(current, baseline),
            normal: summarize(current), slower: summarize(run(120)),
            straight: summarize(run(240, 500, 0)), unsmoothed: summarize(run(240, 0)),
            same: payload(current, run()).scenarios
          }));
        """
        result = subprocess.run(
            ["node", "-e", script], cwd=ROOT, check=True, capture_output=True, text=True
        )
        cls.model = json.loads(result.stdout)

    def test_speed_changes_acceleration_only(self):
        fast, slow = self.model["normal"], self.model["slower"]
        self.assertGreater(fast["peakAcceleration"], 0)
        self.assertAlmostEqual(fast["peakAcceleration"], 4 * slow["peakAcceleration"])
        for key in ["peakGrade", "cut", "fill", "earthwork"]:
            self.assertEqual(fast[key], slow[key])

    def test_straight_ramp_and_zero_smoothing(self):
        straight = self.model["straight"]
        self.assertEqual(straight["peakAcceleration"], 0)
        self.assertEqual(straight["earthwork"], 0)
        self.assertAlmostEqual(straight["peakGrade"], 100 * 40 / 12000)
        unsmoothed = self.model["unsmoothed"]
        self.assertEqual(unsmoothed["earthwork"], 0)
        self.assertGreater(unsmoothed["peakGrade"], self.model["normal"]["peakGrade"])

    def test_deterministic_replay_and_strict_contract(self):
        a, b = self.model["same"]
        self.assertEqual(a["outputs"], b["outputs"])
        data = self.model["data"]
        errors, checked = validate_artifact_data(data)
        self.assertEqual(errors, [])
        self.assertEqual(checked, ["scenario_model.schema.json"])
        self.assertTrue(validate_artifact_data(dict(data, scenarios=[a]))[0])
        broken = dict(a, outputs=[{"name": "speed", "value": 2}])
        errors, _ = validate_artifact_data(dict(data, scenarios=[a, broken]))
        self.assertTrue(any("unit" in error for error in errors))

    def test_exported_samples_reproduce_summary(self):
        records = list(csv.DictReader(io.StringIO(self.model["csv"])))
        self.assertEqual(len(records), 962)
        for run in self.model["data"]["scenarios"]:
            rows = [r for r in records if r["scenario"] == run["label"]]
            self.assertEqual([int(r["distance_m"]) for r in rows], list(range(0, 12001, 25)))
            for field in ["track_m", "ground_m"]:
                self.assertEqual(float(rows[0][field]), 100)
                self.assertEqual(float(rows[-1][field]), 140)
            quantities = {q["name"]: q["value"] for q in run["outputs"]}
            offsets = [float(r["track_m"]) - float(r["ground_m"]) for r in rows]
            # The prescribed endpoints have zero depth. Allow for CSV rounding.
            for field, sign in [("cut", -1), ("fill", 1), ("earthwork", 0)]:
                depths = (max(sign * d, 0) if sign else abs(d) for d in offsets)
                self.assertAlmostEqual(quantities[field], 10 * 25 * sum(depths), delta=0.13)
            self.assertEqual(quantities["peakGrade"], max(abs(float(r["grade_pct"])) for r in rows))
            self.assertEqual(
                quantities["peakAcceleration"],
                max(abs(float(r["vertical_acceleration_m_s2"])) for r in rows),
            )


if __name__ == "__main__":
    unittest.main()
