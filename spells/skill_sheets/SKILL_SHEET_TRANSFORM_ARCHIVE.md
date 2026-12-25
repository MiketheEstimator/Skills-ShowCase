# Transform Archive

`SKILL_SHEET_TRANSFORM_ARCHIVE` · `TRANSFORM-003` · `transformation_pipelines`

## Run

Follow the [ZIP archive packaging playbook](../playbooks/SKILL_ZIP_ARCHIVE.md).
Stage only intended files with normalized relative paths (no traversal segments), document archive contents, and preserve deterministic directory layout.

## Verify

Run archive integrity testing, verify member list and uncompressed sizes match expectations, and record UTF-8 filename handling and checksums.

## Deliver

Return a `zip` artifact only after the [envelope contract](../../schemas/artifact_envelope.schema.json) and `QA_GATE_TRANSFORMATION_INTEGRITY` pass.
On `ERR_TRANSFORM_001` stop. Verify source-to-target schema mapping, UTF-8 encoding, and output checksums.
