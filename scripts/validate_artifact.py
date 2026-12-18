#!/usr/bin/env python3
"""Deterministic JSON Schema contract validator for showcase artifacts and envelopes."""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCHEMAS_DIR = ROOT / "schemas"

ARTIFACT_SCHEMA_MAP = {
    "csv": "csv.schema.json",
    "docx": "docx.schema.json",
    "html": "html.schema.json",
    "json": "json.schema.json",
    "md": "markdown.schema.json",
    "markdown": "markdown.schema.json",
    "pdf": "pdf.schema.json",
    "xlsx": "xlsx.schema.json",
    "pptx": "pptx.schema.json",
    "mmd": "diagram.schema.json",
    "puml": "diagram.schema.json",
    "py": "code.schema.json",
    "sh": "code.schema.json",
    "png": "media.schema.json",
    "jpg": "media.schema.json",
    "svg": "media.schema.json",
    "mp4": "media.schema.json",
    "webm": "media.schema.json",
    "prompt-contract": "prompt_contract.schema.json",
    "evidence-review": "evidence_review.schema.json",
    "specification": "specification.schema.json",
    "scenario-model": "scenario_model.schema.json",
}

# fromisoformat also accepts dates, naive times and offsets such as +01:60.
# Check the RFC 3339 shape first, then let datetime check calendar validity.
_DATE_TIME = re.compile(
    r"\d{4}-\d\d-\d\d[Tt]\d\d:\d\d:\d\d(?:\.\d+)?"
    r"(?:[Zz]|[+-](?:[01]\d|2[0-3]):[0-5]\d)",
    re.ASCII,
)

def _is_integer(value: Any) -> bool:
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return True
    return isinstance(value, float) and math.isfinite(value) and value.is_integer()


def _is_number(value: Any) -> bool:
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return True
    return isinstance(value, float) and math.isfinite(value)


_TYPE_CHECKERS = {
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "string": lambda v: isinstance(v, str),
    "integer": _is_integer,
    "number": _is_number,
    "boolean": lambda v: isinstance(v, bool),
    "null": lambda v: v is None,
}


def load_json_file(path: Path) -> Any:
    def reject_constant(value: str) -> None:
        raise ValueError(f"invalid JSON numeric constant {value}")

    return json.loads(path.read_text(encoding="utf-8"), parse_constant=reject_constant)


def _matches_type(value: Any, expected: str | list[str]) -> bool:
    allowed = expected if isinstance(expected, list) else [expected]
    for kind in allowed:
        checker = _TYPE_CHECKERS.get(kind)
        if checker and checker(value):
            return True
    return False


def validate_instance(instance: Any, schema: dict[str, Any], path: str = "$") -> list[str]:
    """Validate a Python object against a JSON Schema subset used in schemas/."""
    errors: list[str] = []
    if not isinstance(schema, dict):
        return [f"{path}: expected a schema object"]
    if isinstance(instance, float) and not math.isfinite(instance):
        return [f"{path}: expected a finite JSON number"]

    expected_type = schema.get("type")
    if expected_type is not None and not _matches_type(instance, expected_type):
        errors.append(f"{path}: expected type {expected_type!r}, got {type(instance).__name__}")
        return errors

    # Python compares False == 0 and True == 1. JSON booleans are distinct.
    if "const" in schema and (
        instance != schema["const"] or isinstance(instance, bool) != isinstance(schema["const"], bool)
    ):
        errors.append(f"{path}: expected const {schema['const']!r}, got {instance!r}")

    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{path}: value {instance!r} is not in enum {schema['enum']!r}")

    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            errors.append(f"{path}: string length {len(instance)} < minLength {schema['minLength']}")
        if "maxLength" in schema and len(instance) > schema["maxLength"]:
            errors.append(f"{path}: string length {len(instance)} > maxLength {schema['maxLength']}")
        if "pattern" in schema and not re.search(schema["pattern"], instance):
            errors.append(f"{path}: value {instance!r} does not match pattern {schema['pattern']!r}")
        if schema.get("format") == "date-time":
            try:
                if not _DATE_TIME.fullmatch(instance):
                    raise ValueError
                datetime.fromisoformat(instance.upper().replace("Z", "+00:00"))
            except ValueError:
                errors.append(f"{path}: invalid RFC 3339 date-time {instance!r}")

    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            errors.append(f"{path}: value {instance} < minimum {schema['minimum']}")
        if "maximum" in schema and instance > schema["maximum"]:
            errors.append(f"{path}: value {instance} > maximum {schema['maximum']}")

    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < schema["minItems"]:
            errors.append(f"{path}: length {len(instance)} < minItems {schema['minItems']}")
        if "maxItems" in schema and len(instance) > schema["maxItems"]:
            errors.append(f"{path}: length {len(instance)} > maxItems {schema['maxItems']}")
        if schema.get("uniqueItems"):
            encoded = [json.dumps(item, sort_keys=True) for item in instance]
            if len(encoded) != len(set(encoded)):
                errors.append(f"{path}: array items must be unique")
        item_schema = schema.get("items")
        if isinstance(item_schema, dict):
            for idx, item in enumerate(instance):
                errors.extend(validate_instance(item, item_schema, f"{path}[{idx}]"))

    if isinstance(instance, dict):
        for req in schema.get("required", []):
            if req not in instance:
                errors.append(f"{path}: missing required key '{req}'")
        props = schema.get("properties", {})
        patterns = schema.get("patternProperties", {})
        for key, value in instance.items():
            contracts = [props[key]] if key in props else []
            contracts.extend(sub for pattern, sub in patterns.items() if re.search(pattern, key))
            if not contracts and schema.get("additionalProperties") is False:
                errors.append(f"{path}: unexpected additional property '{key}'")
            for contract in contracts:
                errors.extend(validate_instance(value, contract, f"{path}.{key}"))

    return errors


