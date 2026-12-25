from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts import validate_integrity as vi


def build_minimal_repo(root: Path) -> None:
    (root / "maps").mkdir(parents=True, exist_ok=True)
    (root / "ontology").mkdir(parents=True, exist_ok=True)
    (root / "schemas").mkdir(parents=True, exist_ok=True)
    (root / "spells" / "playbooks").mkdir(parents=True, exist_ok=True)
    (root / "spells" / "skill_sheets").mkdir(parents=True, exist_ok=True)

    required_prose = " ".join(vi.REQUIRED_TERMS)
    (root / "README.md").write_text(f"# Showcase\n{required_prose}\n", encoding="utf-8")
    (root / "BOOTSTRAP.md").write_text("# Bootstrap\n", encoding="utf-8")
    (root / "INJECTION_PROTOCOL.md").write_text("# Protocol\n", encoding="utf-8")
    (root / "SKILL_TEMPLATE.md").write_text("# Template\n", encoding="utf-8")
    (root / "CATEGORY_MAP.md").write_text(
        "# Category Map\n\ndocuments: authoring and formatting.\n",
        encoding="utf-8",
    )

    playbook = root / "spells" / "playbooks" / "SKILL_DOC_ALPHA.md"
    playbook.write_text("# Alpha Playbook\n", encoding="utf-8")

    (root / "skillpack_manifest.json").write_text(
        json.dumps(
            {
                "manifest_index": {
                    "bootstrap": "./BOOTSTRAP.md",
                    "router": "./maps/router_rules.json",
                    "skills_registry": "./skill_registry.json",
                    "playbooks_dir": "./spells/playbooks/",
                    "skill_sheets_index": "./spells/skill_sheets/index.json",
                    "qa_gates": "./ontology/qa_gates.json",
                    "schemas": "./schemas/",
                }
            }
        ),
        encoding="utf-8",
    )

    skills = [
        {
            "skill_id": "SKILL_DOC_ALPHA",
            "canonical_name": "Alpha Document Workflow",
            "category": "documents",
            "description": "Reusable showcase workflow.",
            "playbook_ref": "./spells/playbooks/SKILL_DOC_ALPHA.md",
            "artifact_types": ["md"],
            "qa_gate_id": "QA_GATE_ALPHA",
        }
    ]
    (root / "skill_registry.json").write_text(
        json.dumps({"version": "1.0.0", "showcase": "2IT_SKILLS", "skills": skills}),
        encoding="utf-8",
    )
    (root / "spells" / "skill_cards.json").write_text(
        json.dumps({"skills": skills}),
        encoding="utf-8",
    )

    (root / "maps" / "router_rules.json").write_text(
        json.dumps(
            {
                "routing_table": [
                    {
                        "node": "DOC_NODE",
                        "intent_triggers": ["markdown"],
                        "output_types": ["md"],
                        "transformation_types": ["author"],
                        "target_skill_ids": ["SKILL_DOC_ALPHA"],
                        "playbook_ref": "./spells/playbooks/SKILL_DOC_ALPHA.md",
                        "confidence_threshold": 0.85,
                    }
                ],
                "fallback_action": "REQUEST_CLARIFICATION_WITH_EXPECTED_OUTPUT_TYPE",
            }
        ),
        encoding="utf-8",
    )

    (root / "ontology" / "qa_gates.json").write_text(
        json.dumps(
            {
                "qa_checks": {
                    "QA_GATE_ALPHA": [{"error_code": "ERR_1", "description": "desc", "resolution": "fix"}],
                    "QA_GATE_SHOWCASE_CONTAMINATION": [
                        {"error_code": "ERR_POLICY_001", "description": "desc", "resolution": "fix"}
                    ],
                }
            }
        ),
        encoding="utf-8",
    )

    sheets = []
    for idx in range(12):
        sid = f"SKILL_SHEET_ALPHA_{chr(65 + idx)}"
        rel = f"./spells/skill_sheets/{sid}.md"
        (root / "spells" / "skill_sheets" / f"{sid}.md").write_text(f"# {sid}\n", encoding="utf-8")
        sheets.append(
            {
                "sheet_id": sid,
                "canonical_name": f"Alpha {chr(65 + idx)}",
                "track": "documents",
                "sheet_ref": rel,
                "primary_playbook_ref": "./spells/playbooks/SKILL_DOC_ALPHA.md",
                "focus_code": f"DOC-{idx:03d}",
            }
        )
    (root / "spells" / "skill_sheets" / "index.json").write_text(
        json.dumps({"skill_sheets": sheets}),
        encoding="utf-8",
    )

    (root / "schemas" / "sample.schema.json").write_text(
        json.dumps(
            {
                "$schema": "https://json-schema.org/draft/2020-12/schema",
                "title": "SampleContract",
                "type": "object",
            }
        ),
        encoding="utf-8",
    )


