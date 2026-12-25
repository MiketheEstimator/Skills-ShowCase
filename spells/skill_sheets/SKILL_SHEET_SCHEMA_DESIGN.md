# Schema Design

`SKILL_SHEET_SCHEMA_DESIGN` · `SCHEMA-PIPE-001` · `schema_design`

## Run

Follow the [OpenAPI and JSON Schema design playbook](../playbooks/SKILL_OPENAPI_SPEC.md).
Define top-level contract metadata (`$schema` or `openapi`), info/server blocks, reusable component definitions, explicit types, and strict `additionalProperties` rules.

## Verify

Validate required keys, enum constraints, regex patterns, and security scheme references against both valid and intentionally malformed sample payloads.

## Deliver

Return a `json-schema` or `openapi` artifact only after the [JSON Schema contract](../../schemas/json_schema.schema.json), [OpenAPI contract](../../schemas/openapi.schema.json), and `QA_GATE_SCHEMA_COMPLIANCE` pass.
On `ERR_SCHEMA_001` stop. Validate against schema and remove non-contract fields.
