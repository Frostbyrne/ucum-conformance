# Runner protocol (all implementations)

Input: JSONL, one case per line:
  {"id": "c001", "op": "validate", "unit": "mg/dL"}
  {"id": "c080", "op": "convert", "from": "Cel", "to": "[degF]", "value": "37"}
  {"id": "c120", "op": "canonical", "unit": "mg/dL"}
  {"id": "c130", "op": "commensurable", "from": "mg", "to": "g"}
`value` is always a decimal *string* (so runners can use their library's decimal type).

Output: JSONL, one line per input case, same order:
  {"id": ..., "impl": "<name>@<version>", "op": ..., "status": "ok"|"rejected"|"error"|"unsupported",
   "valid": bool|null, "value": "<decimal string>"|null, "unit": "<canonical unit>"|null,
   "commensurable": bool|null, "msg": "<library message / exception text>"}
- status=ok: library returned a result. For validate, ok + valid=false means "library says invalid".
- status=rejected: library refused the operation with a documented failure (exception/false return).
- status=error: unexpected crash in the runner.
- status=unsupported: the implementation has no API for this op.

Usage: each runner reads cases from argv[1] (or stdin) and writes to argv[2] (or stdout).
`cases.sample.jsonl` is a 134-case smoke set; the real corpus is generated elsewhere.

Extra op for FHIRPath engines (quantity semantics as clinicians hit them):
  {"id": "c140", "op": "compare", "cmp": "="|"~"|"<"|">", "from": "g", "value": "1", "to": "mg", "value2": "1000"}
  Output field `value` holds "true"/"false"/"empty" (FHIRPath empty collection).
UCUM-library runners may answer `compare` by converting `to`->`from` and comparing exactly; they should
report status "unsupported" if they have no conversion.
