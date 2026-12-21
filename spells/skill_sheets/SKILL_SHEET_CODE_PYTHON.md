# Code Python

`SKILL_SHEET_CODE_PYTHON` · `CODE-PIPE-001` · `code_generation`

## Run

Follow the [Python script playbook](../playbooks/SKILL_CODE_PYTHON_GENERAL.md).
Start with a `#!/usr/bin/env python3` shebang, explicit CLI argument parsing, a `main()` entry point guarded by `if __name__ == '__main__':`, and clear dependency notes.

## Verify

Remove unresolved placeholder comments, run syntax compilation (`python3 -m py_compile`), and exercise happy-path and error-path exit codes.

## Deliver

Return a `py` artifact only after the [payload contract](../../schemas/code.schema.json) and `QA_GATE_CODE_QUALITY` pass.
On `ERR_CODE_001` stop. Run syntax checks and remove placeholder tokens.
