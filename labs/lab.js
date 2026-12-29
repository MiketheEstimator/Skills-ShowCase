window.Lab = (() => {
  'use strict';
  const data = window.labContracts;
  const feedback = document.getElementById('download-status');
  let timer;
  function clearMessage() {
    clearTimeout(timer);
    if (feedback) feedback.textContent = '';
  }
  function message(text) {
    if (!feedback) return;
    feedback.textContent = text;
    clearTimeout(timer);
    timer = setTimeout(() => { feedback.textContent = ''; }, 4800);
  }
  if (typeof document.addEventListener === 'function') {
    document.addEventListener('keydown', e => {
      if (e.key === 'Escape' && feedback && feedback.textContent) clearMessage();
    });
  }
  function download(filename, content, mimeType) {
    const url = URL.createObjectURL(new Blob([content], {type: mimeType}));
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    link.rel = 'noopener';
    if (document.body && typeof document.body.append === 'function') {
      document.body.append(link);
      link.click();
      if (typeof link.remove === 'function') link.remove();
    } else {
      link.click();
    }
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  }
  function copyText(text, label = 'Output') {
    const content = typeof text === 'string' ? text : String(text ?? '');
    if (typeof navigator !== 'undefined' && navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
      return Promise.resolve(navigator.clipboard.writeText(content)).then(
        () => {
          message(label + ' copied to clipboard.');
          return true;
        },
        () => fallbackCopy(content, label)
      );
    }
    return Promise.resolve(fallbackCopy(content, label));
  }
  function fallbackCopy(content, label) {
    if (!document.createElement || !document.body || typeof document.execCommand !== 'function') {
      message('Clipboard unavailable. Select and copy manually.');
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
    } catch {
      ok = false;
    }
    if (typeof area.remove === 'function') area.remove();
    message(ok ? label + ' copied to clipboard.' : 'Clipboard unavailable. Select and copy manually.');
    return ok;
  }
  function buildEnvelope(payload) {
    if (!payload || typeof payload !== 'object' || Array.isArray(payload) || typeof payload.artifact_type !== 'string' || !payload.artifact_type) {
      return { doc: null, errors: ['Invalid payload.'] };
    }
    if (!data || !data.registry || !Array.isArray(data.registry.skills)) {
      return { doc: null, errors: ['Contract registry unavailable.'] };
    }
    if (typeof Contracts !== 'object' || !Contracts || typeof Contracts.validate !== 'function') {
      return { doc: null, errors: ['Contract validator unavailable.'] };
    }
    const skill = data.registry.skills.find(s => s && Array.isArray(s.artifact_types) && s.artifact_types.includes(payload.artifact_type));
    if (!skill) return { doc: null, errors: ['Unknown artifact type.'] };
    const doc = {
      skill_id: skill.skill_id, artifact_type: payload.artifact_type, payload,
      validation: { qa_gates_checked: [skill.qa_gate_id], status: 'pass' },
      trace: { created_at: new Date().toISOString(), manifest_version: data.version }
    };
    const errors = Contracts.validate(doc, data);
    if (errors.length) return { doc: null, errors };
    return { doc, errors: [] };
  }
  function exportArtifact(payload) {
    const result = buildEnvelope(payload);
    if (!result.doc) return message('Export blocked. ' + result.errors[0]);
    download(result.doc.artifact_type + '.json', JSON.stringify(result.doc, null, 2) + '\n', 'application/json');
    message('Envelope and payload checked. JSON export ready.');
  }
  return { download, buildEnvelope, exportArtifact, copyText, message };
})();
