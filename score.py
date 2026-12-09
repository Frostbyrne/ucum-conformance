#!/usr/bin/env python3
"""Score every implementation's results against the exact oracle expectations, case by case, classify every
disagreement by clinical severity, and group disagreements by root cause per implementation.

    python3 -I score.py RAW_DIR OUT_DIR

RAW_DIR holds <impl>/<corpus>.jsonl (runner output, runners/README.md) and optionally versions-*.txt.
Expectations come from corpus/<corpus>.expected.jsonl (corpus/build_corpus.py; FHIRPath rules in
corpus/FHIRPATH_RULES.md). Writes OUT_DIR/{scores.md, scores.csv, disagreements.jsonl, candidates.csv, SUMMARY.md}.

Severity (see README / SUMMARY):
  S1 silently wrong number: conversion/comparison returns a wrong value or a wrong truth value
  S2 accepts an invalid or dangerous unit / treats non-commensurable units as commensurable
  S3 spurious reject of a valid unit, or failed valid conversion / comparison
  S4 precision / format / result-shape deviation without clinical harm

Numeric tolerance (documented in SUMMARY.md):
  pass  relative error <= 1e-9 (double rounding is not a finding)
  S4    relative error <= 1e-4 (0.01 %, clinically negligible: precision or a slightly different constant), or the
        result is the exact value correctly rounded to its own significant digits AND the relative error is <= 1 %
  S1    anything else
Ambiguous cases (expected["ambiguous"]) are excluded from scores; results are still listed in disagreements.jsonl.
"""
from __future__ import annotations

import csv
import json
import math
import os
import re
import sys
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from fractions import Fraction

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "oracle"))
import ucum_oracle as U  # noqa: E402

CORPORA = ["functional", "clinical", "canonical", "fhirpath", "compare"]
SEV_ORDER = {"S1": 1, "S2": 2, "S3": 3, "S4": 4}

# kind of each runner (for the scores table)
KIND = {
    "ucum-java": "UCUM library (Java; reference impl under HAPI / validator / tx servers)",
    "hapi-ucumutil": "HAPI JPA quantity-search normalisation",
    "hapi-fhirpath-r4": "HAPI R4 FHIRPath (FhirContext.newFhirPath)",
    "hl7core-fhirpath-r5": "org.hl7.fhir.core FHIRPathEngine (validator setup)",
    "ucum-lhc": "UCUM library (JS; under fhirpath.js, cql-execution)",
    "fhirpath-js": "FHIRPath engine (JS)",
    "medplum": "FHIRPath engine (Medplum core)",
    "fhir-metrics": "UCUM library (.NET; Firely)",
    "firely-fhirpath": "FHIRPath engine (Firely .NET SDK)",
    "ucumvert": "UCUM library (Python, Pint-backed)",
    "fhirpathpy": "FHIRPath engine (Python)",
    "octofhir-ucum": "UCUM library (Rust; under octofhir fhirpath-rs)",
    "ucum-units": "UCUM library (Rust)",
    "gofhir": "UCUM library (Go)",
    "mu": "UCUM library (Go)",
    "iimos": "UCUM library (Go)",
}


# ------------------------------------------------------------------------------------------------
# numbers
# ------------------------------------------------------------------------------------------------
def to_frac(s):
    if s is None:
        return None
    s = str(s).strip().lstrip("~")
    if "/" in s:
        n, d = s.split("/")
        return Fraction(int(n), int(d))
    try:
        d = Decimal(s)
    except InvalidOperation:
        return None
    if not d.is_finite():
        return None
    return Fraction(d)


def sig_digits(s):
    try:
        d = Decimal(str(s).strip())
    except InvalidOperation:
        return 15
    t = d.as_tuple()
    digits = list(t.digits)
    while len(digits) > 1 and digits[0] == 0:
        digits.pop(0)
    return max(1, len(digits))


def round_sig(x: Fraction, n: int, mode) -> Decimal:
    d = Decimal(x.numerator) / Decimal(x.denominator) if x.denominator != 1 else Decimal(x.numerator)
    if d == 0:
        return d
    q = Decimal(1).scaleb(d.adjusted() - n + 1)
    return d.quantize(q, rounding=mode)


def is_correct_rounding(got_str: str, exp: Fraction) -> bool:
    """True if got_str is the exact value correctly rounded to got_str's own number of significant digits."""
    from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, localcontext
    try:
        g = Decimal(str(got_str).strip())
    except InvalidOperation:
        return False
    n = sig_digits(got_str)
    with localcontext() as c:
        c.prec = 200
        return any(round_sig(exp, n, m) == g for m in (ROUND_HALF_UP, ROUND_HALF_EVEN))


