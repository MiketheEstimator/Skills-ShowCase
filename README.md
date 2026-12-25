# 2IT Skills Showcase

Browse reusable skills for deterministic artifact workflows, run three interactive labs and inspect the research behind two causal discovery experiments. All examples run locally in a modern browser. No API key or build step is required.

## Try it

Open [index.html](index.html) from the extracted repository, or run the following command in this directory and visit [localhost](http://localhost:3000/).

```sh
python3 -m http.server 3000 --bind 127.0.0.1
```

| Project | Try this | Result |
| --- | --- | --- |
| [Evidence ledger](labs/evidence.html) | Check the quotation, approve its meaning, then issue revision B. Use the current values and review again. | The old approval expires. Ticket allocation changes from 320 to 240 and the print order changes from 13 to 10 sheets. Export the review history as JSON. |
| [Spec compiler](labs/spec.html) | Select the conflict demo. Choose local storage or change delivery to a hosted app. | The compiler releases Markdown and JSON once the structured choices are compatible. Review the written requirements separately. |
| [Rail–Terrain Studio](labs/terrain.html) | Pin a baseline and halve the speed with the same track geometry. | Peak modeled vertical acceleration drops to a quarter of its previous value. Earthworks stay fixed. Inspect the assumptions and export JSON or CSV. |
| [SQL Contract Studio](labs/database.html) | Pick a relational preset, toggle SQLite safety checks or introduce an unsafe query, and switch output tabs. | Static QA checks flag missing foreign keys, transactions, indexes, or unparameterized patterns before exporting a validated `sql` or `sqlite` envelope. |
| [Skill atlas](index.html#skill-atlas) | Choose a rule, skill or quality gate. Search for a file format. | Highlight the linked path and download its references. The atlas exports a map of the registry. |
| [Causal discovery](experiments/swarmite-exp001/index.html) | Compare policies on the same seeded worlds. | See recovered, missed and spurious edges alongside the archived pilot results. |
| [Research observatory](experiments/swarmite-exp002/index.html) | Follow a protocol to its recorded result or try the five-node simulator. | Compare experiments under a fixed intervention budget. The browser simulator is a simplified teaching model. |
| [Skill authoring studio](labs/skill-author.html) | Load a starter preset and edit its contract fields or test local repo files. | Validate naming, category, sheet, and policy rules live, then export playbook, execution sheet, registry, and router snippets. |
| [Black Cathedral](works/black-cathedral.html) | Launch the single-file 3D WebGL game on desktop or phone and step onto the frontispiece. | Original Gothic action RPG by Michael Collopy featuring nine ruined regions, embedded Crimson Text typography, and local save slots. |
| [The Constant](works/the-constant.html) | Browse the four-part structure, preview the manuscript inline, or download the full PDF. | Original literary hard-SF novel (~88,000 words, 293 pages) by Michael Collopy framed through the Pell Station pre-drift archive. |

The three interactive labs use synthetic examples. The rail model illustrates trade-offs and cannot certify a design. The research archive preserves negative and inconclusive findings. Read each experiment's protocol before interpreting the results.

## Follow an artifact

1. Enter a task in the [intent router](index.html#router-simulator). It scores the triggers, output types and transformation verbs in [router rules](maps/router_rules.json). A route is a plan. Ambiguous conversions require a clearer destination.
2. Inspect the matched skill in the [registry](index.html#skill-explorer). The playbook describes the process. Its matching execution sheet and quality gate describe what to check.
3. Run a lab, export its JSON and load the file in the [validator](index.html#contracts). It checks the envelope, skill, gate references and typed payload. A structural check cannot establish that a claim is true or that a human actually reviewed it.

The browser uses the checked-in snapshot when opened from disk. Over HTTP it reads local repository files, with the snapshot as a fallback. Lab inputs stay in the browser. Download results before leaving a lab.

## Command line

Use Python 3.11 or later. The command-line tools need only the standard library. The JSON validator implements the schema keywords used by this repository. The route command enforces the public-language policy by default.

```sh
python3 scripts/route_intent.py --list-routes
python3 scripts/route_intent.py --prompt "Convert CSV to JSON" --emit-envelope --json
python3 scripts/route_intent.py --prompt "Verify a claim" --json
python3 scripts/validate_artifact.py evidence-review.json --strict-registry --json
python3 scripts/audit_showcase.py --strict
```

For the fourth command, supply the path to a JSON file exported by the evidence lab. A route scaffold has status `warn` and no completed gates. A validation result identifies the schemas it checked. An untyped payload receives only an envelope check in the CLI. Passing `--strict-registry` (and the web validator) also checks registry membership and `INTEGRITY_POLICY.md` compliance, and the web validator requires a typed payload for a passing release. The audit command checks public-facing link integrity, owner-handle and repository-URL hygiene, queue artifact paths, and cross-contract coverage metrics.

## Extend the skillpack

- Start with [BOOTSTRAP.md](BOOTSTRAP.md), the [manifest](skillpack_manifest.json) and the [category map](CATEGORY_MAP.md). Copy the [skill template](SKILL_TEMPLATE.md) (or draft contracts in the [skill authoring studio](labs/skill-author.html)) and write a playbook in `spells/playbooks/`.
- Register the skill in `skill_registry.json` and mirror its skill list in `spells/skill_cards.json`. Update `maps/router_rules.json`, `ontology/qa_gates.json` and `spells/skill_sheets/index.json`. Match both the playbook path and category when adding a sheet.
- Add [schema contracts](schemas/README.md), the payload mapping in `scripts/validate_artifact.py` and aliases in `scripts/route_intent.py`. For a new interactive lab, also update `LABS` in `scripts/sync_showcase.py` and the project library in `index.html`.
- Refresh the offline bundles, then run the checks below. Install Node.js 18+ to include the browser model tests. No npm packages are required.

```sh
python3 scripts/sync_showcase.py
python3 scripts/sync_showcase.py --check
python3 scripts/validate_integrity.py
python3 scripts/validate_referential_integrity.py
python3 scripts/validate_skillpack.py
python3 scripts/audit_showcase.py --strict
python3 -m unittest discover -s tests -v
```

See [integrity policy](INTEGRITY_POLICY.md), [directory tree](DIRECTORY_TREE.md) and [migration notes](MIGRATION_NOTES.md) for maintenance details. The bundled Inter font is distributed under the [SIL Open Font License](assets/Inter-LICENSE.txt).
