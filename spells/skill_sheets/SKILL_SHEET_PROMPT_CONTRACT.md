# Prompt Contract

`SKILL_SHEET_PROMPT_CONTRACT` · `PROMPT-PIPE-001` · `prompt_contracts`

## Run

Follow the [Prompt contract and session state playbook](../playbooks/SKILL_LLM_SESSION_STATE.md).
Declare role, goals, hard constraints, acceptance criteria, and compact active registers so long workflows maintain state without instruction drift.

## Verify

Check that every required control section is populated, serialize active constraints cleanly, and confirm unresolved items are marked explicitly.

## Deliver

Return a `prompt-contract` artifact only after the [payload contract](../../schemas/prompt_contract.schema.json) and `QA_GATE_PROMPT_CONTRACT` pass.
On `ERR_PROMPT_001` stop. Rebuild prompt contract with full control sections.
