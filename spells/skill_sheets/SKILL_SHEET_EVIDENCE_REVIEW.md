# Evidence ledger

`SKILL_SHEET_EVIDENCE_REVIEW` · `EVIDENCE-001` · `validation_qa`

## Run

Follow the [Evidence ledger playbook](../playbooks/SKILL_EVIDENCE_REVIEW.md).
Collect the issued source ID, revision, locator and exact excerpt. Keep superseded versions available for comparison. Compare the excerpt with the located passage. A match establishes only the text. Record a separate human decision on meaning, quantity and units.

## Verify

Resolve each dependent task in order, recording its owner, inputs, calculation and quantity. Block missing or circular dependencies. When the source changes, revoke approval and withhold dependent outputs. Repeat both checks and refresh derived values. Preserve the event history.

## Deliver

Return an `evidence-review` artifact only after the [payload contract](../../schemas/evidence_review.schema.json) and `QA_GATE_EVIDENCE_REVIEW` pass.
On `ERR_EVIDENCE_001` stop. Check the current revision, reconcile the claim and obtain a new human decision.
