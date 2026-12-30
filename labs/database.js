/* SQL Contract Studio — offline relational DDL & SQLite QA workbench. */
const DatabaseLab = (() => {
  'use strict';

  const SKILL_ID = 'SKILL_DATA_SQL';
  const QA_GATE_ID = 'QA_GATE_DATABASE_INTEGRITY';

  const FALLBACK_BUNDLE = {
    version: '4.0.0',
    formats: { sql: 'database.schema.json', sqlite: 'database.schema.json' },
    registry: {
      skills: [
        {
          skill_id: SKILL_ID,
          canonical_name: 'SQL and SQLite Workflow',
          category: 'data_serialization',
          description: 'Author relational SQL schemas and offline SQLite databases with foreign key constraints, indexes, transactions and parameterized access.',
          playbook_ref: './spells/playbooks/SKILL_DATABASE_SQLITE_GENERAL.md',
          artifact_types: ['sql', 'sqlite'],
          qa_gate_id: QA_GATE_ID
        }
      ]
    },
    qa_gates: {
      qa_checks: {
        [QA_GATE_ID]: [
          {
            error_code: 'ERR_DB_001',
            description: 'SQL script or SQLite database omitted foreign key enforcement, transaction safety, parameterization, or integrity verification.',
            resolution: 'Enable foreign keys, wrap schema migrations in a transaction, parameterize queries, verify indexes, and run integrity checks.'
          }
        ]
      }
    },
    schemas: {
      'artifact_envelope.schema.json': {
        $schema: 'https://json-schema.org/draft/2020-12/schema',
        $id: 'https://aces.example/schemas/artifact_envelope.schema.json',
        title: 'ArtifactEnvelope',
        type: 'object',
        required: ['skill_id', 'artifact_type', 'payload', 'validation'],
        properties: {
          skill_id: {
            type: 'string',
            description: 'Skill identifier used to generate this artifact.'
          },
          artifact_type: {
            type: 'string',
            description: 'Output artifact type, for example docx, pdf, xlsx, json.'
          },
          payload: {
            description: 'Artifact content or structured payload.',
            type: ['object', 'array', 'string', 'number', 'boolean', 'null']
          },
          validation: {
            type: 'object',
            required: ['qa_gates_checked', 'status'],
            properties: {
              qa_gates_checked: {
                type: 'array',
                items: { type: 'string' }
              },
              status: {
                type: 'string',
                enum: ['pass', 'warn', 'fail']
              },
              notes: {
                type: 'array',
                items: { type: 'string' }
              }
            },
            additionalProperties: false
          },
          trace: {
            type: 'object',
            properties: {
              created_at: { type: 'string', format: 'date-time' },
              model: { type: 'string' },
              manifest_version: { type: 'string' }
            },
            additionalProperties: false
          }
        },
        additionalProperties: false
      },
      'database.schema.json': {
        $schema: 'https://json-schema.org/draft/2020-12/schema',
        $id: 'https://showcase.local/schemas/database.schema.json',
        title: 'Database SQL Artifact Contract',
        type: 'object',
        additionalProperties: false,
        required: [
          'artifact_type',
          'schema_version',
          'file_name',
          'mime_type',
          'dialect',
          'table_count',
          'foreign_keys_enabled',
          'parameterized_queries_only',
          'integrity_check_passed'
        ],
        properties: {
          artifact_type: { type: 'string', enum: ['sql', 'sqlite'] },
          schema_version: { type: 'string', pattern: '^[0-9]+\\.[0-9]+\\.[0-9]+$' },
          file_name: { type: 'string', pattern: '^[^\\/]+\\.(sql|sqlite|db)$' },
          mime_type: {
            type: 'string',
            enum: ['application/sql', 'application/vnd.sqlite3', 'text/plain']
          },
          dialect: {
            type: 'string',
            enum: ['sqlite', 'postgresql', 'ansi-sql']
          },
          table_count: { type: 'integer', minimum: 1 },
          foreign_keys_enabled: { type: 'boolean', const: true },
          parameterized_queries_only: { type: 'boolean', const: true },
          integrity_check_passed: { type: 'boolean', const: true },
          wal_mode: { type: 'boolean' },
          migration_transactional: { type: 'boolean' },
          indexes_verified: { type: 'boolean' },
          seed_row_count: { type: 'integer', minimum: 0 },
          checksum_sha256: { type: 'string', pattern: '^[a-fA-F0-9]{64}$' }
        }
      }
    }
  };

  const PRESETS = [
    {
      id: 'artifact_catalog',
      label: 'Artifact catalog',
      fileName: 'artifact_catalog.sql',
      artifactType: 'sqlite',
      dialect: 'sqlite',
      sql: `-- Artifact catalog schema (SQLite 3.x)
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;
PRAGMA encoding = 'UTF-8';

BEGIN;

CREATE TABLE IF NOT EXISTS workspaces (
  id         INTEGER PRIMARY KEY,
  slug       TEXT NOT NULL UNIQUE,
  title      TEXT NOT NULL,
  status     TEXT NOT NULL DEFAULT 'active'
                  CHECK (status IN ('active', 'archived'))
);

CREATE TABLE IF NOT EXISTS artifacts (
  id            INTEGER PRIMARY KEY,
  workspace_id  INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
  artifact_type TEXT NOT NULL,
  schema_ver    TEXT NOT NULL DEFAULT '1.0.0',
  file_name     TEXT NOT NULL,
  UNIQUE (workspace_id, file_name)
);

CREATE TABLE IF NOT EXISTS validation_runs (
  id           INTEGER PRIMARY KEY,
  artifact_id  INTEGER NOT NULL REFERENCES artifacts(id) ON DELETE CASCADE,
  gate_id      TEXT NOT NULL,
  status       TEXT NOT NULL CHECK (status IN ('pass', 'warn', 'fail')),
  checked_at   TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_artifacts_workspace ON artifacts (workspace_id);
CREATE INDEX IF NOT EXISTS idx_runs_artifact ON validation_runs (artifact_id);

INSERT OR IGNORE INTO workspaces (id, slug, title, status) VALUES
  (1, 'core-showcase', 'Core Showcase', 'active'),
  (2, 'lab-exports', 'Lab Exports', 'active');

INSERT OR IGNORE INTO artifacts (id, workspace_id, artifact_type, schema_ver, file_name) VALUES
  (1, 1, 'json', '1.0.0', 'registry.json'),
  (2, 2, 'sqlite', '1.0.0', 'artifact_catalog.sqlite');

COMMIT;`
    },
    {
      id: 'experiment_log',
      label: 'Experiment log',
      fileName: 'experiment_log.sql',
      artifactType: 'sql',
      dialect: 'sqlite',
      sql: `-- Causal experiment benchmark log (SQLite 3.x)
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

BEGIN;

CREATE TABLE IF NOT EXISTS studies (
  id         INTEGER PRIMARY KEY,
  code       TEXT NOT NULL UNIQUE,
  protocol   TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS runs (
  id        INTEGER PRIMARY KEY,
  study_id  INTEGER NOT NULL REFERENCES studies(id) ON DELETE CASCADE,
  policy    TEXT NOT NULL,
  seed      INTEGER NOT NULL CHECK (seed >= 0),
  budget    INTEGER NOT NULL CHECK (budget > 0)
);

CREATE TABLE IF NOT EXISTS metrics (
  id      INTEGER PRIMARY KEY,
  run_id  INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
  name    TEXT NOT NULL,
  value   REAL NOT NULL,
  UNIQUE (run_id, name)
);

CREATE INDEX IF NOT EXISTS idx_runs_study ON runs (study_id);
CREATE INDEX IF NOT EXISTS idx_metrics_run ON metrics (run_id);

INSERT OR IGNORE INTO studies (id, code, protocol) VALUES
  (1, 'EXP-001', 'experiments/swarmite-exp001/EXPERIMENT_PROTOCOL.md');

INSERT OR IGNORE INTO runs (id, study_id, policy, seed, budget) VALUES
  (1, 1, 'hybrid-v4', 42, 12);

COMMIT;`
    },
    {
      id: 'workflow_tasks',
      label: 'Workflow tasks',
      fileName: 'workflow_tasks.sql',
      artifactType: 'sql',
      dialect: 'postgresql',
      sql: `-- Transactional workflow task ledger (PostgreSQL)
BEGIN;

CREATE TABLE IF NOT EXISTS workflows (
  id     INTEGER PRIMARY KEY,
  code   VARCHAR(64) NOT NULL UNIQUE,
  title  VARCHAR(160) NOT NULL
);

CREATE TABLE IF NOT EXISTS tasks (
  id           INTEGER PRIMARY KEY,
  workflow_id  INTEGER NOT NULL REFERENCES workflows(id) ON DELETE CASCADE,
  title        VARCHAR(160) NOT NULL,
  priority     INTEGER NOT NULL DEFAULT 2 CHECK (priority BETWEEN 1 AND 5),
  status       VARCHAR(24) NOT NULL DEFAULT 'queued'
               CHECK (status IN ('queued', 'running', 'done', 'blocked'))
);

CREATE INDEX IF NOT EXISTS idx_tasks_workflow ON tasks (workflow_id);

INSERT INTO workflows (id, code, title) VALUES
  (1, 'WF-AUDIT', 'Contract Verification Run');

INSERT INTO tasks (id, workflow_id, title, priority, status) VALUES
  (1, 1, 'Validate schema metadata', 1, 'done'),
  (2, 1, 'Verify integrity policy', 1, 'queued');

COMMIT;`
    }
  ];

  function stripComments(sql) {
    return String(sql || '')
      .replace(/\/\*[\s\S]*?\*\//g, ' ')
      .replace(/--[^\n]*/g, ' ');
  }

  function extractTables(cleanSql) {
    const tables = [];
    const headerRe = /CREATE\s+TABLE\s+(IF\s+NOT\s+EXISTS\s+)?(?:"?(\w+)"?\.)?"?(\w+)"?\s*\(/gi;
    let match;
    while ((match = headerRe.exec(cleanSql)) !== null) {
      const idempotent = Boolean(match[1]);
      const name = match[3].toLowerCase();
      let depth = 1;
      let i = headerRe.lastIndex;
      while (i < cleanSql.length && depth > 0) {
        if (cleanSql[i] === '(') depth += 1;
        else if (cleanSql[i] === ')') depth -= 1;
        i += 1;
      }
      const body = cleanSql.slice(headerRe.lastIndex, i - 1);
      const fkCols = new Set();
      const inlineFkRe = /(?:^|,)\s*"?(\w+)"?\s+[^,]*?\bREFERENCES\b/gi;
      let fk;
      while ((fk = inlineFkRe.exec(body)) !== null) {
        fkCols.add(fk[1].toLowerCase());
      }
      const tableFkRe = /FOREIGN\s+KEY\s*\(([^)]+)\)\s*REFERENCES/gi;
      while ((fk = tableFkRe.exec(body)) !== null) {
        fk[1].split(',').forEach(col => {
          const cleaned = col.replace(/["`\s]/g, '').toLowerCase();
          if (cleaned) fkCols.add(cleaned);
        });
      }
      const pkCols = new Set();
      const pkInlineRe = /(?:^|,)\s*"?(\w+)"?\s+[^,]*?\bPRIMARY\s+KEY\b/gi;
      let pk;
      while ((pk = pkInlineRe.exec(body)) !== null) {
        pkCols.add(pk[1].toLowerCase());
      }
      const pkTableRe = /PRIMARY\s+KEY\s*\(([^)]+)\)/gi;
      while ((pk = pkTableRe.exec(body)) !== null) {
        const first = pk[1].split(',')[0].replace(/["`\s]/g, '').toLowerCase();
        if (first) pkCols.add(first);
      }
      const hasCheck = /\bCHECK\s*\(/i.test(body);
      tables.push({
        name,
        idempotent,
        foreignKeys: Array.from(fkCols),
        primaryKeys: Array.from(pkCols),
        hasCheck
      });
      headerRe.lastIndex = i;
    }
    return tables;
  }

  function extractIndexes(cleanSql) {
    const indexes = [];
    const idxRe = /CREATE\s+(?:UNIQUE\s+)?INDEX\s+(?:IF\s+NOT\s+EXISTS\s+)?"?(\w+)"?\s+ON\s+(?:"?\w+"?\.)?"?(\w+)"?\s*\(([^)]+)\)/gi;
    let match;
    while ((match = idxRe.exec(cleanSql)) !== null) {
      const cols = match[3]
        .split(',')
        .map(c => c.trim().replace(/\s+(?:ASC|DESC)$/i, '').replace(/["`\s]/g, '').toLowerCase())
        .filter(Boolean);
      indexes.push({
        name: match[1].toLowerCase(),
        table: match[2].toLowerCase(),
        columns: cols
      });
    }
    return indexes;
  }

  function countSeedRows(cleanSql) {
    let total = 0;
    const insertRe = /INSERT\s+(?:OR\s+\w+\s+)?INTO\s+[\s\S]*?\bVALUES\s*([\s\S]*?);/gi;
    let match;
    while ((match = insertRe.exec(cleanSql)) !== null) {
      const valuesBlock = match[1];
      let depth = 0;
      let inStr = false;
      for (let i = 0; i < valuesBlock.length; i += 1) {
        const ch = valuesBlock[i];
        if (ch === "'" && valuesBlock[i - 1] !== '\\') {
          if (inStr && valuesBlock[i + 1] === "'") {
            i += 1;
            continue;
          }
          inStr = !inStr;
        } else if (!inStr) {
          if (ch === '(') {
            if (depth === 0) total += 1;
            depth += 1;
          } else if (ch === ')' && depth > 0) {
            depth -= 1;
          }
        }
      }
    }
    return total;
  }

  function analyzeSql(sqlText, options = {}) {
    const dialect = options.dialect || 'sqlite';
    const clean = stripComments(sqlText);
    const tables = extractTables(clean);
    const indexes = extractIndexes(clean);
    const seedRowCount = countSeedRows(clean);
    const totalFks = tables.reduce((sum, t) => sum + t.foreignKeys.length, 0);

    const hasFkPragma = /\bPRAGMA\s+foreign_keys\s*=\s*(?:ON|1|TRUE)\b/i.test(clean);
    const walMode = /\bPRAGMA\s+journal_mode\s*=\s*['"]?WAL['"]?\b/i.test(clean);
    const hasBegin = /\b(?:BEGIN(?:\s+(?:DEFERRED|IMMEDIATE|EXCLUSIVE))?(?:\s+TRANSACTION)?|START\s+TRANSACTION)\b/i.test(clean);
    const hasCommit = /\bCOMMIT(?:\s+TRANSACTION)?\b/i.test(clean);
    const migrationTransactional = hasBegin && hasCommit;

    const unsafePatterns = [
      /\bf["'](?:SELECT|INSERT|UPDATE|DELETE)\b/i,
      /\$\{[^}]+\}/,
      /["']\s*\+\s*[a-z_]\w*/i,
      /\b(?:SELECT|INSERT|UPDATE|DELETE)\b[^\n;]*\.format\s*\(/i,
      /\b(?:SELECT|INSERT|UPDATE|DELETE)\b[^\n;]*%s\b/i
    ];
    const hasUnsafeInterpolation = unsafePatterns.some(re => re.test(String(sqlText || '')));
    const hasDestructive = /\b(?:DROP\s+(?:TABLE|DATABASE|SCHEMA)|TRUNCATE\s+TABLE)\b/i.test(clean);
    const hasSelectStar = /\bSELECT\s+\*\s+FROM\b/i.test(clean);

    const missingFkIndexes = [];
    for (const table of tables) {
      for (const col of table.foreignKeys) {
        const coveredByPk = table.primaryKeys[0] === col;
        const coveredByIdx = indexes.some(idx => idx.table === table.name && idx.columns[0] === col);
        if (!coveredByPk && !coveredByIdx) {
          missingFkIndexes.push(`${table.name}.${col}`);
        }
      }
    }
    const indexesVerified = missingFkIndexes.length === 0;
    const allIdempotent = tables.length > 0 && tables.every(t => t.idempotent);
    const hasChecks = tables.some(t => t.hasCheck);
    const fkSatisfied = dialect === 'sqlite' ? hasFkPragma : (totalFks > 0 || tables.length > 0);

    const checks = [
      {
        id: 'has_tables',
        label: 'Schema defines tables',
        severity: 'required',
        passed: tables.length >= 1,
        detail: tables.length >= 1
          ? `Found ${tables.length} CREATE TABLE statement${tables.length === 1 ? '' : 's'}.`
          : 'Add at least one CREATE TABLE statement.'
      },
      {
        id: 'foreign_keys_pragma',
        label: dialect === 'sqlite' ? 'PRAGMA foreign_keys = ON' : 'Relational foreign keys',
        severity: 'required',
        passed: fkSatisfied,
        detail: dialect === 'sqlite'
          ? (hasFkPragma ? 'SQLite enforces foreign key constraints on this connection.' : 'Add PRAGMA foreign_keys = ON; before DDL/DML statements.')
          : (totalFks > 0 ? `Detected ${totalFks} declared foreign key reference${totalFks === 1 ? '' : 's'}.` : 'Tables declared without foreign key references (valid for standalone tables).')
      },
      {
        id: 'transaction_wrapped',
        label: 'Transaction wrapper',
        severity: 'required',
        passed: migrationTransactional,
        detail: migrationTransactional
          ? 'Statements are wrapped in BEGIN / COMMIT.'
          : 'Wrap DDL and seed statements between BEGIN; and COMMIT;.'
      },
      {
        id: 'parameterized_safe',
        label: 'No string-interpolated queries',
        severity: 'required',
        passed: !hasUnsafeInterpolation,
        detail: !hasUnsafeInterpolation
          ? 'No f-string, concatenation, .format(), or ${} query interpolation detected.'
          : 'Remove interpolated query patterns; bind runtime values with ? or :name placeholders.'
      },
      {
        id: 'no_destructive',
        label: 'No destructive DROP / TRUNCATE',
        severity: 'required',
        passed: !hasDestructive,
        detail: !hasDestructive
          ? 'No DROP TABLE, DROP DATABASE, DROP SCHEMA, or TRUNCATE TABLE found.'
          : 'Remove destructive DROP or TRUNCATE statements from release migrations.'
      },
      {
        id: 'fk_indexes',
        label: 'Foreign key index coverage',
        severity: 'advisory',
        passed: indexesVerified,
        detail: indexesVerified
          ? (totalFks > 0 ? `All ${totalFks} foreign key column${totalFks === 1 ? '' : 's'} have a leading index or primary key.` : 'No foreign keys require index verification.')
          : `Unindexed foreign key column(s): ${missingFkIndexes.join(', ')}.`
      },
      {
        id: 'idempotent_ddl',
        label: 'Idempotent CREATE TABLE',
        severity: 'advisory',
        passed: allIdempotent,
        detail: allIdempotent
          ? 'Every CREATE TABLE uses IF NOT EXISTS.'
          : 'Use CREATE TABLE IF NOT EXISTS for safe re-runs.'
      },
      {
        id: 'check_constraints',
        label: 'Domain CHECK constraints',
        severity: 'advisory',
        passed: hasChecks,
        detail: hasChecks
          ? 'At least one table validates column domains with CHECK (...).'
          : 'Add CHECK constraints to validate enums, status values, or numeric bounds.'
      },
      {
        id: 'wal_mode',
        label: 'SQLite WAL journal mode',
        severity: 'advisory',
        passed: dialect !== 'sqlite' || walMode,
        detail: dialect !== 'sqlite'
          ? `WAL pragma is SQLite-specific (skipped for ${dialect}).`
          : (walMode ? 'PRAGMA journal_mode = WAL enabled for concurrent reads.' : 'Consider PRAGMA journal_mode = WAL; for concurrent offline reads.')
      },
      {
        id: 'no_select_star',
        label: 'Explicit projection columns',
        severity: 'advisory',
        passed: !hasSelectStar,
        detail: !hasSelectStar
          ? 'No SELECT * queries detected.'
          : 'Prefer explicit column names over SELECT * in durable queries.'
      }
    ];

    const passedRequired = checks.filter(c => c.severity === 'required').every(c => c.passed);
    const advisoryWarnings = checks.filter(c => c.severity === 'advisory' && !c.passed).length;

    return {
      tables,
      indexes,
      totalFks,
      seedRowCount,
      walMode,
      hasFkPragma,
      migrationTransactional,
      hasUnsafeInterpolation,
      indexesVerified,
      missingFkIndexes,
      checks,
      passedRequired,
      advisoryWarnings,
      integrityPassed: passedRequired
    };
  }

  function normalizeFileName(rawName, artifactType) {
    const cleaned = String(rawName || '')
      .trim()
      .replace(/[\\/'"\r\n\t]+/g, '')
      .replace(/\s+/g, '_');
    const fallback = artifactType === 'sqlite' ? 'schema.sqlite' : 'schema.sql';
    if (!cleaned) return fallback;
    if (/\.(sql|sqlite|db)$/i.test(cleaned)) return cleaned;
    return cleaned + (artifactType === 'sqlite' ? '.sqlite' : '.sql');
  }

  function buildMetadataPayload(analysis, options = {}) {
    const artifactType = options.artifactType === 'sqlite' ? 'sqlite' : 'sql';
    const dialect = ['sqlite', 'postgresql', 'ansi-sql'].includes(options.dialect)
      ? options.dialect
      : 'sqlite';
    const fileName = normalizeFileName(options.fileName, artifactType);
    const payload = {
      artifact_type: artifactType,
      schema_version: '1.0.0',
      file_name: fileName,
      mime_type: artifactType === 'sqlite' ? 'application/vnd.sqlite3' : 'application/sql',
      dialect,
      table_count: analysis.tables.length,
      foreign_keys_enabled: dialect === 'sqlite' ? analysis.hasFkPragma : true,
      parameterized_queries_only: !analysis.hasUnsafeInterpolation,
      integrity_check_passed: analysis.integrityPassed,
      wal_mode: analysis.walMode,
      migration_transactional: analysis.migrationTransactional,
      indexes_verified: analysis.indexesVerified,
      seed_row_count: analysis.seedRowCount
    };
    if (options.checksumSha256 && /^[a-fA-F0-9]{64}$/.test(options.checksumSha256)) {
      payload.checksum_sha256 = options.checksumSha256.toLowerCase();
    }
    return payload;
  }

  function buildEnvelope(payload, analysis, version = '4.0.0') {
    const passed = Boolean(analysis && analysis.passedRequired);
    return {
      skill_id: SKILL_ID,
      artifact_type: payload.artifact_type,
      payload,
      validation: {
        qa_gates_checked: passed ? [QA_GATE_ID] : [],
        status: passed ? 'pass' : 'fail',
        notes: passed
          ? [
              `Static QA passed for ${payload.table_count} table${payload.table_count === 1 ? '' : 's'} (${payload.dialect}).`,
              analysis.advisoryWarnings > 0
                ? `${analysis.advisoryWarnings} advisory note${analysis.advisoryWarnings === 1 ? '' : 's'} recorded.`
                : 'All advisory SQLite/SQL hygiene checks passed.'
            ]
          : ['ERR_DB_001: Resolve required QA gate failures before releasing this artifact.']
      },
      trace: {
        created_at: new Date().toISOString(),
        model: 'sql-contract-studio',
        manifest_version: version
      }
    };
  }

  function buildPythonHelper(fileName, dialect) {
    const dbName = normalizeFileName(fileName, 'sqlite').replace(/\.sql$/i, '.sqlite');
    const sqlName = normalizeFileName(fileName, 'sql').replace(/\.(sqlite|db)$/i, '.sql');
    const dbLiteral = JSON.stringify(dbName);
    const sqlLiteral = JSON.stringify(sqlName);
    if (dialect !== 'sqlite') {
      return `# Parameterized access note for ${dialect}
# Run ${sqlName} inside a transaction with your database driver.
# Always bind parameters (e.g. %s or $1) instead of string formatting.

SQL_SCRIPT = ${sqlLiteral}
print(f"Apply {SQL_SCRIPT} using a transactional client session.")
`;
    }
    return `"""Safe stdlib SQLite loader and integrity check for ${dbName}."""
from pathlib import Path
import sqlite3

DB_PATH = Path(${dbLiteral})
SQL_PATH = Path(${sqlLiteral})


def init_and_verify(db_path: Path = DB_PATH, sql_path: Path = SQL_PATH) -> None:
    schema_sql = sql_path.read_text(encoding="utf-8")
    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(schema_sql)
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            raise RuntimeError(f"integrity_check failed: {integrity}")
        fk_errors = conn.execute("PRAGMA foreign_key_check").fetchall()
        if fk_errors:
            raise RuntimeError(f"foreign_key_check found {len(fk_errors)} violation(s)")


def fetch_by_id(conn: sqlite3.Connection, table_query: str, record_id: int):
    # Use parameterized '?' placeholders for all runtime values.
    return conn.execute(table_query, (record_id,)).fetchone()


if __name__ == "__main__":
    init_and_verify()
    print(f"Verified {DB_PATH}")
`;
  }

  async function computeSha256Hex(text) {
    if (typeof crypto === 'undefined' || !crypto.subtle || typeof TextEncoder === 'undefined') {
      return null;
    }
    try {
      const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text));
      return Array.from(new Uint8Array(digest))
        .map(b => b.toString(16).padStart(2, '0'))
        .join('');
    } catch {
      return null;
    }
  }

  function el(tag, attrs = {}, children = []) {
    const node = document.createElement(tag);
    for (const [key, val] of Object.entries(attrs)) {
      if (key === 'className') node.className = val;
      else if (key === 'textContent') node.textContent = val;
      else if (val !== null && val !== undefined) node.setAttribute(key, String(val));
    }
    for (const child of children) {
      node.append(typeof child === 'string' ? document.createTextNode(child) : child);
    }
    return node;
  }

  async function loadContractBundle() {
    const clone = JSON.parse(JSON.stringify(FALLBACK_BUNDLE));
    if (typeof fetch !== 'function' || (typeof location !== 'undefined' && location.protocol === 'file:')) {
      return clone;
    }
    try {
      const [dbSchema, envSchema] = await Promise.all([
        fetch('../schemas/database.schema.json').then(r => (r.ok ? r.json() : null)),
        fetch('../schemas/artifact_envelope.schema.json').then(r => (r.ok ? r.json() : null))
      ]);
      if (dbSchema) clone.schemas['database.schema.json'] = dbSchema;
      if (envSchema) clone.schemas['artifact_envelope.schema.json'] = envSchema;
    } catch {
      // Offline or restricted origin — keep synchronized fallback bundle.
    }
    return clone;
  }

  function mount() {
    const root = document.getElementById('database-lab');
    if (!root) return;

    let bundle = FALLBACK_BUNDLE;
    loadContractBundle().then(loaded => {
      bundle = loaded;
      render();
    });

    const state = {
      presetIndex: 0,
      fileName: PRESETS[0].fileName,
      artifactType: PRESETS[0].artifactType,
      dialect: PRESETS[0].dialect,
      sql: PRESETS[0].sql,
      activeTab: 'checks',
      checksum: null,
      checksumSeq: 0
    };

    const status = document.getElementById('download-status');
    function announce(msg) {
      if (!status) return;
      status.textContent = msg;
    }

    const presetsBar = el('div', { className: 'row presets', role: 'group', 'aria-label': 'Relational schema presets' }, [
      el('span', { className: 'eyebrow', textContent: 'Presets' })
    ]);
    const presetButtons = PRESETS.map((preset, idx) => {
      const btn = el('button', { type: 'button', 'aria-pressed': String(idx === 0), textContent: preset.label });
      btn.addEventListener('click', () => applyPreset(idx));
      presetsBar.append(btn);
      return btn;
    });
    const resetBtn = el('button', { type: 'button', id: 'db-reset', className: 'quiet', textContent: 'Reset preset' });
    resetBtn.addEventListener('click', () => applyPreset(state.presetIndex));
    presetsBar.append(resetBtn);

    const fileInput = el('input', { id: 'db-filename', type: 'text', value: state.fileName, autocomplete: 'off' });
    const typeSelect = el('select', { id: 'db-artifact-type' }, [
      el('option', { value: 'sqlite', textContent: 'sqlite (database)' }),
      el('option', { value: 'sql', textContent: 'sql (script)' })
    ]);
    typeSelect.value = state.artifactType;
    const dialectSelect = el('select', { id: 'db-dialect' }, [
      el('option', { value: 'sqlite', textContent: 'SQLite' }),
      el('option', { value: 'postgresql', textContent: 'PostgreSQL' }),
      el('option', { value: 'ansi-sql', textContent: 'ANSI SQL' })
    ]);
    dialectSelect.value = state.dialect;

    const sqlArea = el('textarea', {
      id: 'db-sql-input',
      className: 'sql-editor',
      spellcheck: 'false',
      'aria-label': 'SQL schema and seed script'
    });
    sqlArea.value = state.sql;

    const addPragmaBtn = el('button', { type: 'button', textContent: 'Insert SQLite pragmas' });
    addPragmaBtn.addEventListener('click', () => {
      const lines = [];
      if (!/\bPRAGMA\s+foreign_keys\s*=\s*(?:ON|1|TRUE)\b/i.test(state.sql)) lines.push('PRAGMA foreign_keys = ON;');
      if (!/\bPRAGMA\s+journal_mode\s*=\s*['"]?WAL['"]?\b/i.test(state.sql)) lines.push('PRAGMA journal_mode = WAL;');
      if (!lines.length) {
        announce('SQLite foreign_keys and WAL pragmas are already present.');
        return;
      }
      state.sql = `${lines.join('\n')}\n\n${state.sql}`;
      sqlArea.value = state.sql;
      refreshChecksum();
      render();
      announce('Inserted SQLite safety pragmas.');
    });

    const wrapTxBtn = el('button', { type: 'button', textContent: 'Wrap in BEGIN / COMMIT' });
    wrapTxBtn.addEventListener('click', () => {
      const clean = stripComments(state.sql);
      if (/\bBEGIN\b/i.test(clean) && /\bCOMMIT\b/i.test(clean)) {
        announce('Script is already wrapped in a transaction.');
        return;
      }
      state.sql = `BEGIN;\n\n${state.sql.trim()}\n\nCOMMIT;`;
      sqlArea.value = state.sql;
      refreshChecksum();
      render();
      announce('Wrapped SQL statements in BEGIN / COMMIT.');
    });

    const demoUnsafeBtn = el('button', { type: 'button', textContent: 'Test unsafe query' });
    demoUnsafeBtn.addEventListener('click', () => {
      state.sql = `${state.sql.trim()}\n\n-- Demo violation caught by QA_GATE_DATABASE_INTEGRITY:\n-- Python example: f"SELECT * FROM artifacts WHERE id = {user_id}"\n`;
      sqlArea.value = state.sql;
      refreshChecksum();
      render();
      announce('Added interpolated query example to demonstrate QA gate blocking.');
    });

    const editorPanel = el('section', { className: 'panel stack', 'aria-labelledby': 'editor-heading' }, [
      el('div', { className: 'row row-spread' }, [
        el('h2', { id: 'editor-heading', textContent: 'Schema input' }),
        el('span', { className: 'tag', textContent: QA_GATE_ID })
      ]),
      el('div', { className: 'field-grid' }, [
        el('label', { for: 'db-filename' }, ['File name', fileInput]),
        el('label', { for: 'db-artifact-type' }, ['Artifact type', typeSelect]),
        el('label', { for: 'db-dialect' }, ['Dialect', dialectSelect])
      ]),
      el('label', { for: 'db-sql-input' }, ['SQL DDL / DML', sqlArea]),
      el('div', { className: 'quick-toggles' }, [addPragmaBtn, wrapTxBtn, demoUnsafeBtn])
    ]);

    const gateBanner = el('div', { className: 'notice gate-banner', role: 'status', 'aria-live': 'polite' });
    const summaryStrip = el('div', { className: 'summary-strip', 'aria-label': 'Static analysis metrics' });

    const tabDefs = [
      { id: 'checks', label: 'QA checks' },
      { id: 'python', label: 'Python helper' },
      { id: 'payload', label: 'Metadata JSON' },
      { id: 'envelope', label: 'Envelope' }
    ];
    const tablist = el('div', { className: 'tablist', role: 'tablist', 'aria-label': 'Inspection views' });
    const tabButtons = tabDefs.map((tab, idx) => {
      const btn = el('button', {
        type: 'button',
        role: 'tab',
        id: `db-tab-${tab.id}`,
        className: 'tab-btn',
        'aria-controls': `db-panel-${tab.id}`,
        'aria-selected': String(tab.id === state.activeTab),
        tabindex: tab.id === state.activeTab ? '0' : '-1',
        textContent: tab.label
      });
      btn.addEventListener('click', () => activateTab(tab.id, false));
      btn.addEventListener('keydown', e => {
        if (e.altKey || e.ctrlKey || e.metaKey) return;
        let next = null;
        if (e.key === 'ArrowRight') next = (idx + 1) % tabDefs.length;
        else if (e.key === 'ArrowLeft') next = (idx - 1 + tabDefs.length) % tabDefs.length;
        else if (e.key === 'Home') next = 0;
        else if (e.key === 'End') next = tabDefs.length - 1;
        if (next === null) return;
        e.preventDefault();
        activateTab(tabDefs[next].id, true);
      });
      tablist.append(btn);
      return btn;
    });

    const tabPanel = el('div', {
      id: `db-panel-${state.activeTab}`,
      role: 'tabpanel',
      'aria-labelledby': `db-tab-${state.activeTab}`
    });

    const downloadSqlBtn = el('button', { type: 'button', textContent: 'Download .sql' });
    const copyOutputBtn = el('button', { type: 'button', textContent: 'Copy output' });
    const exportEnvelopeBtn = el('button', { type: 'button', className: 'primary', textContent: 'Export validated JSON' });

    const outputPanel = el('section', { className: 'panel stack', 'aria-labelledby': 'output-heading' }, [
      el('div', { className: 'row row-spread' }, [
        el('h2', { id: 'output-heading', textContent: 'Verification & export' }),
        el('span', { className: 'tag', textContent: SKILL_ID })
      ]),
      gateBanner,
      summaryStrip,
      tablist,
      tabPanel,
      el('div', { className: 'actions' }, [exportEnvelopeBtn, downloadSqlBtn, copyOutputBtn])
    ]);

    root.append(presetsBar, el('div', { className: 'lab-grid' }, [editorPanel, outputPanel]));

    function activateTab(tabId, focusTab) {
      state.activeTab = tabId;
      tabDefs.forEach((def, idx) => {
        const selected = def.id === tabId;
        tabButtons[idx].setAttribute('aria-selected', String(selected));
        tabButtons[idx].setAttribute('tabindex', selected ? '0' : '-1');
        if (selected && focusTab) tabButtons[idx].focus();
      });
      tabPanel.id = `db-panel-${tabId}`;
      tabPanel.setAttribute('aria-labelledby', `db-tab-${tabId}`);
      render();
    }

    function applyPreset(idx) {
      const preset = PRESETS[idx];
      if (!preset) return;
      state.presetIndex = idx;
      state.fileName = preset.fileName;
      state.artifactType = preset.artifactType;
      state.dialect = preset.dialect;
      state.sql = preset.sql;
      fileInput.value = state.fileName;
      typeSelect.value = state.artifactType;
      dialectSelect.value = state.dialect;
      sqlArea.value = state.sql;
      presetButtons.forEach((b, i) => b.setAttribute('aria-pressed', String(i === idx)));
      refreshChecksum();
      render();
      announce(`Loaded ${preset.label} preset.`);
    }

    function refreshChecksum() {
      const seq = (state.checksumSeq += 1);
      computeSha256Hex(state.sql).then(hex => {
        if (seq !== state.checksumSeq) return;
        state.checksum = hex;
        if (state.activeTab === 'payload' || state.activeTab === 'envelope') render();
      });
    }

    function validateContract(envelope) {
      const validator = (typeof Contracts === 'object' && Contracts && typeof Contracts.validate === 'function')
        ? Contracts
        : (typeof window !== 'undefined' && window.Contracts && typeof window.Contracts.validate === 'function'
            ? window.Contracts
            : null);
      return validator ? validator.validate(envelope, bundle) : ['Contract validator unavailable.'];
    }

    function render() {
      const analysis = analyzeSql(state.sql, { dialect: state.dialect });
      const payload = buildMetadataPayload(analysis, {
        fileName: state.fileName,
        artifactType: state.artifactType,
        dialect: state.dialect,
        checksumSha256: state.checksum
      });
      const envelope = buildEnvelope(payload, analysis, bundle.version);
      const schemaErrors = validateContract(envelope);

      gateBanner.className = `notice gate-banner${analysis.passedRequired && !schemaErrors.length ? '' : ' fail'}`;
      gateBanner.textContent = '';
      if (analysis.passedRequired && !schemaErrors.length) {
        gateBanner.append(
          el('strong', { className: 'success', textContent: 'QA_GATE_DATABASE_INTEGRITY ready · ' }),
          document.createTextNode(
            analysis.advisoryWarnings
              ? `All required checks passed (${analysis.advisoryWarnings} advisory note${analysis.advisoryWarnings === 1 ? '' : 's'}).`
              : 'All required and advisory checks passed. Export validated against database.schema.json.'
          )
        );
      } else {
        const failed = analysis.checks.filter(c => c.severity === 'required' && !c.passed);
        gateBanner.append(
          el('strong', { className: 'danger', textContent: 'ERR_DB_001 blocked · ' }),
          document.createTextNode(
            failed.length
              ? `Fix ${failed.length} required check${failed.length === 1 ? '' : 's'}: ${failed.map(c => c.label).join(', ')}.`
              : schemaErrors[0]
          )
        );
      }

      summaryStrip.textContent = '';
      const metrics = [
        ['Tables', String(analysis.tables.length)],
        ['Foreign keys', String(analysis.totalFks)],
        ['Indexes', String(analysis.indexes.length)],
        ['Seed rows', String(analysis.seedRowCount)]
      ];
      metrics.forEach(([label, val]) => {
        summaryStrip.append(el('div', { className: 'metric-tile' }, [
          el('span', { className: 'metric-label', textContent: label }),
          el('span', { className: 'metric-val', textContent: val })
        ]));
      });

      tabPanel.textContent = '';
      if (state.activeTab === 'checks') {
        const list = el('ul', { className: 'check-list' });
        analysis.checks.forEach(check => {
          const statusClass = check.passed ? 'pass' : (check.severity === 'required' ? 'fail' : 'warn');
          const statusLabel = check.passed ? 'pass' : (check.severity === 'required' ? 'fail' : 'warn');
          list.append(el('li', { className: 'check-item' }, [
            el('span', { className: `check-badge ${statusClass}`, textContent: statusLabel }),
            el('div', {}, [
              el('strong', { textContent: check.label }),
              el('div', { className: 'check-detail', textContent: check.detail })
            ])
          ]));
        });
        tabPanel.append(list);
      } else if (state.activeTab === 'python') {
        tabPanel.append(el('pre', { className: 'code-output', textContent: buildPythonHelper(state.fileName, state.dialect) }));
      } else if (state.activeTab === 'payload') {
        tabPanel.append(el('pre', { className: 'code-output', textContent: JSON.stringify(payload, null, 2) }));
      } else {
        tabPanel.append(el('pre', { className: 'code-output', textContent: JSON.stringify(envelope, null, 2) }));
      }

      exportEnvelopeBtn.disabled = !analysis.passedRequired || schemaErrors.length > 0;
    }

    fileInput.addEventListener('input', () => {
      state.fileName = fileInput.value;
      render();
    });
    typeSelect.addEventListener('change', () => {
      state.artifactType = typeSelect.value;
      render();
    });
    dialectSelect.addEventListener('change', () => {
      state.dialect = dialectSelect.value;
      render();
    });
    sqlArea.addEventListener('input', () => {
      state.sql = sqlArea.value;
      refreshChecksum();
      render();
    });

    function getActiveCopySpec() {
      const analysis = analyzeSql(state.sql, { dialect: state.dialect });
      const payload = buildMetadataPayload(analysis, {
        fileName: state.fileName,
        artifactType: state.artifactType,
        dialect: state.dialect,
        checksumSha256: state.checksum
      });
      const envelope = buildEnvelope(payload, analysis, bundle.version);
      if (state.activeTab === 'checks') {
        const lines = analysis.checks.map(check => {
          const tag = check.passed ? 'PASS' : (check.severity === 'required' ? 'FAIL' : 'WARN');
          return `[${tag}] ${check.label}: ${check.detail}`;
        });
        return { label: 'QA checks summary', text: lines.join('\n') };
      }
      if (state.activeTab === 'python') {
        return { label: 'Python helper', text: buildPythonHelper(state.fileName, state.dialect) };
      }
      if (state.activeTab === 'payload') {
        return { label: 'Metadata JSON', text: JSON.stringify(payload, null, 2) };
      }
      return { label: 'Artifact envelope', text: JSON.stringify(envelope, null, 2) };
    }

    downloadSqlBtn.addEventListener('click', () => {
      const outName = normalizeFileName(state.fileName, 'sql').replace(/\.(sqlite|db)$/i, '.sql');
      if (window.Lab && typeof window.Lab.download === 'function') {
        window.Lab.download(outName, state.sql.trim() + '\n', 'application/sql');
        announce(`Downloaded ${outName}.`);
      }
    });

    copyOutputBtn.addEventListener('click', () => {
      const { label, text } = getActiveCopySpec();
      if (window.Lab && typeof window.Lab.copyText === 'function') {
        window.Lab.copyText(text, label);
      } else {
        announce('Clipboard unavailable. Select and copy manually.');
      }
    });

    exportEnvelopeBtn.addEventListener('click', () => {
      const analysis = analyzeSql(state.sql, { dialect: state.dialect });
      const payload = buildMetadataPayload(analysis, {
        fileName: state.fileName,
        artifactType: state.artifactType,
        dialect: state.dialect,
        checksumSha256: state.checksum
      });
      const envelope = buildEnvelope(payload, analysis, bundle.version);
      const errors = validateContract(envelope);
      if (!analysis.passedRequired || errors.length) {
        announce(`Export blocked. ${errors[0] || 'ERR_DB_001: Required checks failed.'}`);
        return;
      }
      if (window.Lab && typeof window.Lab.download === 'function') {
        const exportName = `${payload.artifact_type}.json`;
        window.Lab.download(exportName, JSON.stringify(envelope, null, 2) + '\n', 'application/json');
        announce(`Envelope and payload checked. ${exportName} export ready.`);
      }
    });

    refreshChecksum();
    render();
  }

  if (typeof document !== 'undefined' && typeof document.getElementById === 'function') {
    mount();
  }

  return {
    SKILL_ID,
    QA_GATE_ID,
    FALLBACK_BUNDLE,
    PRESETS,
    stripComments,
    extractTables,
    extractIndexes,
    countSeedRows,
    analyzeSql,
    normalizeFileName,
    buildMetadataPayload,
    buildEnvelope,
    buildPythonHelper
  };
})();

if (typeof module !== 'undefined') module.exports = DatabaseLab;
