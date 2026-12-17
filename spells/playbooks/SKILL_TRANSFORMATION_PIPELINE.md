---
name: SKILL_TRANSFORMATION_PIPELINE
description: "General-purpose multi-stage artifact transformation pipeline covering HTML, XML, and archive packaging with schema and checksum verification."
---

# SKILL_TRANSFORMATION_PIPELINE

## Metadata
- skill_id: `SKILL_TRANSFORM_PIPELINE`
- canonical_name: `Artifact Transformation Pipeline`
- category: `transformation_pipelines`
- description: `Deterministic multi-stage transformation workflow for converting, normalizing, and packaging structured artifacts into HTML, XML, or ZIP deliverables.`
- artifact_types: `["html", "xml", "zip"]`
- playbook_ref: `./spells/playbooks/SKILL_TRANSFORMATION_PIPELINE.md`
- qa_gate_id: `QA_GATE_TRANSFORMATION_INTEGRITY`

## Intent Profile
- primary_intents: `["transform artifact", "convert format", "package bundle", "pipeline export", "cross-format"]`
- output_types: `["html", "xml", "zip"]`
- transformation_types: `["convert", "package", "normalize", "transform"]`
- fidelity_level: `high`

## Execution Contract
1. Resolve source format, target output type, and linked transformation skill sheet (`SKILL_SHEET_TRANSFORM_*`).
2. Normalize input structure, UTF-8 encoding, and metadata fields before conversion.
3. Execute deterministic format transformation while preserving structural hierarchy and checksums.
4. Validate target artifact against `schemas/artifact_envelope.schema.json` and `QA_GATE_TRANSFORMATION_INTEGRITY`.
5. Return the packaged artifact together with manifest and validation status.

## Failure Policy
- fail_closed_on_schema_violation: true
- fail_closed_on_integrity_policy_violation: true

## Stage Checklist
- [ ] UTF-8 encoding preserved across every transformation stage
- [ ] Output archive or markup validates cleanly with zero broken internal references
- [ ] `ArtifactEnvelope` metadata (`skill_id`, `artifact_type`, `validation.status`) recorded