def num_verdict(got: Fraction, exp: Fraction, input_value: str | None, got_str: str | None = None):
    """('pass'|'S4'|'S1', pattern, rel_error)"""
    if exp == 0:
        err = abs(got)
        rel = float(err)
    else:
        rel = float(abs(got - exp) / abs(exp))
    if rel <= 1e-9:
        return "pass", "", rel
    if rel <= 1e-4:
        return "S4", "small numeric deviation (rel err <= 0.01 %: precision or constant)", rel
    # a correctly rounded result (e.g. ucum-java's significant-figure propagation: 70 [in_i] -> 178 cm) is a
    # precision issue only if the loss is small; beyond 1 % it is a silently wrong number
    if got_str is not None and exp != 0 and rel <= 1e-2 and is_correct_rounding(got_str, exp):
        return "S4", f"result correctly rounded to {sig_digits(got_str)} significant figure(s) (rel err <= 1 %)", rel
    return "S1", "", rel


def ratio_desc(got, exp):
    if exp == 0 or got == 0:
        return f"got {float(got):.6g}, expected {float(exp):.6g}"
    r = float(got / exp)
    lg = math.log10(abs(r))
    if abs(lg - round(lg)) < 1e-6 and round(lg) != 0:
        return f"off by factor 10^{round(lg)}"
    return f"ratio got/expected = {r:.7g}"


# ------------------------------------------------------------------------------------------------
# unit features (for grouping)
# ------------------------------------------------------------------------------------------------
SPECIAL_RE = re.compile(r"Cel|\[degF\]|\[degRe\]|\[pH\]|B\[|dB|Np|\[p'diop\]|%\[slope\]|\[hp_|\[kp_|bit_s|\[degR\]")


def unit_feature(u: str) -> str:
    if u is None:
        return "?"
    if u == "":
        return "empty string"
    a = U.analyse(u)
    if a["valid"]:
        if a.get("kind") == "special":
            return f"special unit ({a.get('special_atom')})"
        if a.get("kind") == "special_in_algebra":
            return "special unit in algebra"
        if a.get("kind") == "arbitrary":
            return "arbitrary unit (" + ",".join(a.get("arbitrary_atoms", [])[:1]) + ")"
        if "{" in u:
            return "annotation"
        if re.search(r"10[*^]", u):
            return "10* power"
        if u.startswith("/"):
            return "leading solidus"
        if re.search(r"eq|osm|mol", u):
            return "mol/eq/osm"
        if re.search(r"\[[^\]]+\]", u):
            return "bracketed customary atom " + re.search(r"\[[^\]]+\]", u).group(0)
        return "proper unit"
    err = a.get("error", "")
    ci = U.analyse(u, mode="ci")["valid"]
    if ci:
        return "valid only case-insensitively"
    if " " in u:
        return "contains whitespace"
    if any(ord(ch) > 127 for ch in u):
        return "non-ASCII"
    m = re.match(r"unknown unit symbol '([^']*)'", err)
    if m:
        return f"unknown symbol '{m.group(1)}'"
    return re.sub(r"'[^']*'", "'…'", err)[:60] or "invalid"


def special_pair(a, b):
    for u in (a, b):
        x = U.analyse(u) if u is not None else {"valid": False}
        if x.get("valid") and x.get("kind") == "special":
            return x.get("special_atom")
    return None


# ------------------------------------------------------------------------------------------------
# per-op classification -> (verdict, severity, pattern, got_desc)
#   verdict: pass | fail | unsupported | unconverted | unscorable
# ------------------------------------------------------------------------------------------------
def cls_validate(r, e):
    if r["status"] == "unsupported":
        return "unsupported", None, "", ""
    got_valid = r.get("valid") if r["status"] == "ok" else False
    got = f"valid={got_valid}" + (f" ({r['status']})" if r["status"] != "ok" else "")
    if r["status"] == "error" and e["valid"]:
        return "fail", "S3", f"crash on valid unit: {unit_feature(e['unit'])}", got + " " + r.get("msg", "")[:80]
    if bool(got_valid) == e["valid"]:
        return "pass", None, "", got
    if got_valid and not e["valid"]:
        return "fail", "S2", f"accepts invalid unit: {unit_feature(e['unit'])}", got
    return "fail", "S3", f"rejects valid unit: {unit_feature(e['unit'])}", got + " " + r.get("msg", "")[:80]


