#!/usr/bin/env python3
"""Repository-wide hygiene, link, policy-leak, and coverage audit for 2IT Skills Showcase.

Complements scripts/validate_integrity.py without duplicating its core schema checks:
- Public-facing URL / owner-handle leak scan across INTEGRITY_POLICY.md scope
- Internal HTML href/src/#fragment integrity across showcase, labs, and experiments
- Internal Markdown link integrity across docs and skill sheets (ignoring code fences)
- Experiment queue artifact path integrity (experiments/swarmite-queue/QUEUE.json)
- Cross-contract coverage metrics (unrouted skills, unused gates/categories, sheet parity)
- External catalog JSON structural validation (external/google_drive/catalog.json)
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]

PUBLIC_DOCS = (
    "README.md",
    "BOOTSTRAP.md",
    "INJECTION_PROTOCOL.md",
    "SKILL_TEMPLATE.md",
    "CATEGORY_MAP.md",
    "skillpack_manifest.json",
    "skill_registry.json",
    "maps/router_rules.json",
    "ontology/qa_gates.json",
    "spells/skill_sheets/index.json",
    "index.html",
)

QUEUE_REF_KEYS = (
    "protocol",
    "runner",
    "result_artifact",
    "evaluation_artifact",
    "mechanics_artifact",
    "screen_artifact",
    "training_artifact",
    "training_grid",
    "validation_artifact",
    "historical_artifact",
)

EXTERNAL_SCHEMES = ("http://", "https://", "mailto:", "data:", "blob:", "javascript:")


class _HtmlLinkParser(HTMLParser):
    """Collect document IDs (including duplicates) and local href/src references from an HTML file."""

    def __init__(self) -> None:
        super().__init__()
        self.ids: set[str] = set()
        self.id_order: list[str] = []
        self.refs: list[tuple[str, str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k: v for k, v in attrs if v is not None}
        if "id" in attr_map and attr_map["id"]:
            el_id = attr_map["id"]
            self.ids.add(el_id)
            self.id_order.append(el_id)
        for attr in ("href", "src"):
            val = attr_map.get(attr)
            if val:
                self.refs.append((tag, attr, val.strip()))


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _infer_owner_handle(root: Path) -> str | None:
    """Infer repository owner handle from git origin remote without hardcoding it."""
    if not (root / ".git").exists():
        return None
    try:
        proc = subprocess.run(
            ["git", "config", "--get", "remote.origin.url"],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    url = proc.stdout.strip()
    match = re.search(r"github\.com[:/]([A-Za-z0-9-]+)/(?:[^/\s]+?)(?:\.git)?$", url)
    return match.group(1).lower() if match else None


def _rel(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def _iter_public_scope_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for name in PUBLIC_DOCS:
        candidate = root / name
        if candidate.is_file():
            files.append(candidate)
    for folder in ("assets", "labs"):
        d = root / folder
        if d.is_dir():
            for path in sorted(d.rglob("*")):
                if path.is_file() and path.suffix in {".html", ".css", ".js", ".svg"}:
                    files.append(path)
    sheets_dir = root / "spells" / "skill_sheets"
    if sheets_dir.is_dir():
        files.extend(sorted(sheets_dir.glob("*.md")))
    return files


def audit_public_leaks(
    root: Path,
    errors: list[str],
    owner_handle: str | None = None,
) -> int:
    """Check public-facing files for repo URL or owner-handle leaks."""
    handle = owner_handle.lower().strip() if owner_handle else _infer_owner_handle(root)
    files = _iter_public_scope_files(root)
    for path in files:
        text = path.read_text(encoding="utf-8", errors="replace").lower()
        rel = _rel(path, root)
        if "github.com/" in text:
            errors.append(f"public_leak: {rel} contains a github.com/ URL")
        if handle and len(handle) >= 4 and handle in text:
            errors.append(f"public_leak: {rel} contains repository owner handle")
    return len(files)


def audit_html_links(root: Path, errors: list[str]) -> int:
    """Validate local href/src references, duplicate IDs, and same/cross-page #fragment IDs in HTML pages."""
    pages: list[Path] = []
    for candidate in (root / "index.html",):
        if candidate.is_file():
            pages.append(candidate)
    labs_dir = root / "labs"
    if labs_dir.is_dir():
        pages.extend(sorted(labs_dir.glob("*.html")))
    exp_dir = root / "experiments"
    if exp_dir.is_dir():
        pages.extend(sorted(exp_dir.glob("*/index.html")))

    resolved_root = root.resolve()
    parsed_pages: dict[Path, _HtmlLinkParser] = {}
    for page in pages:
        parser = _HtmlLinkParser()
        parser.feed(page.read_text(encoding="utf-8"))
        resolved_page = page.resolve()
        parsed_pages[resolved_page] = parser
        rel = _rel(page, root)
        seen_ids: set[str] = set()
        reported_dups: set[str] = set()
        for el_id in parser.id_order:
            if el_id in seen_ids and el_id not in reported_dups:
                errors.append(f"html_dup_id: {rel} contains duplicate id='{el_id}'")
                reported_dups.add(el_id)
            seen_ids.add(el_id)

    ref_count = 0
    for page in pages:
        parser = parsed_pages[page.resolve()]
        rel = _rel(page, root)
        for _tag, attr, raw in parser.refs:
            if raw.lower().startswith(EXTERNAL_SCHEMES):
                continue
            ref_count += 1
            if raw.startswith("#"):
                # Allow dynamic client routes like #skill-explorer/SKILL_ID by validating the anchor root.
                frag = unquote(raw[1:].split("/", 1)[0])
                if frag and frag not in parser.ids:
                    errors.append(f"html_link: {rel} {attr}='{raw}' targets missing id '{frag}'")
                continue
            before_frag, sep, raw_frag = raw.partition("#")
            path_part = unquote(before_frag.split("?", 1)[0])
            if not path_part:
                continue
            target = (page.parent / path_part).resolve()
            if not target.is_relative_to(resolved_root):
                errors.append(f"html_link: {rel} {attr}='{raw}' escapes repository root")
            elif not target.exists():
                errors.append(f"html_link: {rel} {attr}='{raw}' target not found")
            elif sep and raw_frag and target in parsed_pages:
                frag = unquote(raw_frag.split("/", 1)[0])
                if frag and frag not in parsed_pages[target].ids:
                    errors.append(
                        f"html_link: {rel} {attr}='{raw}' targets missing id '{frag}' in {_rel(target, root)}"
                    )
    return ref_count


