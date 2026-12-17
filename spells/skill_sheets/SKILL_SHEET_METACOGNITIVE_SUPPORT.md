# SKILL_SHEET_METACOGNITIVE_SUPPORT

## Track
metacognitive_support

## Intent
Reusable showcase workflow for metacognitive support artifacts.

## Primary References
- Playbook: `./spells/playbooks/SKILL_METACOGNITIVE_WORKFLOW.md`
- Registry: `./skill_registry.json`
- QA gates: `./ontology/qa_gates.json`

## Execution Contract
1. Resolve intent and route to selected skill.
2. Execute transformation using declared playbook.
3. Validate against schema and QA gate.
4. Return artifact with validation status.

## Focus Code
`META-PIPE-001`
