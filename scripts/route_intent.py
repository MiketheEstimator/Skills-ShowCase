#!/usr/bin/env python3
"""Deterministic intent router and execution bundle resolver for 2IT SKILLS Showcase.

Implements the five-stage operational loop documented in BOOTSTRAP.md and
INJECTION_PROTOCOL.md:
  1. Intent analysis against maps/router_rules.json
  2. Skill resolution from skill_registry.json
  3. Execution overlay selection from spells/skill_sheets/index.json
  4. Schema contract resolution from schemas/
  5. QA gate & INTEGRITY_POLICY.md fail-closed compliance verification
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

if __package__:
    from .validate_artifact import ARTIFACT_SCHEMA_MAP as ARTIFACT_SCHEMA_FILES
else:  # Direct invocation via python scripts/route_intent.py
    from validate_artifact import ARTIFACT_SCHEMA_MAP as ARTIFACT_SCHEMA_FILES

ROOT = Path(__file__).resolve().parents[1]

ARTIFACT_TYPE_ALIASES: dict[str, list[str]] = {
    "docx": ["docx", "word"],
    "md": ["md", "markdown"],
    "pdf": ["pdf"],
    "xlsx": ["xlsx", "spreadsheet", "workbook", "excel"],
    "csv": ["csv"],
    "json": ["json"],
    "yaml": ["yaml"],
    "yml": ["yml"],
    "toml": ["toml"],
    "ini": ["ini", "ini file", "cfg", "setup.cfg", "configparser"],
    "sql": ["sql", "sql script", "ddl", "dml", "migration script"],
    "sqlite": ["sqlite", "sqlite database", "offline database"],
    "pptx": ["pptx", "slides", "presentation", "deck"],
    "mmd": ["mmd", "mermaid"],
    "puml": ["puml", "plantuml"],
    "png": ["png", "image"],
    "jpg": ["jpg", "jpeg"],
    "svg": ["svg", "vector"],
    "gif": ["gif", "animated gif"],
    "mp4": ["mp4", "video"],
    "webm": ["webm"],
    "py": ["py", "python"],
    "sh": ["sh", "bash", "shell"],
    "docker": ["docker", "container", "containerize"],
    "compose": ["compose", "docker-compose"],
    "ipynb": ["ipynb", "notebook", "jupyter notebook"],
    "prompt-contract": ["prompt-contract", "prompt contract"],
    "html": ["html", "webpage"],
    "xml": ["xml"],
    "zip": ["zip", "zip archive", "zip bundle"],
    "json-schema": ["json-schema", "json schema", "schema"],
    "openapi": ["openapi", "swagger", "api schema"],
    "validation-report": ["validation-report", "validation report", "qa report"],
    "qa-gate": ["qa-gate", "qa gate"],
    "skill-template": ["skill-template", "skill template", "skill sheet"],
    "session-state": ["session-state", "session state", "workflow memory"],
    "correction-log": ["correction-log", "correction log", "correction loop"],
    "evidence-review": [
        "evidence-review", "evidence review", "evidence ledger", "citation audit",
        "source review", "check citations", "verify a claim",
    ],
    "specification": ["specification", "spec compiler", "compile a spec", "product spec", "technical brief"],
    "scenario-model": [
        "scenario-model", "scenario model", "terrain", "simulation",
        "sensitivity analysis", "compare scenarios",
    ],
}


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_forbidden_terms(root: Path = ROOT) -> list[str]:
    """Load forbidden policy terms from INTEGRITY_POLICY.md without hardcoding literals."""
    policy_path = root / "INTEGRITY_POLICY.md"
    if not policy_path.exists():
        return []
    terms: list[str] = []
    in_forbidden = False
    for raw_line in policy_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if line.startswith("## "):
            in_forbidden = line.lower().startswith("## forbidden terms")
            continue
        if in_forbidden and line.startswith("- "):
            term = line[2:].strip().lower()
            if term:
                terms.append(term)
    return terms


def scan_policy_violations(text: str, root: Path = ROOT) -> list[str]:
    """Return any INTEGRITY_POLICY.md forbidden terms present in text."""
    lowered = text.lower()
    violations: list[str] = []
    for term in load_forbidden_terms(root=root):
        if term in lowered:
            violations.append(term)
    return violations


def load_skillpack_context(root: Path = ROOT) -> dict[str, Any]:
    """Load manifest, registry, router rules, QA gates, and skill sheets index."""
    manifest = _load_json(root / "skillpack_manifest.json")
    index = manifest.get("manifest_index", {})

    router_path = root / index.get("router", "./maps/router_rules.json")
    registry_path = root / index.get("skills_registry", "./skill_registry.json")
    sheets_path = root / index.get("skill_sheets_index", "./spells/skill_sheets/index.json")
    qa_path = root / index.get("qa_gates", "./ontology/qa_gates.json")
    schemas_dir = root / index.get("schemas", "./schemas/")

    router = _load_json(router_path)
    registry = _load_json(registry_path)
    # Nodes can advertise a subset of their skills' formats. Expose the same
    # effective list to scoring, --list-routes, and clarification responses.
    by_id = {s["skill_id"]: s["artifact_types"] for s in registry["skills"]}
    for node in router["routing_table"]:
        outputs = list(node["output_types"])
        for sid in node["target_skill_ids"]:
            outputs.extend(by_id.get(sid, []))
        node["output_types"] = list(dict.fromkeys(outputs))

    return {
        "manifest": manifest,
        "router": router,
        "registry": registry,
        "sheets_index": _load_json(sheets_path),
        "qa_gates": _load_json(qa_path),
        "schemas_dir": schemas_dir,
    }


def _phrase_in_text(phrase: str, lowered_text: str, tokens: set[str]) -> bool:
    norm = phrase.strip().lower()
    if not norm:
        return False
    if " " in norm or "-" in norm:
        return bool(re.search(rf"(?<![a-z0-9]){re.escape(norm)}(?![a-z0-9])", lowered_text))
    return norm in tokens


def _requested_output(prompt: str, supported: list[str]) -> tuple[str | None, bool]:
    """Return a single named destination and whether a conversion is ambiguous."""
    aliases = {
        alias: output
        for output in supported
        for alias in ARTIFACT_TYPE_ALIASES.get(output, [output])
    }
    # Consume longer phrases as a unit, e.g. JSON schema before JSON.
    terms = "|".join(map(re.escape, sorted(aliases, key=len, reverse=True)))
    if not terms:
        return None, False

    def mentions(text: str) -> set[str]:
        matches = set(re.findall(rf"(?<![a-z0-9])(?:{terms})(?![a-z0-9])", text))
        specific = matches - {"image", "video", "schema"}
        return {aliases[m] for m in specific or matches}

    arrow_parts = re.split(r"->|→", prompt)
    conv_match = re.search(r"\b(?:convert|transform|export|translate)\b", prompt)
    conversion = len(arrow_parts) > 1 or bool(conv_match)

    if len(arrow_parts) > 1:
        after_arrow = re.split(r"\b(?:to|into|as)\b", arrow_parts[-1])[0]
        targets = mentions(re.split(r"\bfrom\b", after_arrow)[0])
        if targets or mentions(arrow_parts[-2]):
            return (next(iter(targets)), False) if len(targets) == 1 else (None, True)

    clause = prompt[conv_match.start():] if conv_match else prompt
    parts = re.split(r"\b(?:to|into|as)\b", clause)
    if len(parts) > 1:
        if re.search(r"\bfrom\b", parts[0]):
            before_first_from = mentions(re.split(r"\bfrom\b", parts[0], maxsplit=1)[0])
            if before_first_from:
                return (
                    (next(iter(before_first_from)), False)
                    if len(before_first_from) == 1
                    else (None, True)
                )
        first_targets = mentions(re.split(r"\bfrom\b", parts[1])[0])
        if first_targets:
            return (next(iter(first_targets)), False) if len(first_targets) == 1 else (None, True)
        if conversion and mentions(parts[0]):
            return None, True
        for segment in parts[2:]:
            seg_targets = mentions(re.split(r"\bfrom\b", segment)[0])
            if seg_targets:
                return (next(iter(seg_targets)), False) if len(seg_targets) == 1 else (None, True)

    from_parts = re.split(r"\bfrom\b", clause, maxsplit=1)
    targets = mentions(from_parts[0]) if len(from_parts) > 1 else mentions(prompt)
    if len(targets) == 1:
        return next(iter(targets)), False
    return None, conversion and (len(targets) > 1 or len(from_parts) > 1)


def _infer_output_matches(
    node_outputs: list[str],
    lowered_prompt: str,
    tokens: set[str],
    explicit_output: str | None,
) -> tuple[list[str], bool]:
    matched: list[str] = []
    explicit_hit = False
    norm_explicit = explicit_output.strip().lower() if explicit_output else None

    for out_type in node_outputs:
        key = out_type.lower()
        aliases = ARTIFACT_TYPE_ALIASES.get(key, [key])
        if norm_explicit and (norm_explicit == key or norm_explicit in aliases):
            explicit_hit = True
            if out_type not in matched:
                matched.append(out_type)
        elif not norm_explicit and any(_phrase_in_text(alias, lowered_prompt, tokens) for alias in aliases):
            if out_type not in matched:
                matched.append(out_type)
    return matched, explicit_hit


def _score_node(
    node: dict[str, Any],
    lowered_prompt: str,
    tokens: set[str],
    explicit_output: str | None,
    explicit_transform: str | None,
) -> dict[str, Any]:
    triggers = node.get("intent_triggers", [])
    outputs = node.get("output_types", [])
    transforms = node.get("transformation_types", [])

    matched_triggers = [
        trig for trig in triggers if _phrase_in_text(trig, lowered_prompt, tokens)
    ]
    matched_outputs, explicit_output_hit = _infer_output_matches(
        outputs, lowered_prompt, tokens, explicit_output
    )

    matched_transforms: list[str] = []
    explicit_transform_hit = False
    norm_transform = explicit_transform.strip().lower() if explicit_transform else None
    for tr in transforms:
        tr_lower = tr.lower()
        if norm_transform and tr_lower == norm_transform:
            explicit_transform_hit = True
            matched_transforms.append(tr)
        elif _phrase_in_text(tr_lower, lowered_prompt, tokens):
            matched_transforms.append(tr)

    score = 0.0
    if explicit_output_hit:
        score = 0.85
        score += min(0.10, 0.05 * len(matched_triggers))
        score += min(0.05, 0.05 * len(matched_transforms))
    else:
        if matched_triggers:
            score += min(0.76, 0.62 + 0.14 * (len(matched_triggers) - 1))
        if matched_outputs:
            score += min(0.20, 0.20 * len(matched_outputs))
        if matched_transforms:
            score += min(0.12, 0.08 + 0.04 * (len(matched_transforms) - 1))

    if explicit_output and not explicit_output_hit:
        score *= 0.25
    if explicit_transform and not explicit_transform_hit and not explicit_output_hit:
        score *= 0.85

    score = round(min(1.0, score), 4)
    threshold = float(node.get("confidence_threshold", 0.8))

    return {
        "node": node.get("node"),
        "score": score,
        "confidence_threshold": threshold,
        "meets_threshold": score >= threshold,
        "matched_triggers": matched_triggers,
        "matched_outputs": matched_outputs,
        "matched_transforms": matched_transforms,
        "target_skill_ids": list(node.get("target_skill_ids", [])),
        "playbook_ref": node.get("playbook_ref"),
    }


def _select_skill_sheet(
    skill: dict[str, Any], sheets: list[dict[str, Any]]
) -> dict[str, Any] | None:
    playbook_ref = skill.get("playbook_ref")
    category = skill.get("category")

    for sheet in sheets:
        if sheet.get("primary_playbook_ref") == playbook_ref and sheet.get("track") == category:
            return sheet
    for sheet in sheets:
        if sheet.get("primary_playbook_ref") == playbook_ref:
            return sheet
    for sheet in sheets:
        if sheet.get("track") == category:
            return sheet
    return None


def _resolve_schema_ref(
    artifact_type: str, schemas_dir: Path, root: Path
) -> str:
    schema_name = ARTIFACT_SCHEMA_FILES.get(artifact_type.lower())
    if schema_name:
        candidate = schemas_dir / schema_name
        if candidate.exists():
            return "./" + str(candidate.relative_to(root)).replace("\\", "/")
    envelope = schemas_dir / "artifact_envelope.schema.json"
    if envelope.exists():
        return "./" + str(envelope.relative_to(root)).replace("\\", "/")
    return "./schemas/artifact_envelope.schema.json"


def _rank_skills_for_node(
    candidate_ids: list[str],
    skill_map: dict[str, dict[str, Any]],
    matched_outputs: list[str],
    lowered_prompt: str,
    tokens: set[str],
    explicit_output: str | None,
) -> list[dict[str, Any]]:
    norm_explicit = explicit_output.strip().lower() if explicit_output else None
    ranked: list[tuple[bool, int, int, dict[str, Any]]] = []
    for idx, sid in enumerate(candidate_ids):
        skill = skill_map.get(sid)
        if not skill:
            continue
        atypes = [a.lower() for a in skill.get("artifact_types", [])]
        matched_lower = {m.lower() for m in matched_outputs}
        composite_targets = {"ipynb", "docker", "compose", "prompt-contract", "json-schema", "openapi"}
        specificity = 0
        supports_requested = False
        for at in atypes:
            aliases = ARTIFACT_TYPE_ALIASES.get(at, [at])
            if norm_explicit and (norm_explicit == at or norm_explicit in aliases):
                supports_requested = True
            if at in matched_lower:
                specificity += 40
                if at in composite_targets:
                    specificity += 20
            for alias in aliases:
                if _phrase_in_text(alias, lowered_prompt, tokens):
                    specificity += 90 if (" " in alias or "-" in alias) else 25
                    break
        for word in re.findall(r"[a-z0-9]+", skill.get("canonical_name", "").lower()):
            if word in tokens and word not in {"workflow", "generation", "artifact"}:
                specificity += 8
        ranked.append((supports_requested, specificity, -idx, skill))
    ranked.sort(reverse=True)
    return [item[-1] for item in ranked]


def route_intent(
    prompt: str,
    *,
    output_type: str | None = None,
    transform: str | None = None,
    root: Path = ROOT,
    strict_policy: bool = True,
) -> dict[str, Any]:
    """Resolve an intent prompt through router rules, registry, sheets, schemas, and QA gates."""
    combined_input = " ".join(part for part in [prompt, output_type or "", transform or ""] if part)
    if strict_policy:
        violations = scan_policy_violations(combined_input, root=root)
        if violations:
            return {
                "status": "blocked_policy_violation",
                "error_code": "ERR_POLICY_001",
                "qa_gate_id": "QA_GATE_SHOWCASE_CONTAMINATION",
                "violations": violations,
                "fallback_action": "REJECT_CONTAMINATED_INPUT",
            }

    ctx = load_skillpack_context(root=root)
    lowered_prompt = prompt.lower()
    tokens = set(re.findall(r"[a-z0-9_-]+", lowered_prompt))
    # Also include hyphen-split subtokens so e.g. "prompt-contract" hits both
    for tok in list(tokens):
        if "-" in tok:
            tokens.update(tok.split("-"))

    routing_table = ctx["router"].get("routing_table", [])
    fallback_action = ctx["router"].get(
        "fallback_action", "REQUEST_CLARIFICATION_WITH_EXPECTED_OUTPUT_TYPE"
    )
    supported_outputs = sorted({out for node in routing_table for out in node["output_types"]})
    ambiguous = False
    if not output_type:
        output_type, ambiguous = _requested_output(lowered_prompt, supported_outputs)

    candidates = [
        _score_node(node, lowered_prompt, tokens, output_type, transform)
        for node in routing_table
    ]
    candidates.sort(
        key=lambda c: (
            c["meets_threshold"],
            c["score"],
            len(c["matched_outputs"]),
            len(c["matched_triggers"]),
        ),
        reverse=True,
    )

    if ambiguous or not candidates or not candidates[0]["meets_threshold"]:
        return {
            "status": "clarification_required",
            "fallback_action": fallback_action,
            "supported_output_types": supported_outputs,
            "candidates": candidates,
        }

    winner = candidates[0]
    skills = ctx["registry"].get("skills", [])
    skill_map = {s["skill_id"]: s for s in skills if "skill_id" in s}
    ranked_skills = _rank_skills_for_node(
        winner["target_skill_ids"],
        skill_map,
        winner["matched_outputs"],
        lowered_prompt,
        tokens,
        output_type,
    )
    selected_skill = ranked_skills[0] if ranked_skills else None
    if not selected_skill:
        return {
            "status": "clarification_required",
            "fallback_action": fallback_action,
            "candidates": candidates,
        }

    selected_output = (
        output_type.lower()
        if output_type and output_type.lower() in [a.lower() for a in selected_skill.get("artifact_types", [])]
        else next(
            (
                at
                for at in selected_skill.get("artifact_types", [])
                if at.lower() in [m.lower() for m in winner["matched_outputs"]]
            ),
            selected_skill.get("artifact_types", ["json"])[0],
        )
    )

    sheets = ctx["sheets_index"].get("skill_sheets", [])
    sheet = _select_skill_sheet(selected_skill, sheets)
    qa_checks = ctx["qa_gates"].get("qa_checks", {})
    qa_gate_id = selected_skill.get("qa_gate_id")
    gate_rules = qa_checks.get(qa_gate_id, [])
    contamination_rules = qa_checks.get("QA_GATE_SHOWCASE_CONTAMINATION", [])
    schema_ref = _resolve_schema_ref(selected_output, ctx["schemas_dir"], root)

    return {
        "status": "routed",
        "manifest_version": ctx["manifest"].get("version", "4.0.0"),
        "route": winner,
        "selected_skill": selected_skill,
        "alternate_skills": [s["skill_id"] for s in ranked_skills[1:]],
        "selected_output_type": selected_output,
        "skill_sheet": sheet,
        "schema_ref": schema_ref,
        "envelope_schema_ref": "./schemas/artifact_envelope.schema.json",
        "qa_gate": {
            "qa_gate_id": qa_gate_id,
            "checks": gate_rules,
            "global_policy_gate": "QA_GATE_SHOWCASE_CONTAMINATION",
            "global_policy_checks": contamination_rules,
        },
        "candidates": candidates,
    }


def build_artifact_envelope(
    routing_result: dict[str, Any],
    *,
    payload: Any = None,
    model: str = "deterministic-router",
) -> dict[str, Any]:
    """Scaffold a route plan. No artifact checks or QA gates have run yet."""
    if routing_result.get("status") != "routed":
        raise ValueError(
            f"Cannot build artifact envelope for non-routed status: {routing_result.get('status')}"
        )
    skill = routing_result["selected_skill"]
    return {
        "skill_id": skill["skill_id"],
        "artifact_type": routing_result["selected_output_type"],
        "payload": payload if payload is not None else {},
        "validation": {
            "qa_gates_checked": [],
            "status": "warn",
            "notes": [
                "Route plan only. Payload validation and QA gates are pending.",
                f"Routed via node {routing_result['route']['node']} (score={routing_result['route']['score']}).",
                f"Target schema contract: {routing_result['schema_ref']}.",
            ],
        },
        "trace": {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "model": model,
            "manifest_version": routing_result.get("manifest_version", "4.0.0"),
        },
    }


def list_routes_summary(root: Path = ROOT) -> dict[str, Any]:
    """Return a structured summary of routing nodes, skills, sheets, and schemas."""
    ctx = load_skillpack_context(root=root)
    return {
        "skillpack_name": ctx["manifest"].get("skillpack_name"),
        "version": ctx["manifest"].get("version"),
        "nodes": [
            {
                "node": n.get("node"),
                "confidence_threshold": n.get("confidence_threshold"),
                "output_types": n.get("output_types", []),
                "transformation_types": n.get("transformation_types", []),
                "target_skill_ids": n.get("target_skill_ids", []),
            }
            for n in ctx["router"].get("routing_table", [])
        ],
        "fallback_action": ctx["router"].get("fallback_action"),
        "skill_count": len(ctx["registry"].get("skills", [])),
        "sheet_count": len(ctx["sheets_index"].get("skill_sheets", [])),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Deterministic intent router for the 2IT SKILLS Showcase."
    )
    parser.add_argument("--prompt", help="Natural-language request prompt to route.")
    parser.add_argument("--output-type", help="Explicit expected artifact output type (e.g. pdf, json, pptx).")
    parser.add_argument("--transform", help="Explicit transformation type (e.g. validate, convert, generate).")
    parser.add_argument("--emit-envelope", action="store_true", help="Include a scaffolded ArtifactEnvelope in output.")
    parser.add_argument("--list-routes", action="store_true", help="Print configured router nodes and exit.")
    parser.add_argument("--json", action="store_true", help="Output structured JSON.")
    parser.add_argument("--no-strict-policy", action="store_true", help="Disable fail-closed policy blocking.")
    args = parser.parse_args(argv)

    if args.list_routes:
        summary = list_routes_summary()
        if args.json:
            print(json.dumps(summary, indent=2))
        else:
            print(f"{summary['skillpack_name']} v{summary['version']} ({summary['skill_count']} skills, {summary['sheet_count']} sheets)")
            for node in summary["nodes"]:
                print(f"- {node['node']} (threshold={node['confidence_threshold']}): outputs={node['output_types']} -> {node['target_skill_ids']}")
        return 0

    if not args.prompt:
        parser.error("Either --prompt or --list-routes must be supplied.")

    result = route_intent(
        args.prompt,
        output_type=args.output_type,
        transform=args.transform,
        strict_policy=not args.no_strict_policy,
    )

    if args.emit_envelope and result.get("status") == "routed":
        result["artifact_envelope"] = build_artifact_envelope(result)

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        status = result.get("status")
        if status == "routed":
            skill = result["selected_skill"]
            sheet = result.get("skill_sheet") or {}
            print(f"STATUS: routed")
            print(f"NODE:   {result['route']['node']} (score={result['route']['score']} >= {result['route']['confidence_threshold']})")
            print(f"SKILL:  {skill['skill_id']} ({skill['canonical_name']})")
            print(f"OUTPUT: {result['selected_output_type']}")
            print(f"SHEET:  {sheet.get('sheet_id', 'none')} -> {sheet.get('sheet_ref', 'none')}")
            print(f"SCHEMA: {result['schema_ref']}")
            print(f"GATE:   {result['qa_gate']['qa_gate_id']} + {result['qa_gate']['global_policy_gate']}")
            if args.emit_envelope:
                print(json.dumps(result["artifact_envelope"], indent=2))
        elif status == "blocked_policy_violation":
            print(f"STATUS: blocked_policy_violation ({result['error_code']})")
            print(f"GATE:   {result['qa_gate_id']}")
            print(f"ACTION: {result['fallback_action']}")
        else:
            print(f"STATUS: {status}")
            print(f"ACTION: {result.get('fallback_action')}")
            print(f"SUPPORTED OUTPUTS: {', '.join(result.get('supported_output_types', []))}")

    if result.get("status") == "blocked_policy_violation":
        return 2
    if result.get("status") == "clarification_required":
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
