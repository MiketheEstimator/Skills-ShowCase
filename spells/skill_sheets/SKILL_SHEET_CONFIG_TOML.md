# Config Toml

`SKILL_SHEET_CONFIG_TOML` · `DATA-STRUCT-005` · `data_serialization`

## Run

Follow the [TOML configuration playbook](../playbooks/SKILL_CONFIG_TOML_VALIDATE.md).
Use explicit table headers, lowercase booleans, unambiguous string quoting, and ISO-8601 date/time literals for package or build metadata.

## Verify

Parse with a strict TOML parser (such as Python `tomllib`), reject duplicate keys or redeclared tables, and confirm required fields are present.

## Deliver

Return a `toml` artifact only after the [payload contract](../../schemas/config.schema.json) and `QA_GATE_SCHEMA_COMPLIANCE` pass.
On `ERR_SCHEMA_001` stop. Validate against schema and remove non-contract fields.
