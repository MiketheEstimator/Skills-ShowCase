"""Deterministic unit tests for the archived Swarmite EXP-001 Python research engines."""
from __future__ import annotations

import importlib.util
import json
import math
import random
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXP001 = ROOT / "experiments" / "swarmite-exp001"


def _load_module(filename: str):
    path = EXP001 / filename
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


class Exp001ResearchEngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.v2 = _load_module("run_experiment_v2.py")
        cls.v7 = _load_module("ensemble_planner_v7.py")
        cls.v8 = _load_module("model_aware_controller_v8.py")

    def test_v2_primitives_determinism_and_episode_bounds(self) -> None:
        self.assertAlmostEqual(self.v2.entropy(0.5), 1.0, places=6)
        self.assertLess(self.v2.entropy(0.01), 0.1)
        self.assertAlmostEqual(self.v2.sigmoid(0.0), 0.5, places=8)
        self.assertGreater(self.v2.sigmoid(2.0), 0.8)

        w1 = self.v2.make_world(seed=42, n=7)
        w2 = self.v2.make_world(seed=42, n=7)
        self.assertEqual(w1, w2)
        for i, j in w1:
            self.assertLess(i, j)

        ep = self.v2.run_episode(seed=17, n=6, budget=8, role_selector=self.v2.fixed("novel"))
        self.assertGreaterEqual(ep["accuracy"], 0.0)
        self.assertLessEqual(ep["accuracy"], 1.0)
        self.assertGreaterEqual(ep["efficiency"], 0.0)
        self.assertGreaterEqual(ep["steps"], 1)
        self.assertLessEqual(ep["steps"], 8)
        self.assertEqual(len(ep["role_rewards"]), ep["steps"])

        best, means, stats, rows = self.v2.train_bandit(seeds=[1, 2, 3], n=6, budget=5)
        self.assertIn(best, self.v2.ROLES)
        self.assertEqual(set(means.keys()), set(self.v2.ROLES))
        self.assertEqual(len(rows), 3)
        self.assertEqual(sum(v["n"] for v in stats.values()), sum(r["steps"] for r in rows))

    def test_v7_bayesian_update_metrics_and_transfer_worlds(self) -> None:
        truth, costs = self.v7.make_world(seed=101, n=6, transfer=False)
        truth_t, costs_t = self.v7.make_world(seed=101, n=6, transfer=True)
        self.assertEqual(len(costs), 6)
        self.assertEqual(len(costs_t), 6)
        self.assertEqual(costs, [1 + 0.08 * i for i in range(6)])
        self.assertTrue(all(c >= 0.7 for c in costs_t))

        beliefs = {(i, j): 0.5 for i in range(6) for j in range(i + 1, 6)}
        mw = {m: 1.0 / len(self.v7.MODELS) for m in self.v7.MODELS}
        obs = self.v7.observe(truth, node=0, n=6, rng=random.Random(7), transfer=False)
        new_beliefs, new_mw = self.v7.bayes_update(dict(beliefs), dict(mw), obs)
        self.assertAlmostEqual(sum(new_mw.values()), 1.0, places=9)
        self.assertTrue(all(0.0 <= p <= 1.0 for p in new_beliefs.values()))
        self.assertTrue(all(0.0 <= w <= 1.0 for w in new_mw.values()))
        self.assertGreaterEqual(self.v7.js_model_entropy(new_mw), 0.0)
        self.assertLessEqual(self.v7.js_model_entropy(new_mw), math.log2(len(self.v7.MODELS)) + 1e-9)

        # Perfect beliefs yield exact F1=1, accuracy=1, brier=0.
        perfect = {e: (1.0 if e in truth_t else 0.0) for e in beliefs}
        mm = self.v7.metrics(truth_t, perfect)
        self.assertAlmostEqual(mm["accuracy"], 1.0, places=9)
        self.assertAlmostEqual(mm["brier"], 0.0, places=9)
        if truth_t:
            self.assertAlmostEqual(mm["f1"], 1.0, places=9)

        out = self.v7.run(seed=19, n=6, budget=8, policy="robust", transfer=True)
        self.assertAlmostEqual(sum(out["model_weights"].values()), 1.0, places=9)
        self.assertGreaterEqual(out["steps"], 1)
        self.assertLessEqual(out["steps"], 8)
        self.assertGreaterEqual(out["brier"], 0.0)
        self.assertLessEqual(out["brier"], 1.0)

    def test_v8_controller_runs_cleanly_and_tracks_switches(self) -> None:
        out_orig = self.v8.run(seed=23, n=6, budget=8, transfer=False)
        out_xfer = self.v8.run(seed=23, n=6, budget=10, transfer=True, noisy_threshold=0.5, coverage_threshold=0.4)
        for out, max_steps in ((out_orig, 8), (out_xfer, 10)):
            self.assertGreaterEqual(out["steps"], 1)
            self.assertLessEqual(out["steps"], max_steps)
            self.assertGreaterEqual(out["switches"], 0)
            self.assertGreaterEqual(out["final_noisy_mass"], 0.0)
            self.assertLessEqual(out["final_noisy_mass"], 1.0 + 1e-9)
            self.assertGreaterEqual(out["accuracy"], 0.0)
            self.assertLessEqual(out["accuracy"], 1.0)

    def test_archived_results_json_invariants(self) -> None:
        v2_res = json.loads((EXP001 / "pilot_results_v2.json").read_text(encoding="utf-8"))
        self.assertIn(v2_res["meta_train"]["selected_role"], self.v2.ROLES)
        for row in v2_res["held_out"].values():
            self.assertGreaterEqual(row["accuracy"], 0.0)
            self.assertLessEqual(row["accuracy"], 1.0)

        v7_res = json.loads((EXP001 / "ensemble_planner_v7_results.json").read_text(encoding="utf-8"))
        for regime in ("original", "transfer"):
            for pol in ("info", "novel", "robust"):
                row = v7_res[regime][pol]
                self.assertGreaterEqual(row["f1"], 0.0)
                self.assertLessEqual(row["f1"], 1.0)
                self.assertGreaterEqual(row["brier"], 0.0)
                self.assertLessEqual(row["brier"], 1.0)

        v8_res = json.loads((EXP001 / "model_aware_controller_v8_results.json").read_text(encoding="utf-8"))
        self.assertEqual(v8_res["selected"]["noisy_threshold"], 0.75)
        self.assertEqual(v8_res["selected"]["coverage_threshold"], 0.90)
        for regime in ("original", "transfer"):
            self.assertIn("model_aware", v8_res["test"][regime])


if __name__ == "__main__":
    unittest.main()