def _strip_code_fences(markdown: str) -> str:
    """Remove fenced code blocks so sample snippets are not treated as live links."""
    lines: list[str] = []
    in_fence = False
    for line in markdown.splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if not in_fence:
            lines.append(line)
    return "\n".join(lines)


def audit_markdown_links(root: Path, errors: list[str]) -> int:
    """Validate relative Markdown links across top-level README, skill sheets, and experiment READMEs."""
    docs: list[Path] = []
    readme = root / "README.md"
    if readme.is_file():
        docs.append(readme)
    sheets_dir = root / "spells" / "skill_sheets"
    if sheets_dir.is_dir():
        docs.extend(sorted(sheets_dir.glob("*.md")))
    exp_dir = root / "experiments"
    if exp_dir.is_dir():
        docs.extend(sorted(exp_dir.glob("*/README.md")))

    resolved_root = root.resolve()
    link_count = 0
    for doc in docs:
        cleaned = _strip_code_fences(doc.read_text(encoding="utf-8", errors="replace"))
        rel = _rel(doc, root)
        for match in re.finditer(r"\[[^\]]*\]\(([^)\s]+)(?:\s+[\"'][^\"']*[\"'])?\)", cleaned):
            href = match.group(1).strip()
            if not href or href.lower().startswith(EXTERNAL_SCHEMES) or href.startswith("#"):
                continue
            link_count += 1
            path_part = unquote(href.split("#", 1)[0].split("?", 1)[0])
            if not path_part:
                continue
            target = (doc.parent / path_part).resolve()
            if not target.is_relative_to(resolved_root):
                errors.append(f"markdown_link: {rel} -> '{href}' escapes repository root")
            elif not target.exists():
                errors.append(f"markdown_link: {rel} -> '{href}' target not found")
    return link_count


