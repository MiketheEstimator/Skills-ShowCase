"""Automated tests for SKILL_DATA_SQL contracts, SQL Contract Studio, EXP-002 polish, and showcase.js UX."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import route_intent  # noqa: E402
import validate_artifact as va  # noqa: E402
import validate_integrity as vi  # noqa: E402


def _luminance(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    channels = []
    for i in (0, 2, 4):
        v = int(h[i : i + 2], 16) / 255.0
        channels.append(v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def _contrast_ratio(fg: str, bg: str) -> float:
    lighter, darker = sorted((_luminance(fg), _luminance(bg)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


class _LandmarkParser(HTMLParser):
    VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}

    def __init__(self) -> None:
        super().__init__()
        self.tags: list[str] = []
        self.stack: list[str] = []
        self.balance_errors: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags.append(tag)
        if tag not in self.VOID_TAGS:
            self.stack.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag in self.VOID_TAGS:
            return
        if not self.stack or self.stack[-1] != tag:
            self.balance_errors.append(f"Mismatched </{tag}>; stack={self.stack[-3:]}")
        else:
            self.stack.pop()


class DatabaseSkillAndSchemaTests(unittest.TestCase):
    def test_database_schema_contract_and_policy_clean(self) -> None:
        schema_path = ROOT / "schemas" / "database.schema.json"
        raw = schema_path.read_text(encoding="utf-8")
        lowered = raw.lower()
        for term in vi.FORBIDDEN_TERMS:
            self.assertNotIn(term, lowered)
        self.assertNotIn("mikethe" + "esti" + "mator", lowered)
        self.assertNotIn("github.com/", lowered)

        schema = json.loads(raw)
        self.assertEqual(schema.get("$schema"), "https://json-schema.org/draft/2020-12/schema")
        self.assertEqual(schema.get("type"), "object")
        self.assertIs(schema.get("additionalProperties"), False)

        valid_sqlite = {
            "artifact_type": "sqlite",
            "schema_version": "1.0.0",
            "file_name": "artifact_catalog.sqlite",
            "mime_type": "application/vnd.sqlite3",
            "dialect": "sqlite",
            "table_count": 3,
            "foreign_keys_enabled": True,
            "parameterized_queries_only": True,
            "integrity_check_passed": True,
            "wal_mode": True,
            "migration_transactional": True,
            "indexes_verified": True,
            "seed_row_count": 4,
            "checksum_sha256": "a" * 64,
        }
        errors, checked = va.validate_artifact_data(valid_sqlite, strict_registry=True)
        self.assertEqual(errors, [])
        self.assertEqual(checked, ["database.schema.json"])

        valid_sql_envelope = {
            "skill_id": "SKILL_DATA_SQL",
            "artifact_type": "sql",
            "payload": dict(
                valid_sqlite,
                artifact_type="sql",
                file_name="schema.sql",
                mime_type="application/sql",
                dialect="postgresql",
            ),
            "validation": {
                "qa_gates_checked": ["QA_GATE_DATABASE_INTEGRITY"],
                "status": "pass",
            },
            "trace": {
                "created_at": "2026-12-25T06:00:00Z",
                "manifest_version": "4.0.0",
            },
        }
        env_errors, env_checked = va.validate_artifact_data(valid_sql_envelope, strict_registry=True)
        self.assertEqual(env_errors, [])
        self.assertEqual(env_checked, ["artifact_envelope.schema.json", "database.schema.json"])

        # Negative cases: disabled FK, bad extension, negative table_count, unknown field
        bad_payload = dict(
            valid_sqlite,
            file_name="bad.txt",
            table_count=0,
            foreign_keys_enabled=False,
            extra="disallowed",
        )
        bad_errors, _ = va.validate_artifact_data(bad_payload)
        joined = " ".join(bad_errors)
        self.assertIn("file_name", joined)
        self.assertIn("table_count", joined)
        self.assertIn("foreign_keys_enabled", joined)
        self.assertIn("extra", joined)

    def test_sql_routing_and_parquet_fallback_preserved(self) -> None:
        sql_route = route_intent.route_intent("Export a relational SQL migration script")
        self.assertEqual(sql_route["status"], "routed")
        self.assertEqual(sql_route["route"]["node"], "TABULAR_AND_SERIALIZED_DATA")
        self.assertEqual(sql_route["selected_skill"]["skill_id"], "SKILL_DATA_SQL")
        self.assertEqual(sql_route["selected_output_type"], "sql")
        self.assertEqual(sql_route["schema_ref"], "./schemas/database.schema.json")
        self.assertEqual(sql_route["qa_gate"]["qa_gate_id"], "QA_GATE_DATABASE_INTEGRITY")
        self.assertEqual(sql_route["skill_sheet"]["sheet_id"], "SKILL_SHEET_DATA_SQL")

        sqlite_route = route_intent.route_intent("Build an offline SQLite database")
        self.assertEqual(sqlite_route["status"], "routed")
        self.assertEqual(sqlite_route["selected_skill"]["skill_id"], "SKILL_DATA_SQL")
        self.assertEqual(sqlite_route["selected_output_type"], "sqlite")

        # Existing negative case stays intact
        parquet_route = route_intent.route_intent("Convert CSV to Parquet to use in Python")
        self.assertEqual(parquet_route["status"], "clarification_required")


@unittest.skipUnless(shutil.which("node"), "Node is required for database lab JS tests")
class DatabaseLabParityTests(unittest.TestCase):
    def test_fallback_bundle_matches_canonical_files_exactly(self) -> None:
        node_script = """
