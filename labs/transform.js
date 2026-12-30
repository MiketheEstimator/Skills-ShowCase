(() => {
  'use strict';

  const MAX_SAFE_INT = 9007199254740991;
  const INT_RE = /^(?:0|-?[1-9][0-9]*)$/;
  const FLOAT_RE = /^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+|[eE][+-]?[0-9]+|\.[0-9]+[eE][+-]?[0-9]+)$/;
  const SUPPORTED_DELIMITERS = [',', '\t', ';'];

  const SAMPLES = [
    {
      id: 'catalog',
      label: 'Catalog (CSV)',
      fileName: 'catalog.csv',
      delimiter: 'auto',
      inferTypes: true,
      text: [
        'item_id,name,category,unit_price,in_stock,notes',
        '00101,"Widget, Compact",hardware,19.50,true,"Includes ""clip"" fastener"',
        '00102,Sensor Pack,electronics,42.00,false,Pending restock',
        '00103,Cable Kit,accessories,12.75,true,"Length: 2m',
        'Braided jacket"'
      ].join('\n')
    },
    {
      id: 'metrics',
      label: 'Metrics (TSV)',
      fileName: 'metrics.tsv',
      delimiter: 'auto',
      inferTypes: true,
      text: [
        'run_id\tpolicy\tscore\tlatency_ms\tpassed',
        '1\tbaseline\t0.84\t145\ttrue',
        '2\tguarded\t0.91\t162\ttrue',
        '3\tcompact\t0.79\t98\tfalse'
      ].join('\n')
    },
    {
      id: 'jagged',
      label: 'QA failure demo',
      fileName: 'broken.csv',
      delimiter: 'auto',
      inferTypes: true,
      text: [
        'id,label,status',
        '1,Alpha,ready',
        '2,Beta',
        '3,Gamma,ready,extra_column'
      ].join('\n')
    }
  ];

  function stripBom(text) {
    const raw = typeof text === 'string' ? text : String(text ?? '');
    return raw.startsWith('\uFEFF') ? raw.slice(1) : raw;
  }

  function normalizeLineEndings(text) {
    return stripBom(text).replace(/\r\n/g, '\n').replace(/\r/g, '\n');
  }

  function countOutsideQuotes(line, delimiter) {
    let inQuotes = false;
    let count = 0;
    for (let i = 0; i < line.length; i++) {
      const ch = line[i];
      if (ch === '"') {
        if (inQuotes && line[i + 1] === '"') i++;
        else inQuotes = !inQuotes;
      } else if (ch === delimiter && !inQuotes) {
        count++;
      }
    }
    return count;
  }

  function detectDelimiter(text) {
    const normalized = normalizeLineEndings(text);
    const lines = normalized.split('\n').filter(line => line.trim() !== '').slice(0, 5);
    if (!lines.length) return ',';
    let best = ',';
    let bestScore = -1;
    for (const delim of SUPPORTED_DELIMITERS) {
      const counts = lines.map(line => countOutsideQuotes(line, delim));
      const positive = counts.filter(n => n > 0);
      if (!positive.length) continue;
      const first = counts[0];
      const consistent = counts.filter(n => n === first).length;
      const total = positive.reduce((a, b) => a + b, 0);
      const score = consistent * 100 + total;
      if (score > bestScore) {
        bestScore = score;
        best = delim;
      }
    }
    return best;
  }

  function parseDelimited(text, delimiter = ',') {
    const delim = SUPPORTED_DELIMITERS.includes(delimiter) ? delimiter : ',';
    const src = normalizeLineEndings(text);
    const rows = [];
    let row = [];
    let field = '';
    let inQuotes = false;
    let fieldQuoted = false;
    let fieldStart = true;
    let rowHasQuotes = false;
    let line = 1;
    let rowStartLine = 1;

    const pushRow = () => {
      row.push(field);
      const isBlankUnquoted = row.length === 1 && row[0].trim() === '' && !rowHasQuotes;
      if (!isBlankUnquoted) {
        rows.push({ line: rowStartLine, values: row });
      }
      row = [];
      field = '';
      fieldQuoted = false;
      fieldStart = true;
      rowHasQuotes = false;
    };

    for (let i = 0; i < src.length; i++) {
      const ch = src[i];
      if (inQuotes) {
        if (ch === '"') {
          if (src[i + 1] === '"') {
            field += '"';
            i++;
          } else {
            inQuotes = false;
            const next = src[i + 1];
            if (next !== undefined && next !== delim && next !== '\n') {
              throw new Error(`Unexpected character '${next}' after closing quote on line ${line}.`);
            }
          }
        } else {
          field += ch;
          if (ch === '\n') line++;
        }
        continue;
      }

      if (ch === '"') {
        if (!fieldStart) {
          throw new Error(`Unexpected quote inside unquoted field on line ${line}.`);
        }
        inQuotes = true;
        fieldQuoted = true;
        rowHasQuotes = true;
        fieldStart = false;
      } else if (ch === delim) {
        row.push(field);
        field = '';
        fieldQuoted = false;
        fieldStart = true;
      } else if (ch === '\n') {
        pushRow();
        line++;
        rowStartLine = line;
      } else {
        if (fieldQuoted) {
          throw new Error(`Unexpected character '${ch}' after closing quote on line ${line}.`);
        }
        field += ch;
        fieldStart = false;
      }
    }

    if (inQuotes) {
      throw new Error(`Unclosed quote starting on line ${rowStartLine}.`);
    }
    if (field !== '' || row.length > 0 || rowHasQuotes) {
      pushRow();
    }
    return rows;
  }

  function inferValue(raw, inferTypes = true) {
    const value = typeof raw === 'string' ? raw : String(raw ?? '');
    if (!inferTypes) return value;
    const trimmed = value.trim();
    if (trimmed === '') return null;
    if (trimmed === 'true') return true;
    if (trimmed === 'false') return false;
    if (INT_RE.test(trimmed)) {
      const parsed = Number(trimmed);
      if (Number.isSafeInteger(parsed)) return parsed === 0 ? 0 : parsed;
      return value;
    }
    if (FLOAT_RE.test(trimmed)) {
      const parsed = Number(trimmed);
      if (!Number.isFinite(parsed)) return value;
      if (parsed === 0) return 0;
      if (Number.isInteger(parsed) && Math.abs(parsed) <= MAX_SAFE_INT) return parsed;
      return parsed;
    }
    return value;
  }

  function valueKind(val) {
    if (val === null) return 'empty';
    if (typeof val === 'boolean') return 'boolean';
    if (typeof val === 'number') return Number.isInteger(val) ? 'integer' : 'number';
    return 'string';
  }

  function inspectTable(text, options = {}) {
    const normalized = normalizeLineEndings(text);
    const warnings = [];
    if (normalized.includes('\uFFFD')) {
      warnings.push('Replacement character (U+FFFD) detected. Verify UTF-8 source encoding.');
    }
    const requested = options.delimiter || 'auto';
    const delimiter = SUPPORTED_DELIMITERS.includes(requested)
      ? requested
      : detectDelimiter(normalized);
    const inferTypes = options.inferTypes !== false;

    const issues = [];
    let parsedRows;
    try {
      parsedRows = parseDelimited(normalized, delimiter);
    } catch (err) {
      issues.push(err.message || 'Failed to parse delimited input.');
      return {
        valid: false,
        delimiter,
        headers: [],
        rows: [],
        issues,
        warnings,
        uniformRowWidth: false,
        columnSummary: [],
        recordCount: 0
      };
    }

    if (!parsedRows.length) {
      return {
        valid: false,
        delimiter,
        headers: [],
        rows: [],
        issues: ['Input contains no header row or data records.'],
        warnings,
        uniformRowWidth: false,
        columnSummary: [],
        recordCount: 0
      };
    }

    const headers = parsedRows[0].values.map(h => h.trim());
    const dataRows = parsedRows.slice(1);
    const seenLower = new Map();
    headers.forEach((header, idx) => {
      if (!header) {
        issues.push(`Header column ${idx + 1} is empty.`);
        return;
      }
      const key = header.toLowerCase();
      if (seenLower.has(key)) {
        issues.push(`Duplicate header '${header}' collides with '${seenLower.get(key)}'.`);
      } else {
        seenLower.set(key, header);
      }
    });

    let uniformRowWidth = true;
    for (const entry of dataRows) {
      if (entry.values.length !== headers.length) {
        uniformRowWidth = false;
        issues.push(
          `Row on line ${entry.line} has ${entry.values.length} fields; expected ${headers.length}.`
        );
      }
    }

    const columnSummary = headers.map((name, colIdx) => {
      const types = new Set();
      let emptyCount = 0;
      const samples = [];
      for (const entry of dataRows) {
        if (colIdx >= entry.values.length) continue;
        const typed = inferValue(entry.values[colIdx], inferTypes);
        const kind = valueKind(typed);
        if (kind === 'empty' || (typed === '' && !inferTypes)) {
          emptyCount++;
        } else {
          types.add(kind);
          const preview = String(typed);
          if (samples.length < 3 && !samples.includes(preview)) samples.push(preview);
        }
      }
      let inferredType = 'empty';
      if (types.size === 1) inferredType = Array.from(types)[0];
      else if (types.size === 2 && types.has('integer') && types.has('number')) inferredType = 'number';
      else if (types.size > 1) inferredType = 'mixed';
      return { name: name || `column_${colIdx + 1}`, inferredType, emptyCount, samples };
    });

    return {
      valid: issues.length === 0,
      delimiter,
      headers,
      rows: dataRows,
      issues,
      warnings,
      uniformRowWidth,
      columnSummary,
      recordCount: dataRows.length
    };
  }

  function toJsonRecords(table, options = {}) {
    if (!table || !table.valid) return [];
    const inferTypes = options.inferTypes !== false;
    return table.rows.map(entry => {
      const record = {};
      table.headers.forEach((header, idx) => {
        record[header] = inferValue(entry.values[idx], inferTypes);
      });
      return record;
    });
  }

  function quoteField(raw, delimiter) {
    const text = raw === null || raw === undefined ? '' : String(raw);
    if (text.includes(delimiter) || text.includes('"') || text.includes('\n') || text.includes('\r')) {
      return '"' + text.replace(/"/g, '""') + '"';
    }
    return text;
  }

  function serializeDelimited(headers, rows, delimiter = ',') {
    const delim = SUPPORTED_DELIMITERS.includes(delimiter) ? delimiter : ',';
    const lines = [headers.map(cell => quoteField(cell, delim)).join(delim)];
    for (const entry of rows) {
      const vals = Array.isArray(entry) ? entry : entry.values;
      lines.push(vals.map(cell => quoteField(cell, delim)).join(delim));
    }
    return lines.join('\n') + '\n';
  }

  function normalizeFileName(name, ext) {
    const cleaned = String(name || 'export')
      .trim()
      .split(/[/\\]/)
      .pop()
      .replace(/^\.+/, '');
    const stem = cleaned.replace(/\.[^.]+$/, '') || 'export';
    return `${stem}.${ext}`;
  }

  function utf8Bytes(str) {
    const bytes = [];
    for (let i = 0; i < str.length; i++) {
      let code = str.charCodeAt(i);
      if (code >= 0xD800 && code <= 0xDBFF && i + 1 < str.length) {
        const next = str.charCodeAt(i + 1);
        if (next >= 0xDC00 && next <= 0xDFFF) {
          code = 0x10000 + ((code - 0xD800) << 10) + (next - 0xDC00);
          i++;
        }
      }
      if (code <= 0x7F) {
        bytes.push(code);
      } else if (code <= 0x7FF) {
        bytes.push(0xC0 | (code >> 6), 0x80 | (code & 0x3F));
      } else if (code <= 0xFFFF) {
        bytes.push(0xE0 | (code >> 12), 0x80 | ((code >> 6) & 0x3F), 0x80 | (code & 0x3F));
      } else {
        bytes.push(
          0xF0 | (code >> 18),
          0x80 | ((code >> 12) & 0x3F),
          0x80 | ((code >> 6) & 0x3F),
          0x80 | (code & 0x3F)
        );
      }
    }
    return bytes;
  }

  const SHA256_K = [
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2
  ];

  function rotr(value, bits) {
    return (value >>> bits) | (value << (32 - bits));
  }

  function computeSha256Hex(text) {
    const msg = utf8Bytes(typeof text === 'string' ? text : String(text ?? ''));
    const bitLen = msg.length * 8;
    msg.push(0x80);
    while ((msg.length % 64) !== 56) msg.push(0);
    const high = Math.floor(bitLen / 0x100000000);
    const low = bitLen >>> 0;
    for (let i = 3; i >= 0; i--) msg.push((high >>> (i * 8)) & 0xFF);
    for (let i = 3; i >= 0; i--) msg.push((low >>> (i * 8)) & 0xFF);

    const h = [
      0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
      0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19
    ];
    const w = new Array(64);
    for (let offset = 0; offset < msg.length; offset += 64) {
      for (let i = 0; i < 16; i++) {
        w[i] = (
          (msg[offset + i * 4] << 24) |
          (msg[offset + i * 4 + 1] << 16) |
          (msg[offset + i * 4 + 2] << 8) |
          msg[offset + i * 4 + 3]
        ) >>> 0;
      }
      for (let i = 16; i < 64; i++) {
        const s0 = (rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >>> 3)) >>> 0;
        const s1 = (rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >>> 10)) >>> 0;
        w[i] = (w[i - 16] + s0 + w[i - 7] + s1) >>> 0;
      }
      let [a, b, c, d, e, f, g, hh] = h;
      for (let i = 0; i < 64; i++) {
        const s1 = (rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25)) >>> 0;
        const ch = ((e & f) ^ ((~e) & g)) >>> 0;
        const temp1 = (hh + s1 + ch + SHA256_K[i] + w[i]) >>> 0;
        const s0 = (rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22)) >>> 0;
        const maj = ((a & b) ^ (a & c) ^ (b & c)) >>> 0;
        const temp2 = (s0 + maj) >>> 0;
        hh = g;
        g = f;
        f = e;
        e = (d + temp1) >>> 0;
        d = c;
        c = b;
        b = a;
        a = (temp1 + temp2) >>> 0;
      }
      h[0] = (h[0] + a) >>> 0;
      h[1] = (h[1] + b) >>> 0;
      h[2] = (h[2] + c) >>> 0;
      h[3] = (h[3] + d) >>> 0;
      h[4] = (h[4] + e) >>> 0;
      h[5] = (h[5] + f) >>> 0;
      h[6] = (h[6] + g) >>> 0;
      h[7] = (h[7] + hh) >>> 0;
    }
    return h.map(word => word.toString(16).padStart(8, '0')).join('');
  }

  function buildCsvMetadata(table, fileName = 'export.csv') {
    if (!table || !table.valid) return null;
    return {
      artifact_type: 'csv',
      schema_version: '1.0.0',
      file_name: normalizeFileName(fileName, 'csv'),
      mime_type: 'text/csv',
      encoding: 'utf-8',
      delimiter: table.delimiter,
      has_header_row: true,
      column_count: table.headers.length,
      row_count: table.rows.length,
      uniform_row_width: true
    };
  }

  function buildJsonMetadata(records, fileName = 'export.json', checksumHex) {
    const jsonText = JSON.stringify(records, null, 2) + '\n';
    const digest = checksumHex || computeSha256Hex(jsonText);
    return {
      artifact_type: 'json',
      schema_version: '1.0.0',
      file_name: normalizeFileName(fileName, 'json'),
      mime_type: 'application/json',
      record_count: Array.isArray(records) ? records.length : 0,
      strict_contract: true,
      checksum_sha256: digest
    };
  }

  function delimiterLabel(delim) {
    if (delim === '\t') return 'Tab (\\t)';
    if (delim === ';') return 'Semicolon (;)';
    return 'Comma (,)';
  }

  const MAX_FILE_BYTES = 5 * 1024 * 1024;

  function filterTableRows(rows, query, inferTypes = true) {
    const list = Array.isArray(rows) ? rows : [];
    const needle = String(query ?? '').trim().toLowerCase();
    if (!needle) return list;
    return list.filter(entry => {
      const vals = Array.isArray(entry) ? entry : (entry && Array.isArray(entry.values) ? entry.values : []);
      return vals.some(raw => {
        if (String(raw ?? '').toLowerCase().includes(needle)) return true;
        const typed = inferValue(raw, inferTypes);
        return String(typed).toLowerCase().includes(needle);
      });
    });
  }

  const exportedApi = {
    SAMPLES,
    MAX_FILE_BYTES,
    stripBom,
    normalizeLineEndings,
    detectDelimiter,
    parseDelimited,
    inferValue,
    inspectTable,
    filterTableRows,
    toJsonRecords,
    serializeDelimited,
    normalizeFileName,
    computeSha256Hex,
    buildCsvMetadata,
    buildJsonMetadata
  };

  if (typeof document === 'undefined') {
    module.exports = exportedApi;
    return;
  }

  const root = document.getElementById('transform');
  if (!root) return;

  function escapeHtml(value) {
    return String(value)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  root.innerHTML = `
    <div class="row tx-examples" role="group" aria-label="Sample datasets">
      <span class="eyebrow">Samples</span>
      ${SAMPLES.map((s, i) => `<button type="button" data-sample="${i}" aria-pressed="${i === 0}">${escapeHtml(s.label)}</button>`).join('')}
      <button type="button" id="tx-reset" class="quiet">Reset</button>
    </div>
    <div class="lab-grid">
      <section class="panel stack tx-dropzone" id="tx-source-panel" aria-labelledby="tx-input-heading">
        <div class="row tx-head">
          <h2 id="tx-input-heading">Source table</h2>
          <span class="tag" id="tx-delim-badge">Comma (,)</span>
        </div>
        <div class="row tx-file-row">
          <label for="tx-file">Load or drop CSV/TSV file</label>
          <input id="tx-file" type="file" accept=".csv,.tsv,.txt,text/csv,text/tab-separated-values">
        </div>
        <div class="tx-controls">
          <label for="tx-filename">File name
            <input id="tx-filename" type="text" value="catalog.csv" spellcheck="false">
          </label>
          <label for="tx-delimiter">Delimiter
            <select id="tx-delimiter">
              <option value="auto">Auto-detect</option>
              <option value=",">Comma (,)</option>
              <option value="&#9;">Tab (\\t)</option>
              <option value=";">Semicolon (;)</option>
            </select>
          </label>
          <label class="tx-toggle" for="tx-infer">
            <input id="tx-infer" type="checkbox" checked>
            Infer types
          </label>
        </div>
        <div class="tx-input-group">
          <label for="tx-source">Delimited input (RFC 4180 quotes supported)
            <textarea id="tx-source" class="tx-source" spellcheck="false"></textarea>
          </label>
        </div>
        <p id="tx-feedback" role="status" aria-live="polite"></p>
        <ul id="tx-issues" class="tx-issues" hidden></ul>
        <p id="tx-warnings" class="tx-warning" hidden></p>
      </section>

      <section class="panel stack" aria-labelledby="tx-output-heading">
        <div class="row tx-head">
          <h2 id="tx-output-heading">Transformed artifact</h2>
          <span class="tag" id="tx-status-tag">Checking</span>
        </div>
        <div class="tx-metrics" aria-label="Table summary metrics">
          <div class="tx-stat"><span>Columns</span><strong id="tx-cols">0</strong></div>
          <div class="tx-stat"><span>Records</span><strong id="tx-rows">0</strong></div>
          <div class="tx-stat"><span>Row width</span><strong id="tx-width">—</strong></div>
          <div class="tx-stat"><span>JSON bytes</span><strong id="tx-bytes">0</strong></div>
        </div>
        <div class="tx-chips" id="tx-chips" aria-label="Column type summary"></div>
        <div class="tx-tabs" role="tablist" aria-label="Preview mode">
          <button type="button" role="tab" id="tx-tab-table" aria-selected="true" aria-controls="tx-panel-table">Table view</button>
          <button type="button" role="tab" id="tx-tab-code" aria-selected="false" aria-controls="tx-panel-code" tabindex="-1">Output preview</button>
          <button type="button" role="tab" id="tx-tab-contracts" aria-selected="false" aria-controls="tx-panel-contracts" tabindex="-1">Schema contracts</button>
        </div>

        <div id="tx-panel-table" role="tabpanel" aria-labelledby="tx-tab-table">
          <div class="tx-filter-bar">
            <label for="tx-row-filter" class="sr-only">Filter table rows</label>
            <input id="tx-row-filter" type="search" placeholder="Filter rows across all columns (Esc to clear)" autocomplete="off">
            <button type="button" id="tx-row-filter-clear" class="quiet" hidden>Clear</button>
            <span id="tx-row-filter-status" class="tx-filter-status muted" role="status" aria-live="polite"></span>
          </div>
          <div class="tx-table-wrap" tabindex="0" aria-label="Parsed table preview">
            <table id="tx-table"></table>
          </div>
        </div>

        <div id="tx-panel-code" role="tabpanel" aria-labelledby="tx-tab-code" hidden>
          <div class="row tx-format-row" style="margin-bottom:10px">
            <label for="tx-format">Output format</label>
            <select id="tx-format">
              <option value="json">JSON records (.json)</option>
              <option value="csv">Normalized CSV (.csv)</option>
              <option value="tsv">Normalized TSV (.tsv)</option>
            </select>
          </div>
          <pre id="tx-code" class="tx-code" tabindex="0" aria-label="Serialized output preview"></pre>
        </div>

        <div id="tx-panel-contracts" role="tabpanel" aria-labelledby="tx-tab-contracts" hidden>
          <div class="tx-contracts">
            <div class="tx-contract-card">
              <div class="row tx-head"><h3>CSV metadata</h3><span class="tag" id="tx-csv-badge">—</span></div>
              <div class="tx-checksum" id="tx-csv-note"></div>
              <pre id="tx-csv-json" class="tx-code" tabindex="0" aria-label="CSV metadata contract JSON"></pre>
            </div>
            <div class="tx-contract-card">
              <div class="row tx-head"><h3>JSON metadata</h3><span class="tag" id="tx-json-badge">—</span></div>
              <div class="row tx-sha-row">
                <div class="tx-checksum">SHA-256: <code id="tx-sha256">—</code></div>
                <button type="button" id="tx-copy-sha" class="tx-mini-btn" disabled>Copy hash</button>
              </div>
              <pre id="tx-json-meta" class="tx-code" tabindex="0" aria-label="JSON metadata contract JSON"></pre>
            </div>
          </div>
        </div>

        <div class="actions tx-actions">
          <button type="button" id="tx-copy">Copy output</button>
          <button type="button" id="tx-download">Download output</button>
          <button type="button" id="tx-export-csv">Export CSV envelope</button>
          <button type="button" id="tx-export-json" class="primary">Export JSON envelope</button>
        </div>
      </section>
    </div>`;

  const el = id => root.querySelector('#tx-' + id);
  const sampleButtons = Array.from(root.querySelectorAll('[data-sample]'));
  const tabs = [el('tab-table'), el('tab-code'), el('tab-contracts')];
  const panels = [el('panel-table'), el('panel-code'), el('panel-contracts')];
  let activeSample = 0;
  let state = null;

  function validatePayload(payload) {
    if (!payload || typeof Contracts !== 'object' || !Contracts || typeof Contracts.validate !== 'function' || !window.labContracts) {
      return ['Contract validator unavailable.'];
    }
    const skill = window.labContracts.registry.skills.find(
      s => Array.isArray(s.artifact_types) && s.artifact_types.includes(payload.artifact_type)
    );
    if (!skill) return ['Skill missing from lab snapshot.'];
    const envelope = {
      skill_id: skill.skill_id,
      artifact_type: payload.artifact_type,
      payload,
      validation: { qa_gates_checked: [skill.qa_gate_id], status: 'pass' },
      trace: { created_at: new Date().toISOString(), manifest_version: window.labContracts.version }
    };
    return Contracts.validate(envelope, window.labContracts);
  }

  function setActiveTab(index, moveFocus = false) {
    tabs.forEach((tab, i) => {
      const selected = i === index;
      tab.setAttribute('aria-selected', String(selected));
      tab.tabIndex = selected ? 0 : -1;
      panels[i].hidden = !selected;
    });
    if (moveFocus) tabs[index].focus();
  }

  tabs.forEach((tab, index) => {
    tab.addEventListener('click', () => setActiveTab(index));
    tab.addEventListener('keydown', e => {
      if (e.altKey || e.ctrlKey || e.metaKey) return;
      let next = null;
      if (e.key === 'ArrowRight') next = (index + 1) % tabs.length;
      else if (e.key === 'ArrowLeft') next = (index - 1 + tabs.length) % tabs.length;
      else if (e.key === 'Home') next = 0;
      else if (e.key === 'End') next = tabs.length - 1;
      if (next === null) return;
      e.preventDefault();
      setActiveTab(next, true);
    });
  });

  function renderTablePreview(table, inferTypes) {
    const tbl = el('table');
    const query = el('row-filter').value;
    const clearBtn = el('row-filter-clear');
    const statusEl = el('row-filter-status');
    clearBtn.hidden = !query;

    if (!table.headers.length) {
      tbl.innerHTML = '<tbody><tr><td class="muted">No columns detected.</td></tr></tbody>';
      statusEl.textContent = '';
      return;
    }

    const filteredRows = filterTableRows(table.rows, query, inferTypes);
    const hasFilter = query.trim().length > 0;
    if (hasFilter) {
      statusEl.textContent = `${filteredRows.length} of ${table.rows.length} row${table.rows.length === 1 ? '' : 's'}`;
    } else {
      statusEl.textContent = table.rows.length ? `${table.rows.length} row${table.rows.length === 1 ? '' : 's'}` : '';
    }

    const caption = `<caption class="sr-only">Parsed tabular preview (${filteredRows.length} of ${table.rows.length} rows shown)</caption>`;
    const head = '<thead><tr>' + table.headers.map(h => `<th scope="col">${escapeHtml(h || '(empty)')}</th>`).join('') + '</tr></thead>';
    const bodyRows = filteredRows.slice(0, 100).map(entry => {
      const cells = table.headers.map((_, idx) => {
        if (idx >= entry.values.length) return '<td class="danger">(missing)</td>';
        const val = inferValue(entry.values[idx], inferTypes);
        if (val === null) return '<td class="is-null">null</td>';
        if (typeof val === 'boolean') return `<td class="is-bool">${val}</td>`;
        if (typeof val === 'number') return `<td class="is-num">${val}</td>`;
        return `<td>${escapeHtml(val)}</td>`;
      });
      return '<tr>' + cells.join('') + '</tr>';
    }).join('');
    const emptyNotice = table.rows.length === 0
      ? `<tr><td colspan="${table.headers.length}" class="muted">Header-only input (0 data records).</td></tr>`
      : filteredRows.length === 0
        ? `<tr><td colspan="${table.headers.length}" class="muted">No rows match "${escapeHtml(query.trim())}". Press Escape or Clear to show all rows.</td></tr>`
        : '';
    const extraNotice = filteredRows.length > 100
      ? `<tr><td colspan="${table.headers.length}" class="muted">Showing first 100 of ${filteredRows.length} matching rows.</td></tr>`
      : '';
    tbl.innerHTML = caption + head + '<tbody>' + bodyRows + emptyNotice + extraNotice + '</tbody>';
  }

  function currentOutputText() {
    if (!state || !state.table.valid) return { text: '', ext: 'json', mime: 'application/json' };
    const format = el('format').value;
    if (format === 'csv') {
      return {
        text: serializeDelimited(state.table.headers, state.table.rows, ','),
        ext: 'csv',
        mime: 'text/csv;charset=utf-8'
      };
    }
    if (format === 'tsv') {
      return {
        text: serializeDelimited(state.table.headers, state.table.rows, '\t'),
        ext: 'tsv',
        mime: 'text/tab-separated-values;charset=utf-8'
      };
    }
    return { text: state.jsonText, ext: 'json', mime: 'application/json' };
  }

  function render() {
    const raw = el('source').value;
    const fileName = el('filename').value.trim() || 'export.csv';
    const delimiter = el('delimiter').value;
    const inferTypes = el('infer').checked;
    const table = inspectTable(raw, { delimiter, inferTypes });
    const records = toJsonRecords(table, { inferTypes });
    const jsonText = table.valid ? JSON.stringify(records, null, 2) + '\n' : '';
    const checksum = table.valid ? computeSha256Hex(jsonText) : '';
    const csvMeta = buildCsvMetadata(table, fileName);
    const jsonMeta = table.valid ? buildJsonMetadata(records, fileName, checksum) : null;
    const byteLen = table.valid ? utf8Bytes(jsonText).length : 0;

    state = { table, records, jsonText, checksum, csvMeta, jsonMeta, fileName };

    el('delim-badge').textContent = delimiterLabel(table.delimiter);
    el('source').setAttribute('aria-invalid', String(!table.valid));
    el('cols').textContent = String(table.headers.length);
    el('rows').textContent = String(table.rows.length);
    el('width').textContent = table.headers.length
      ? (table.uniformRowWidth ? 'Uniform' : 'Jagged')
      : '—';
    el('width').className = table.headers.length ? (table.uniformRowWidth ? 'success' : 'danger') : '';
    el('bytes').textContent = String(byteLen);

    el('status-tag').textContent = table.valid ? 'Contract ready' : 'Blocked';
    el('status-tag').className = 'tag ' + (table.valid ? 'success' : 'danger');
    el('feedback').className = table.valid ? 'success' : 'danger';
    el('feedback').textContent = table.valid
      ? `Parsed ${table.rows.length} record(s) across ${table.headers.length} column(s) with uniform row width.`
      : `Blocked (${table.issues.length} issue${table.issues.length === 1 ? '' : 's'}). Fix the source table to unlock exports.`;

    el('issues').hidden = table.issues.length === 0;
    el('issues').innerHTML = table.issues.map(msg => `<li>${escapeHtml(msg)}</li>`).join('');
    el('warnings').hidden = table.warnings.length === 0;
    el('warnings').textContent = table.warnings.join(' ');

    el('chips').innerHTML = table.columnSummary.map(col =>
      `<span class="tx-chip">${escapeHtml(col.name)}: <b>${col.inferredType}</b>${col.emptyCount ? ` (${col.emptyCount} empty)` : ''}</span>`
    ).join('');

    renderTablePreview(table, inferTypes);

    const out = currentOutputText();
    el('code').textContent = table.valid ? out.text : '// Fix structural issues above to preview serialized output.';

    const csvErrors = csvMeta ? validatePayload(csvMeta) : ['Blocked'];
    const jsonErrors = jsonMeta ? validatePayload(jsonMeta) : ['Blocked'];
    el('csv-badge').textContent = csvMeta && !csvErrors.length ? 'pass' : 'fail';
    el('csv-badge').className = 'tag ' + (csvMeta && !csvErrors.length ? 'success' : 'danger');
    el('json-badge').textContent = jsonMeta && !jsonErrors.length ? 'pass' : 'fail';
    el('json-badge').className = 'tag ' + (jsonMeta && !jsonErrors.length ? 'success' : 'danger');

    const normalizedCsvName = normalizeFileName(fileName, 'csv');
    el('csv-note').textContent = fileName.toLowerCase().endsWith('.csv')
      ? `Matches csv.schema.json (${normalizedCsvName}).`
      : `Contract file_name normalized to ${normalizedCsvName} to satisfy csv.schema.json.`;
    el('csv-json').textContent = csvMeta ? JSON.stringify(csvMeta, null, 2) : '// Blocked until source table is valid.';
    el('sha256').textContent = checksum || '—';
    el('json-meta').textContent = jsonMeta ? JSON.stringify(jsonMeta, null, 2) : '// Blocked until source table is valid.';

    const disabled = !table.valid;
    el('copy').disabled = disabled;
    el('copy-sha').disabled = disabled || !checksum;
    el('download').disabled = disabled;
    el('export-csv').disabled = disabled || csvErrors.length > 0;
    el('export-json').disabled = disabled || jsonErrors.length > 0;
  }

  function loadLocalFile(file) {
    if (!file) return;
    if (file.size > MAX_FILE_BYTES) {
      window.Lab.message(`File exceeds ${Math.round(MAX_FILE_BYTES / (1024 * 1024))} MB browser preview limit.`);
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      el('filename').value = file.name;
      el('delimiter').value = 'auto';
      el('source').value = String(reader.result || '');
      el('row-filter').value = '';
      sampleButtons.forEach(btn => btn.setAttribute('aria-pressed', 'false'));
      render();
      window.Lab.message(`Loaded ${file.name}.`);
    };
    reader.onerror = () => window.Lab.message('Could not read the selected file.');
    reader.readAsText(file, 'utf-8');
  }

  function loadSample(index) {
    const sample = SAMPLES[index] || SAMPLES[0];
    activeSample = index;
    sampleButtons.forEach((btn, i) => btn.setAttribute('aria-pressed', String(i === index)));
    el('filename').value = sample.fileName;
    el('delimiter').value = sample.delimiter;
    el('infer').checked = sample.inferTypes;
    el('source').value = sample.text;
    el('format').value = 'json';
    el('row-filter').value = '';
    render();
  }

  sampleButtons.forEach((btn, i) => btn.addEventListener('click', () => loadSample(i)));
  el('reset').addEventListener('click', () => {
    loadSample(0);
    setActiveTab(0);
    window.Lab.message('Sample reset to catalog dataset.');
  });
  for (const id of ['source', 'filename', 'delimiter', 'infer', 'format']) {
    const evt = id === 'source' || id === 'filename' ? 'input' : 'change';
    el(id).addEventListener(evt, () => {
      if (id === 'source') {
        sampleButtons.forEach(btn => btn.setAttribute('aria-pressed', 'false'));
      }
      render();
    });
  }
  el('row-filter').addEventListener('input', () => {
    if (state) renderTablePreview(state.table, el('infer').checked);
  });
  el('row-filter').addEventListener('keydown', e => {
    if (e.key === 'Escape' && el('row-filter').value) {
      e.preventDefault();
      el('row-filter').value = '';
      if (state) renderTablePreview(state.table, el('infer').checked);
    }
  });
  el('row-filter-clear').addEventListener('click', () => {
    el('row-filter').value = '';
    if (state) renderTablePreview(state.table, el('infer').checked);
    el('row-filter').focus();
  });
  el('file').addEventListener('change', e => {
    const file = e.target.files && e.target.files[0];
    loadLocalFile(file);
  });

  const dropzone = el('source-panel');
  if (dropzone) {
    dropzone.addEventListener('dragover', e => {
      e.preventDefault();
      dropzone.classList.add('is-dragover');
    });
    dropzone.addEventListener('dragleave', e => {
      if (!dropzone.contains(e.relatedTarget)) dropzone.classList.remove('is-dragover');
    });
    dropzone.addEventListener('drop', e => {
      e.preventDefault();
      dropzone.classList.remove('is-dragover');
      const file = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
      loadLocalFile(file);
    });
  }

  el('copy').addEventListener('click', () => {
    const out = currentOutputText();
    if (out.text) window.Lab.copyText(out.text, out.ext.toUpperCase() + ' output');
  });
  el('copy-sha').addEventListener('click', () => {
    if (state && state.checksum) window.Lab.copyText(state.checksum, 'SHA-256 digest');
  });
  el('download').addEventListener('click', () => {
    const out = currentOutputText();
    if (!out.text) return;
    const downloadName = normalizeFileName(state.fileName, out.ext);
    window.Lab.download(downloadName, out.text, out.mime);
    window.Lab.message(`Downloaded ${downloadName}.`);
  });
  el('export-csv').addEventListener('click', () => {
    if (state && state.csvMeta) window.Lab.exportArtifact(state.csvMeta);
  });
  el('export-json').addEventListener('click', () => {
    if (state && state.jsonMeta) window.Lab.exportArtifact(state.jsonMeta);
  });

  loadSample(activeSample);
})();