def audit_queue_references(root: Path, errors: list[str]) -> dict[str, int]:
    """Validate artifact path references inside experiments/swarmite-queue/QUEUE.json."""
    queue_path = root / "experiments" / "swarmite-queue" / "QUEUE.json"
    if not queue_path.is_file():
        return {"entries": 0, "refs_checked": 0}
    try:
        data = _load_json(queue_path)
    except json.JSONDecodeError as exc:
        errors.append(f"queue_ref: experiments/swarmite-queue/QUEUE.json invalid JSON ({exc})")
        return {"entries": 0, "refs_checked": 0}
    items = data.get("queue")
    if not isinstance(items, list):
        errors.append("queue_ref: QUEUE.json 'queue' field must be an array")
        return {"entries": 0, "refs_checked": 0}

    resolved_root = root.resolve()
    refs_checked = 0
    for item in items:
        if not isinstance(item, dict):
            continue
        item_id = item.get("id", "<unknown>")
        for key in QUEUE_REF_KEYS:
            val = item.get(key)
            if not isinstance(val, str) or not val.strip():
                continue
            refs_checked += 1
            target = (root / val).resolve()
            if not target.is_relative_to(resolved_root):
                errors.append(f"queue_ref: {item_id}.{key} escapes repository root ('{val}')")
            elif not target.is_file():
                errors.append(f"queue_ref: {item_id}.{key} missing file ('{val}')")
    return {"entries": len(items), "refs_checked": refs_checked}


def _load_declared_categories(root: Path) -> set[str]:
    cat_path = root / "CATEGORY_MAP.md"
    if not cat_path.is_file():
        return set()
    categories: set[str] = set()
    for line in cat_path.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^([a-z][a-z0-9_]*):\s+\S+", line.strip())
        if match:
            categories.add(match.group(1))
    return categories


def audit_coverage(
    root: Path,
    errors: list[str],
    warnings: list[str],
) -> dict[str, Any]:
    """Compute cross-contract coverage across registry, router, QA gates, categories, and sheets."""
    reg_path = root / "skill_registry.json"
    router_path = root / "maps" / "router_rules.json"
    qa_path = root / "ontology" / "qa_gates.json"
    sheets_path = root / "spells" / "skill_sheets" / "index.json"

    if not all(p.is_file() for p in (reg_path, router_path, qa_path, sheets_path)):
        return {}

    skills = _load_json(reg_path).get("skills", [])
    routing_table = _load_json(router_path).get("routing_table", [])
    qa_checks = _load_json(qa_path).get("qa_checks", {})
    sheets = _load_json(sheets_path).get("skill_sheets", [])
    declared_categories = _load_declared_categories(root)

    skill_ids = {s.get("skill_id") for s in skills if isinstance(s, dict) and s.get("skill_id")}
    routed_ids = {
        sid
        for node in routing_table
        if isinstance(node, dict)
        for sid in node.get("target_skill_ids", [])
    }
    unrouted = sorted(skill_ids - routed_ids)
    for sid in unrouted:
        errors.append(f"coverage: skill '{sid}' is not targeted by any routing_table node")

    used_gates = {s.get("qa_gate_id") for s in skills if isinstance(s, dict) and s.get("qa_gate_id")}
    unused_gates = sorted(set(qa_checks.keys()) - used_gates)
    for gate_id in unused_gates:
        warnings.append(f"coverage: QA gate '{gate_id}' is not referenced by any skill")

    used_categories = {s.get("category") for s in skills if isinstance(s, dict) and s.get("category")}
    unused_categories = sorted(declared_categories - used_categories)
    for category in unused_categories:
        warnings.append(f"coverage: category '{category}' in CATEGORY_MAP.md has no registered skills")

    sheet_playbooks = {
        s.get("primary_playbook_ref") for s in sheets if isinstance(s, dict) and s.get("primary_playbook_ref")
    }
    missing_exact_sheet = sorted(
        s["skill_id"]
        for s in skills
        if isinstance(s, dict) and s.get("skill_id") and s.get("playbook_ref") not in sheet_playbooks
    )
    for sid in missing_exact_sheet:
        warnings.append(f"coverage: skill '{sid}' has no skill sheet matching its playbook_ref")

    return {
        "skills": len(skill_ids),
        "routing_nodes": len(routing_table),
        "qa_gates": len(qa_checks),
        "skill_sheets": len(sheets),
        "categories_declared": len(declared_categories),
        "unrouted_skills": unrouted,
        "unused_qa_gates": unused_gates,
        "unused_categories": unused_categories,
        "skills_without_exact_sheet": missing_exact_sheet,
    }