def cls_convert(r, e, fhirpath_engine=False):
    if r["status"] == "unsupported":
        return "unsupported", None, "", ""
    ok = r["status"] == "ok" and r.get("value") not in (None, "", "empty")
    got = (r.get("value") or "") + (f" '{r['unit']}'" if r.get("unit") else "") if ok else f"{r['status']}: {r.get('msg', '')[:100]}"
    if e["convertible"]:
        if not ok:
            sp = special_pair(e["from"], e["to"])
            feat = f"special unit ({sp})" if sp else (unit_feature(e["from"]) if unit_feature(e["from"]) != "proper unit" else unit_feature(e["to"]))
            return "fail", "S3", f"refuses valid conversion: {feat}", got
        g = to_frac(r["value"])
        if g is None:
            return "fail", "S3", "non-numeric result", got
        if fhirpath_engine and r.get("unit") not in (None, e["to"]):
            # toQuantity returned a quantity in another unit: physically right? (N1 wording tolerates unconverted)
            back = U.convert(r["value"], r["unit"], e["to"]) if U.analyse(r["unit"])["valid"] else {"ok": False}
            if back["ok"] and num_verdict(back["value"] if isinstance(back["value"], Fraction) else to_frac(str(back["value"])),
                                          to_frac(e["value_exact"]), None)[0] == "pass":
                return "unconverted", None, "toQuantity(unit) returned the quantity unconverted", got
            return "fail", "S1", f"returned unit '{r['unit']}' with a non-equivalent value", got
        x = to_frac(e["value_exact"])
        v, pat, rel = num_verdict(g, x, e.get("value"), r["value"])
        if v == "pass":
            return "pass", None, "", got
        if v == "S4":
            return "fail", "S4", pat, got
        sp = special_pair(e["from"], e["to"])
        if sp:
            return "fail", "S1", f"wrong special-unit conversion ({sp})", got
        if rel <= 0.5 and is_correct_rounding(r["value"], x):
            return "fail", "S1", "result rounded to too few significant figures (error > 1 %)", got
        return "fail", "S1", f"wrong conversion factor: {ratio_desc(g, x)}", got
    # not convertible
    if ok:
        if fhirpath_engine and r.get("unit") == e["from"] and to_frac(r["value"]) == to_frac(e["value"]):
            # FHIRPath toQuantity(unit) handing back the input unchanged (R6): hides the refusal, number still right
            return "fail", "S4", "toQuantity(non-convertible unit) returns the input unchanged", got
        if not (e["src_valid"] and e["dst_valid"]):
            bad = e["from"] if not e["src_valid"] else e["to"]
            return "fail", "S2", f"converts with invalid unit: {unit_feature(bad)}", got
        return "fail", "S2", f"converts non-commensurable units ({e.get('category', '')}: {e.get('reason', '')[:40]})", got
    return "pass", None, "", got


def cls_commensurable(r, e):
    if r["status"] == "unsupported":
        return "unsupported", None, "", ""
    got_c = r.get("commensurable") if r["status"] == "ok" else False
    got = f"commensurable={got_c}" + (f" ({r['status']})" if r["status"] != "ok" else "")
    if bool(got_c) == e["commensurable"]:
        return "pass", None, "", got
    if got_c:
        if not (e["src_valid"] and e["dst_valid"]):
            bad = e["from"] if not e["src_valid"] else e["to"]
            return "fail", "S2", f"commensurable with invalid unit: {unit_feature(bad)}", got
        return "fail", "S2", f"says non-commensurable units are commensurable ({e.get('category', '')})", got
    sp = special_pair(e["from"], e["to"])
    feat = f"special unit ({sp})" if sp else unit_feature(e["from"])
    return "fail", "S3", f"says commensurable units are not: {feat}", got


def cls_canonical(r, e):
    if r["status"] == "unsupported":
        return "unsupported", None, "", ""
    ok = r["status"] == "ok" and r.get("value") not in (None, "")
    got = f"{r.get('value')} '{r.get('unit')}'" if ok else f"{r['status']}: {r.get('msg', '')[:100]}"
    if not e["canonical_ok"]:
        if ok and not e["valid"]:
            return "fail", "S2", f"normalises invalid unit: {unit_feature(e['unit'])}", got
        if ok:
            return "fail", "S4", "normalises a unit with no canonical form", got
        return "pass", None, "", got
    if not ok:
        return "fail", "S3", f"fails to normalise valid unit: {unit_feature(e['unit'])}", got
    g = to_frac(r["value"])
    if g is None:
        return "fail", "S3", "non-numeric canonical value", got
    unit = r.get("unit")
    if unit is not None:
        a = U.analyse(unit)
        if not a["valid"] or a.get("kind") not in ("proper", "arbitrary"):
            return "unscorable", None, "canonical unit not parseable as UCUM", got
        if a["dims"] != e["dims"]:
            return "fail", "S1", f"wrong canonical dimension ({a['canonical_units']} vs {e['canonical_units']})", got
        g = g * a["factor"]
    x = to_frac(e["value_exact"])
    # rounding check only meaningful when the value is reported directly in canonical units (factor 1)
    gs = r["value"] if unit is None or U.analyse(unit).get("factor") == 1 else None
    v, pat, rel = num_verdict(g, x, e["value"], gs)
    if v == "pass":
        return "pass", None, "", got
    if v == "S4":
        return "fail", "S4", pat, got
    if e.get("kind") == "special":
        return "fail", "S1", f"wrong canonical value for special unit ({e['unit']})", got
    if gs is not None and rel < 0.5 and is_correct_rounding(gs, x):
        return "fail", "S1", "canonical value rounded to too few significant figures (error > 1 %)", got
    return "fail", "S1", f"wrong canonical factor: {ratio_desc(g, x)}", got


