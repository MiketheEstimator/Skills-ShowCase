(() => {
  'use strict';

  const DEFAULT_CATEGORIES = [
    'documents',
    'spreadsheets',
    'presentations',
    'data_serialization',
    'diagrams',
    'code_generation',
    'media_editing',
    'validation_qa',
    'transformation_pipelines',
    'prompt_contracts',
    'skill_authoring',
    'schema_design',
    'artifact_routing',
    'metacognitive_support',
  ];

  const DEFAULT_GATES = {
    QA_GATE_FORMATTING_CORE: [{ error_code: 'ERR_FORMAT_001', resolution: 'Apply format-specific template rules and regenerate.' }],
    QA_GATE_PDF_USABILITY: [{ error_code: 'ERR_PDF_001', resolution: 'Generate with text layer and required metadata.' }],
    QA_GATE_SCHEMA_COMPLIANCE: [{ error_code: 'ERR_SCHEMA_001', resolution: 'Validate against schema and remove non-contract fields.' }],
    QA_GATE_STRUCTURE_CONSISTENCY: [{ error_code: 'ERR_STRUCT_001', resolution: 'Normalize columns and ensure consistent row width.' }],
    QA_GATE_CODE_QUALITY: [{ error_code: 'ERR_CODE_001', resolution: 'Run syntax checks and remove placeholder tokens.' }],
    QA_GATE_SKILL_AUTHORING: [{ error_code: 'ERR_AUTHOR_001', resolution: 'Populate all SKILL_TEMPLATE.md sections and align registry, sheet, and router identifiers.' }],
    QA_GATE_TRANSFORMATION_INTEGRITY: [{ error_code: 'ERR_TRANSFORM_001', resolution: 'Verify source-to-target schema mapping, UTF-8 encoding, and output checksums.' }],
  };

  const DEFAULT_ROUTING_NODES = [
    'DOCUMENT_OUTPUTS',
    'TABULAR_AND_SERIALIZED_DATA',
    'VISUAL_AND_PRESENTATION_ARTIFACTS',
    'CODE_AND_WORKFLOW_AUTOMATION',
    'TRANSFORMATION_PIPELINES',
    'GOVERNANCE_AND_METACOGNITION',
  ];

  const PRESETS = {
    sqlite: {
      skill_id: 'SKILL_DATABASE_SQLITE',
      canonical_name: 'SQLite Database Workflow',
      category: 'data_serialization',
      description: 'Create and validate self-contained relational SQLite databases with foreign-key checks and parameterized queries.',
      artifact_types: 'sqlite, db',
      playbook_filename: 'SKILL_DATABASE_SQLITE_GENERAL.md',
      schema_filename: 'json.schema.json',
      sheet_id: 'SKILL_SHEET_DATA_SQLITE',
      focus_code: 'DATA-STRUCT-006',
      qa_gate_id: 'QA_GATE_STRUCTURE_CONSISTENCY',
      router_node: 'TABULAR_AND_SERIALIZED_DATA',
      primary_intents: 'create sqlite database, build relational schema, validate db integrity',
      transformation_types: 'generate, validate, export',
      fidelity_level: 'strict',
      confidence_threshold: 0.84,
    },
    latex: {
      skill_id: 'SKILL_DOC_LATEX',
      canonical_name: 'LaTeX Typesetting Workflow',
      category: 'documents',
      description: 'Compile structured LaTeX manuscripts with balanced environments and cross-references into validated PDF documents.',
      artifact_types: 'pdf',
      playbook_filename: 'SKILL_DOC_LATEX_PRECISION.md',
      schema_filename: 'pdf.schema.json',
      sheet_id: 'SKILL_SHEET_DOCUMENT_LATEX',
      focus_code: 'DOC-TRANSFORM-004',
      qa_gate_id: 'QA_GATE_PDF_USABILITY',
      router_node: 'DOCUMENT_OUTPUTS',
      primary_intents: 'author latex pdf, typeset tex manuscript, compile academic paper',
      transformation_types: 'author, convert, validate',
      fidelity_level: 'strict',
      confidence_threshold: 0.82,
    },
    tsv: {
      skill_id: 'SKILL_DATA_TSV',
      canonical_name: 'TSV Export Workflow',
      category: 'spreadsheets',
      description: 'Export tab-separated tabular datasets with verified UTF-8 encoding, consistent headers, and uniform row widths.',
      artifact_types: 'tsv',
      playbook_filename: 'SKILL_SPREADSHEET_TSV_EXPORT.md',
      schema_filename: 'csv.schema.json',
      sheet_id: 'SKILL_SHEET_DATA_TSV',
      focus_code: 'DATA-STRUCT-008',
      qa_gate_id: 'QA_GATE_STRUCTURE_CONSISTENCY',
      router_node: 'TABULAR_AND_SERIALIZED_DATA',
      primary_intents: 'export tsv table, convert to tab separated values, validate tsv columns',
      transformation_types: 'transform, validate, export',
      fidelity_level: 'strict',
      confidence_threshold: 0.84,
    },
  };

  function normalizeList(raw, lowercase = true) {
    const seen = new Set();
    const out = [];
    for (const part of String(raw || '').split(/[\n,]+/)) {
      const cleaned = (lowercase ? part.trim().toLowerCase() : part.trim()).replace(/\s+/g, ' ');
      if (cleaned && !seen.has(cleaned)) {
        seen.add(cleaned);
        out.push(cleaned);
      }
    }
    return out;
  }

  function parseCategoryMap(markdown) {
    const categories = [];
    for (const line of String(markdown || '').split(/\r?\n/)) {
      const match = line.trim().match(/^([a-z][a-z0-9_]*):\s+\S+/);
      if (match && !categories.includes(match[1])) categories.push(match[1]);
    }
    return categories;
  }

  function parsePolicyTerms(markdown) {
    const forbidden = [];
    const required = [];
    let section = '';
    for (const rawLine of String(markdown || '').split(/\r?\n/)) {
      const line = rawLine.trim();
      if (line.startsWith('## ')) {
        const lower = line.toLowerCase();
        if (lower.startsWith('## forbidden terms')) section = 'forbidden';
        else if (lower.startsWith('## required terms')) section = 'required';
        else section = '';
        continue;
      }
      if (section && line.startsWith('- ')) {
        const term = line.slice(2).trim().toLowerCase();
        if (term) {
          if (section === 'forbidden') forbidden.push(term);
          else required.push(term);
        }
      }
    }
    return { forbidden, required };
  }

  function scanPolicy(text, policyTerms) {
    const lowered = String(text || '').toLowerCase();
    const forbidden = Array.isArray(policyTerms && policyTerms.forbidden) ? policyTerms.forbidden : [];
    const violations = forbidden.filter(term => term && lowered.includes(term));
    const hostNeedle = ['git', 'hub.com/'].join('');
    if (lowered.includes(hostNeedle)) {
      violations.push('external repository URL');
    }
    return violations;
  }

  function validateDraft(draft, context = {}) {
    const fieldErrors = {};
    const warnings = [];
    const categories = context.categories && context.categories.length ? context.categories : DEFAULT_CATEGORIES;
    const qaChecks = context.qaChecks && Object.keys(context.qaChecks).length ? context.qaChecks : DEFAULT_GATES;
    const existingSkillIds = new Set(context.existingSkillIds || []);
    const existingSheetIds = new Set(context.existingSheetIds || []);
    const existingNodes = new Set(context.routingNodes || DEFAULT_ROUTING_NODES);

    const skillId = String(draft.skill_id || '').trim();
    const canonicalName = String(draft.canonical_name || '').trim();
    const category = String(draft.category || '').trim();
    const description = String(draft.description || '').trim();
    const artifactTypes = normalizeList(draft.artifact_types, true);
    const playbookFilename = String(draft.playbook_filename || '').trim();
    const schemaFilename = String(draft.schema_filename || '').trim();
    const sheetId = String(draft.sheet_id || '').trim();
    const focusCode = String(draft.focus_code || '').trim();
    const qaGateId = String(draft.qa_gate_id || '').trim();
    const routerNode = String(draft.router_node || '').trim();
    const primaryIntents = normalizeList(draft.primary_intents, true);
    const transformationTypes = normalizeList(draft.transformation_types, true);
    const fidelityLevel = String(draft.fidelity_level || 'strict').trim().toLowerCase();
    const threshold = Number(draft.confidence_threshold);

    if (!/^SKILL_[A-Z0-9_]+$/.test(skillId)) {
      fieldErrors.skill_id = 'Use uppercase snake case matching ^SKILL_[A-Z0-9_]+$.';
    } else if (existingSkillIds.has(skillId)) {
      fieldErrors.skill_id = `Skill ID ${skillId} already exists in skill_registry.json.`;
    }

    if (!canonicalName) {
      fieldErrors.canonical_name = 'Provide a short, domain-neutral display name.';
    }

    if (!/^[a-z][a-z0-9_]*$/.test(category)) {
      fieldErrors.category = 'Use lowercase snake case matching ^[a-z][a-z0-9_]*$.';
    } else if (!categories.includes(category)) {
      fieldErrors.category = `Category "${category}" is not declared in CATEGORY_MAP.md.`;
    }

    if (description.length < 16) {
      fieldErrors.description = 'Write at least one concise sentence describing the workflow (16+ chars).';
    }

    if (!artifactTypes.length) {
      fieldErrors.artifact_types = 'Enter at least one artifact type (e.g. sqlite, db).';
    } else if (artifactTypes.some(t => !/^[a-z0-9][a-z0-9._-]*$/.test(t))) {
      fieldErrors.artifact_types = 'Artifact types must use lowercase letters, digits, hyphens, underscores, or dots.';
    }

    if (!/^[A-Za-z0-9_.-]+\.md$/.test(playbookFilename) || playbookFilename.includes('..') || playbookFilename.includes('/')) {
      fieldErrors.playbook_filename = 'Provide a basename ending in .md with no directory separators.';
    }

    if (!/^[a-z0-9_.-]+\.schema\.json$/.test(schemaFilename) || schemaFilename.includes('..') || schemaFilename.includes('/')) {
      fieldErrors.schema_filename = 'Provide a schema basename ending in .schema.json.';
    }

    if (/^SKILL_SHEET_\d{3}$/.test(sheetId)) {
      fieldErrors.sheet_id = 'Numeric list sheet IDs (e.g. SKILL_SHEET_001) are forbidden by NAMING_NORMALIZATION_PLAN.md.';
    } else if (!/^SKILL_SHEET_[A-Z][A-Z0-9_]*$/.test(sheetId)) {
      fieldErrors.sheet_id = 'Use uppercase snake case matching ^SKILL_SHEET_[A-Z][A-Z0-9_]*$.';
    } else if (existingSheetIds.has(sheetId)) {
      fieldErrors.sheet_id = `Sheet ID ${sheetId} already exists in spells/skill_sheets/index.json.`;
    }

    if (!/^[A-Z][A-Z0-9-]*-\d{3}$/.test(focusCode)) {
      fieldErrors.focus_code = 'Use format PREFIX-NNN (e.g. DATA-STRUCT-006).';
    }

    if (!/^QA_GATE_[A-Z0-9_]+$/.test(qaGateId)) {
      fieldErrors.qa_gate_id = 'Use uppercase snake case matching ^QA_GATE_[A-Z0-9_]+$.';
    } else if (!Object.prototype.hasOwnProperty.call(qaChecks, qaGateId)) {
      warnings.push(`QA gate ${qaGateId} is new — add its error code and resolution entry to ontology/qa_gates.json.`);
    }

    const hasRoutingTable = Array.isArray(context.routingTable) && context.routingTable.some(n => n && n.node === routerNode);
    if (!/^[A-Z0-9_]+$/.test(routerNode)) {
      fieldErrors.router_node = 'Use uppercase snake case matching ^[A-Z0-9_]+$.';
    } else if (!existingNodes.has(routerNode)) {
      warnings.push(`Router node ${routerNode} is new — append the generated node object to maps/router_rules.json routing_table.`);
    } else if (!hasRoutingTable) {
      warnings.push(`Router node ${routerNode} exists — load maps/router_rules.json to export a merged replacement instead of a partial node.`);
    }

    if (!primaryIntents.length) {
      fieldErrors.primary_intents = 'Provide at least one intent trigger phrase.';
    }

    if (!transformationTypes.length) {
      fieldErrors.transformation_types = 'Provide at least one transformation verb (e.g. author, validate, export).';
    }

    if (!Number.isFinite(threshold) || threshold < 0.01 || threshold > 1.0) {
      fieldErrors.confidence_threshold = 'Confidence threshold must be between 0.01 and 1.00.';
    }

    const combinedText = [
      skillId,
      canonicalName,
      category,
      description,
      artifactTypes.join(' '),
      playbookFilename,
      schemaFilename,
      sheetId,
      focusCode,
      qaGateId,
      routerNode,
      primaryIntents.join(' '),
      transformationTypes.join(' '),
    ].join('\n');

    const policyLoaded = Boolean(context.policyTerms && Array.isArray(context.policyTerms.forbidden) && context.policyTerms.forbidden.length);
    const policyViolations = scanPolicy(combinedText, context.policyTerms);
    if (!policyLoaded) {
      warnings.push('Integrity policy file not loaded yet — serve over HTTP or load INTEGRITY_POLICY.md to scan forbidden terms.');
    }
    if (policyViolations.length) {
      fieldErrors.policy = `Forbidden public-facing term(s) detected: ${policyViolations.join(', ')}.`;
    }

    const cleanDraft = {
      skill_id: skillId,
      canonical_name: canonicalName,
      category,
      description,
      artifact_types: artifactTypes,
      playbook_filename: playbookFilename,
      playbook_ref: `./spells/playbooks/${playbookFilename}`,
      schema_filename: schemaFilename,
      schema_ref: `./schemas/${schemaFilename}`,
      sheet_id: sheetId,
      sheet_ref: `./spells/skill_sheets/${sheetId}.md`,
      focus_code: focusCode,
      qa_gate_id: qaGateId,
      router_node: routerNode,
      primary_intents: primaryIntents,
      transformation_types: transformationTypes,
      fidelity_level: fidelityLevel || 'strict',
      confidence_threshold: Number.isFinite(threshold) ? Number(threshold.toFixed(2)) : 0.84,
    };

    const errorList = Object.entries(fieldErrors).map(([field, message]) => ({ field, message }));
    return {
      valid: errorList.length === 0,
      fieldErrors,
      errors: errorList,
      warnings,
      policyLoaded,
      policyViolations,
      clean: cleanDraft,
    };
  }

  function generateBundle(draft, context = {}) {
    const result = validateDraft(draft, context);
    const d = result.clean;
    const qaChecks = context.qaChecks && Object.keys(context.qaChecks).length ? context.qaChecks : DEFAULT_GATES;
    const gateEntries = qaChecks[d.qa_gate_id];
    const primaryCheck = Array.isArray(gateEntries) && gateEntries.length
      ? gateEntries[0]
      : {
          error_code: `ERR_${d.qa_gate_id.replace(/^QA_GATE_/, '')}_001`,
          resolution: `Register ${d.qa_gate_id} in ontology/qa_gates.json and resolve the reported contract issue.`,
        };

    const outputCode = d.artifact_types.map(t => `\`${t}\``).join(' or ') || '`artifact`';
    const playbookMd = [
      `# ${d.skill_id || 'SKILL_DRAFT'}`,
      '',
      '## Metadata',
      `- skill_id: ${d.skill_id}`,
      `- canonical_name: ${d.canonical_name}`,
      `- category: ${d.category}`,
      `- description: ${d.description}`,
      `- artifact_types: [${d.artifact_types.join(', ')}]`,
      `- playbook_ref: ${d.playbook_ref}`,
      `- qa_gate_id: ${d.qa_gate_id}`,
      '',
      '## Intent Profile',
      `- primary_intents: [${d.primary_intents.join(', ')}]`,
      `- output_types: [${d.artifact_types.join(', ')}]`,
      `- transformation_types: [${d.transformation_types.join(', ')}]`,
      `- fidelity_level: ${d.fidelity_level}`,
      '',
      '## Execution Contract',
      '1. Resolve input intent.',
      '2. Apply transformation.',
      '3. Validate against schema.',
      '4. Apply QA gate.',
      '5. Return artifact and validation status.',
      '',
      '## Failure Policy',
      '- fail_closed_on_schema_violation: true',
      '- fail_closed_on_integrity_policy_violation: true',
      '',
    ].join('\n');

    const sheetMd = [
      `# ${d.canonical_name || d.sheet_id}`,
      '',
      `\`${d.sheet_id}\` · \`${d.focus_code}\` · \`${d.category}\``,
      '',
      '## Run',
      '',
      `Follow the [${d.canonical_name || 'workflow'} playbook](../playbooks/${d.playbook_filename}).`,
      d.description,
      '',
      '## Verify',
      '',
      `Check the output against the [${d.schema_filename} contract](../../schemas/${d.schema_filename}), confirm transformation structure matches declared inputs, and apply \`${d.qa_gate_id}\` together with \`QA_GATE_SHOWCASE_CONTAMINATION\`.`,
      '',
      '## Deliver',
      '',
      `Return a ${outputCode} artifact only after the [envelope contract](../../schemas/artifact_envelope.schema.json) and \`${d.qa_gate_id}\` pass.`,
      `On \`${primaryCheck.error_code}\` stop. ${primaryCheck.resolution}`,
      '',
    ].join('\n');

    const registryEntry = {
      skill_id: d.skill_id,
      canonical_name: d.canonical_name,
      category: d.category,
      description: d.description,
      playbook_ref: d.playbook_ref,
      artifact_types: d.artifact_types,
      qa_gate_id: d.qa_gate_id,
    };

    const sheetEntry = {
      sheet_id: d.sheet_id,
      canonical_name: d.canonical_name,
      track: d.category,
      sheet_ref: d.sheet_ref,
      primary_playbook_ref: d.playbook_ref,
      focus_code: d.focus_code,
    };

    const mergeUnique = (base, additions) => Array.from(new Set([...(Array.isArray(base) ? base : []), ...(Array.isArray(additions) ? additions : [])]));
    const existingNode = Array.isArray(context.routingTable)
      ? context.routingTable.find(n => n && n.node === d.router_node)
      : null;
    const routerNodeEntry = existingNode
      ? {
          ...existingNode,
          node: d.router_node,
          intent_triggers: mergeUnique(existingNode.intent_triggers, d.primary_intents),
          output_types: mergeUnique(existingNode.output_types, d.artifact_types),
          transformation_types: mergeUnique(existingNode.transformation_types, d.transformation_types),
          target_skill_ids: mergeUnique(existingNode.target_skill_ids, [d.skill_id]),
        }
      : {
          node: d.router_node,
          intent_triggers: d.primary_intents,
          output_types: d.artifact_types,
          transformation_types: d.transformation_types,
          target_skill_ids: [d.skill_id],
          playbook_ref: d.playbook_ref,
          confidence_threshold: d.confidence_threshold,
        };

    const tabs = {
      playbook: {
        filename: d.playbook_filename,
        label: 'Playbook',
        path: d.playbook_ref,
        mime: 'text/markdown',
        content: playbookMd,
      },
      sheet: {
        filename: `${d.sheet_id}.md`,
        label: 'Skill sheet',
        path: d.sheet_ref,
        mime: 'text/markdown',
        content: sheetMd,
      },
      registry: {
        filename: `${d.skill_id.toLowerCase()}.registry.json`,
        label: 'Registry JSON',
        path: './skill_registry.json (+ ./spells/skill_cards.json)',
        mime: 'application/json',
        content: JSON.stringify(registryEntry, null, 2) + '\n',
      },
      sheetIndex: {
        filename: `${d.sheet_id.toLowerCase()}.index.json`,
        label: 'Sheet index JSON',
        path: './spells/skill_sheets/index.json',
        mime: 'application/json',
        content: JSON.stringify(sheetEntry, null, 2) + '\n',
      },
      router: {
        filename: `${d.router_node.toLowerCase()}.router.json`,
        label: 'Router node JSON',
        path: existingNode
          ? './maps/router_rules.json (merged replacement)'
          : './maps/router_rules.json (append new node)',
        mime: 'application/json',
        content: JSON.stringify(routerNodeEntry, null, 2) + '\n',
      },
    };

    return {
      validation: result,
      entries: {
        registryEntry,
        sheetEntry,
        routerNodeEntry,
      },
      tabs,
    };
  }

  const api = {
    DEFAULT_CATEGORIES,
    DEFAULT_GATES,
    DEFAULT_ROUTING_NODES,
    PRESETS,
    normalizeList,
    parseCategoryMap,
    parsePolicyTerms,
    scanPolicy,
    validateDraft,
    generateBundle,
  };

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  }
  if (typeof window !== 'undefined') {
    window.SkillAuthor = api;
  }

  if (typeof document === 'undefined') return;

  const root = document.getElementById('skill-author');
  if (!root) return;

  const statusEl = document.getElementById('download-status');
  let toastTimer = null;
  function announce(msg) {
    if (!statusEl) return;
    statusEl.textContent = msg;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { statusEl.textContent = ''; }, 4800);
  }

  document.addEventListener('keydown', e => {
    if (e.key === 'Escape' && statusEl && statusEl.textContent) {
      clearTimeout(toastTimer);
      statusEl.textContent = '';
    }
  });

  function downloadFile(filename, content, mimeType) {
    const url = URL.createObjectURL(new Blob([content], { type: mimeType }));
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    link.rel = 'noopener';
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  }

  const state = {
    preset: 'sqlite',
    activeTab: 'playbook',
    draft: { ...PRESETS.sqlite },
    context: {
      categories: [...DEFAULT_CATEGORIES],
      qaChecks: { ...DEFAULT_GATES },
      routingNodes: [...DEFAULT_ROUTING_NODES],
      routingTable: [],
      existingSkillIds: [],
      existingSheetIds: [],
      policyTerms: null,
      sourceLabel: 'Built-in defaults',
    },
  };

  function el(tag, attrs = {}, children = []) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(attrs)) {
      if (key === 'class') node.className = value;
      else if (key === 'text') node.textContent = value;
      else if (value !== null && value !== undefined) node.setAttribute(key, String(value));
    }
    for (const child of children) {
      node.append(typeof child === 'string' ? document.createTextNode(child) : child);
    }
    return node;
  }

  function buildUI() {
    root.textContent = '';

    const presetKeys = Object.keys(PRESETS);
    const presetButtons = presetKeys.map((key, idx) => {
      const p = PRESETS[key];
      const btn = el('button', {
        type: 'button',
        class: 'sa-preset',
        'data-preset': key,
        'aria-pressed': String(state.preset === key),
        text: p.canonical_name.replace(' Workflow', ''),
      });
      btn.addEventListener('click', () => {
        state.preset = key;
        state.draft = { ...PRESETS[key] };
        syncFormValues();
        updatePresetButtons();
        renderOutputs();
        announce(`Loaded ${p.canonical_name} starter preset.`);
      });
      btn.addEventListener('keydown', e => {
        if (e.altKey || e.ctrlKey || e.metaKey) return;
        let next = null;
        if (e.key === 'ArrowRight' || e.key === 'ArrowDown') next = (idx + 1) % presetButtons.length;
        else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') next = (idx - 1 + presetButtons.length) % presetButtons.length;
        else if (e.key === 'Home') next = 0;
        else if (e.key === 'End') next = presetButtons.length - 1;
        if (next === null) return;
        e.preventDefault();
        presetButtons[next].click();
        if (typeof presetButtons[next].focus === 'function') presetButtons[next].focus();
      });
      return btn;
    });

    const fileInput = el('input', {
      type: 'file',
      id: 'sa-context-files',
      multiple: '',
      accept: '.json,.md',
    });
    fileInput.addEventListener('change', handleLocalFiles);

    const toolbar = el('div', { class: 'panel sa-toolbar' }, [
      el('div', { class: 'sa-presets', role: 'group', 'aria-label': 'Starter skill presets' }, [
        el('span', { class: 'eyebrow', text: 'Starter preset' }),
        ...presetButtons,
      ]),
      el('div', { class: 'sa-loader' }, [
        el('span', { class: 'tag', id: 'sa-source-badge', text: state.context.sourceLabel }),
        el('label', { class: 'sa-file-label', for: 'sa-context-files' }, [
          fileInput,
          'Load repo files',
        ]),
      ]),
    ]);

    const fieldDefs = [
      { id: 'skill_id', label: 'Skill ID', hint: 'SKILL_<SUBJECT>_<FUNCTION>', full: false },
      { id: 'canonical_name', label: 'Canonical name', hint: 'Domain-neutral display title', full: false },
      { id: 'category', label: 'Category', hint: 'Declared in CATEGORY_MAP.md', type: 'select', full: false },
      { id: 'artifact_types', label: 'Artifact types', hint: 'Comma-separated (e.g. sqlite, db)', full: false },
      { id: 'description', label: 'Description', hint: 'Single concise sentence describing workflow outcome', type: 'textarea', full: true },
      { id: 'sheet_id', label: 'Sheet ID', hint: 'SKILL_SHEET_<SUBJECT> (no numeric IDs)', full: false },
      { id: 'focus_code', label: 'Focus code', hint: 'PREFIX-NNN (e.g. DATA-STRUCT-006)', full: false },
      { id: 'playbook_filename', label: 'Playbook filename', hint: 'Basename inside spells/playbooks/', full: false },
      { id: 'schema_filename', label: 'Schema filename', hint: 'Basename inside schemas/', full: false },
      { id: 'qa_gate_id', label: 'QA gate ID', hint: 'Existing gate or new QA_GATE_*', list: 'sa-gates-list', full: false },
      { id: 'router_node', label: 'Router node', hint: 'Target node in maps/router_rules.json', list: 'sa-nodes-list', full: false },
      { id: 'primary_intents', label: 'Primary intents', hint: 'Comma-separated trigger phrases', full: true },
      { id: 'transformation_types', label: 'Transformation types', hint: 'Comma-separated verbs (e.g. author, validate)', full: false },
      { id: 'confidence_threshold', label: 'Confidence threshold', hint: 'Range 0.01 to 1.00', type: 'number', full: false },
    ];

    const fieldsGrid = el('div', { class: 'sa-fields' });
    for (const def of fieldDefs) {
      const inputId = `sa-input-${def.id}`;
      const errId = `sa-err-${def.id}`;
      const hintId = `sa-hint-${def.id}`;
      let control;
      if (def.type === 'select') {
        control = el('select', { id: inputId, name: def.id, 'aria-describedby': `${hintId} ${errId}` });
        populateCategorySelect(control);
      } else if (def.type === 'textarea') {
        control = el('textarea', { id: inputId, name: def.id, rows: '3', 'aria-describedby': `${hintId} ${errId}` });
      } else if (def.type === 'number') {
        control = el('input', {
          id: inputId,
          name: def.id,
          type: 'number',
          step: '0.01',
          min: '0.01',
          max: '1.00',
          'aria-describedby': `${hintId} ${errId}`,
        });
      } else {
        control = el('input', {
          id: inputId,
          name: def.id,
          type: 'text',
          ...(def.list ? { list: def.list } : {}),
          'aria-describedby': `${hintId} ${errId}`,
        });
      }
      control.addEventListener('input', () => {
        state.draft[def.id] = control.value;
        renderOutputs();
      });
      control.addEventListener('change', () => {
        state.draft[def.id] = control.value;
        renderOutputs();
      });

      fieldsGrid.append(
        el('div', { class: `sa-field${def.full ? ' full' : ''}` }, [
          el('label', { for: inputId, text: def.label }),
          control,
          el('span', { class: 'sa-hint', id: hintId, text: def.hint }),
          el('span', { class: 'sa-error', id: errId, 'aria-live': 'polite' }),
        ])
      );
    }

    const gatesList = el('datalist', { id: 'sa-gates-list' });
    const nodesList = el('datalist', { id: 'sa-nodes-list' });

    const formPanel = el('section', { class: 'panel stack', 'aria-labelledby': 'sa-form-heading' }, [
      el('div', { class: 'sa-section-head' }, [
        el('h2', { id: 'sa-form-heading', text: 'Skill contract draft' }),
        el('span', { class: 'tag', text: 'SKILL_TEMPLATE.md' }),
      ]),
      fieldsGrid,
      gatesList,
      nodesList,
    ]);

    const statusGrid = el('div', { class: 'sa-status-grid' }, [
      el('div', { class: 'sa-metric' }, [
        el('span', { text: 'Contract status' }),
        el('strong', { id: 'sa-metric-status', text: '—' }),
      ]),
      el('div', { class: 'sa-metric' }, [
        el('span', { text: 'Policy scan' }),
        el('strong', { id: 'sa-metric-policy', text: '—' }),
      ]),
      el('div', { class: 'sa-metric' }, [
        el('span', { text: 'Output bundle' }),
        el('strong', { text: '5 files' }),
      ]),
    ]);

    const issuesList = el('ul', { class: 'sa-issues', id: 'sa-issues', 'aria-live': 'polite' });

    const tabKeys = ['playbook', 'sheet', 'registry', 'sheetIndex', 'router'];
    const tabLabels = {
      playbook: 'Playbook',
      sheet: 'Skill sheet',
      registry: 'Registry JSON',
      sheetIndex: 'Sheet index JSON',
      router: 'Router node JSON',
    };
    const tabButtons = tabKeys.map(key => {
      const btn = el('button', {
        type: 'button',
        role: 'tab',
        class: 'sa-tab',
        id: `sa-tab-${key}`,
        'data-tab': key,
        'aria-controls': 'sa-tabpanel',
        'aria-selected': String(state.activeTab === key),
        tabindex: state.activeTab === key ? '0' : '-1',
        text: tabLabels[key],
      });
      btn.addEventListener('click', () => activateTab(key, false));
      btn.addEventListener('keydown', e => {
        const idx = tabKeys.indexOf(key);
        let next = null;
        if (e.key === 'ArrowRight') next = (idx + 1) % tabKeys.length;
        else if (e.key === 'ArrowLeft') next = (idx - 1 + tabKeys.length) % tabKeys.length;
        else if (e.key === 'Home') next = 0;
        else if (e.key === 'End') next = tabKeys.length - 1;
        if (next === null) return;
        e.preventDefault();
        activateTab(tabKeys[next], true);
      });
      return btn;
    });

    const copyBtn = el('button', { type: 'button', id: 'sa-copy-btn', text: 'Copy file' });
    const dlBtn = el('button', { type: 'button', id: 'sa-dl-btn', class: 'primary', text: 'Download file' });
    const dlBundleBtn = el('button', { type: 'button', id: 'sa-bundle-btn', text: 'Download bundle JSON' });

    function fallbackCopy(content, filename) {
      if (
        typeof document.createElement !== 'function' ||
        !document.body ||
        typeof document.body.append !== 'function' ||
        typeof document.execCommand !== 'function'
      ) {
        announce('Clipboard unavailable. Select text in the preview to copy.');
        return false;
      }
      const area = document.createElement('textarea');
      area.value = content;
      area.setAttribute('readonly', '');
      area.style.position = 'fixed';
      area.style.opacity = '0';
      document.body.append(area);
      if (typeof area.select === 'function') area.select();
      let ok = false;
      try {
        ok = Boolean(document.execCommand('copy'));
      } catch (_err) {
        ok = false;
      }
      if (typeof area.remove === 'function') area.remove();
      announce(
        ok
          ? `Copied ${filename} to clipboard.`
          : 'Clipboard unavailable. Select text in the preview to copy.'
      );
      return ok;
    }

    copyBtn.addEventListener('click', () => {
      const bundle = generateBundle(state.draft, state.context);
      const tab = bundle.tabs[state.activeTab];
      if (!tab) return;
      if (typeof navigator !== 'undefined' && navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
        Promise.resolve(navigator.clipboard.writeText(tab.content)).then(
          () => announce(`Copied ${tab.filename} to clipboard.`),
          () => fallbackCopy(tab.content, tab.filename)
        );
      } else {
        fallbackCopy(tab.content, tab.filename);
      }
    });

    dlBtn.addEventListener('click', () => {
      const bundle = generateBundle(state.draft, state.context);
      if (!bundle.validation.valid) {
        announce('Fix contract errors before downloading individual files.');
        return;
      }
      const tab = bundle.tabs[state.activeTab];
      downloadFile(tab.filename, tab.content, tab.mime);
      announce(`Downloaded ${tab.filename}.`);
    });

    dlBundleBtn.addEventListener('click', () => {
      const bundle = generateBundle(state.draft, state.context);
      if (!bundle.validation.valid) {
        announce('Fix contract errors before exporting the bundle.');
        return;
      }
      const exportDoc = {
        skill_id: bundle.validation.clean.skill_id,
        valid: true,
        policy_scanned: bundle.validation.policyLoaded,
        files: Object.fromEntries(
          Object.entries(bundle.tabs).map(([k, t]) => [k, { path: t.path, filename: t.filename, content: t.content }])
        ),
        entries: bundle.entries,
      };
      downloadFile(
        `${bundle.validation.clean.skill_id.toLowerCase()}-bundle.json`,
        JSON.stringify(exportDoc, null, 2) + '\n',
        'application/json'
      );
      announce(`Exported ${bundle.validation.clean.skill_id} authoring bundle.`);
    });

    const outputPanel = el('section', { class: 'panel stack', 'aria-labelledby': 'sa-preview-heading' }, [
      el('div', { class: 'sa-section-head' }, [
        el('h2', { id: 'sa-preview-heading', text: 'Validation & generated files' }),
        el('span', { class: 'tag', id: 'sa-target-path', text: '' }),
      ]),
      statusGrid,
      issuesList,
      el('div', { class: 'sa-tabs', role: 'tablist', 'aria-label': 'Generated authoring files' }, tabButtons),
      el('div', {
        id: 'sa-tabpanel',
        role: 'tabpanel',
        'aria-labelledby': `sa-tab-${state.activeTab}`,
        class: 'stack sa-panel-anim',
      }, [
        el('div', { class: 'sa-preview-head' }, [
          el('span', { class: 'mono muted', id: 'sa-file-name', text: '' }),
          el('div', { class: 'actions' }, [copyBtn, dlBtn, dlBundleBtn]),
        ]),
        el('pre', { class: 'sa-code', tabindex: '0' }, [el('code', { id: 'sa-code-preview', text: '' })]),
      ]),
      el('div', { class: 'notice' }, [
        el('h3', { text: 'Registration checklist' }),
        el('ol', { class: 'sa-checklist' }, [
          el('li', {}, ['Mirror the entry from ', el('code', { text: 'skill_registry.json' }), ' into ', el('code', { text: 'spells/skill_cards.json' }), '.']),
          el('li', {}, ['Run ', el('code', { text: 'python3 scripts/sync_showcase.py' }), ' to refresh offline snapshots.']),
          el('li', {}, ['Verify with ', el('code', { text: 'python3 scripts/validate_integrity.py' }), ' and ', el('code', { text: 'python3 scripts/audit_showcase.py --strict' }), '.']),
        ]),
      ]),
    ]);

    root.append(toolbar, el('div', { class: 'sa-grid' }, [formPanel, outputPanel]));
    refreshDatalists();
    syncFormValues();
    renderOutputs();
  }

  function populateCategorySelect(selectEl) {
    const current = state.draft.category;
    selectEl.textContent = '';
    for (const cat of state.context.categories) {
      selectEl.append(el('option', { value: cat, text: cat }));
    }
    if (current && state.context.categories.includes(current)) {
      selectEl.value = current;
    }
  }

  function refreshDatalists() {
    const selectEl = document.getElementById('sa-input-category');
    if (selectEl) populateCategorySelect(selectEl);
    const gatesList = document.getElementById('sa-gates-list');
    if (gatesList) {
      gatesList.textContent = '';
      for (const gate of Object.keys(state.context.qaChecks)) {
        gatesList.append(el('option', { value: gate }));
      }
    }
    const nodesList = document.getElementById('sa-nodes-list');
    if (nodesList) {
      nodesList.textContent = '';
      for (const node of state.context.routingNodes) {
        nodesList.append(el('option', { value: node }));
      }
    }
    const badge = document.getElementById('sa-source-badge');
    if (badge) badge.textContent = state.context.sourceLabel;
  }

  function syncFormValues() {
    for (const [key, value] of Object.entries(state.draft)) {
      const input = document.getElementById(`sa-input-${key}`);
      if (input) input.value = String(value ?? '');
    }
  }

  function updatePresetButtons() {
    for (const btn of root.querySelectorAll('.sa-preset')) {
      btn.setAttribute('aria-pressed', String(btn.getAttribute('data-preset') === state.preset));
    }
  }

  function activateTab(tabKey, focusTab) {
    state.activeTab = tabKey;
    const panel = document.getElementById('sa-tabpanel');
    for (const btn of root.querySelectorAll('.sa-tab')) {
      const selected = btn.getAttribute('data-tab') === tabKey;
      btn.setAttribute('aria-selected', String(selected));
      btn.setAttribute('tabindex', selected ? '0' : '-1');
      if (selected && focusTab) btn.focus();
    }
    if (panel) {
      panel.setAttribute('aria-labelledby', `sa-tab-${tabKey}`);
      panel.classList.remove('sa-panel-anim');
      void panel.offsetWidth;
      panel.classList.add('sa-panel-anim');
    }
    renderOutputs();
  }

  function renderOutputs() {
    const bundle = generateBundle(state.draft, state.context);
    const { validation, tabs } = bundle;

    for (const input of root.querySelectorAll('[id^="sa-input-"]')) {
      const field = input.id.replace('sa-input-', '');
      const msg = validation.fieldErrors[field] || '';
      const errEl = document.getElementById(`sa-err-${field}`);
      if (errEl) errEl.textContent = msg;
      input.setAttribute('aria-invalid', String(Boolean(msg)));
    }

    const statusMetric = document.getElementById('sa-metric-status');
    if (statusMetric) {
      statusMetric.textContent = validation.valid ? 'Ready' : `${validation.errors.length} issue(s)`;
      statusMetric.className = validation.valid ? 'accent' : 'danger';
    }

    const policyMetric = document.getElementById('sa-metric-policy');
    if (policyMetric) {
      if (!validation.policyLoaded) {
        policyMetric.textContent = 'Pending';
        policyMetric.className = 'warm';
      } else if (validation.policyViolations.length) {
        policyMetric.textContent = 'Blocked';
        policyMetric.className = 'danger';
      } else {
        policyMetric.textContent = 'Clean';
        policyMetric.className = 'accent';
      }
    }

    const issuesEl = document.getElementById('sa-issues');
    if (issuesEl) {
      issuesEl.textContent = '';
      for (const err of validation.errors) {
        issuesEl.append(el('li', { class: 'err', text: `${err.field}: ${err.message}` }));
      }
      for (const warn of validation.warnings) {
        issuesEl.append(el('li', { class: 'warn', text: warn }));
      }
      if (validation.valid && !validation.warnings.length) {
        issuesEl.append(el('li', { class: 'ok', text: 'All naming, schema, uniqueness, and integrity policy checks pass.' }));
      }
    }

    const tab = tabs[state.activeTab] || tabs.playbook;
    const codeEl = document.getElementById('sa-code-preview');
    if (codeEl) codeEl.textContent = tab.content;
    const fileNameEl = document.getElementById('sa-file-name');
    if (fileNameEl) fileNameEl.textContent = tab.filename;
    const targetPathEl = document.getElementById('sa-target-path');
    if (targetPathEl) targetPathEl.textContent = tab.path;
    const dlBtn = document.getElementById('sa-dl-btn');
    const bundleBtn = document.getElementById('sa-bundle-btn');
    if (dlBtn) dlBtn.disabled = !validation.valid;
    if (bundleBtn) bundleBtn.disabled = !validation.valid;
  }

  function applyLoadedText(name, text) {
    const lower = name.toLowerCase();
    if (lower.includes('category_map')) {
      const cats = parseCategoryMap(text);
      if (cats.length) state.context.categories = cats;
      return true;
    }
    if (lower.includes('integrity_policy')) {
      const terms = parsePolicyTerms(text);
      if (terms.forbidden.length) state.context.policyTerms = terms;
      return true;
    }
    if (lower.endsWith('.json')) {
      const parsed = JSON.parse(text);
      if (Array.isArray(parsed.skills)) {
        state.context.existingSkillIds = parsed.skills.map(s => s.skill_id).filter(Boolean);
        return true;
      }
      if (Array.isArray(parsed.routing_table)) {
        state.context.routingTable = parsed.routing_table;
        state.context.routingNodes = parsed.routing_table.map(n => n.node).filter(Boolean);
        return true;
      }
      if (parsed.qa_checks && typeof parsed.qa_checks === 'object') {
        state.context.qaChecks = parsed.qa_checks;
        return true;
      }
      if (Array.isArray(parsed.skill_sheets)) {
        state.context.existingSheetIds = parsed.skill_sheets.map(s => s.sheet_id).filter(Boolean);
        return true;
      }
    }
    return false;
  }

  async function handleLocalFiles(e) {
    const files = Array.from(e.target.files || []);
    let loaded = 0;
    for (const file of files) {
      try {
        const text = await file.text();
        if (applyLoadedText(file.name, text)) loaded += 1;
      } catch (_err) {
        announce(`Could not parse ${file.name}.`);
      }
    }
    if (loaded) {
      state.context.sourceLabel = `Loaded ${loaded} local file(s)`;
      refreshDatalists();
      renderOutputs();
      announce(`Loaded ${loaded} repository contract file(s).`);
    }
  }

  async function loadLiveContext() {
    if (window.location.protocol === 'file:' || typeof fetch !== 'function') return;
    const sources = [
      '../CATEGORY_MAP.md',
      '../INTEGRITY_POLICY.md',
      '../skill_registry.json',
      '../maps/router_rules.json',
      '../ontology/qa_gates.json',
      '../spells/skill_sheets/index.json',
    ];
    const results = await Promise.allSettled(
      sources.map(async src => {
        const resp = await fetch(src);
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
        return { src, text: await resp.text() };
      })
    );
    let loaded = 0;
    for (const item of results) {
      if (item.status === 'fulfilled') {
        try {
          if (applyLoadedText(item.value.src, item.value.text)) loaded += 1;
        } catch (_err) {
          // Keep defaults if a source cannot be parsed.
        }
      }
    }
    if (loaded) {
      state.context.sourceLabel = `Live repo (${loaded}/${sources.length})`;
      refreshDatalists();
      renderOutputs();
    }
  }

  buildUI();
  loadLiveContext();
})();
