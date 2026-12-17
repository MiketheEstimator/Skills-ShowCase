# SkillPack Schemas

This directory contains strict, machine-validated contracts used by the 2IT SKILLS Showcase.

## Purpose
- Provide deterministic output contracts for LLM artifact generation.
- Enforce registry and router contract structure prior to CI checks.
- Enable pre-deployment validation in CI and local unit tests.
- Reduce regressions from prompt, router, or playbook drift.

## Current Schemas
- `artifact_envelope.schema.json`: Common envelope for generated outputs and validation metadata.
- `docx.schema.json`: Structural contract for DOCX document artifacts.
- `json.schema.json`: Structural contract for strict JSON export artifacts.
- `pdf.schema.json`: Structural contract for selectable-text PDF artifacts.
- `xlsx.schema.json`: Structural contract for formula-checked XLSX workbooks.
- `skill_registry.schema.json`: Contract for `skill_registry.json` entries and metadata.
- `router_rules.schema.json`: Contract for `maps/router_rules.json` routing nodes and thresholds.

## Validation
Use the repository validator and test suite:

```bash
python3 scripts/validate_skillpack.py
python3 -m unittest discover -s tests -v
```

This checks schema structure, manifest mappings, category parity, and cross-file references.
