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

ROOT = Path(__file__).resolve().parents[1]

ARTIFACT_TYPE_ALIASES: dict[str, list[str]] = {
    "docx": ["docx", "word"],
    "md": ["md", "markdown"],
    "pdf": ["pdf"],
    "xlsx": ["xlsx", "spreadsheet", "workbook", "excel"],
    "csv": ["csv"],
    "json": ["json"],
    "yaml": ["yaml", "yml"],
    "yml": ["yml", "yaml"],
    "toml": ["toml"],
    "pptx": ["pptx", "slides", "presentation", "deck"],
    "mmd": ["mmd", "mermaid"],
    "puml": ["puml", "plantuml"],
    "png": ["png", "image"],
    "jpg": ["jpg", "jpeg", "image"],
    "svg": ["svg", "vector"],
    "gif": ["gif", "animated gif"],
    "mp4": ["mp4", "video"],
    "webm": ["webm", "video"],
    "py": ["py", "python"],
    "sh": ["sh", "bash", "shell"],
    "docker": ["docker", "container", "containerize"],
    "compose": ["compose", "docker-compose"],
    "ipynb": ["ipynb", "notebook", "jupyter notebook"],
    "prompt-contract": ["prompt-contract", "prompt contract"],
    "html": ["html", "webpage"],
    "json-schema": ["json-schema", "json schema", "schema"],
    "openapi": ["openapi", "swagger"],
}

ARTIFACT_SCHEMA_FILES: dict[str, str] = {
    "docx": "docx.schema.json",
    "pdf": "pdf.schema.json",
    "xlsx": "xlsx.schema.json",
    "json": "json.schema.json",
    "yaml": "config.schema.json",
    "yml": "config.schema.json",
    "toml": "config.schema.json",
    "ini": "config.schema.json",
    "csv": "csv.schema.json",
    "html": "html.schema.json",
    "md": "markdown.schema.json",
    "markdown": "markdown.schema.json",
    "pptx": "pptx.schema.json",
    "mmd": "diagram.schema.json",
    "puml": "diagram.schema.json",
    "py": "code.schema.json",
    "sh": "code.schema.json",
    "docker": "container.schema.json",
    "compose": "container.schema.json",
    "ipynb": "notebook.schema.json",
    "png": "media.schema.json",
    "jpg": "media.schema.json",
    "svg": "media.schema.json",
    "gif": "media.schema.json",
    "mp4": "media.schema.json",
    "webm": "media.schema.json",
    "prompt-contract": "prompt_contract.schema.json",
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

    return {
        "manifest": manifest,
        "router": _load_json(router_path),
        "registry": _load_json(registry_path),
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
        elif any(_phrase_in_text(alias, lowered_prompt, tokens) for alias in aliases):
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
    if explicit_transform and not explicit_transform_hit:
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
    ranked: list[tuple[int, int, dict[str, Any]]] = []
    for idx, sid in enumerate(candidate_ids):
        skill = skill_map.get(sid)
        if not skill:
            continue
        atypes = [a.lower() for a in skill.get("artifact_types", [])]
        matched_lower = {m.lower() for m in matched_outputs}
        composite_targets = {"ipynb", "docker", "compose", "prompt-contract", "json-schema", "openapi"}
        specificity = 0
        for at in atypes:
            aliases = ARTIFACT_TYPE_ALIASES.get(at, [at])
            if norm_explicit and (norm_explicit == at or norm_explicit in aliases):
                specificity += 100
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
        ranked.append((specificity, -idx, skill))
    ranked.sort(reverse=True)
    return [item[2] for item in ranked]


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

    if not candidates or not candidates[0]["meets_threshold"]:
        supported_outputs = sorted(
            {
                out
                for node in routing_table
                for out in node.get("output_types", [])
            }
        )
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
    """Build an ArtifactEnvelope object matching schemas/artifact_envelope.schema.json."""
    if routing_result.get("status") != "routed":
        raise ValueError(
            f"Cannot build artifact envelope for non-routed status: {routing_result.get('status')}"
        )
    skill = routing_result["selected_skill"]
    gate = routing_result["qa_gate"]
    gates_checked = [gate["qa_gate_id"], gate["global_policy_gate"]]
    return {
        "skill_id": skill["skill_id"],
        "artifact_type": routing_result["selected_output_type"],
        "payload": payload if payload is not None else {},
        "validation": {
            "qa_gates_checked": gates_checked,
            "status": "pass",
            "notes": [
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
