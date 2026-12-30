#!/usr/bin/env python3
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_TERMS = [
    "subcontractor",
    "rfi",
    "cpm",
    "masterformat",
    "estimator",
    "trade routing",
    "live construction package",
]
REQUIRED_TERMS = [
    "skill",
    "validation",
    "schema",
    "routing",
    "artifact",
    "transformation",
    "structure",
    "workflow",
    "template",
    "contract",
]
PUBLIC_FILES = [
    "README.md",
    "BOOTSTRAP.md",
    "INJECTION_PROTOCOL.md",
    "skillpack_manifest.json",
    "skill_registry.json",
    "maps/router_rules.json",
    "ontology/qa_gates.json",
    "SKILL_TEMPLATE.md",
    "spells/skill_sheets/index.json",
]
OPTIONAL_PUBLIC_FILES = [
    "CATEGORY_MAP.md",
    "index.html",
]


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


SKILL_ID_RE = re.compile(r"^SKILL_[A-Z0-9_]+$")
SHEET_ID_RE = re.compile(r"^SKILL_SHEET_[A-Z][A-Z0-9_]*$")
QA_GATE_ID_RE = re.compile(r"^QA_GATE_[A-Z0-9_]+$")
ERROR_CODE_RE = re.compile(r"^ERR_[A-Z0-9_]+$")


def check_exists(label: str, rel: str, errors: list[str], root: Path = ROOT) -> None:
    if not rel or not isinstance(rel, str):
        errors.append(f"{label}: missing path '{rel}'")
        return
    target = (root / rel).resolve()
    if not target.is_relative_to(root.resolve()):
        errors.append(f"{label}: path escapes repository root '{rel}'")
        return
    if not target.exists():
        errors.append(f"{label}: missing path '{rel}'")


def load_categories(root: Path = ROOT) -> set[str]:
    category_map = root / "CATEGORY_MAP.md"
    if not category_map.exists():
        return set()
    categories: set[str] = set()
    for line in category_map.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^([a-z][a-z0-9_]*):\s+\S+", line.strip())
        if match:
            categories.add(match.group(1))
    return categories


def validate_manifest(errors: list[str], root: Path = ROOT) -> None:
    manifest = load_json(root / "skillpack_manifest.json")
    index = manifest.get("manifest_index", {})
    for key in [
        "bootstrap",
        "router",
        "skills_registry",
        "playbooks_dir",
        "skill_sheets_index",
        "qa_gates",
        "schemas",
    ]:
        if key not in index:
            errors.append(f"manifest_index: missing key '{key}'")
            continue
        check_exists(f"manifest_index.{key}", index[key], errors, root=root)


def validate_registry(errors: list[str], root: Path = ROOT) -> set[str]:
    registry = load_json(root / "skill_registry.json")
    skills = registry.get("skills", [])
    declared_categories = load_categories(root)
    ids: set[str] = set()
    for i, skill in enumerate(skills, start=1):
        sid = skill.get("skill_id")
        if not sid:
            errors.append(f"skills[{i}]: missing skill_id")
            continue
        if not isinstance(sid, str) or not SKILL_ID_RE.match(sid):
            errors.append(f"skills[{i}]: invalid skill_id format '{sid}'")
        if sid in ids:
            errors.append(f"skills[{i}]: duplicate skill_id '{sid}'")
        ids.add(sid)
        for key in ["playbook_ref", "qa_gate_id", "category", "artifact_types"]:
            if key not in skill:
                errors.append(f"skills[{i}] ({sid}): missing key '{key}'")
        category = skill.get("category")
        if declared_categories and category and category not in declared_categories:
            errors.append(f"skills[{i}] ({sid}): unknown category '{category}'")
        artifact_types = skill.get("artifact_types")
        if "artifact_types" in skill:
            if (
                not isinstance(artifact_types, list)
                or not artifact_types
                or any(not isinstance(item, str) or not item.strip() for item in artifact_types)
            ):
                errors.append(f"skills[{i}] ({sid}): artifact_types must be a non-empty list of strings")
            elif len(set(artifact_types)) != len(artifact_types):
                errors.append(f"skills[{i}] ({sid}): duplicate entry in artifact_types")
        check_exists(f"skills[{i}] ({sid}).playbook_ref", skill.get("playbook_ref", ""), errors, root=root)

    skill_cards_path = root / "spells/skill_cards.json"
    if skill_cards_path.exists():
        cards = load_json(skill_cards_path)
        if cards.get("skills") != skills:
            errors.append("spells/skill_cards.json: out of sync with skill_registry.json")
    return ids


