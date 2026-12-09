// ucum-lhc runner: node run.js cases.jsonl out.jsonl
const fs = require('fs');
const ucum = require('@lhncbc/ucum-lhc');
const VERSION = require('@lhncbc/ucum-lhc/package.json').version;
const u = ucum.UcumLhcUtils.getInstance();
const inp = fs.readFileSync(process.argv[2] || 0, 'utf8').split('\n').filter(Boolean);
const out = [];
for (const line of inp) {
  const c = JSON.parse(line);
  const r = { id: c.id, impl: 'ucum-lhc@' + VERSION, op: c.op, status: 'ok', valid: null, value: null, unit: null, commensurable: null, msg: '' };
  try {
    if (c.op === 'validate') {
      const v = u.validateUnitString(c.unit, false);
      // 'valid' only if accepted AND not silently rewritten to a different code
      r.valid = v.status === 'valid';
      r.unit = v.ucumCode;
      r.msg = (v.msg || []).join(' | ');
    } else if (c.op === 'convert') {
      const v = u.convertUnitTo(c.from, Number(c.value), c.to);
      if (v.status === 'succeeded') r.value = String(v.toVal);
      else r.status = 'rejected';
      r.msg = (v.msg || []).join(' | ');
    } else if (c.op === 'canonical') {
      const v = u.convertToBaseUnits(c.unit, Number(c.value ?? '1'));
      if (v.status === 'succeeded') {
        r.value = String(v.magnitude);
        r.unit = Object.entries(v.unitToExp || {}).map(([k, e]) => e === 1 ? k : k + e).join('.') || '1';
      } else r.status = 'rejected';
      r.msg = (v.msg || []).join(' | ');
    } else if (c.op === 'commensurable') {
      // no direct API: a successful 1-unit conversion means commensurable
      const v = u.convertUnitTo(c.from, 1, c.to);
      r.commensurable = v.status === 'succeeded';
      if (v.status === 'error' || v.status === 'invalid') r.status = 'rejected';
      r.msg = (v.msg || []).join(' | ');
    } else r.status = 'unsupported';
  } catch (e) { r.status = 'error'; r.msg = String(e && e.message || e); }
  out.push(JSON.stringify(r));
}
fs.writeFileSync(process.argv[3] || 1, out.join('\n') + '\n');
