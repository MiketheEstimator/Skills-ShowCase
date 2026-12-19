# SKILL_SHEET_TRANSFORM_PIPELINE

## Track
transformation_pipelines

## Intent
Reusable showcase workflow for multi-stage transformation pipelines covering HTML, XML, and ZIP archive packaging.

## Primary References
- Playbook: `./spells/playbooks/SKILL_TRANSFORMATION_PIPELINE.md`
- Registry: `./skill_registry.json`
- QA gates: `./ontology/qa_gates.json`

## Execution Contract
1. Resolve source format, target output type, and linked transformation contract schema.
2. Normalize input structure, UTF-8 encoding, and metadata fields before conversion.
3. Execute deterministic transformation while verifying archive safety and checksums.
4. Validate against schema and `QA_GATE_TRANSFORMATION_INTEGRITY`, returning validation status.

## Focus Code
`TRANSFORM-004`