def fp_answer(r):
    if r["status"] in ("rejected", "error"):
        return "error"
    if r["status"] == "unsupported":
        return "unsupported"
    if r.get("rtype") == "quantity":
        return "quantity"
    v = r.get("value")
    return v if v in ("true", "false", "empty") else "other"


def cls_fhirpath(r, e):
    ans = fp_answer(r)
    got = ans if ans != "quantity" else f"{r.get('value')} '{r.get('unit')}'"
    if ans == "error":
        got = "error: " + r.get("msg", "")[:100]
    if ans == "unsupported":
        return "unsupported", None, "", ""
    rule, variant = e.get("rule", ""), e.get("variant", "")
    tag = f"[{rule} {variant}]"
    if e["expected"] == "quantity":
        if ans == "quantity":
            g = to_frac(r.get("value"))
            gu = r.get("unit")
            if g is None:
                return "fail", "S4", f"{tag} toQuantity returned a non-numeric quantity", got
            if gu == e["q_unit"]:
                v, pat, rel = num_verdict(g, to_frac(e["q_value_exact"]), e["q_from"][0], r.get("value"))
                if v == "pass":
                    return "pass", None, "", got
                if v == "S4":
                    return "fail", "S4", f"{tag} toQuantity {pat}", got
                sp = special_pair(e["q_from"][1], e["q_unit"])
                return "fail", "S1", f"{tag} toQuantity(unit) wrong value" + (f" (special {sp})" if sp else f": {ratio_desc(g, to_frac(e['q_value_exact']))}"), got
            if gu == e["q_from"][1] and g == to_frac(e["q_from"][0]):
                return "unconverted", None, f"{tag} toQuantity(unit) ignores the unit argument", got
            if gu and U.analyse(gu)["valid"]:
                back = U.convert(r["value"], gu, e["q_unit"])
                if back["ok"] and num_verdict(back["value"] if isinstance(back["value"], Fraction) else to_frac(str(back["value"])),
                                              to_frac(e["q_value_exact"]), None)[0] == "pass":
                    return "unconverted", None, f"{tag} toQuantity(unit) returned another equivalent unit", got
            return "fail", "S1", f"{tag} toQuantity(unit) returned a non-equivalent quantity", got
        sev = e["severity"].get(ans, "S3")
        what = "toQuantity(unit) unsupported/refused" if ans in ("empty", "error") else f"toQuantity returned {ans}"
        return "fail", sev, f"{tag} {what}", got
    if ans in e["accept"]:
        return "pass", None, "", got
    if ans == "quantity":
        gu = r.get("unit")
        if gu == e.get("q_from", [None, None])[1] and "quantity-unchanged" in e["severity"]:
            return "fail", e["severity"]["quantity-unchanged"], f"{tag} toQuantity(non-convertible unit) returns the input unchanged", got
        sev = e["severity"].get("quantity-relabelled", "S2")
        return "fail", sev, f"{tag} toQuantity(non-convertible/invalid unit) returns a quantity", got
    sev = e["severity"].get(ans)
    if sev is None:
        sev = "S4"
    # describe the root-cause-relevant shape
    exp = e["expected"]
    if rule.startswith("R1") or rule.startswith("R2"):
        if ans in ("true", "false"):
            what = f"wrong truth value for commensurable quantities (expected {exp}, got {ans})"
        else:
            what = f"no answer ({ans}) for commensurable quantities"
    elif rule.startswith("R3"):
        what = f"non-commensurable units: got {ans}"
    elif rule.startswith("R4"):
        what = f"invalid UCUM unit: got {ans}"
    elif rule.startswith("R7"):
        what = f"convertsToQuantity(unit): got {ans} (expected {exp})"
    elif rule.startswith("R8"):
        what = f"value without a UCUM code: got {ans}"
    else:
        what = f"got {ans}, expected {exp}"
    return "fail", sev, f"{tag} {what}", got


