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
  function exportArtifact(payload) {
    if (!payload || typeof payload !== 'object' || Array.isArray(payload) || typeof payload.artifact_type !== 'string' || !payload.artifact_type) {
      return message('Export blocked. Invalid payload.');
    }
    if (!data || !data.registry || !Array.isArray(data.registry.skills)) {
      return message('Export blocked. Contract registry unavailable.');
    }
    const skill = data.registry.skills.find(s => Array.isArray(s.artifact_types) && s.artifact_types.includes(payload.artifact_type));
    if (!skill) return message('Export blocked. Unknown artifact type.');
    const doc = {
      skill_id: skill.skill_id, artifact_type: payload.artifact_type, payload,
      validation: {qa_gates_checked: [skill.qa_gate_id], status: 'pass'},
      trace: {created_at: new Date().toISOString(), manifest_version: data.version}
    };
    const errors = Contracts.validate(doc, data);
    if (errors.length) return message('Export blocked. ' + errors[0]);
    download(doc.artifact_type + '.json', JSON.stringify(doc, null, 2) + '\n', 'application/json');
    message('Envelope and payload checked. JSON export ready.');
  }
  return {download, exportArtifact};
})();
