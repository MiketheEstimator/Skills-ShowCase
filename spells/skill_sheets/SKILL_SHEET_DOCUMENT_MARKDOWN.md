# Document Markdown

`SKILL_SHEET_DOCUMENT_MARKDOWN` · `DOC-TRANSFORM-001` · `documents`

## Run

Follow the [Markdown document playbook](../playbooks/SKILL_DOC_MARKDOWN_GENERAL.md).
Keep a single top-level H1 heading, logical section hierarchy, explicit language tags on fenced code blocks, and UTF-8 line endings.

## Verify

Check every relative link and anchor resolves, confirm tables align cleanly, and verify heading levels do not skip tiers without reason.

## Deliver

Return a `md` artifact only after the [payload contract](../../schemas/markdown.schema.json) and `QA_GATE_FORMATTING_CORE` pass.
On `ERR_FORMAT_001` stop. Apply format-specific template rules and regenerate.