const DatabaseLab = require('./labs/database.js');
console.log(JSON.stringify(DatabaseLab.FALLBACK_BUNDLE));
"""
        proc = subprocess.run(["node", "-e", node_script], cwd=ROOT, capture_output=True, text=True, check=True)
        bundle = json.loads(proc.stdout)

        manifest = json.loads((ROOT / "skillpack_manifest.json").read_text(encoding="utf-8"))
        registry = json.loads((ROOT / "skill_registry.json").read_text(encoding="utf-8"))
        qa_gates = json.loads((ROOT / "ontology/qa_gates.json").read_text(encoding="utf-8"))
        env_schema = json.loads((ROOT / "schemas/artifact_envelope.schema.json").read_text(encoding="utf-8"))
        db_schema = json.loads((ROOT / "schemas/database.schema.json").read_text(encoding="utf-8"))

        skill_entry = next(s for s in registry["skills"] if s["skill_id"] == "SKILL_DATA_SQL")
        self.assertEqual(bundle["version"], manifest["version"])
        self.assertEqual(bundle["registry"]["skills"], [skill_entry])
        self.assertEqual(
            bundle["qa_gates"]["qa_checks"]["QA_GATE_DATABASE_INTEGRITY"],
            qa_gates["qa_checks"]["QA_GATE_DATABASE_INTEGRITY"],
        )
        self.assertEqual(bundle["schemas"]["artifact_envelope.schema.json"], env_schema)
        self.assertEqual(bundle["schemas"]["database.schema.json"], db_schema)

    def test_presets_pass_js_and_python_strict_validation_and_violations_block(self) -> None:
        node_script = r"""
const assert = require('node:assert/strict');
const Contracts = require('./assets/contracts.js');
const DatabaseLab = require('./labs/database.js');

const envelopes = DatabaseLab.PRESETS.map(preset => {
  const analysis = DatabaseLab.analyzeSql(preset.sql, { dialect: preset.dialect });
  assert.equal(analysis.passedRequired, true, `Preset ${preset.id} failed required checks`);
  assert.equal(analysis.indexesVerified, true, `Preset ${preset.id} has unindexed FK`);
  const payload = DatabaseLab.buildMetadataPayload(analysis, {
    fileName: preset.fileName,
    artifactType: preset.artifactType,
    dialect: preset.dialect
  });
  const env = DatabaseLab.buildEnvelope(payload, analysis, DatabaseLab.FALLBACK_BUNDLE.version);
  assert.deepEqual(Contracts.validate(env, DatabaseLab.FALLBACK_BUNDLE), []);
  return env;
});

// Negative checks: commented-out pragmas must NOT pass; destructive & interpolated SQL must fail.
const badSql = `
-- PRAGMA foreign_keys = ON;
-- BEGIN;
CREATE TABLE items (
  id INTEGER PRIMARY KEY,
  parent_id INTEGER REFERENCES parents(id)
);
DROP TABLE old_items;
SELECT * FROM items;
-- f"SELECT * FROM items WHERE id = {uid}"
`;
const bad = DatabaseLab.analyzeSql(badSql, { dialect: 'sqlite' });
const byId = Object.fromEntries(bad.checks.map(c => [c.id, c.passed]));
assert.equal(byId.foreign_keys_pragma, false);
assert.equal(byId.transaction_wrapped, false);
assert.equal(byId.no_destructive, false);
assert.equal(byId.parameterized_safe, false);
assert.equal(byId.fk_indexes, false);
assert.equal(byId.no_select_star, false);
assert.equal(bad.passedRequired, false);

const badPayload = DatabaseLab.buildMetadataPayload(bad, {
  fileName: 'bad.sql',
  artifactType: 'sql',
  dialect: 'sqlite'
});
const badEnv = DatabaseLab.buildEnvelope(badPayload, bad);
assert.equal(badEnv.validation.status, 'fail');
assert.ok(Contracts.validate(badEnv, DatabaseLab.FALLBACK_BUNDLE).length > 0);

