# Validation Qa

`SKILL_SHEET_VALIDATION_QA` · `VALIDATE-001` · `validation_qa`

## Run

Follow the [Validation and QA audit playbook](../playbooks/SKILL_VALIDATION_QA_GENERAL.md).
Evaluate the candidate artifact against its declared schema contract, referenced QA gates, and the public-language integrity policy before approving release.

## Verify

Record every failed rule with its error code, confirm forbidden contamination terms are absent and required showcase terms remain present, and fail closed on violations.

## Deliver

Return a `validation-report` or `qa-gate` artifact only after the [QA gate contract](../../schemas/qa_gate.schema.json), [envelope contract](../../schemas/artifact_envelope.schema.json), and `QA_GATE_SHOWCASE_CONTAMINATION` pass.
On `ERR_POLICY_001` stop. Replace contaminated language with domain-neutral showcase framing.