def cls_compare(r, e):
    if r["status"] == "unsupported":
        return "unsupported", None, "", ""
    ans = r.get("value") if r["status"] == "ok" else "empty"
    if ans in e["accept"] or (ans == "empty" and "error" in e["accept"]):
        return "pass", None, "", ans
    sev = e["severity"].get(ans) or e["severity"].get("error" if ans == "empty" else ans) or "S4"
    rule = e.get("rule", "")
    if rule.startswith("R1") or rule.startswith("R2"):
        what = f"compare API: wrong result for commensurable quantities (expected {e['expected']}, got {ans})"
    elif rule.startswith("R3"):
        what = f"compare API: non-commensurable units compared (got {ans})"
    else:
        what = f"compare API: invalid unit (got {ans})"
    return "fail", sev, what, ans


FHIRPATH_ENGINES = {"fhirpath-js", "medplum", "fhirpathpy", "firely-fhirpath", "hapi-fhirpath-r4", "hl7core-fhirpath-r5"}


def classify(impl, r, e):
    op = e["op"]
    if op == "validate":
        return cls_validate(r, e)
    if op == "convert":
        return cls_convert(r, e, impl in FHIRPATH_ENGINES)
    if op == "commensurable":
        return cls_commensurable(r, e)
    if op == "canonical":
        return cls_canonical(r, e)
    if op == "fhirpath":
        return cls_fhirpath(r, e)
    if op == "compare":
        return cls_compare(r, e)
    raise ValueError(op)


def case_input(e):
    op = e["op"]
    if op == "validate":
        return f"validate '{e['unit']}'"
    if op == "convert":
        return f"{e['value']} '{e['from']}' -> '{e['to']}'"
    if op == "commensurable":
        return f"commensurable('{e['from']}', '{e['to']}')"
    if op == "canonical":
        return f"canonical({e['value']} '{e['unit']}')"
    if op == "fhirpath":
        obs = e.get("obs")
        if obs:
            q = ", ".join(f"{k[4:]}={v}" for k, v in obs.items() if k != "obs_value")
            return f"{e['expr']}  [valueQuantity value={obs['obs_value']}{', ' + q if q else ''}]"
        return e["expr"]
    if op == "compare":
        return f"compare {e['value']} '{e['from']}' {e['cmp']} {e['value2']} '{e['to']}'"
    return json.dumps(e)


def case_expected(e):
    op = e["op"]
    if op == "validate":
        return "valid" if e["valid"] else "invalid"
    if op == "convert":
        if not e["convertible"]:
            return "refuse (" + e.get("reason", "")[:60] + ")"
        x = to_frac(e["value_exact"])
        return f"{float(x):.10g}" + (" (exact " + e["value_exact"] + ")" if "/" in e["value_exact"] else "")
    if op == "commensurable":
        return str(e["commensurable"]).lower()
    if op == "canonical":
        if not e["canonical_ok"]:
            return "refuse"
        return f"{float(to_frac(e['value_exact'])):.10g} {e['canonical_units']}"
    if op in ("fhirpath", "compare"):
        if e.get("expected") is None:
            return "ambiguous (" + e.get("ambiguity", "") + ")"
        if e["expected"] == "quantity":
            return f"{float(to_frac(e['q_value_exact'])):.10g} '{e['q_unit']}'"
        return e["expected"] + (f" (also ok: {','.join(a for a in e['accept'] if a != e['expected'])})" if len(e["accept"]) > 1 else "")
    return ""


# ------------------------------------------------------------------------------------------------
# root causes: automatic pattern -> human label, upstream issue (from scout/prior.md, never filed by us)
# Each entry: (impl regex, pattern regex, root cause label, upstream issue or "")
# Order matters: first match wins. Patterns not matched keep their automatic description.
# ------------------------------------------------------------------------------------------------
ROOT_CAUSES: list[dict] = []
RC_FILE = os.path.join(ROOT, "results", "root_causes.json")
if os.path.exists(RC_FILE):
    ROOT_CAUSES = json.load(open(RC_FILE))


def root_cause(x):
    """Map a disagreement row to a human root-cause label (results/root_causes.json, first match wins)."""
    for rc in ROOT_CAUSES:
        if re.search(rc["impl"], x["impl"]) and re.search(rc.get("pattern", ""), x["pattern"]) \
                and re.search(rc.get("input", ""), x["input"]) and re.search(rc.get("got", ""), x["got"]) \
                and (not rc.get("severity") or rc["severity"] == x["severity"]):
            return rc["label"], rc.get("issue", "")
    return "(unlabelled) " + x["pattern"], ""


