# Config Ini

`SKILL_SHEET_CONFIG_INI` · `DATA-STRUCT-007` · `data_serialization`

## Run

Follow the [INI configuration playbook](../playbooks/SKILL_CONFIG_INI_GENERAL.md).
Group keys under explicit `[section]` headers, use `=` consistently with UTF-8 encoding, avoid tab indentation, escape literal `%` as `%%` when interpolation is enabled, and keep credentials out of committed files by referencing environment variables or placeholders.

## Verify

Parse with `configparser.ConfigParser(strict=True)` to reject duplicate sections or keys, confirm required sections and non-empty values resolve cleanly, test any `%(key)s` interpolations, and verify no secrets or unredacted tokens remain.

## Deliver

Return an `ini` artifact only after the [configuration contract](../../schemas/config.schema.json) and `QA_GATE_SCHEMA_COMPLIANCE` pass.
On `ERR_SCHEMA_001` stop. Validate against schema and remove non-contract fields.
