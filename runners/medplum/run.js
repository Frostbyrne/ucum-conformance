// Medplum (@medplum/core) FHIRPath runner: node run.js cases.jsonl out.jsonl
// Medplum has no UCUM library; this records what its FHIRPath engine does with quantities.
const fs = require('fs');
const { evalFhirPath } = require('@medplum/core');
const path = require('path');
const VERSION = JSON.parse(fs.readFileSync(path.join(path.dirname(require.resolve('@medplum/core')), '..', '..', 'package.json'), 'utf8')).version;  // package.json is not in "exports"
const lit = (u) => `'${String(u).replace(/\\/g, '\\\\').replace(/'/g, "\\'")}'`;
const q = (v, u) => `(${v} ${lit(u)})`;
// op "fhirpath" (corpus/FHIRPATH_RULES.md): optional Observation.valueQuantity built from obs_* fields
function obs(c) {
  if (!('obs_value' in c)) return null;
  const q = { value: Number(c.obs_value) };
  for (const k of ['unit', 'system', 'code']) if (('obs_' + k) in c) q[k] = c['obs_' + k];
  return { resourceType: 'Observation', status: 'final', code: { text: 'x' }, valueQuantity: q };
}
function norm(v) {
  if (v.length === 0) return { value: 'empty', rtype: 'empty' };
  if (v.length > 1) return { value: 'multiple:' + v.length, rtype: 'other' };
  const x = v[0];
  if (typeof x === 'boolean') return { value: String(x), rtype: 'boolean' };
  if (x && typeof x === 'object' && 'value' in x)
    return { value: String(x.value), unit: x.code ?? x.unit ?? null, rtype: 'quantity' };
  return { value: JSON.stringify(x), rtype: 'other' };
}
const inp = fs.readFileSync(process.argv[2] || 0, 'utf8').split('\n').filter(Boolean);
const out = [];
for (const line of inp) {
  const c = JSON.parse(line);
  const r = { id: c.id, impl: '@medplum/core@' + VERSION, op: c.op, status: 'ok', valid: null, value: null, unit: null, commensurable: null, msg: '' };
  let expr = '';
  try {
    if (c.op === 'convert') {
      expr = `${q(c.value, c.from)}.toQuantity(${lit(c.to)})`;
      const v = evalFhirPath(expr, {});
      if (v.length === 1 && v[0] && typeof v[0] === 'object') {
        r.value = String(v[0].value); r.unit = v[0].unit ?? v[0].code ?? null;
        if (r.unit !== c.to) r.msg = 'returned unit differs from requested target';
      } else r.status = 'rejected';
    } else if (c.op === 'compare') {
      expr = `${q(c.value, c.from)} ${c.cmp} ${q(c.value2, c.to)}`;
      const v = evalFhirPath(expr, {});
      r.value = v.length ? String(v[0]) : 'empty';
    } else if (c.op === 'commensurable') {
      expr = `${q(1, c.from)}.convertsToQuantity(${lit(c.to)})`;
      const v = evalFhirPath(expr, {});
      r.commensurable = v.length === 1 ? v[0] === true : null;
      r.msg = 'convertsToQuantity(unit) probe';
    } else if (c.op === 'fhirpath') {
      expr = c.expr;
      const res = obs(c);
      Object.assign(r, norm(evalFhirPath(expr, res || {})));
    } else r.status = 'unsupported';  // no validate / canonical API
  } catch (e) { r.status = 'rejected'; r.msg = String(e && e.message || e).slice(0, 300); }
  r.expr = expr;
  out.push(JSON.stringify(r));
}
fs.writeFileSync(process.argv[3] || 1, out.join('\n') + '\n');