def resolve_schema_for_artifact(artifact: dict[str, Any], schemas_dir: Path = DEFAULT_SCHEMAS_DIR) -> Path | None:
    atype = artifact.get("artifact_type")
    if not isinstance(atype, str):
        return None
    filename = ARTIFACT_SCHEMA_MAP.get(atype.lower())
    if not filename:
        return None
    candidate = schemas_dir / filename
    return candidate if candidate.is_file() else None


def is_envelope(data: Any) -> bool:
    return isinstance(data, dict) and {"skill_id", "artifact_type", "payload", "validation"}.issubset(data.keys())


def validate_artifact_data(
    data: Any,
    schema_path: Path | None = None,
    schemas_dir: Path = DEFAULT_SCHEMAS_DIR,
    validate_envelope: bool | None = None,
) -> tuple[list[str], list[str]]:
    """Validate artifact JSON data and return (errors, schemas_checked)."""
    errors: list[str] = []
    checked: list[str] = []

    if not isinstance(data, dict):
        return [f"$: root artifact must be a JSON object, got {type(data).__name__}"], checked

    if schema_path is not None and schema_path.name != "artifact_envelope.schema.json":
        schema = load_json_file(schema_path)
        checked.append(schema_path.name)
        errors.extend(validate_instance(data, schema))
        return errors, checked

    check_envelope = is_envelope(data) if validate_envelope is None else validate_envelope
    if check_envelope or schema_path is not None:
        env_schema_path = schema_path or schemas_dir / "artifact_envelope.schema.json"
        if not env_schema_path.is_file():
            errors.append(f"missing envelope schema at '{env_schema_path}'")
            return errors, checked
        env_schema = load_json_file(env_schema_path)
        checked.append(env_schema_path.name)
        errors.extend(validate_instance(data, env_schema))

        payload = data.get("payload")
        if isinstance(payload, dict) and "artifact_type" in payload:
            payload_schema_path = resolve_schema_for_artifact(payload, schemas_dir=schemas_dir)
            if payload_schema_path is None:
                errors.append(f"$.payload: cannot resolve schema for artifact_type={payload['artifact_type']!r}")
            else:
                if payload["artifact_type"] != data.get("artifact_type"):
                    errors.append("$.payload.artifact_type: must match envelope artifact_type")
                checked.append(payload_schema_path.name)
                errors.extend(
                    validate_instance(payload, load_json_file(payload_schema_path), path="$.payload")
                )
        return errors, checked

    resolved = resolve_schema_for_artifact(data, schemas_dir=schemas_dir)
    if resolved is None:
        atype = data.get("artifact_type")
        errors.append(f"cannot resolve schema for artifact_type={atype!r}; pass --schema explicitly")
        return errors, checked

    checked.append(resolved.name)
    errors.extend(validate_instance(data, load_json_file(resolved)))
    return errors, checked


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate JSON artifact metadata or ArtifactEnvelope payloads against schemas/."
    )
    parser.add_argument("artifact", type=Path, help="Path to JSON artifact or envelope file")
    parser.add_argument("--schema", type=Path, default=None, help="Explicit JSON Schema path")
    parser.add_argument("--schemas-dir", type=Path, default=DEFAULT_SCHEMAS_DIR, help="Schemas directory")
    parser.add_argument("--envelope", action="store_true", help="Force ArtifactEnvelope validation")
    parser.add_argument("--json", action="store_true", dest="json_output", help="Emit JSON output")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        data = load_json_file(args.artifact)
        errors, checked = validate_artifact_data(
            data,
            schema_path=args.schema,
            schemas_dir=args.schemas_dir,
            validate_envelope=True if args.envelope else None,
        )
    except (OSError, ValueError, re.error) as exc:
        errors, checked = [str(exc)], []

    if args.json_output:
        print(json.dumps({"valid": not errors, "schemas_checked": checked, "errors": errors}, indent=2))
    elif errors:
        print("Artifact validation failed:")
        for err in errors:
            print(f" - {err}")
    else:
        print(f"Artifact validation passed ({', '.join(checked)}).")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
