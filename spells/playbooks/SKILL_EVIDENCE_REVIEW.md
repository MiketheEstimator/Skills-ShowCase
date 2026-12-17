# Evidence ledger

Trace a claim to a current source, verify the excerpt and review dependent quantities after a revision.

## Metadata

- Skill `SKILL_EVIDENCE_REVIEW` in `validation_qa`
- Output `evidence-review`
- Quality gate `QA_GATE_EVIDENCE_REVIEW`
- [Execution sheet](../skill_sheets/SKILL_SHEET_EVIDENCE_REVIEW.md) · [Example](../../labs/evidence.html)

## Intent profile

Use this workflow for evidence review, evidence ledger, citation audit. Request missing inputs before execution.

## Execution contract

1. Collect the issued source ID, revision, locator and exact excerpt. Keep superseded versions available for comparison.
2. Compare the excerpt with the located passage. A match establishes only the text. Record a separate human decision on meaning, quantity and units.
3. Resolve each dependent task in order, recording its owner, inputs, calculation and quantity. Block missing or circular dependencies.
4. When the source changes, revoke approval and withhold dependent outputs. Repeat both checks and refresh derived values. Preserve the event history.
5. Validate the payload against [evidence_review.schema.json](../../schemas/evidence_review.schema.json) and the surrounding [artifact envelope](../../schemas/artifact_envelope.schema.json). Record the checks performed.

## Failure policy

An excerpt, interpretation or downstream quantity is stale or unverified. Check the current revision, reconcile the claim and obtain a new human decision. Withhold delivery on schema or integrity policy failure.