# ------------------------------------------------------------------------------------------------
SUMMARY_HEAD = """# UCUM conformance audit: summary (work in progress)

Run date {date}. Raw runner output: `results/{date}/` (GitHub Actions artifacts, unmodified).
Generated by `score.py` from the corpora in `corpus/` and the root-cause labels in `results/root_causes.json`.
AI-built (Claude, Anthropic). Nothing here has been reported upstream yet; every candidate below still needs a
minimal standalone reproduction against the pinned release before anyone files it.

## What was run

16 implementation entry points, all versions pinned (resolved versions in `results/{date}/versions-*.txt`):

| layer | implementations |
|---|---|
| UCUM libraries | ucum-java 1.0.12, ucum-lhc 8.0.1, Fhir.Metrics 1.4.2, ucumvert 0.3.3 (Pint 0.26.2), octofhir-ucum 0.9.3, ucum-units 0.1.0, gofhir/ucum v4.5.4, mattwiller/mu v0.3.0, iimos/ucum v0.0.4 |
| search normalisation | HAPI FHIR 9.0.0 `UcumServiceUtil.getCanonicalForm` (resolves ucum-java 1.0.9) |
| FHIRPath engines | fhirpath.js 6.0.0, @medplum/core 5.2.18, fhirpathpy 3.0.2, Firely SDK 6.10.0, HAPI 9.0.0 `FhirContext.forR4().newFhirPath()` (org.hl7.fhir.r4 6.10.3), org.hl7.fhir.core 7.0.10 R5 `FHIRPathEngine` set up as the validator does (ucum-java 1.0.11) |

Corpora (`corpus/*.jsonl`, expectations in `*.expected.jsonl`):

- `functional` 588 cases: the official UcumFunctionalTests.xml (validation + conversion), re-expected with the exact oracle.
- `clinical` 1021 cases: 410 validations, 312 conversions and 299 derived commensurability checks of clinical units.
- `canonical` 428 cases: value + unit to canonical value + unit (what quantity search indexes).
- `fhirpath` 535 cases: `=`, `~`, `<`, `>`, `toQuantity(unit)`, `convertsToQuantity(unit)` on literals and on `Observation.valueQuantity` with and without `code` (rules and spec links: `corpus/FHIRPATH_RULES.md`).
- `compare` 108 cases: the native quantity-comparison API of Fhir.Metrics (`TryCompare`).

Expected values come from `oracle/ucum_oracle.py` (exact `Fraction` arithmetic over the UCUM 2.2 essence).
Cases with no unambiguous answer are marked `ambiguous` and excluded from every score: arbitrary units on both sides
(UCUM 24-25 vs the essence's `[IU] := 1 [iU]`), special units in algebra (`Cel/h`), numeric factors on special units
(`2.Cel`), `%[slope]`, grammar extensions, the empty string.

## Severity and numeric tolerance

- **S1** silently wrong number: a conversion / normalisation returns a wrong value, or a comparison returns the wrong truth value.
- **S2** accepts an invalid or dangerous unit, or treats non-commensurable units as commensurable.
- **S3** spurious reject of a valid unit, or a failed valid conversion / comparison (safe but unhelpful).
- **S4** precision, format or result-shape deviation without clinical harm.

Numbers: relative error <= 1e-9 passes; <= 1e-4 (0.01 %) is S4; a result that is the exact value correctly rounded to
its own significant digits with error <= 1 % is S4 (ucum-java's significant-figure model); anything else is S1.

## Runner caveats (read before quoting any number)

- Scores are not comparable across layers. FHIRPath engines receive the clinical conversions as `toQuantity(unit)` and
  the commensurability checks as `convertsToQuantity(unit)`, so one missing function produces hundreds of S3 rows; read
  the root-cause tables, not the totals.
- Approximated operations: Fhir.Metrics has no validate API (approximated by `TryCanonicalize`) and no
  commensurability API (approximated by `TryConvertTo`); ucum-lhc and iimos commensurability = "a 1-unit conversion
  succeeds"; ucum-units canonical value = `factor * v + offset` from `analyze()` (log units marked unsupported);
  octofhir canonical value = `convert(v, unit, canonical_unit)`; iimos has no canonical API.
- ucumvert canonical units are Pint base units (kg, not g) and are not UCUM strings, so those rows are "unscorable",
  not failures. ucumvert's `from_ucum` returns a Quantity whose magnitude carries UCUM numeric factors; run 1 of this
  harness dropped that magnitude (a harness bug, fixed before the run reported here).
- Firely FHIRPath computed booleans come back as `FPBoolean`; run 1 misread them (fixed).
- The core R5 runner uses `SimpleWorkerContext...fromNothing()` plus a UCUM service, like the validator, but without
  loading FHIR packages. HAPI's FhirPathR4 runs with the default `FhirContext` validation support.
- HAPI search normalisation is exercised through `UcumServiceUtil.getCanonicalForm`, not through a running JPA server;
  Medplum's server-side quantity search was not examined.
- Not covered: the `ucum` Rust crate 0.2.0 (MSRV 1.100), ucumate, CQL engines, Ontoserver / tx.fhir.org.
- Spec-literal oracle choices some readers will dispute: `0.5.mg` means 0 x 5 mg; `eq` = `mol` (so refusing
  mEq -> mmol is S3); `mol` is a dimensionless count; `MG` is valid (megagauss).
"""


