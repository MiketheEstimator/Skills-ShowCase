# SkillPack Schemas

This directory contains strict, machine-validated contracts used by the 2IT SKILLS Showcase.

## Purpose
- Provide deterministic output contracts for LLM artifact generation.
- Enforce registry, router, QA gate, and skill sheet contract structure prior to CI checks.
- Enable pre-deployment validation via `scripts/validate_artifact.py`, CI workflows, and local unit tests.
- Reduce regressions from prompt, router, or playbook drift.

## Current Schemas
- `artifact_envelope.schema.json`: Common envelope for generated outputs and validation metadata.
- `code.schema.json`: Structural contract for executable Python and Bash source artifacts.
- `config.schema.json`: Structural contract for validated YAML, TOML, and INI configuration artifacts.
- `container.schema.json`: Structural contract for pinned, non-root container and compose packaging artifacts.
- `csv.schema.json`: Structural contract for UTF-8 CSV exports with consistent row widths.
- `diagram.schema.json`: Structural contract for Mermaid and PlantUML diagram artifacts.
- `docx.schema.json`: Structural contract for DOCX document artifacts.
- `html.schema.json`: Structural contract for accessible, self-contained HTML artifacts.
- `json.schema.json`: Structural contract for strict JSON export artifacts.
- `markdown.schema.json`: Structural contract for validated Markdown documents.
- `media.schema.json`: Structural contract for optimized image, animated GIF, and video outputs.
- `notebook.schema.json`: Structural contract for sanitized Jupyter notebook (`.ipynb`) artifacts.
- `pdf.schema.json`: Structural contract for selectable-text PDF artifacts.
- `pptx.schema.json`: Structural contract for structured presentation slide decks.
- `prompt_contract.schema.json`: Structural contract for fail-closed prompt contracts.
- `qa_gates.schema.json`: Governance contract for `ontology/qa_gates.json`.
- `router_rules.schema.json`: Governance contract for `maps/router_rules.json` routing nodes and thresholds.
- `skill_registry.schema.json`: Governance contract for `skill_registry.json` entries and metadata.
- `skill_sheets_index.schema.json`: Governance contract for `spells/skill_sheets/index.json` entries.
- `xlsx.schema.json`: Structural contract for formula-checked XLSX workbooks.

## Validation
Use the repository validators and test suite:

```bash
python3 scripts/validate_skillpack.py
python3 scripts/validate_artifact.py ontology/qa_gates.json --schema schemas/qa_gates.schema.json
python3 -m unittest discover -s tests -v
```

This checks schema structure, manifest mappings, category parity, and cross-file references.
