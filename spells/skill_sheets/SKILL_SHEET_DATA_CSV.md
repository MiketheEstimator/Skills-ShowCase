# Data Csv

`SKILL_SHEET_DATA_CSV` · `DATA-STRUCT-002` · `data_serialization`

## Run

Follow the [Structured CSV export playbook](../playbooks/SKILL_STRUCTURED_CSV_EXPORT.md).
Normalize header names, choose an explicit delimiter and UTF-8 encoding (with optional BOM only when spreadsheet import requires it), and quote embedded delimiters properly.

## Verify

Confirm every row matches header column width, inspect newline escaping, and verify totals or row counts match the source table.

## Deliver

Return a `csv` artifact only after the [payload contract](../../schemas/csv.schema.json) and `QA_GATE_STRUCTURE_CONSISTENCY` pass.
On `ERR_STRUCT_001` stop. Normalize columns and ensure consistent row width.
