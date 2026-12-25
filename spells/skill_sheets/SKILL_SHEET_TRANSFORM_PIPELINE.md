# Transform Pipeline

`SKILL_SHEET_TRANSFORM_PIPELINE` · `TRANSFORM-004` · `transformation_pipelines`

## Run

Follow the [transformation pipeline playbook](../playbooks/SKILL_TRANSFORMATION_PIPELINE.md).
Resolve the source format, target output type, UTF-8 encoding, and linked contract schema before executing each staged conversion for `html`, `xml`, or `zip` archive bundles.

## Verify

Verify source-to-target schema mapping, structural fidelity, archive member safety (no path traversal or absolute paths), and output checksums after transformation.

## Deliver

Return a staged `html`, `xml`, or `zip` artifact only after the matching contract ([HTML](../../schemas/html.schema.json), [XML](../../schemas/xml.schema.json), or [archive](../../schemas/archive.schema.json)) and `QA_GATE_TRANSFORMATION_INTEGRITY` pass.
On `ERR_TRANSFORM_001` stop. Verify source-to-target schema mapping, UTF-8 encoding, and output checksums.
