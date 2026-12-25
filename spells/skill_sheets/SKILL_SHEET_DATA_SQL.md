# Data Sql

`SKILL_SHEET_DATA_SQL` · `DATA-STRUCT-006` · `data_serialization`

## Run

Follow the [SQLite database playbook](../playbooks/SKILL_DATABASE_SQLITE_GENERAL.md) or prototype in the [SQL Contract Studio](../../labs/database.html).
Define relational tables with `CREATE TABLE IF NOT EXISTS`, explicit primary and foreign keys, `CHECK` constraints, UTF-8 encoding, and supporting indexes. Wrap migrations in explicit transactions (`BEGIN` / `COMMIT`) and enable `PRAGMA foreign_keys = ON` (plus `PRAGMA journal_mode = WAL` for concurrent SQLite access). Use `?` or named `:param` placeholders for all runtime queries.

## Verify

Run `PRAGMA integrity_check` and `PRAGMA foreign_key_check` for SQLite databases, review `EXPLAIN QUERY PLAN` for foreign-key and lookup indexes, and confirm no destructive statements or string-interpolated queries remain.

## Deliver

Return a `sql` or `sqlite` artifact only after the [database contract](../../schemas/database.schema.json) and `QA_GATE_DATABASE_INTEGRITY` pass.
On `ERR_DB_001` stop. Enable foreign keys, wrap migrations in a transaction, parameterize queries, verify indexes, and run integrity checks.
