# Data Xlsx

`SKILL_SHEET_DATA_XLSX` · `DATA-STRUCT-003` · `spreadsheets`

## Run

Follow the [Spreadsheet modeling playbook](../playbooks/SKILL_XLSX_FILE.md).
Separate input assumptions from formula cells, apply consistent typography and RGB color conventions (inputs vs. formulas), and preserve existing templates when updating.

## Verify

Recalculate all sheets, confirm zero formula error tokens (`#REF!`, `#DIV/0!`, `#VALUE!`, `#NAME?`, `#N/A`), and verify sheet names and totals match inputs.

## Deliver

Return a `xlsx` artifact only after the [payload contract](../../schemas/xlsx.schema.json) and `QA_GATE_SPREADSHEET_RELIABILITY` pass.
On `ERR_XLSX_001` stop. Rebuild formulas and apply style consistency pass.
