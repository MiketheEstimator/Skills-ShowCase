# Document Pdf

`SKILL_SHEET_DOCUMENT_PDF` · `DOC-TRANSFORM-003` · `documents`

## Run

Follow the [Precision PDF playbook](../playbooks/SKILL_AUTOMATED_PRECISION_PDF.md).
Generate from structured HTML or programmatic layout coordinates with explicit page margins, embedded fonts, and document metadata (title and author).

## Verify

Confirm text remains selectable and searchable, verify page count and breaks across sections, and inspect merged outputs for consistent orientation.

## Deliver

Return a `pdf` artifact only after the [payload contract](../../schemas/pdf.schema.json) and `QA_GATE_PDF_USABILITY` pass.
On `ERR_PDF_001` stop. Generate with text layer and required metadata.
