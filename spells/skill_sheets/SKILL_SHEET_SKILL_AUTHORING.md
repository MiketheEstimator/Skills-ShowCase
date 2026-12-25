# Skill Authoring

`SKILL_SHEET_SKILL_AUTHORING` · `AUTHOR-001` · `skill_authoring`

## Run

Follow the [Skill authoring template playbook](../playbooks/SKILL_SKILL_AUTHORING_TEMPLATE.md).
Copy `SKILL_TEMPLATE.md`, populate metadata, intent profile, execution contract, and failure policy sections, and choose normalized canonical identifiers.

## Verify

Align the playbook reference, `skill_registry.json`, `spells/skill_cards.json`, `maps/router_rules.json`, `ontology/qa_gates.json`, and `spells/skill_sheets/index.json`.

## Deliver

Return a `md` or `skill-template` artifact only after the [skill template contract](../../schemas/skill_template.schema.json), [registry contract](../../schemas/skill_registry.schema.json), [sheet index contract](../../schemas/skill_sheets_index.schema.json), and `QA_GATE_SKILL_AUTHORING` pass.
On `ERR_AUTHOR_001` stop. Populate all SKILL_TEMPLATE.md sections and align registry, sheet, and router identifiers.