console.log(JSON.stringify(envelopes));
"""
        proc = subprocess.run(["node", "-e", node_script], cwd=ROOT, capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        envelopes = json.loads(proc.stdout)
        self.assertEqual(len(envelopes), 3)
        for env in envelopes:
            errors, checked = va.validate_artifact_data(env, strict_registry=True)
            self.assertEqual(errors, [], f"Python rejected {env['payload']['file_name']}: {errors}")
            self.assertEqual(checked, ["artifact_envelope.schema.json", "database.schema.json"])


class AccessibilityAndPolishTests(unittest.TestCase):
    def test_database_lab_html_css_policy_and_contrast(self) -> None:
        html = (ROOT / "labs/database.html").read_text(encoding="utf-8")
        css = (ROOT / "labs/database.css").read_text(encoding="utf-8")
        js = (ROOT / "labs/database.js").read_text(encoding="utf-8")

        for label, text in (("database.html", html), ("database.css", css), ("database.js", js)):
            lowered = text.lower()
            for term in vi.FORBIDDEN_TERMS:
                self.assertNotIn(term, lowered, f"Forbidden term '{term}' in {label}")
            self.assertNotIn("mikethe" + "esti" + "mator", lowered, f"Owner handle in {label}")
            self.assertNotIn("github.com/", lowered, f"Repo URL in {label}")

        parser = _LandmarkParser()
        parser.feed(html)
        self.assertEqual(parser.balance_errors, [])
        for landmark in ("header", "main", "footer", "nav"):
            self.assertIn(landmark, parser.tags)
        self.assertEqual(parser.tags.count("h1"), 1)

        for marker in (
            'meta name="description"',
            'property="og:title"',
            'rel="icon"',
            "skip-link",
            'aria-live="polite"',
        ):
            self.assertIn(marker, html)
        self.assertIn("forced-colors", css)
        self.assertIn("@media print", css)
        self.assertNotIn("style:", js)

        # Verify shared dark-theme lab.css contrast targets stay above WCAG AA 4.5:1
        self.assertGreaterEqual(_contrast_ratio("#f3f6f8", "#0b0e12"), 4.5)
        self.assertGreaterEqual(_contrast_ratio("#a2afbe", "#13181e"), 4.5)
        self.assertGreaterEqual(_contrast_ratio("#8b98a7", "#0c1015"), 4.5)
        self.assertGreaterEqual(_contrast_ratio("#70efbd", "#13181e"), 4.5)
        self.assertGreaterEqual(_contrast_ratio("#062118", "#70efbd"), 4.5)

    def test_exp002_favicon_print_forced_colors_and_key_guards(self) -> None:
        html = (ROOT / "experiments/swarmite-exp002/index.html").read_text(encoding="utf-8")
        self.assertIn('<link rel="icon" href="../../assets/mark.svg"', html)
        self.assertIn("@media (forced-colors: active)", html)
        self.assertIn("@media print", html)
        self.assertIn("@media (prefers-reduced-motion: reduce)", html)
        self.assertIn("if (e.altKey || e.ctrlKey || e.metaKey) return;", html)
        self.assertIn("active.isContentEditable", html)
        self.assertIn("if (hasActiveFilter) resetFilters();", html)

    @unittest.skipUnless(shutil.which("node"), "Node is required for showcase.js tests")
    def test_showcase_js_trims_filter_labels_and_reports_empty_group(self) -> None:
        source = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

function makeEl(text = '', group = '') {
  const attrs = {};
  const listeners = {};
  return {
    textContent: text,
    hidden: false,
    dataset: group ? { group } : {},
    classList: { toggle() {} },
    setAttribute(k, v) { attrs[k] = String(v); },
    getAttribute(k) { return attrs[k] ?? null; },
    append(...nodes) { this._appended = (this._appended || []).concat(nodes); },
    addEventListener(t, fn) { (listeners[t] ||= []).push(fn); },
    focus() {},
    getContext() { return { drawImage() {} }; },
    closest() { return null; },
  };
}

const filters = [makeEl('  All  '), makeEl('  Workflows  '), makeEl('  EmptyGroup  ')];
const projects = [makeEl('', 'Workflows')];
const libraryHead = makeEl();
const badge = makeEl('1');
const liveStatus = makeEl();
liveStatus.id = 'library-status';

const single = {
  '#library-status': liveStatus,
  '.library-head': libraryHead,
  '.library-head h2 span': badge,
  '#projects': makeEl(),
};
const multi = {
  '#steps button': [],
  'a.project': projects,
  '.pager > button': [],
  '.filters button': filters,
  '.views button': [],
};
const context = {
  document: {
    querySelector: s => single[s] || null,
    querySelectorAll: s => multi[s] || [],
    createElement: () => makeEl(),
  },
};
vm.runInNewContext(fs.readFileSync('assets/showcase.js', 'utf8'), context);

filters[1].onclick();
assert.equal(projects[0].hidden, false);
assert.equal(badge.textContent, '1');
assert.equal(liveStatus.textContent, 'Showing 1 of 1 projects in Workflows');

filters[2].onclick();
assert.equal(projects[0].hidden, true);
assert.equal(badge.textContent, '0');
assert.equal(liveStatus.textContent, 'No projects match EmptyGroup');
"""
        proc = subprocess.run(["node", "-e", source], cwd=ROOT, capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)


    def test_database_js_uses_lexical_contracts_and_fails_closed(self) -> None:
        js = (ROOT / "labs/database.js").read_text(encoding="utf-8")
        self.assertIn("function validateContract(envelope)", js)
        self.assertIn("typeof Contracts === 'object'", js)
        self.assertIn("Contract validator unavailable.", js)
        self.assertNotIn("window.Contracts.validate(envelope, bundle) : []", js)


if __name__ == "__main__":
    unittest.main()
