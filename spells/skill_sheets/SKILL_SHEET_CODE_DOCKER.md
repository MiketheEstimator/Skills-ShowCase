# Code Docker

`SKILL_SHEET_CODE_DOCKER` · `CODE-PIPE-003` · `code_generation`

## Run

Follow the [Container packaging playbook](../playbooks/SKILL_CODE_DOCKER_PACKAGE.md).
Pin base image tags, disable interactive package prompts, use multi-stage builds where practical, set a non-root runtime user, and include clean metadata labels.

## Verify

Verify COPY paths and health checks, remove temporary caches and secret values from layers, and confirm reproducible build and entrypoint definitions.

## Deliver

Return a `docker` or `compose` artifact only after the [payload contract](../../schemas/container.schema.json) and `QA_GATE_CODE_QUALITY` pass.
On `ERR_CODE_001` stop. Run syntax checks and remove placeholder tokens.
