---
name: SKILL_VALIDATION_QA_GENERAL
description: "General-purpose validation and quality gate workflow for schema compliance, referential integrity, and public-facing showcase policy verification."
---

# SKILL_VALIDATION_QA_GENERAL

## Metadata
- skill_id: `SKILL_VALIDATION_QA`
- canonical_name: `Validation and QA Workflow`
- category: `validation_qa`
- description: `Deterministic validation and quality gate workflow for artifact contracts, referential integrity, and showcase policy compliance.`
- artifact_types: `["validation-report", "qa-gate"]`
- playbook_ref: `./spells/playbooks/SKILL_VALIDATION_QA_GENERAL.md`
- qa_gate_id: `QA_GATE_SHOWCASE_CONTAMINATION`

## Intent Profile
- primary_intents: `["validate", "audit", "verify contract", "check qa gate", "policy scan"]`
- output_types: `["validation-report", "qa-gate"]`
- transformation_types: `["validate", "audit"]`
- fidelity_level: `strict`

## Execution Contract
1. Resolve target artifact, schema contract, and governing QA gate from `ontology/qa_gates.json`.
2. Verify structural integrity across `skillpack_manifest.json`, `skill_registry.json`, `maps/router_rules.json`, and `spells/skill_sheets/index.json`.
3. Validate output payload against the matching JSON schema contract in `schemas/`.
4. Scan public-facing surfaces for forbidden terms and required showcase vocabulary per `INTEGRITY_POLICY.md`.
5. Emit a structured validation report with pass/warn/fail status and fail closed on any policy or schema violation.

## Failure Policy
- fail_closed_on_schema_violation: true
- fail_closed_on_integrity_policy_violation: true

## Verification Loop
```bash
python3 scripts/validate_integrity.py
python3 scripts/validate_referential_integrity.py
python3 scripts/validate_skillpack.py
python3 -m unittest discover -s tests -v
```
