# Schema Json

`SKILL_SHEET_SCHEMA_JSON` · `SCHEMA-PIPE-002` · `schema_design`

## Run

Follow the [JSON Schema validation playbook](../playbooks/SKILL_VALIDATED_JSON_EXPORT.md).
Model explicit property types, required fields, bounds (`minLength`, `minimum`, `minItems`), and closed objects so invalid payloads fail deterministically.

## Verify

Exercise positive and negative test instances, confirm integer/number and boolean distinctions, and verify error paths pinpoint offending fields.

## Deliver

Return a `json` artifact only after the [payload contract](../../schemas/json.schema.json) and `QA_GATE_SCHEMA_COMPLIANCE` pass.
On `ERR_SCHEMA_001` stop. Validate against schema and remove non-contract fields.
