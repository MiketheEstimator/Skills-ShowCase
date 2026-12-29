// Structural checks for the subset of JSON Schema used by this skillpack.
const Contracts = (() => {
  'use strict';
  const types = {
    object: v => v !== null && typeof v === 'object' && !Array.isArray(v),
    array: Array.isArray, integer: Number.isInteger, number: Number.isFinite,
    string: v => typeof v === 'string', boolean: v => typeof v === 'boolean', null: v => v === null
  };
  function timestamp(s) {
    const parts = /^(\d{4})-(\d\d)-(\d\d)T(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d(?:\.\d+)?(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)$/i.exec(s);
    if (!parts || +parts[1] === 0) return false;
    const day = new Date(s.slice(0,10) + 'T00:00:00Z');
    return Number.isFinite(day.getTime()) && day.toISOString().slice(0,10) === s.slice(0,10);
  }

  function canonical(value) {
    if (Array.isArray(value)) return '[' + value.map(canonical).join(',') + ']';
    if (types.object(value)) {
      return '{' + Object.keys(value).sort().map(k => JSON.stringify(k) + ':' + canonical(value[k])).join(',') + '}';
    }
    return JSON.stringify(value);
  }

  function inspect(value, schema, path, errors) {
    const reject = message => errors.push(path + ' — ' + message);
    if (!schema) return reject('Missing schema.');
    if (schema.type && ![schema.type].flat().some(t => Object.hasOwn(types, t) && types[t](value))) {
      return reject('Expected ' + [schema.type].flat().join(' or ') + '.');
    }
    if (Object.hasOwn(schema, 'const') && canonical(value) !== canonical(schema.const)) {
      reject('Expected ' + JSON.stringify(schema.const) + '.');
    }
    if (schema.enum && !schema.enum.some(opt => canonical(value) === canonical(opt))) {
      const options = schema.enum.map(opt => (typeof opt === 'string' ? opt : JSON.stringify(opt)));
      reject('Choose one of ' + options.join(', ') + '.');
    }
    if (types.string(value)) {
      const size = Array.from(value).length;
      if (size < schema.minLength || size > schema.maxLength) reject('Invalid string length.');
      if (schema.pattern && !new RegExp(schema.pattern).test(value)) reject('Does not match the required pattern.');
      if (schema.format === 'date-time' && !timestamp(value)) reject('Expected an RFC 3339 date and time with time zone.');
    }
    if (types.number(value) && (value < schema.minimum || value > schema.maximum)) reject('Number outside allowed range.');
    if (Array.isArray(value)) {
      if (value.length < schema.minItems || value.length > schema.maxItems) reject('Unexpected item count.');
      if (schema.uniqueItems && new Set(value.map(canonical)).size !== value.length) reject('Duplicate items.');
      if (schema.items) value.forEach((v,i) => inspect(v, schema.items, path + '[' + i + ']', errors));
    }
    if (types.object(value)) {
      for (const key of schema.required || []) if (!Object.hasOwn(value, key)) reject('Missing ' + key + '.');
      for (const [key, child] of Object.entries(value)) {
        const prop = schema.properties || {};
        const rules = Object.hasOwn(prop, key) ? [prop[key]] : [];
        for (const [pattern, rule] of Object.entries(schema.patternProperties || {})) {
          if (new RegExp(pattern).test(key)) rules.push(rule);
        }
        if (!rules.length && schema.additionalProperties === false) reject('Unexpected property ' + key + '.');
        for (const rule of rules) inspect(child, rule, path + '.' + key, errors);
      }
    }
  }

  function validate(doc, data) {
    const errors = [];
    const schemas = data && types.object(data.schemas) ? data.schemas : {};
    const formats = data && types.object(data.formats) ? data.formats : {};
    const skills = data && data.registry && Array.isArray(data.registry.skills) ? data.registry.skills : [];
    const checks = data && data.qa_gates && types.object(data.qa_gates.qa_checks) ? data.qa_gates.qa_checks : {};
    const envelopeSchema = Object.hasOwn(schemas, 'artifact_envelope.schema.json') ? schemas['artifact_envelope.schema.json'] : null;
    inspect(doc, envelopeSchema, '$', errors);
    if (!types.object(doc)) return errors;
    const skill = skills.find(s => s && s.skill_id === doc.skill_id);
    if (!skill) errors.push('Unknown skill ID.');
    else if (!Array.isArray(skill.artifact_types) || !skill.artifact_types.includes(doc.artifact_type)) {
      errors.push('Skill does not produce this artifact type.');
    }
    const gates = Array.isArray(doc.validation?.qa_gates_checked) ? doc.validation.qa_gates_checked : [];
    if (gates.some(g => typeof g !== 'string' || !Object.hasOwn(checks, g))) errors.push('Unknown QA gate.');
    if (doc.validation?.status === 'pass' && skill && !gates.includes(skill.qa_gate_id)) {
      errors.push('Missing required QA gate for a passing result.');
    }
    if (types.object(doc.payload) && Object.hasOwn(doc.payload,'artifact_type') && typeof doc.payload.artifact_type !== 'string') {
      errors.push('Invalid payload type.');
    } else if (types.object(doc.payload) && typeof doc.payload.artifact_type === 'string') {
      if (doc.payload.artifact_type !== doc.artifact_type) errors.push('Payload and envelope artifact types differ.');
      const schemaName = Object.hasOwn(formats, doc.payload.artifact_type) ? formats[doc.payload.artifact_type] : null;
      if (typeof schemaName !== 'string' || !Object.hasOwn(schemas, schemaName)) errors.push('No registered payload schema.');
      else inspect(doc.payload, schemas[schemaName], '$.payload', errors);
    } else if (doc.validation?.status === 'pass') {
      errors.push('A passing result needs a typed payload so it can be checked.');
    }
    return errors;
  }
  return {validate};
})();
if (typeof module !== 'undefined') module.exports = Contracts;