def write_summary(out, md, md2, cand, date):
    """SUMMARY.md = SUMMARY_HEAD (method, severity, caveats) + generated tables + root causes by severity."""
    parts = [SUMMARY_HEAD.replace("{date}", date).rstrip() + "\n"]
    parts.append("## Scores per implementation\n\n`scored` excludes ambiguous and unsupported cases. "
                 "`unconverted` = toQuantity(unit) returned a physically equal quantity in another unit (tolerated, see corpus/FHIRPATH_RULES.md R5).\n")
    parts.append("\n".join(md) + "\n")
    names = {"S1": "S1: silently wrong number or truth value", "S2": "S2: accepts invalid / non-commensurable units",
             "S3": "S3: spurious reject / failed valid conversion", "S4": "S4: precision / format"}
    parts.append("## Root causes by severity\n\nOne row per (implementation, root cause); `count` = scored cases it explains. "
                 "Full list with two examples each: `candidates.csv`.\n")
    for sev in ("S1", "S2", "S3", "S4"):
        rows = [c for c in cand if c["severity"] == sev]
        if not rows:
            continue
        parts.append(f"### {names[sev]}\n")
        parts.append("| impl | root cause | count | example | upstream |\n|---|---|---|---|---|")
        for c in rows:
            ex = c["example_1"].replace("|", "\\|")
            parts.append(f"| {c['impl']} | {c['root_cause']} | {c['count']} | {ex} | {c['upstream_issue']} |")
        parts.append("")
    parts.append("## Per implementation and corpus\n\n" + "\n".join(md2) + "\n")
    with open(os.path.join(out, "SUMMARY.md"), "w") as f:
        f.write("\n".join(parts))