class TestValidateIntegrity(unittest.TestCase):
    def test_real_repository_passes_integrity_checks(self) -> None:
        errors = vi.validate_integrity(vi.ROOT)
        self.assertEqual(errors, [])

    def test_cli_entrypoints_exit_zero(self) -> None:
        for script_name in [
            "scripts/validate_integrity.py",
            "scripts/validate_referential_integrity.py",
            "scripts/validate_skillpack.py",
        ]:
            proc = subprocess.run(
                [sys.executable, str(vi.ROOT / script_name)],
                cwd=vi.ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=f"{script_name} failed: {proc.stdout}\n{proc.stderr}")
            self.assertIn("Integrity validation passed.", proc.stdout)

    def test_minimal_fixture_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build_minimal_repo(root)
            self.assertEqual(vi.validate_integrity(root), [])

    def test_rejects_unknown_category_and_mirror_drift(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build_minimal_repo(root)
            reg_path = root / "skill_registry.json"
            reg = json.loads(reg_path.read_text(encoding="utf-8"))
            reg["skills"][0]["category"] = "undeclared_category"
            reg_path.write_text(json.dumps(reg), encoding="utf-8")

            errors = vi.validate_integrity(root)
            self.assertTrue(any("unknown category 'undeclared_category'" in e for e in errors))
            self.assertTrue(any("out of sync with skill_registry.json" in e for e in errors))

    def test_rejects_duplicate_skill_and_unknown_qa_gate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build_minimal_repo(root)
            reg_path = root / "skill_registry.json"
            reg = json.loads(reg_path.read_text(encoding="utf-8"))
            dup = dict(reg["skills"][0])
            dup["qa_gate_id"] = "QA_GATE_DOES_NOT_EXIST"
            reg["skills"].append(dup)
            reg_path.write_text(json.dumps(reg), encoding="utf-8")
            (root / "spells" / "skill_cards.json").write_text(
                json.dumps({"skills": reg["skills"]}), encoding="utf-8"
            )

            errors = vi.validate_integrity(root)
            self.assertTrue(any("duplicate skill_id 'SKILL_DOC_ALPHA'" in e for e in errors))
            self.assertTrue(any("unknown QA gate 'QA_GATE_DOES_NOT_EXIST'" in e for e in errors))

    def test_rejects_invalid_router_threshold_and_unknown_skill(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build_minimal_repo(root)
            router_path = root / "maps" / "router_rules.json"
            router = json.loads(router_path.read_text(encoding="utf-8"))
            router["routing_table"][0]["target_skill_ids"].append("SKILL_MISSING")
            router["routing_table"][0]["confidence_threshold"] = 1.25
            router["routing_table"].append(dict(router["routing_table"][0]))
            router_path.write_text(json.dumps(router), encoding="utf-8")

            errors = vi.validate_integrity(root)
            self.assertTrue(any("unknown skill_id 'SKILL_MISSING'" in e for e in errors))
            self.assertTrue(any("invalid confidence_threshold" in e for e in errors))
            self.assertTrue(any("duplicate node 'DOC_NODE'" in e for e in errors))

    def test_rejects_numeric_and_mismatched_skill_sheets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build_minimal_repo(root)
            index_path = root / "spells" / "skill_sheets" / "index.json"
            index = json.loads(index_path.read_text(encoding="utf-8"))
            bad_file = root / "spells" / "skill_sheets" / "SKILL_SHEET_001.md"
            bad_file.write_text("# Bad\n", encoding="utf-8")
            index["skill_sheets"][0]["sheet_id"] = "SKILL_SHEET_MISMATCH"
            index["skill_sheets"][0]["sheet_ref"] = "./spells/skill_sheets/SKILL_SHEET_001.md"
            index_path.write_text(json.dumps(index), encoding="utf-8")

            errors = vi.validate_integrity(root)
            self.assertTrue(any("numeric list filename forbidden" in e for e in errors))
            self.assertTrue(any("does not match filename stem" in e for e in errors))

    def test_rejects_forbidden_term_and_missing_required_term(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build_minimal_repo(root)
            forbidden_word = "esti" + "mator"
            (root / "README.md").write_text(f"# Showcase\n{forbidden_word}\n", encoding="utf-8")

            errors = vi.validate_integrity(root)
            self.assertTrue(any(f"forbidden term detected '{forbidden_word}'" in e for e in errors))
            self.assertTrue(any("required term missing" in e for e in errors))

    def test_rejects_malformed_schema_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build_minimal_repo(root)
            (root / "schemas" / "broken.schema.json").write_text("{invalid json", encoding="utf-8")

            errors = vi.validate_integrity(root)
            self.assertTrue(any("schemas/broken.schema.json: invalid JSON" in e for e in errors))

    def test_rejects_invalid_artifact_types_entries(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build_minimal_repo(root)
            reg_path = root / "skill_registry.json"
            reg = json.loads(reg_path.read_text(encoding="utf-8"))
            reg["skills"][0]["artifact_types"] = ["md", "   "]
            reg_path.write_text(json.dumps(reg), encoding="utf-8")
            (root / "spells" / "skill_cards.json").write_text(
                json.dumps({"skills": reg["skills"]}), encoding="utf-8"
            )

            errors = vi.validate_integrity(root)
            self.assertTrue(any("artifact_types must be a non-empty list of strings" in e for e in errors))

    def test_rejects_missing_router_fallback_action(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build_minimal_repo(root)
            router_path = root / "maps" / "router_rules.json"
            router = json.loads(router_path.read_text(encoding="utf-8"))
            router["fallback_action"] = "   "
            router_path.write_text(json.dumps(router), encoding="utf-8")

            errors = vi.validate_integrity(root)
            self.assertTrue(any("missing or invalid 'fallback_action'" in e for e in errors))

    def test_rejects_unknown_skill_sheet_track(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build_minimal_repo(root)
            index_path = root / "spells" / "skill_sheets" / "index.json"
            index = json.loads(index_path.read_text(encoding="utf-8"))
            index["skill_sheets"][0]["track"] = "undeclared_track"
            index_path.write_text(json.dumps(index), encoding="utf-8")

            errors = vi.validate_integrity(root)
            self.assertTrue(any("unknown track 'undeclared_track'" in e for e in errors))

    def test_rejects_invalid_schema_regex_pattern(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build_minimal_repo(root)
            (root / "schemas" / "bad_regex.schema.json").write_text(
                json.dumps(
                    {
                        "$schema": "https://json-schema.org/draft/2020-12/schema",
                        "title": "BadRegex",
                        "type": "object",
                        "properties": {"code": {"type": "string", "pattern": "[unclosed"}},
                        "patternProperties": {"(unclosed": {"type": "string"}},
                    }
                ),
                encoding="utf-8",
            )

            errors = vi.validate_integrity(root)
            self.assertTrue(any("invalid regex pattern '[unclosed'" in e for e in errors))
            self.assertTrue(any("invalid patternProperties regex '(unclosed'" in e for e in errors))

    def test_ignores_instance_valued_pattern_fields_in_schemas(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build_minimal_repo(root)
            (root / "schemas" / "instance_data.schema.json").write_text(
                json.dumps(
                    {
                        "$schema": "https://json-schema.org/draft/2020-12/schema",
                        "title": "InstanceData",
                        "type": "object",
                        "default": {"pattern": "["},
                        "examples": [{"pattern": "("}],
                        "const": {"pattern": "["},
                        "enum": [{"pattern": "["}],
                        "properties": {
                            "valid_nested": {
                                "type": "object",
                                "default": {"patternProperties": {"[": {}}},
                            }
                        },
                    }
                ),
                encoding="utf-8",
            )
            self.assertEqual(vi.validate_integrity(root), [])

            (root / "schemas" / "bad_defs.schema.json").write_text(
                json.dumps(
                    {
                        "$schema": "https://json-schema.org/draft/2020-12/schema",
                        "title": "BadDefs",
                        "type": "object",
                        "$defs": {"token": {"type": "string", "pattern": "[bad"}},
                        "allOf": [{"items": {"type": "string", "pattern": "(oops"}}],
                    }
                ),
                encoding="utf-8",
            )
            errors = vi.validate_integrity(root)
            self.assertTrue(any("invalid regex pattern '[bad'" in e for e in errors))
            self.assertTrue(any("invalid regex pattern '(oops'" in e for e in errors))

    def test_scans_nested_assets_for_forbidden_terms(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build_minimal_repo(root)
            nested = root / "assets" / "nested"
            nested.mkdir(parents=True)
            forbidden_word = "sub" + "contractor"
            (nested / "widget.js").write_text(f"// {forbidden_word}\n", encoding="utf-8")

            errors = vi.validate_integrity(root)
            self.assertTrue(any(f"forbidden term detected '{forbidden_word}'" in e for e in errors))


if __name__ == "__main__":
    unittest.main()
