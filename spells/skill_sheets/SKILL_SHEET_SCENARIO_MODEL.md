# Scenario modeling

`SKILL_SHEET_SCENARIO_MODEL` · `MODEL-001` · `transformation_pipelines`

## Run

Follow the [Scenario modeling playbook](../playbooks/SKILL_SCENARIO_MODEL.md).
Define the calculation, units, parameter ranges and sample interval. Use a stable identifier for the model version. Pin a baseline before adjusting the inputs. Apply the same formulas and sampling to every scenario.

## Verify

Check that values are finite and dimensionally consistent. With equal inputs, all differences must be zero. Record model limitations and inputs alongside the results. Make the comparison inspectable with an export of the sample values.

## Deliver

Return a `scenario-model` artifact only after the [payload contract](../../schemas/scenario_model.schema.json) and `QA_GATE_SCENARIO_MODEL` pass.
On `ERR_MODEL_001` stop. Specify model assumptions and units, then recompute both scenarios using the same definitions.
