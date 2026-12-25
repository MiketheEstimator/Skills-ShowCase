# Document Docx

`SKILL_SHEET_DOCUMENT_DOCX` · `DOC-TRANSFORM-002` · `documents`

## Run

Follow the [Word document playbook](../playbooks/SKILL_DOC_WORD_DOCX.md).
Configure page size, margins, and reusable paragraph styles before inserting tables, headings, headers, or footers.

## Verify

Check heading hierarchy, consistent table borders and column widths, smart-quote encoding, and visual pagination without orphaned headings.

## Deliver

Return a `docx` artifact only after the [payload contract](../../schemas/docx.schema.json) and `QA_GATE_FORMATTING_CORE` pass.
On `ERR_FORMAT_001` stop. Apply format-specific template rules and regenerate.