def validate_router(skill_ids: set[str], errors: list[str], root: Path = ROOT) -> None:
    router = load_json(root / "maps/router_rules.json")
    fallback = router.get("fallback_action")
    if not isinstance(fallback, str) or not fallback.strip():
        errors.append("router: missing or invalid 'fallback_action'")
    seen_nodes: set[str] = set()
    for i, node in enumerate(router.get("routing_table", []), start=1):
        node_name = node.get("node", "")
        if not node_name:
            errors.append(f"routing_table[{i}]: missing node")
        elif node_name in seen_nodes:
            errors.append(f"routing_table[{i}]: duplicate node '{node_name}'")
        else:
            seen_nodes.add(node_name)

        check_exists(f"routing_table[{i}].playbook_ref", node.get("playbook_ref", ""), errors, root=root)
        for sid in node.get("target_skill_ids", []):
            if sid not in skill_ids:
                errors.append(f"routing_table[{i}]: unknown skill_id '{sid}'")
        for key in ["output_types", "transformation_types", "intent_triggers", "target_skill_ids"]:
            if not node.get(key):
                errors.append(f"routing_table[{i}]: missing or empty '{key}'")

        threshold = node.get("confidence_threshold")
        if (
            isinstance(threshold, bool)
            or not isinstance(threshold, (int, float))
            or not (0.0 < float(threshold) <= 1.0)
        ):
            errors.append(
                f"routing_table[{i}]: invalid confidence_threshold '{threshold}' (expected 0 < value <= 1.0)"
            )


def validate_qa(errors: list[str], root: Path = ROOT) -> set[str]:
    qa_doc = load_json(root / "ontology/qa_gates.json")
    qa = qa_doc.get("qa_checks", {})
    if not isinstance(qa, dict):
        errors.append("qa_checks: must be an object")
        return set()
    if "QA_GATE_SHOWCASE_CONTAMINATION" not in qa:
        errors.append("qa_checks: missing QA_GATE_SHOWCASE_CONTAMINATION")
    for gate_id, checks in qa.items():
        if not isinstance(gate_id, str) or not QA_GATE_ID_RE.match(gate_id):
            errors.append(f"qa_checks: invalid gate ID format '{gate_id}'")
        if not isinstance(checks, list) or not checks:
            errors.append(f"qa_checks.{gate_id}: must be a non-empty list of rule objects")
            continue
        for idx, rule in enumerate(checks, start=1):
            if not isinstance(rule, dict):
                errors.append(f"qa_checks.{gate_id}[{idx}]: must be an object")
                continue
            code = rule.get("error_code")
            if not isinstance(code, str) or not ERROR_CODE_RE.match(code):
                errors.append(f"qa_checks.{gate_id}[{idx}]: invalid error_code '{code}'")
            for field in ("description", "resolution"):
                val = rule.get(field)
                if not isinstance(val, str) or not val.strip():
                    errors.append(f"qa_checks.{gate_id}[{idx}]: missing or empty '{field}'")
    return set(qa.keys())


def validate_skill_sheets(errors: list[str], root: Path = ROOT) -> None:
    index = load_json(root / "spells/skill_sheets/index.json")
    sheets = index.get("skill_sheets", [])
    declared_categories = load_categories(root)
    if len(sheets) < 12:
        errors.append(f"skill_sheets: expected at least 12 entries, found {len(sheets)}")
    seen: set[str] = set()
    for i, sheet in enumerate(sheets, start=1):
        sid = sheet.get("sheet_id", "")
        ref = sheet.get("sheet_ref", "")
        if not sid:
            errors.append(f"skill_sheets[{i}]: missing sheet_id")
        elif not isinstance(sid, str) or not SHEET_ID_RE.match(sid):
            errors.append(f"skill_sheets[{i}]: invalid sheet_id format '{sid}'")
        elif sid in seen:
            errors.append(f"skill_sheets[{i}]: duplicate sheet_id '{sid}'")
        seen.add(sid)
        track = sheet.get("track")
        if declared_categories and track is not None and track not in declared_categories:
            errors.append(f"skill_sheets[{i}] ({sid}): unknown track '{track}'")
        check_exists(f"skill_sheets[{i}].sheet_ref", ref, errors, root=root)
        primary_playbook = sheet.get("primary_playbook_ref")
        if primary_playbook is not None:
            check_exists(
                f"skill_sheets[{i}].primary_playbook_ref",
                primary_playbook,
                errors,
                root=root,
            )
        if ref:
            path = Path(ref)
            if re.search(r"SKILL_SHEET_\d{3}\.md$", path.name):
                errors.append(f"skill_sheets[{i}]: numeric list filename forbidden '{path.name}'")
            if sid and path.stem != sid:
                errors.append(
                    f"skill_sheets[{i}]: sheet_id '{sid}' does not match filename stem '{path.stem}'"
                )


SCHEMA_DICT_KEYWORDS = ("properties", "dependentSchemas", "definitions", "$defs")
SCHEMA_SINGLE_KEYWORDS = (
    "additionalProperties",
    "additionalItems",
    "contains",
    "propertyNames",
    "not",
    "if",
    "then",
    "else",
    "unevaluatedProperties",
    "unevaluatedItems",
    "contentSchema",
)
SCHEMA_LIST_KEYWORDS = ("allOf", "anyOf", "oneOf", "prefixItems")


