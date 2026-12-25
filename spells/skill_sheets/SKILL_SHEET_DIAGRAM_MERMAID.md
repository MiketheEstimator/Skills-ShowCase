# Diagram Mermaid

`SKILL_SHEET_DIAGRAM_MERMAID` · `DIAG-PIPE-001` · `diagrams`

## Run

Follow the [Mermaid diagram playbook](../playbooks/SKILL_DIAGRAM_MERMAID_AUTOGEN.md).
Declare the diagram type and direction explicitly, use stable node identifiers, quote labels containing punctuation, and group related nodes in subgraphs when helpful.

## Verify

Check balanced delimiters, verify every referenced node and edge connects cleanly, and confirm rendered syntax matches the intended graph topology.

## Deliver

Return a `mmd` artifact only after the [payload contract](../../schemas/diagram.schema.json) and `QA_GATE_DIAGRAM_VALIDITY` pass.
On `ERR_DIAGRAM_001` stop. Validate syntax and ensure required nodes/edges exist.
