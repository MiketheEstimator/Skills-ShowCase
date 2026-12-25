# Presentation Pptx

`SKILL_SHEET_PRESENTATION_PPTX` · `PRES-PIPE-001` · `presentations`

## Run

Follow the [Slide deck playbook](../playbooks/SKILL_PPTX_SKILL.md).
Plan a concise slide outline with one clear takeaway per slide, consistent layouts, readable typography, and structured title/body hierarchy.

## Verify

Extract text to check completeness, inspect rendered slide images for clipping or overlap, and verify notes and media references remain intact.

## Deliver

Return a `pptx` artifact only after the [payload contract](../../schemas/pptx.schema.json) and `QA_GATE_PRESENTATION_READINESS` pass.
On `ERR_PPT_001` stop. Enforce title/body hierarchy and slide consistency.
