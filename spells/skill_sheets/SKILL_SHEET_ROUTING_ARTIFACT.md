# Routing Artifact

`SKILL_SHEET_ROUTING_ARTIFACT` · `ROUTE-PIPE-001` · `artifact_routing`

## Run

Follow the [Rendered HTML routing playbook](../playbooks/SKILL_RENDERED_HTML_DOCUMENT.md).
Select a self-contained HTML rendering path with semantic landmarks, responsive viewport metadata, explicit charset, and safe asset embedding or relative paths.

## Verify

Confirm markup structure, accessible labels, and routing metadata agree with the requested `html` output type before handing off or converting to PDF.

## Deliver

Return a `html` artifact only after the [payload contract](../../schemas/html.schema.json) and `QA_GATE_ROUTING_COHERENCE` pass.
On `ERR_ROUTE_001` stop. Recalculate route using output type and transformation type.
