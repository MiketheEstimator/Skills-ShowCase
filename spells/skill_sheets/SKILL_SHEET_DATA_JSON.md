# Data Json

`SKILL_SHEET_DATA_JSON` · `DATA-STRUCT-001` · `data_serialization`

## Run

Follow the [Validated JSON export playbook](../playbooks/SKILL_VALIDATED_JSON_EXPORT.md).
Serialize records with UTF-8 encoding, stable key ordering, explicit schema version, and deterministic formatting (pretty for review or compact for transfer).

## Verify

Parse the output strictly (no trailing commas or NaN/Infinity tokens), validate against the target contract, and reconcile record counts with the source.

## Deliver

Return a `json` artifact only after the [payload contract](../../schemas/json.schema.json) and `QA_GATE_SCHEMA_COMPLIANCE` pass.
On `ERR_SCHEMA_001` stop. Validate against schema and remove non-contract fields.