def audit_drive_catalog(root: Path, errors: list[str]) -> int:
    """Validate external/google_drive/catalog.json structure when present."""
    catalog_path = root / "external" / "google_drive" / "catalog.json"
    if not catalog_path.is_file():
        return 0
    try:
        data = _load_json(catalog_path)
    except json.JSONDecodeError as exc:
        errors.append(f"drive_catalog: invalid JSON ({exc})")
        return 0
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        errors.append("drive_catalog: root must be an object with an 'items' array")
        return 0
    seen_ids: set[str] = set()
    for idx, item in enumerate(data["items"], start=1):
        if not isinstance(item, dict):
            errors.append(f"drive_catalog: items[{idx}] must be an object")
            continue
        item_id = item.get("id")
        if not isinstance(item_id, str) or not item_id.strip():
            errors.append(f"drive_catalog: items[{idx}] missing non-empty string 'id'")
        elif item_id in seen_ids:
            errors.append(f"drive_catalog: duplicate item id '{item_id}'")
        else:
            seen_ids.add(item_id)
        for field in ("source_path", "checksum"):
            if field in item and (not isinstance(item[field], str) or not item[field].strip()):
                errors.append(f"drive_catalog: items[{idx}].{field} must be a non-empty string")
    return len(data["items"])


def audit_showcase(root: Path = ROOT, owner_handle: str | None = None) -> dict[str, Any]:
    """Run all showcase hygiene, link, policy-leak, queue, and coverage audits."""
    errors: list[str] = []
    warnings: list[str] = []
    public_files_scanned = audit_public_leaks(root, errors, owner_handle=owner_handle)
    html_refs_checked = audit_html_links(root, errors)
    markdown_links_checked = audit_markdown_links(root, errors)
    queue_stats = audit_queue_references(root, errors)
    coverage = audit_coverage(root, errors, warnings)
    drive_items = audit_drive_catalog(root, errors)

    return {
        "status": "pass" if not errors else "fail",
        "metrics": {
            "public_files_scanned": public_files_scanned,
            "html_refs_checked": html_refs_checked,
            "markdown_links_checked": markdown_links_checked,
            "queue_entries": queue_stats["entries"],
            "queue_refs_checked": queue_stats["refs_checked"],
            "drive_catalog_items": drive_items,
            **coverage,
        },
        "errors": errors,
        "warnings": warnings,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="Repository root to audit.")
    parser.add_argument("--owner-handle", help="Explicit owner handle to scan for in public-facing files.")
    parser.add_argument("--json", action="store_true", help="Emit structured JSON report.")
    parser.add_argument("--strict", action="store_true", help="Exit 1 on any error (default behavior).")
    parser.add_argument(
        "--fail-on-warnings",
        action="store_true",
        help="Exit 1 if any coverage warning is reported.",
    )
    args = parser.parse_args(argv)

    report = audit_showcase(root=args.root.resolve(), owner_handle=args.owner_handle)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        metrics = report["metrics"]
        print(
            f"Audit {report['status'].upper()}: "
            f"{metrics['public_files_scanned']} public files, "
            f"{metrics['html_refs_checked']} HTML refs, "
            f"{metrics['markdown_links_checked']} Markdown links, "
            f"{metrics['queue_refs_checked']} queue refs checked."
        )
        if report["errors"]:
            print("Errors:")
            for err in report["errors"]:
                print(f" - {err}")
        if report["warnings"]:
            print("Warnings:")
            for warn in report["warnings"]:
                print(f" - {warn}")
        if not report["errors"] and not report["warnings"]:
            print("No errors or warnings found.")

    if report["errors"]:
        return 1
    if args.fail_on_warnings and report["warnings"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
