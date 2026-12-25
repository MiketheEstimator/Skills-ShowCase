# Diagram Plantuml

`SKILL_SHEET_DIAGRAM_PLANTUML` · `DIAG-PIPE-002` · `diagrams`

## Run

Follow the [PlantUML diagram playbook](../playbooks/SKILL_DIAGRAM_PLANTUML_AUTOGEN.md).
Wrap definitions in `@startuml` / `@enduml`, declare participants or classes with clear visibility modifiers, and label relationships and message directions consistently.

## Verify

Verify balanced blocks and valid arrow syntax, check for dangling or undeclared actors, and confirm the rendered layout preserves readable hierarchy.

## Deliver

Return a `puml` artifact only after the [payload contract](../../schemas/diagram.schema.json) and `QA_GATE_DIAGRAM_VALIDITY` pass.
On `ERR_DIAGRAM_001` stop. Validate syntax and ensure required nodes/edges exist.
