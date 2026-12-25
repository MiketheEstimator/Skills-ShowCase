# Config Yaml

`SKILL_SHEET_CONFIG_YAML` · `DATA-STRUCT-004` · `data_serialization`

## Run

Follow the [YAML configuration playbook](../playbooks/SKILL_CONFIG_YAML_VALIDATE.md).
Indent exclusively with 2 spaces (never tabs), quote ambiguous scalar strings (such as version tags or booleans), and organize top-level keys predictably.

## Verify

Parse cleanly with a strict safe loader, reject duplicate mapping keys, and confirm every required field matches the target contract.

## Deliver

Return a `yaml` or `yml` artifact only after the [payload contract](../../schemas/config.schema.json) and `QA_GATE_SCHEMA_COMPLIANCE` pass.
On `ERR_SCHEMA_001` stop. Validate against schema and remove non-contract fields.