def load_jsonl(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def main(raw, out):
    os.makedirs(out, exist_ok=True)
    exp = {c: load_jsonl(os.path.join(ROOT, "corpus", f"{c}.expected.jsonl")) for c in CORPORA
           if os.path.exists(os.path.join(ROOT, "corpus", f"{c}.expected.jsonl"))}
    impls = sorted(d for d in os.listdir(raw) if os.path.isdir(os.path.join(raw, d)))
    stats = {}
    per_corpus = defaultdict(Counter)
    versions = {}
    rows = []
    for impl in impls:
        st = Counter()
        for corpus, el in exp.items():
            p = os.path.join(raw, impl, f"{corpus}.jsonl")
            if not os.path.exists(p):
                continue
            rl = load_jsonl(p)
            assert len(rl) == len(el), (impl, corpus, len(rl), len(el))
            for r, e in zip(rl, el):
                assert r["id"] == e["id"], (impl, corpus, r["id"], e["id"])
                versions.setdefault(impl, r.get("impl", impl))
                verdict, sev, pattern, got = classify(impl, r, e)
                amb = e.get("ambiguous", False)
                if amb:
                    st["ambiguous"] += 1
                elif verdict == "pass":
                    st["pass"] += 1
                elif verdict == "fail":
                    st[sev] += 1
                else:
                    st[verdict] += 1
                if not amb and verdict in ("pass", "fail"):
                    st["scored"] += 1
                pc = per_corpus[(impl, corpus)]
                pc["n"] += 1
                if amb:
                    pc["ambiguous"] += 1
                elif verdict == "pass":
                    pc["pass"] += 1; pc["scored"] += 1
                elif verdict == "fail":
                    pc[sev] += 1; pc["scored"] += 1
                else:
                    pc[verdict] += 1
                if verdict in ("fail", "unconverted", "unscorable") or (amb and verdict != "unsupported"):
                    rows.append({"impl": impl, "version": r.get("impl", impl), "corpus": corpus, "id": e["id"], "op": e["op"],
                                 "category": e.get("category", ""), "ambiguous": amb, "verdict": verdict, "severity": sev,
                                 "pattern": pattern, "input": case_input(e), "expected": case_expected(e), "got": got,
                                 "msg": r.get("msg", "")[:200]})
        stats[impl] = st
    with open(os.path.join(out, "disagreements.jsonl"), "w") as f:
        for x in rows:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")

    # scores
    hdr = ["impl", "version", "scored", "pass", "pass %", "S1", "S2", "S3", "S4", "unconverted", "unsupported", "ambiguous (excluded)"]
    table = []
    for impl in impls:
        st = stats[impl]
        sc = st["scored"]
        table.append([impl, versions.get(impl, ""), sc, st["pass"], f"{100 * st['pass'] / sc:.1f}" if sc else "-",
                      st["S1"], st["S2"], st["S3"], st["S4"], st["unconverted"], st["unsupported"], st["ambiguous"]])
    with open(os.path.join(out, "scores.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(hdr)
        w.writerows(table)
    md = ["| " + " | ".join(hdr) + " |", "|" + "---|" * len(hdr)]
    md += ["| " + " | ".join(str(x) for x in row) + " |" for row in table]
    md2 = ["| impl | corpus | scored | pass | S1 | S2 | S3 | S4 | unconverted | unsupported | ambiguous |", "|" + "---|" * 11]
    for (impl, corpus), pc in sorted(per_corpus.items()):
        md2.append(f"| {impl} | {corpus} | {pc['scored']} | {pc['pass']} | {pc['S1']} | {pc['S2']} | {pc['S3']} | {pc['S4']} | "
                   f"{pc['unconverted']} | {pc['unsupported']} | {pc['ambiguous']} |")
    with open(os.path.join(out, "scores.md"), "w") as f:
        f.write("## Per implementation\n\n" + "\n".join(md) + "\n\n## Per implementation and corpus\n\n" + "\n".join(md2) + "\n")

    # root-cause groups (scored disagreements only)
    groups = defaultdict(list)
    for x in rows:
        if x["ambiguous"] or x["verdict"] != "fail":
            continue
        label, issue = root_cause(x)
        groups[(x["impl"], label)].append((x, issue))
    cand = []
    for (impl, label), xs in groups.items():
        sev = min((x["severity"] for x, _ in xs), key=lambda s: SEV_ORDER[s])
        issue = next((i for _, i in xs if i), "")
        # examples: prefer the most severe, then clinical corpus, then distinct inputs
        pref = ["fhirpath", "clinical", "compare", "canonical", "functional"] if impl in FHIRPATH_ENGINES else ["clinical", "compare", "canonical", "fhirpath", "functional"]
        xs_sorted = sorted(xs, key=lambda t: (SEV_ORDER[t[0]["severity"]], pref.index(t[0]["corpus"]), t[0]["id"]))
        ex = []
        seen = set()
        for x, _ in xs_sorted:
            if x["input"] in seen:
                continue
            seen.add(x["input"])
            ex.append(x)
            if len(ex) == 2:
                break
        cand.append({"impl": impl, "version": xs[0][0]["version"], "root_cause": label, "severity": sev, "count": len(xs),
                     "severities": dict(Counter(x["severity"] for x, _ in xs)),
                     "corpora": ",".join(sorted({x["corpus"] for x, _ in xs})),
                     "example_1": f"{ex[0]['id']}: {ex[0]['input']} | expected {ex[0]['expected']} | got {ex[0]['got']}",
                     "example_2": f"{ex[1]['id']}: {ex[1]['input']} | expected {ex[1]['expected']} | got {ex[1]['got']}" if len(ex) > 1 else "",
                     "upstream_issue": issue})
    cand.sort(key=lambda c: (SEV_ORDER[c["severity"]], -c["count"], c["impl"]))
    with open(os.path.join(out, "candidates.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["impl", "version", "root_cause", "severity", "count", "severities", "corpora",
                                          "example_1", "example_2", "upstream_issue"])
        w.writeheader()
        for c in cand:
            w.writerow({**c, "severities": json.dumps(c["severities"])})
    m = re.search(r"\d{4}-\d{2}-\d{2}", os.path.abspath(raw))
    write_summary(out, md, md2, cand, m.group(0) if m else "(undated)")
    print(f"{len(impls)} impls, {len(rows)} disagreement rows, {len(cand)} root-cause groups", file=sys.stderr)
    print("\n".join(md))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
