---
name: SKILL_METACOGNITIVE_WORKFLOW
description: "Domain-neutral metacognitive workflow for session-state registers, constraint tracking, contradiction logging, and deterministic correction loops."
---

# SKILL_METACOGNITIVE_WORKFLOW

## Metadata
- skill_id: `SKILL_METACOGNITIVE_SUPPORT`
- canonical_name: `Metacognitive Session Workflow`
- category: `metacognitive_support`
- description: `Structured session-state, workflow memory, and correction-loop contract for multi-turn deterministic execution.`
- artifact_types: `["session-state", "correction-log"]`
- playbook_ref: `./spells/playbooks/SKILL_METACOGNITIVE_WORKFLOW.md`
- qa_gate_id: `QA_GATE_METACOGNITIVE_STATE`

## Intent Profile
- primary_intents: `["session state", "workflow memory", "correction loop", "constraint register", "state checkpoint"]`
- output_types: `["session-state", "correction-log"]`
- transformation_types: `["checkpoint", "validate", "normalize"]`
- fidelity_level: `strict`

## Execution Contract
1. Initialize typed session registers (`constraints`, `authority_order`, `contradictions`, `missing_inputs`, `corrections`).
2. Append or supersede entries without deleting prior history so the audit trail remains intact.
3. Rehydrate active constraints and unresolved contradictions immediately before artifact synthesis.
4. Halt synthesis if critical contradictions or missing upstream dependencies remain unresolved.
5. Validate the emitted session-state or correction-log artifact against `QA_GATE_METACOGNITIVE_STATE`.

## Failure Policy
- fail_closed_on_schema_violation: true
- fail_closed_on_integrity_policy_violation: true