def _validate_schema_patterns(node: object, label: str, errors: list[str]) -> None:
    if not isinstance(node, dict):
        return
    pattern = node.get("pattern")
    if isinstance(pattern, str):
        try:
            re.compile(pattern)
        except re.error as exc:
            errors.append(f"{label}: invalid regex pattern {pattern!r} ({exc})")
    pattern_props = node.get("patternProperties")
    if isinstance(pattern_props, dict):
        for key, sub in pattern_props.items():
            try:
                re.compile(key)
            except re.error as exc:
                errors.append(f"{label}: invalid patternProperties regex {key!r} ({exc})")
            _validate_schema_patterns(sub, f"{label}.patternProperties[{key}]", errors)
    for key in SCHEMA_DICT_KEYWORDS:
        sub_map = node.get(key)
        if isinstance(sub_map, dict):
            for prop_name, sub_schema in sub_map.items():
                _validate_schema_patterns(sub_schema, f"{label}.{key}.{prop_name}", errors)
    for key in SCHEMA_SINGLE_KEYWORDS:
        sub_schema = node.get(key)
        if isinstance(sub_schema, dict):
            _validate_schema_patterns(sub_schema, f"{label}.{key}", errors)
    items = node.get("items")
    if isinstance(items, dict):
        _validate_schema_patterns(items, f"{label}.items", errors)
    elif isinstance(items, list):
        for idx, sub_schema in enumerate(items):
            _validate_schema_patterns(sub_schema, f"{label}.items[{idx}]", errors)
    for key in SCHEMA_LIST_KEYWORDS:
        sub_list = node.get(key)
        if isinstance(sub_list, list):
            for idx, sub_schema in enumerate(sub_list):
                _validate_schema_patterns(sub_schema, f"{label}.{key}[{idx}]", errors)


def validate_schemas(errors: list[str], root: Path = ROOT) -> None:
    schemas_dir = root / "schemas"
    if not schemas_dir.exists():
        return
    for schema_path in sorted(schemas_dir.glob("*.schema.json")):
        try:
            schema = load_json(schema_path)
        except json.JSONDecodeError as exc:
            errors.append(f"schemas/{schema_path.name}: invalid JSON ({exc})")
            continue
        if not isinstance(schema, dict):
            errors.append(f"schemas/{schema_path.name}: root must be a JSON object")
            continue
        for key in ["$schema", "title", "type"]:
            if key not in schema:
                errors.append(f"schemas/{schema_path.name}: missing schema metadata '{key}'")
        _validate_schema_patterns(schema, f"schemas/{schema_path.name}", errors)


def validate_language_policy(errors: list[str], root: Path = ROOT) -> None:
    texts: list[str] = []
    for rel in PUBLIC_FILES + OPTIONAL_PUBLIC_FILES:
        path = root / rel
        if path.exists():
            texts.append(path.read_text(encoding="utf-8").lower())
    for folder in ("assets", "labs"):
        folder_path = root / folder
        if not folder_path.exists():
            continue
        for path in sorted(folder_path.rglob("*")):
            if path.is_file() and path.suffix in {".html", ".css", ".js", ".svg"}:
                texts.append(path.read_text(encoding="utf-8").lower())
    sheets_dir = root / "spells" / "skill_sheets"
    if sheets_dir.exists():
        for sheet_md in sorted(sheets_dir.glob("*.md")):
            texts.append(sheet_md.read_text(encoding="utf-8").lower())
    blob = "\n".join(texts)
    for term in FORBIDDEN_TERMS:
        if term in blob:
            errors.append(f"integrity_policy: forbidden term detected '{term}'")
    for term in REQUIRED_TERMS:
        if term not in blob:
            errors.append(f"integrity_policy: required term missing '{term}'")


def validate_integrity(root: Path = ROOT) -> list[str]:
    errors: list[str] = []
    validate_manifest(errors, root=root)
    skill_ids = validate_registry(errors, root=root)
    validate_router(skill_ids, errors, root=root)
    qa_ids = validate_qa(errors, root=root)
    registry = load_json(root / "skill_registry.json").get("skills", [])
    for i, skill in enumerate(registry, start=1):
        gate_id = skill.get("qa_gate_id")
        if gate_id and gate_id not in qa_ids:
            errors.append(f"skills[{i}] ({skill.get('skill_id')}): unknown QA gate '{gate_id}'")
    validate_skill_sheets(errors, root=root)
    validate_schemas(errors, root=root)
    validate_language_policy(errors, root=root)
    return errors


def main(root: Path = ROOT) -> int:
    errors = validate_integrity(root=root)
    if errors:
        print("Integrity validation failed:")
        for err in errors:
            print(f" - {err}")
        return 1
    print("Integrity validation passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
