# Skillpack schemas

The [artifact envelope](artifact_envelope.schema.json) describes the producing skill, artifact type, payload, declared checks and optional trace. A typed payload names the same artifact type as its envelope.

| Contract group | Schema names in this directory |
| --- | --- |
| Interactive labs | [evidence review](evidence_review.schema.json), [specification](specification.schema.json), [scenario comparison](scenario_model.schema.json) |
| Documents | [DOCX](docx.schema.json), [PDF](pdf.schema.json), [Markdown](markdown.schema.json), [HTML](html.schema.json) |
| Structured records | [JSON](json.schema.json), [CSV](csv.schema.json), [XLSX](xlsx.schema.json), [XML](xml.schema.json), [config (YAML/TOML/INI)](config.schema.json), [database (SQL/SQLite)](database.schema.json) |
| Visual outputs | [slides](pptx.schema.json), [diagrams](diagram.schema.json), [media (images, GIF, video)](media.schema.json) |
| Programming | [code](code.schema.json), [containers](container.schema.json), [archives (ZIP)](archive.schema.json), [notebooks](notebook.schema.json), [prompt contracts](prompt_contract.schema.json) |
| Design & authoring | [JSON Schema](json_schema.schema.json), [OpenAPI](openapi.schema.json), [skill template](skill_template.schema.json) |
| Session & gates | [QA gate payload](qa_gate.schema.json), [session state](session_state.schema.json), [correction log](correction_log.schema.json) |
| Governance | [registry](skill_registry.schema.json), [routing](router_rules.schema.json), [skill sheets](skill_sheets_index.schema.json), [QA gates](qa_gates.schema.json), [validation reports](validation_report.schema.json) |

The lab contracts contain the result of a simulation, review or compilation. Document, configuration, container, notebook and media contracts describe metadata. They do not inspect the binary file. The skill atlas download describes references and is outside the artifact contracts.

From the repository root, validate a registry file against an explicit schema, validate a strict artifact with registry cross-references, or check a lab download by its declared type.

```sh
python3 scripts/validate_skillpack.py
python3 scripts/validate_artifact.py ontology/qa_gates.json --schema schemas/qa_gates.schema.json --json
python3 scripts/validate_artifact.py scenario-model.json --strict-registry --json
```

When adding a schema, register its type in `ARTIFACT_SCHEMA_MAP`, test positive and negative cases and refresh the browser snapshot with `python3 scripts/sync_showcase.py`.
