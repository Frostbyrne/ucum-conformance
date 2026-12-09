// fhirpath.js runner: node run.js cases.jsonl out.jsonl
// Exercises the UCUM path FHIR authors actually hit: FHIRPath quantity literals,
// toQuantity(unit), convertsToQuantity(unit) and =, ~, <, > on quantities.
const fs = require('fs');
const fhirpath = require('fhirpath');
const model = require('fhirpath/fhir-context/r4');
const VERSION = require('fhirpath/package.json').version;
const q = (v, u) => `(${v} '${String(u).replace(/\\/g, '\\\\').replace(/'/g, "\\'")}')`;
const s = (u) => `'${String(u).replace(/\\/g, '\\\\').replace(/'/g, "\\'")}'`;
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
  let x = v[0];
  if (x && x.data !== undefined && x.path !== undefined) x = x.data;  // ResourceNode
  if (typeof x === 'boolean') return { value: String(x), rtype: 'boolean' };
  if (x && typeof x === 'object' && 'value' in x && 'unit' in x)
    return { value: String(x.value), unit: x.unit == null ? null : String(x.unit).replace(/^'(.*)'$/, '$1'), rtype: 'quantity' };
  if (x && typeof x === 'object' && 'value' in x && ('code' in x || 'system' in x))
    return { value: String(x.value), unit: x.code ?? null, rtype: 'quantity' };
  return { value: JSON.stringify(x), rtype: 'other' };
}
function ev(expr) { return fhirpath.evaluate({}, expr, null, model, { resolveInternalTypes: false }); }
const inp = fs.readFileSync(process.argv[2] || 0, 'utf8').split('\n').filter(Boolean);
const out = [];
for (const line of inp) {
  const c = JSON.parse(line);
  const r = { id: c.id, impl: 'fhirpath.js@' + VERSION, op: c.op, status: 'ok', valid: null, value: null, unit: null, commensurable: null, msg: '' };
  let expr = '';
  try {
    if (c.op === 'validate') {
      // FHIRPath has no unit-validation function and fhirpath.js accepts any quantity literal
      // (toQuantity(sameUnit) is an identity even for 'mcg'), so validation is not observable here.
      r.status = 'unsupported';
    } else if (c.op === 'convert') {
      expr = `${q(c.value, c.from)}.toQuantity(${s(c.to)})`;
      const v = ev(expr);
      if (v.length === 1) { r.value = String(v[0].value); r.unit = v[0].unit == null ? null : String(v[0].unit).replace(/^'(.*)'$/, '$1'); } else r.status = 'rejected';  // FP_Quantity stores the unit quoted
    } else if (c.op === 'commensurable') {
      expr = `${q(1, c.from)}.toQuantity(${s(c.to)}).exists()`;
      const v = ev(expr); r.commensurable = v.length === 1 && v[0] === true;
    } else if (c.op === 'compare') {
      expr = `${q(c.value, c.from)} ${c.cmp} ${q(c.value2, c.to)}`;
      const v = ev(expr); r.value = v.length ? String(v[0]) : 'empty';
    } else if (c.op === 'fhirpath') {
      expr = c.expr;
      const res = obs(c);
      const v = fhirpath.evaluate(res || {}, expr, null, model, { resolveInternalTypes: false });
      Object.assign(r, norm(v));
    } else r.status = 'unsupported';
  } catch (e) { r.status = 'rejected'; r.msg = String(e && e.message || e).slice(0, 300); }
  r.expr = expr;
  out.push(JSON.stringify(r));
}
fs.writeFileSync(process.argv[3] || 1, out.join('\n') + '\n');
