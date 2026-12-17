# Spec compiler

`SKILL_SHEET_SPEC_COMPILE` · `SPEC-001` · `prompt_contracts`

## Run

Follow the [Spec compiler playbook](../playbooks/SKILL_SPEC_COMPILE.md).
Name the product, intended outcome and user. State what is excluded from the first release. Choose a stack, architecture, storage model, identity requirement and delivery size limit. Keep exclusions explicit.

## Verify

Check each choice against deployment constraints. For instance, a tool required to work without a network cannot depend on a live remote query for its primary action. Resolve conflicts explicitly. Write an observable acceptance test for each required behavior and export the same decisions in human and machine readable form.

## Deliver

Return a `specification` artifact only after the [payload contract](../../schemas/specification.schema.json) and `QA_GATE_SPEC_COMPILE` pass.
On `ERR_SPEC_001` stop. Resolve the conflicting choices with the author and regenerate the acceptance tests.
