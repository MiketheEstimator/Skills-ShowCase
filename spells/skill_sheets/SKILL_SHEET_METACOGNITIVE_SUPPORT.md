# Metacognitive Support

`SKILL_SHEET_METACOGNITIVE_SUPPORT` · `META-PIPE-001` · `metacognitive_support`

## Run

Follow the [Metacognitive session workflow playbook](../playbooks/SKILL_METACOGNITIVE_WORKFLOW.md).
Checkpoint active goals, open questions, verified decisions, and user corrections in a concise structured register before resuming multi-step execution.

## Verify

Confirm unresolved constraints and correction history are explicitly linked to verification status so synthesis never relies on stale assumptions.

## Deliver

Return a `session-state` or `correction-log` artifact only after the [session state contract](../../schemas/session_state.schema.json), [correction log contract](../../schemas/correction_log.schema.json), and `QA_GATE_METACOGNITIVE_STATE` pass.
On `ERR_META_001` stop. Rehydrate active registers and record explicit verification status before synthesis.
