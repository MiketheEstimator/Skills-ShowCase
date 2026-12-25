# Transform Xml

`SKILL_SHEET_TRANSFORM_XML` · `TRANSFORM-002` · `transformation_pipelines`

## Run

Follow the [XML transformation playbook](../playbooks/SKILL_STRUCTURED_XML_EXPORT.md).
Write an explicit XML declaration with UTF-8 encoding, declare namespaces cleanly, escape reserved characters, and serialize with consistent indentation.

## Verify

Re-parse with a strict XML parser to confirm well-formedness, verify namespace prefixes and element counts, and record checksum or structural parity.

## Deliver

Return a `xml` artifact only after the [envelope contract](../../schemas/artifact_envelope.schema.json) and `QA_GATE_TRANSFORMATION_INTEGRITY` pass.
On `ERR_TRANSFORM_001` stop. Verify source-to-target schema mapping, UTF-8 encoding, and output checksums.
