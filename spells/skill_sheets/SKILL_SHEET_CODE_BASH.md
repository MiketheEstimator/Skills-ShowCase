# Code Bash

`SKILL_SHEET_CODE_BASH` · `CODE-PIPE-002` · `code_generation`

## Run

Follow the [Shell script playbook](../playbooks/SKILL_CODE_BASH_GENERAL.md).
Start with `#!/usr/bin/env bash` and strict mode (`set -euo pipefail`), quote variable expansions, validate required inputs, and include a concise usage header.

## Verify

Run `bash -n` syntax verification, confirm zero unquoted expansions or leftover placeholder tokens, and verify non-zero exit codes on invalid inputs.

## Deliver

Return a `sh` artifact only after the [payload contract](../../schemas/code.schema.json) and `QA_GATE_CODE_QUALITY` pass.
On `ERR_CODE_001` stop. Run syntax checks and remove placeholder tokens.
