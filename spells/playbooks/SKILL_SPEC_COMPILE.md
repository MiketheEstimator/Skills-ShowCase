# Spec compiler

Compile a product brief into a specification with compatible constraints and testable acceptance criteria.

## Metadata

- Skill `SKILL_SPEC_COMPILE` in `prompt_contracts`
- Output `specification`
- Quality gate `QA_GATE_SPEC_COMPILE`
- [Execution sheet](../skill_sheets/SKILL_SHEET_SPEC_COMPILE.md) · [Example](../../labs/spec.html)

## Intent profile

Use this workflow for specification, spec compiler, product spec. Request missing inputs before execution.

## Execution contract

1. Name the product, intended outcome and user. State what is excluded from the first release.
2. Choose a stack, architecture, storage model, identity requirement and delivery size limit. Keep exclusions explicit.
3. Check each choice against deployment constraints. For instance, a tool required to work without a network cannot depend on a live remote query for its primary action.
4. Resolve conflicts explicitly. Write an observable acceptance test for each required behavior and export the same decisions in human and machine readable form.
5. Validate the payload against [specification.schema.json](../../schemas/specification.schema.json) and the surrounding [artifact envelope](../../schemas/artifact_envelope.schema.json). Record the checks performed.

## Failure policy

Conflicting constraints or incomplete acceptance criteria block the specification. Resolve the conflicting choices with the author and regenerate the acceptance tests. Withhold delivery on schema or integrity policy failure.
