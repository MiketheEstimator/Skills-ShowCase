#!/usr/bin/env python3
"""Deterministic CSV/TSV transformation CLI with exact browser lab parity.

Mirrors the RFC 4180 parser, delimiter detector, type inference, SHA-256 digest,
and CSV/JSON artifact contract envelope builders in ``labs/transform.js``.
Enforces ``INTEGRITY_POLICY.md`` forbidden terms on output by default.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

if __package__:
    from .route_intent import scan_policy_violations
    from .validate_artifact import validate_artifact_data
else:  # Direct invocation via python3 scripts/transform_data.py
    from route_intent import scan_policy_violations
    from validate_artifact import validate_artifact_data

ROOT = Path(__file__).resolve().parents[1]
MAX_SAFE_INT = 9007199254740991
INT_RE = re.compile(r"^(?:0|-?[1-9][0-9]*)$")
FLOAT_RE = re.compile(r"^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+|[eE][+-]?[0-9]+|\.[0-9]+[eE][+-]?[0-9]+)$")
SUPPORTED_DELIMITERS = (",", "\t", ";")
DELIMITER_NAMES = {"auto": "auto", "comma": ",", "tab": "\t", "semicolon": ";", ",": ",", "\t": "\t", ";": ";"}


def strip_bom(text: str) -> str:
    return text[1:] if text.startswith("\ufeff") else text


def normalize_line_endings(text: str) -> str:
    return strip_bom(text).replace("\r\n", "\n").replace("\r", "\n")


def _count_outside_quotes(line: str, delimiter: str) -> int:
    in_quotes = False
    count = 0
    i = 0
    while i < len(line):
        ch = line[i]
        if ch == '"':
            if in_quotes and i + 1 < len(line) and line[i + 1] == '"':
                i += 2
                continue
            in_quotes = not in_quotes
        elif ch == delimiter and not in_quotes:
            count += 1
        i += 1
    return count


def detect_delimiter(text: str) -> str:
    normalized = normalize_line_endings(text)
    lines = [line for line in normalized.split("\n") if line.strip()][:5]
    if not lines:
        return ","
    best = ","
    best_score = -1
    for delim in SUPPORTED_DELIMITERS:
        counts = [_count_outside_quotes(line, delim) for line in lines]
        positive = [n for n in counts if n > 0]
        if not positive:
            continue
        first = counts[0]
        consistent = sum(1 for n in counts if n == first)
        score = consistent * 100 + sum(positive)
        if score > best_score:
            best_score = score
            best = delim
    return best


def parse_delimited(text: str, delimiter: str = ",") -> list[dict[str, Any]]:
    delim = delimiter if delimiter in SUPPORTED_DELIMITERS else ","
    src = normalize_line_endings(text)
    rows: list[dict[str, Any]] = []
    row: list[str] = []
    field_chars: list[str] = []
    in_quotes = False
    field_quoted = False
    field_start = True
    row_has_quotes = False
    line = 1
    row_start_line = 1

    def push_row() -> None:
        nonlocal row, field_chars, field_quoted, field_start, row_has_quotes
        row.append("".join(field_chars))
        is_blank_unquoted = len(row) == 1 and row[0].strip() == "" and not row_has_quotes
        if not is_blank_unquoted:
            rows.append({"line": row_start_line, "values": row})
        row = []
        field_chars = []
        field_quoted = False
        field_start = True
        row_has_quotes = False

    i = 0
    length = len(src)
    while i < length:
        ch = src[i]
        if in_quotes:
            if ch == '"':
                if i + 1 < length and src[i + 1] == '"':
                    field_chars.append('"')
                    i += 2
                    continue
                in_quotes = False
                if i + 1 < length and src[i + 1] not in (delim, "\n"):
                    raise ValueError(
                        f"Unexpected character '{src[i + 1]}' after closing quote on line {line}."
                    )
            else:
                field_chars.append(ch)
                if ch == "\n":
                    line += 1
            i += 1
            continue

        if ch == '"':
            if not field_start:
                raise ValueError(f"Unexpected quote inside unquoted field on line {line}.")
            in_quotes = True
            field_quoted = True
            row_has_quotes = True
            field_start = False
        elif ch == delim:
            row.append("".join(field_chars))
            field_chars = []
            field_quoted = False
            field_start = True
        elif ch == "\n":
            push_row()
            line += 1
            row_start_line = line
        else:
            if field_quoted:
                raise ValueError(f"Unexpected character '{ch}' after closing quote on line {line}.")
            field_chars.append(ch)
            field_start = False
        i += 1

    if in_quotes:
        raise ValueError(f"Unclosed quote starting on line {row_start_line}.")
    if field_chars or row or row_has_quotes:
        push_row()
    return rows


def infer_value(raw: str, infer_types: bool = True) -> Any:
    value = raw if isinstance(raw, str) else str(raw)
    if not infer_types:
        return value
    trimmed = value.strip()
    if trimmed == "":
        return None
    if trimmed == "true":
        return True
    if trimmed == "false":
        return False
    if INT_RE.match(trimmed):
        parsed = int(trimmed)
        if abs(parsed) <= MAX_SAFE_INT:
            return 0 if parsed == 0 else parsed
        return value
    if FLOAT_RE.match(trimmed):
        parsed_f = float(trimmed)
        if not math.isfinite(parsed_f):
            return value
        if parsed_f == 0.0:
            return 0
        if parsed_f.is_integer() and abs(parsed_f) <= MAX_SAFE_INT:
            return int(parsed_f)
        return parsed_f
    return value


def _value_kind(val: Any) -> str:
    if val is None:
        return "empty"
    if isinstance(val, bool):
        return "boolean"
    if isinstance(val, int):
        return "integer"
    if isinstance(val, float):
        return "number"
    return "string"


def inspect_table(text: str, delimiter: str = "auto", infer_types: bool = True) -> dict[str, Any]:
    normalized = normalize_line_endings(text)
    warnings: list[str] = []
    if "\ufffd" in normalized:
        warnings.append("Replacement character (U+FFFD) detected. Verify UTF-8 source encoding.")
    resolved_delim = delimiter if delimiter in SUPPORTED_DELIMITERS else detect_delimiter(normalized)

    try:
        parsed_rows = parse_delimited(normalized, resolved_delim)
    except ValueError as exc:
        return {
            "valid": False,
            "delimiter": resolved_delim,
            "headers": [],
            "rows": [],
            "issues": [str(exc)],
            "warnings": warnings,
            "uniform_row_width": False,
            "column_summary": [],
            "record_count": 0,
        }

    if not parsed_rows:
        return {
            "valid": False,
            "delimiter": resolved_delim,
            "headers": [],
            "rows": [],
            "issues": ["Input contains no header row or data records."],
            "warnings": warnings,
            "uniform_row_width": False,
            "column_summary": [],
            "record_count": 0,
        }

    headers = [h.strip() for h in parsed_rows[0]["values"]]
    data_rows = parsed_rows[1:]
    issues: list[str] = []
    seen_lower: dict[str, str] = {}
    for idx, header in enumerate(headers):
        if not header:
            issues.append(f"Header column {idx + 1} is empty.")
            continue
        key = header.lower()
        if key in seen_lower:
            issues.append(f"Duplicate header '{header}' collides with '{seen_lower[key]}'.")
        else:
            seen_lower[key] = header

    uniform_row_width = True
    for entry in data_rows:
        if len(entry["values"]) != len(headers):
            uniform_row_width = False
            issues.append(
                f"Row on line {entry['line']} has {len(entry['values'])} fields; expected {len(headers)}."
            )

    column_summary: list[dict[str, Any]] = []
    for col_idx, name in enumerate(headers):
        types: set[str] = set()
        empty_count = 0
        samples: list[str] = []
        for entry in data_rows:
            if col_idx >= len(entry["values"]):
                continue
            typed = infer_value(entry["values"][col_idx], infer_types=infer_types)
            kind = _value_kind(typed)
            if kind == "empty" or (typed == "" and not infer_types):
                empty_count += 1
            else:
                types.add(kind)
                preview = str(typed).lower() if isinstance(typed, bool) else str(typed)
                if len(samples) < 3 and preview not in samples:
                    samples.append(preview)
        if not types:
            inferred_type = "empty"
        elif len(types) == 1:
            inferred_type = next(iter(types))
        elif types == {"integer", "number"}:
            inferred_type = "number"
        else:
            inferred_type = "mixed"
        column_summary.append(
            {
                "name": name or f"column_{col_idx + 1}",
                "inferred_type": inferred_type,
                "empty_count": empty_count,
                "samples": samples,
            }
        )

    return {
        "valid": len(issues) == 0,
        "delimiter": resolved_delim,
        "headers": headers,
        "rows": data_rows,
        "issues": issues,
        "warnings": warnings,
        "uniform_row_width": uniform_row_width,
        "column_summary": column_summary,
        "record_count": len(data_rows),
    }


def to_json_records(table: dict[str, Any], infer_types: bool = True) -> list[dict[str, Any]]:
    if not table.get("valid"):
        return []
    headers = table["headers"]
    return [
        {header: infer_value(entry["values"][idx], infer_types=infer_types) for idx, header in enumerate(headers)}
        for entry in table["rows"]
    ]


def _quote_field(raw: Any, delimiter: str) -> str:
    text = "" if raw is None else str(raw)
    if delimiter in text or '"' in text or "\n" in text or "\r" in text:
        return '"' + text.replace('"', '""') + '"'
    return text


def serialize_delimited(headers: list[str], rows: list[Any], delimiter: str = ",") -> str:
    delim = delimiter if delimiter in SUPPORTED_DELIMITERS else ","
    lines = [delim.join(_quote_field(cell, delim) for cell in headers)]
    for entry in rows:
        vals = entry["values"] if isinstance(entry, dict) else entry
        lines.append(delim.join(_quote_field(cell, delim) for cell in vals))
    return "\n".join(lines) + "\n"


def normalize_file_name(name: str, ext: str) -> str:
    base = re.split(r"[/\\]", (name or "export").strip())[-1].lstrip(".")
    stem = re.sub(r"\.[^.]+$", "", base) or "export"
    return f"{stem}.{ext}"


def format_json_records(records: list[dict[str, Any]]) -> str:
    return json.dumps(records, indent=2, ensure_ascii=False, separators=(",", ": "), allow_nan=False) + "\n"


def compute_sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def build_csv_metadata(table: dict[str, Any], file_name: str = "export.csv") -> dict[str, Any] | None:
    if not table.get("valid"):
        return None
    return {
        "artifact_type": "csv",
        "schema_version": "1.0.0",
        "file_name": normalize_file_name(file_name, "csv"),
        "mime_type": "text/csv",
        "encoding": "utf-8",
        "delimiter": table["delimiter"],
        "has_header_row": True,
        "column_count": len(table["headers"]),
        "row_count": len(table["rows"]),
        "uniform_row_width": True,
    }


def build_json_metadata(
    records: list[dict[str, Any]],
    file_name: str = "export.json",
    checksum_hex: str | None = None,
) -> dict[str, Any]:
    digest = checksum_hex or compute_sha256_hex(format_json_records(records))
    return {
        "artifact_type": "json",
        "schema_version": "1.0.0",
        "file_name": normalize_file_name(file_name, "json"),
        "mime_type": "application/json",
        "record_count": len(records),
        "strict_contract": True,
        "checksum_sha256": digest,
    }


def build_envelope(artifact_type: str, payload: dict[str, Any], root: Path = ROOT) -> dict[str, Any]:
    manifest = json.loads((root / "skillpack_manifest.json").read_text(encoding="utf-8"))
    registry = json.loads((root / "skill_registry.json").read_text(encoding="utf-8"))
    skill = next(
        (s for s in registry["skills"] if artifact_type in s.get("artifact_types", [])),
        None,
    )
    if skill is None:
        raise ValueError(f"No registered skill found for artifact_type '{artifact_type}'.")
    return {
        "skill_id": skill["skill_id"],
        "artifact_type": artifact_type,
        "payload": payload,
        "validation": {
            "qa_gates_checked": [skill["qa_gate_id"]],
            "status": "pass",
        },
        "trace": {
            "created_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "manifest_version": manifest["version"],
        },
    }


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="Path to CSV/TSV file, or '-' to read UTF-8 text from stdin.")
    parser.add_argument(
        "--delimiter",
        choices=["auto", "comma", "tab", "semicolon"],
        default="auto",
        help="Input delimiter (default: auto).",
    )
    parser.add_argument("--to", choices=["json", "csv", "tsv"], default="json", dest="target_format")
    parser.add_argument("--infer-types", action="store_true", help="Infer JSON integers, floats, booleans, and nulls.")
    parser.add_argument("--file-name", help="Logical file name for contract metadata.")
    parser.add_argument("--emit-envelope", choices=["csv", "json"], help="Emit a schema-validated artifact envelope.")
    parser.add_argument("--check-only", action="store_true", help="Validate structure and print summary JSON without records.")
    parser.add_argument("--allow-policy-terms", action="store_true", help="Skip INTEGRITY_POLICY.md forbidden-term gate.")
    args = parser.parse_args(argv)

    try:
        if args.input == "-":
            raw_text = sys.stdin.read()
            default_name = "stdin.csv"
        else:
            path = Path(args.input)
            if not path.is_file():
                print(
                    json.dumps({"status": "fail", "errors": [f"Input file not found: {path}"]}, indent=2),
                    file=sys.stderr,
                )
                return 1
            raw_text = path.read_text(encoding="utf-8")
            default_name = path.name
    except (UnicodeDecodeError, OSError) as exc:
        print(
            json.dumps({"status": "fail", "errors": [f"Failed to read UTF-8 input: {exc}"]}, indent=2),
            file=sys.stderr,
        )
        return 1

    if not args.allow_policy_terms:
        violations = scan_policy_violations(raw_text, root=root)
        if violations:
            print(
                json.dumps(
                    {
                        "status": "fail",
                        "errors": [f"Policy violation: forbidden term(s) detected: {', '.join(violations)}"],
                    },
                    indent=2,
                ),
                file=sys.stderr,
            )
            return 1

    delim = DELIMITER_NAMES[args.delimiter]
    table = inspect_table(raw_text, delimiter=delim, infer_types=args.infer_types)
    file_name = args.file_name or default_name

    if not table["valid"]:
        print(
            json.dumps(
                {
                    "status": "fail",
                    "delimiter": table["delimiter"],
                    "issues": table["issues"],
                    "warnings": table["warnings"],
                },
                indent=2,
            ),
            file=sys.stderr,
        )
        return 1

    records = to_json_records(table, infer_types=args.infer_types)
    json_text = format_json_records(records)
    checksum = compute_sha256_hex(json_text)

    if args.emit_envelope:
        if args.emit_envelope == "csv":
            payload = build_csv_metadata(table, file_name=file_name)
        else:
            payload = build_json_metadata(records, file_name=file_name, checksum_hex=checksum)
        assert payload is not None
        envelope = build_envelope(args.emit_envelope, payload, root=root)
        errors, _checked = validate_artifact_data(envelope, root=root)
        if errors:
            print(json.dumps({"status": "fail", "errors": errors}, indent=2), file=sys.stderr)
            return 1
        print(json.dumps(envelope, indent=2, ensure_ascii=False))
        return 0

    if args.check_only:
        summary = {
            "status": "pass",
            "delimiter": table["delimiter"],
            "column_count": len(table["headers"]),
            "row_count": len(table["rows"]),
            "uniform_row_width": table["uniform_row_width"],
            "checksum_sha256": checksum,
            "columns": table["column_summary"],
            "warnings": table["warnings"],
        }
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        return 0

    if args.target_format == "csv":
        sys.stdout.write(serialize_delimited(table["headers"], table["rows"], ","))
    elif args.target_format == "tsv":
        sys.stdout.write(serialize_delimited(table["headers"], table["rows"], "\t"))
    else:
        sys.stdout.write(json_text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
