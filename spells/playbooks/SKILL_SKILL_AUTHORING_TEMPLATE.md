---
name: SKILL_SKILL_AUTHORING_TEMPLATE
description: "General-purpose skill authoring workflow using SKILL_TEMPLATE.md, naming normalization rules, registry registration, router mapping, and QA gate binding."
---

# SKILL_SKILL_AUTHORING_TEMPLATE

## Metadata
- skill_id: `SKILL_SKILL_AUTHORING`
- canonical_name: `Skill Authoring Workflow`
- category: `skill_authoring`
- description: `Structured skill authoring workflow for creating template-compliant skills, normalized skill sheets, router entries, and QA gate bindings.`
- artifact_types: `["md", "skill-template"]`
- playbook_ref: `./spells/playbooks/SKILL_SKILL_AUTHORING_TEMPLATE.md`
- qa_gate_id: `QA_GATE_SKILL_AUTHORING`

## Intent Profile
- primary_intents: `["author skill", "create skill sheet", "register skill", "skill template", "onboard capability"]`
- output_types: `["md", "skill-template"]`
- transformation_types: `["author", "normalize", "validate"]`
- fidelity_level: `strict`

## Execution Contract
1. Copy `SKILL_TEMPLATE.md` and populate Metadata, Intent Profile, Execution Contract, and Failure Policy.
2. Enforce `NAMING_NORMALIZATION_PLAN.md`: `SKILL_<SUBJECT>_<FUNCTION>` IDs, `SKILL_SHEET_<SUBJECT>` filenames, and lowercase snake_case categories from `CATEGORY_MAP.md`.
3. Register the skill in `skill_registry.json` and mirror it in `spells/skill_cards.json`.
4. Add or bind a matching skill sheet in `spells/skill_sheets/index.json`, routing intent in `maps/router_rules.json`, and QA gate in `ontology/qa_gates.json`.
5. Run integrity validation and unit tests to confirm zero dangling references or policy violations.

## Failure Policy
- fail_closed_on_schema_violation: true
- fail_closed_on_integrity_policy_violation: true
