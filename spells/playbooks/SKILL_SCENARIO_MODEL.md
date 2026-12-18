# Scenario modeling

Compare model inputs against a baseline and export the assumptions, units and computed outputs.

## Metadata

- Skill `SKILL_SCENARIO_MODEL` in `transformation_pipelines`
- Output `scenario-model`
- Quality gate `QA_GATE_SCENARIO_MODEL`
- [Execution sheet](../skill_sheets/SKILL_SHEET_SCENARIO_MODEL.md) · [Example](../../labs/terrain.html)

## Intent profile

Use this workflow for scenario model, terrain, simulation. Request missing inputs before execution.

## Execution contract

1. Define the calculation, units, parameter ranges and sample interval. Use a stable identifier for the model version.
2. Pin a baseline before adjusting the inputs. Apply the same formulas and sampling to every scenario.
3. Check that values are finite and dimensionally consistent. With equal inputs, all differences must be zero.
4. Record model limitations and inputs alongside the results. Make the comparison inspectable with an export of the sample values.
5. Validate the payload against [scenario_model.schema.json](../../schemas/scenario_model.schema.json) and the surrounding [artifact envelope](../../schemas/artifact_envelope.schema.json). Record the checks performed.

## Failure policy

A scenario lacks a baseline, units or a reproducible calculation. Specify model assumptions and units, then recompute both scenarios using the same definitions. Withhold delivery on schema or integrity policy failure.
