# Transform Html

`SKILL_SHEET_TRANSFORM_HTML` · `TRANSFORM-001` · `transformation_pipelines`

## Run

Follow the [HTML transformation playbook](../playbooks/SKILL_RENDERED_HTML_DOCUMENT.md).
Produce self-contained, UTF-8 encoded HTML with preserved semantic structure, safe escaped text content, and deterministic inline or relative resource links.

## Verify

Verify converted headings, tables, links, and encoding survive the transformation intact with no truncated sections or broken references.

## Deliver

Return a `html` artifact only after the [payload contract](../../schemas/html.schema.json) and `QA_GATE_TRANSFORMATION_INTEGRITY` pass.
On `ERR_TRANSFORM_001` stop. Verify source-to-target schema mapping, UTF-8 encoding, and output checksums.
