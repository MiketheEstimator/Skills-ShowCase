# Code Notebook

`SKILL_SHEET_CODE_NOTEBOOK` · `CODE-PIPE-004` · `code_generation`

## Run

Follow the [Jupyter notebook playbook](../playbooks/SKILL_CODE_IPYNB_AUTOGEN.md).
Organize cells into narrative title, setup/imports, explicit parameters, transformation steps, and concise summary outputs with valid `nbformat` metadata.

## Verify

Parse as valid JSON with unique cell IDs, check code cells for syntax validity and zero placeholder tokens, and ensure execution order is top-to-bottom.

## Deliver

Return a `ipynb` artifact only after the [payload contract](../../schemas/notebook.schema.json) and `QA_GATE_CODE_QUALITY` pass.
On `ERR_CODE_001` stop. Run syntax checks and remove placeholder tokens.
