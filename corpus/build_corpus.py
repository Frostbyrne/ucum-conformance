#!/usr/bin/env python3
"""Build the audit corpus (runner inputs + oracle expectations). Never hand-edit the outputs.

    python3 -I corpus/build_corpus.py            (from the repo root)

Writes, for each corpus NAME in {functional, clinical, canonical, fhirpath}:
    corpus/NAME.jsonl           runner input: flat {"k": "string"} objects (runners/README.md protocol)
    corpus/NAME.expected.jsonl  oracle expectation per id (same order), with "ambiguous" + reason

Sources:
  functional  official UcumFunctionalTests.xml (oracle/data), via runners/tools/functional_to_jsonl.py,
              re-expected with the exact oracle (oracle/ucum_oracle.py).
  clinical    oracle/clinical_cases.jsonl (validate + convert) plus one `commensurable` case per convert pair.
  canonical   quantity normalisation (what HAPI search indexing does): value+unit -> canonical value+unit.
  fhirpath    FHIRPath quantity suite (=, ~, <, >, toQuantity(unit), convertsToQuantity(unit)) on literals and on
              Observation.valueQuantity with / without `code`. Rules: corpus/FHIRPATH_RULES.md (R1..R9).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from fractions import Fraction

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "oracle"))
import ucum_oracle as U  # noqa: E402

OUT = os.path.join(ROOT, "corpus")
UCUM = "http://unitsofmeasure.org"


def fstr(f):
    """Exact rational as 'n/d' (or 'n'); inexact (Decimal, 60 digits) values as a decimal string."""
    if f is None:
        return None
    if not isinstance(f, Fraction):
        return str(f)
    return f"{f.numerator}/{f.denominator}" if f.denominator != 1 else str(f.numerator)


def write(name, cases, exps):
    assert [c["id"] for c in cases] == [e["id"] for e in exps]
    assert len({c["id"] for c in cases}) == len(cases), name
    for c in cases:
        assert all(isinstance(v, str) for v in c.values()), c
    with open(os.path.join(OUT, name + ".jsonl"), "w") as f:
        for c in cases:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    with open(os.path.join(OUT, name + ".expected.jsonl"), "w") as f:
        for e in exps:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    amb = sum(e["ambiguous"] for e in exps)
    print(f"{name}: {len(cases)} cases ({amb} ambiguous)", file=sys.stderr)


# --------------------------------------------------------------------------------------------
# shared oracle expectations
# --------------------------------------------------------------------------------------------
def unit_info(u):
    a = U.analyse(u)
    return a


def validate_expect(u):
    a = U.analyse(u)
    e = {"op": "validate", "unit": u, "valid": a["valid"], "kind": a.get("kind"),
         "flags": a.get("flags", []), "ambiguous": False, "ambiguity": ""}
    if not a["valid"]:
        e["valid_case_insensitive"] = U.analyse(u, mode="ci")["valid"]
        e["error"] = a.get("error", "")
    if "grammar_extension" in e["flags"]:
        e["ambiguous"], e["ambiguity"] = True, "annotation after a number or ')' is outside the BNF (oracle accepts as extension)"
    if a.get("kind") == "special_in_algebra":
        e["ambiguous"], e["ambiguity"] = True, "special unit in algebra: syntactically valid, no defined semantics (UCUM 22.1)"
    if u == "":
        e["ambiguous"], e["ambiguity"] = True, "empty string: BNF-invalid, but HL7 usage may read it as '1'"
    return e


def convert_expect(value, s, d):
    sa, da = U.analyse(s), U.analyse(d)
    e = {"op": "convert", "from": s, "to": d, "value": value, "src_valid": sa["valid"], "dst_valid": da["valid"],
         "src_kind": sa.get("kind"), "dst_kind": da.get("kind"), "ambiguous": False, "ambiguity": ""}
    rp = U.convert(value, s, d, arbitrary="pragmatic")
    rs = U.convert(value, s, d, arbitrary="strict")
    e["convertible"] = rp["ok"]
    if rp["ok"]:
        e["value_exact"] = fstr(rp["value"])
        e["exact"] = rp.get("exact", True)
        e["linear"] = rp.get("linear", True)
    else:
        e["reason"] = rp.get("reason", "")
    if rp["ok"] != rs["ok"]:
        e["ambiguous"], e["ambiguity"] = True, "arbitrary units: pragmatic reading converts, strict UCUM 25 reading refuses"
    for k in (sa, da):
        if k.get("kind") == "special_in_algebra":
            e["ambiguous"], e["ambiguity"] = True, "special unit in algebra (UCUM 22.1): no defined semantics"
        if "grammar_extension" in k.get("flags", []):
            e["ambiguous"], e["ambiguity"] = True, "annotation after a number or ')' (grammar extension)"
    if re.match(r"^\d+\.", s) and sa.get("kind") == "special" or re.match(r"^\d+\.", d) and da.get("kind") == "special":
        e["ambiguous"], e["ambiguity"] = True, "numeric factor on a special unit (2.Cel): oracle reads it as the UCUM 22.4 scale; not settled"
    if s != d and sa.get("kind") == "arbitrary" and da.get("kind") == "arbitrary" and rp["ok"]:
        # includes [IU] vs [iU] (essence: [IU] := 1 [iU]) and prefix-scaled forms (m[IU]/mL -> [IU]/L)
        e["ambiguous"], e["ambiguity"] = True, "arbitrary unit on both sides: UCUM 24-25 do not settle whether rescaling the same arbitrary unit is a conversion"
    if "%[slope]" in s or "%[slope]" in d:
        e["ambiguous"], e["ambiguity"] = True, "%[slope]: essence <function> says deg, definition text says rad"
    if s == "" or d == "":
        e["ambiguous"], e["ambiguity"] = True, "empty unit string"
    return e


# --------------------------------------------------------------------------------------------
# functional
# --------------------------------------------------------------------------------------------
def build_functional():
    tmpc, tmpe = os.path.join(OUT, ".f.cases.tmp"), os.path.join(OUT, ".f.exp.tmp")
    subprocess.run([sys.executable, "-I", os.path.join(ROOT, "runners/tools/functional_to_jsonl.py"),
                    os.path.join(ROOT, "oracle/data/UcumFunctionalTests.xml"), tmpc, tmpe], check=True)
    cases = [json.loads(l) for l in open(tmpc)]
    official = {}
    for l in open(tmpe):
        o = json.loads(l)
        if o.get("op") != "skip":
            official[o["id"]] = o
    os.remove(tmpc), os.remove(tmpe)
    exps = []
    for c in cases:
        if c["op"] == "validate":
            e = validate_expect(c["unit"])
            e["official_valid"] = official[c["id"]]["valid"]
            if e["official_valid"] != e["valid"]:
                e["ambiguous"], e["ambiguity"] = True, "official file and spec-literal oracle disagree (see oracle/SOURCES.md)"
        else:
            e = convert_expect(c["value"], c["from"], c["to"])
            e["official_value"] = official[c["id"]]["value"]
        e["id"] = c["id"]
        e["category"] = "functional-" + c["op"]
        e["corpus"] = "functional"
        exps.append({"id": e.pop("id"), **e})
    write("functional", cases, exps)


# --------------------------------------------------------------------------------------------
# clinical
# --------------------------------------------------------------------------------------------
def build_clinical():
    cases, exps, pairs = [], [], []
    for l in open(os.path.join(ROOT, "oracle/clinical_cases.jsonl")):
        d = json.loads(l)
        meta = {"category": d["category"], "note": d.get("note", ""), "trap": d.get("trap", ""), "corpus": "clinical"}
        if d["op"] == "validate":
            cases.append({"id": d["id"], "op": "validate", "unit": d["unit"]})
            e = validate_expect(d["unit"])
            assert e["valid"] == d["expected"]["valid"], d
        else:
            cases.append({"id": d["id"], "op": "convert", "from": d["src"], "to": d["dst"], "value": d["value"]})
            e = convert_expect(d["value"], d["src"], d["dst"])
            assert e["convertible"] == d["expected"]["convertible_pragmatic"], d
            pairs.append((d["id"], d["src"], d["dst"], meta, e))
        exps.append({"id": d["id"], **e, **meta})
    seen = set()
    for cid, s, t, meta, ce in pairs:
        if (s, t) in seen:
            continue
        seen.add((s, t))
        kid = "K" + cid[1:]
        cases.append({"id": kid, "op": "commensurable", "from": s, "to": t})
        e = {"op": "commensurable", "from": s, "to": t, "commensurable": ce["convertible"],
             "src_valid": ce["src_valid"], "dst_valid": ce["dst_valid"], "src_kind": ce["src_kind"], "dst_kind": ce["dst_kind"],
             "ambiguous": ce["ambiguous"], "ambiguity": ce["ambiguity"]}
        exps.append({"id": kid, **e, **meta})
    write("clinical", cases, exps)


# --------------------------------------------------------------------------------------------
# canonical (search normalisation)
# --------------------------------------------------------------------------------------------
CANON = [
    # (value, unit, category) -- clinically realistic values, varied significant figures
    ("37", "Cel", "temperature"), ("37.2", "Cel", "temperature"), ("38.5", "Cel", "temperature"), ("0", "Cel", "temperature"),
    ("-40", "Cel", "temperature"), ("98.6", "[degF]", "temperature"), ("100.4", "[degF]", "temperature"),
    ("212", "[degF]", "temperature"), ("32", "[degF]", "temperature"), ("-40", "[degF]", "temperature"),
    ("101", "[degF]", "temperature"), ("310.15", "K", "temperature"), ("37", "mCel", "temperature"),
    ("180", "mg/dL", "mass-concentration"), ("5.5", "mmol/L", "amount-concentration"), ("1.2", "mg/dL", "mass-concentration"),
    ("140", "mmol/L", "amount-concentration"), ("140", "meq/L", "amount-concentration"), ("4.5", "10*3/uL", "count"),
    ("250", "10*9/L", "count"), ("13.5", "g/dL", "mass-concentration"), ("6.5", "%", "fraction"), ("48", "mmol/mol", "fraction"),
    ("70", "[in_i]", "anthropometric"), ("5.5", "[ft_i]", "anthropometric"), ("150", "[lb_av]", "anthropometric"),
    ("12", "[oz_av]", "anthropometric"), ("72", "kg", "anthropometric"), ("1", "[lb_av]", "anthropometric"),
    ("120", "mm[Hg]", "pressure"), ("10", "cm[H2O]", "pressure"), ("101.325", "kPa", "pressure"),
    ("60", "mL/min/{1.73_m2}", "egfr"), ("2", "mg/kg/d", "dosing-rate"), ("0.5", "ug/kg/min", "dosing-rate"),
    ("2000", "kcal", "energy"), ("1", "a", "time"), ("1", "mo", "time"), ("2", "wk", "time"), ("90", "min", "time"),
    ("7.4", "[pH]", "log-special"), ("40", "U/L", "enzyme"), ("2", "ukat/L", "enzyme"), ("1", "[IU]/mL", "arbitrary"),
    ("10", "[iU]/L", "arbitrary"), ("1.5", "mg/mL", "mass-concentration"), ("0.9", "%{saline}", "fraction"),
    ("3", "{tbl}", "annotation"), ("500", "mg", "mass"), ("1", "mL", "volume"), ("1", "dL", "volume"),
    ("1", "L", "volume"), ("1", "cc", "invalid"), ("1", "mcg", "invalid"), ("1", "MG", "invalid"), ("1", "[degC]", "invalid"),
]


def canonical_expect(value, unit):
    a = U.analyse(unit)
    e = {"op": "canonical", "unit": unit, "value": value, "valid": a["valid"], "kind": a.get("kind"),
         "ambiguous": False, "ambiguity": ""}
    if not a["valid"]:
        e["canonical_ok"] = False
        e["error"] = a.get("error", "")
        return e
    if a["kind"] in ("proper", "arbitrary"):
        e["canonical_ok"] = True
        e["dims"] = a["dims"]
        e["canonical_units"] = a["canonical_units"]
        e["value_exact"] = fstr(U.frac(value) * a["factor"])
        e["exact"] = True
        if a["kind"] == "arbitrary":
            e["ambiguous"], e["ambiguity"] = True, "arbitrary unit: strict UCUM 25 gives it no canonical form"
    elif a["kind"] == "special":
        r = U.convert(value, unit, a["canonical_units"])
        e["canonical_ok"] = r["ok"]
        e["dims"] = a["dims"]
        e["canonical_units"] = a["canonical_units"]
        e["value_exact"] = fstr(r["value"]) if r["ok"] else None
        e["exact"] = r.get("exact", True)
    else:
        e["canonical_ok"] = False
        e["ambiguous"], e["ambiguity"] = True, "special unit in algebra"
    if "grammar_extension" in a.get("flags", []):
        e["ambiguous"], e["ambiguity"] = True, "grammar extension"
    return e


def build_canonical():
    cases, exps = [], []
    for i, (v, u, cat) in enumerate(CANON, 1):
        cid = f"N{i:03d}"
        cases.append({"id": cid, "op": "canonical", "unit": u, "value": v})
        exps.append({"id": cid, **canonical_expect(v, u), "category": cat, "corpus": "canonical"})
    # every valid, non-special unit in the clinical validate set at value 1 (canonical factor check)
    seen = {u for _, u, _ in CANON}
    n = len(cases)
    for l in open(os.path.join(ROOT, "oracle/clinical_cases.jsonl")):
        d = json.loads(l)
        if d["op"] != "validate" or d["unit"] in seen:
            continue
        seen.add(d["unit"])
        n += 1
        cid = f"N{n:03d}"
        cases.append({"id": cid, "op": "canonical", "unit": d["unit"], "value": "1"})
        exps.append({"id": cid, **canonical_expect("1", d["unit"]), "category": d["category"], "corpus": "canonical"})
    write("canonical", cases, exps)


# --------------------------------------------------------------------------------------------
# FHIRPath quantity suite (rules R1..R9 in corpus/FHIRPATH_RULES.md)
# --------------------------------------------------------------------------------------------
def lit(v, u):
    return f"{v} '" + u.replace("\\", "\\\\").replace("'", "\\'") + "'"


def ulit(u):
    return "'" + u.replace("\\", "\\\\").replace("'", "\\'") + "'"


def qual(u):
    """'valid' / 'invalid' / 'ambiguous' for a UCUM unit inside FHIRPath."""
    a = U.analyse(u)
    if not a["valid"]:
        return "invalid"
    if a.get("kind") == "special_in_algebra" or "grammar_extension" in a.get("flags", []):
        return "ambiguous"
    return "valid"


def relation(v1, u1, v2, u2):
    """Exact comparison of v1 u1 vs v2 u2: -1/0/1, 'noncomm', 'invalid', or 'ambiguous'."""
    q1, q2 = qual(u1), qual(u2)
    if "invalid" in (q1, q2):
        return "invalid"
    if "ambiguous" in (q1, q2):
        return "ambiguous"
    rp = U.convert(v2, u2, u1, arbitrary="pragmatic")
    rs = U.convert(v2, u2, u1, arbitrary="strict")
    if rp["ok"] != rs["ok"]:
        return "ambiguous"
    if not rp["ok"]:
        return "noncomm"
    if not rp.get("exact", True):
        return "ambiguous"
    x, y = U.frac(v1), rp["value"]
    return (x > y) - (x < y)


def cmp_expect(rel, op):
    """expected / accept-set / severity of each wrong answer for `a op b`. Rule ids -> FHIRPATH_RULES.md"""
    if rel == "ambiguous":
        return {"ambiguous": True, "ambiguity": "unit with no unambiguous UCUM reading (arbitrary/special-in-algebra/inexact)",
                "expected": None, "accept": [], "severity": {}, "rule": "R9"}
    if isinstance(rel, int):
        b = {"=": rel == 0, "~": rel == 0, "<": rel < 0, ">": rel > 0}[op]
        good, bad = ("true", "false") if b else ("false", "true")
        return {"expected": good, "accept": [good], "severity": {bad: "S1", "empty": "S3", "error": "S3"},
                "rule": "R1" if op in "=~" else "R2"}
    if rel == "noncomm":
        if op == "=":
            return {"expected": "empty", "accept": ["empty", "false"], "severity": {"true": "S2", "error": "S4"}, "rule": "R3"}
        if op == "~":
            return {"expected": "false", "accept": ["false", "empty"], "severity": {"true": "S2", "error": "S4"}, "rule": "R3"}
        return {"expected": "empty", "accept": ["empty", "error"], "severity": {"true": "S2", "false": "S2"}, "rule": "R3"}
    # invalid unit on either side
    if op == "=":
        return {"expected": "empty", "accept": ["empty", "error"], "severity": {"true": "S2", "false": "S4"}, "rule": "R4"}
    if op == "~":
        return {"expected": "false", "accept": ["false", "error"], "severity": {"true": "S2", "empty": "S4"}, "rule": "R4"}
    return {"expected": "empty", "accept": ["empty", "error"], "severity": {"true": "S2", "false": "S2"}, "rule": "R4"}


# (v1, u1, v2, u2, note)
PAIRS = [
    ("1", "g", "1000", "mg", "mass prefix"), ("0.5", "g", "500", "mg", "mass prefix"), ("1", "L", "1000", "mL", "volume prefix"),
    ("1", "mmol/L", "1000", "umol/L", "amount concentration"), ("100", "mg/dL", "1", "g/L", "mass concentration"),
    ("1", "kg", "1000", "g", "kg base"), ("37", "Cel", "98.6", "[degF]", "special affine Cel/[degF]"),
    ("37", "Cel", "310.15", "K", "special affine Cel/K"), ("120", "mm[Hg]", "15.99864", "kPa", "mm[Hg] exact factor"),
    ("4.5", "10*3/uL", "4.5", "10*9/L", "count units"), ("6.5", "%", "0.065", "1", "percent"), ("1", "h", "60", "min", "time"),
    ("1", "[lb_av]", "0.45359237", "kg", "avoirdupois pound exact"), ("70", "[in_i]", "177.8", "cm", "inch exact"),
    ("140", "meq/L", "140", "mmol/L", "eq = mol in UCUM 2.2"), ("1", "a", "365.25", "d", "Julian year"),
    ("2000", "kcal", "8368", "kJ", "thermochemical calorie"),
    ("500", "mg", "1", "g", "ordering"), ("1", "g", "999", "mg", "ordering"), ("0.9", "L", "1000", "mL", "ordering"),
    ("37.5", "Cel", "99", "[degF]", "ordering across Cel/[degF]"), ("101", "[degF]", "38", "Cel", "fever threshold"),
    ("140", "mm[Hg]", "18", "kPa", "ordering"), ("4", "10*3/uL", "4500", "/uL", "ordering counts"),
    ("1", "Cel", "1", "K", "special-as-linear trap"), ("50", "[degF]", "10", "Cel", "special-as-linear trap (50 F = 10 C)"),
    ("1", "g", "1", "mL", "mass vs volume"), ("100", "mg/dL", "5.5", "mmol/L", "mass vs amount"),
    ("10", "[IU]", "10", "U", "arbitrary vs enzyme unit"), ("1", "%", "1", "mg/dL", "dimensionless vs mass conc"),
    ("1", "U/L", "1", "u/L", "enzyme unit vs atomic mass unit"), ("1", "[IU]/mL", "1000", "[IU]/L", "same arbitrary unit"),
    ("1", "mcg", "1000", "ng", "invalid mcg"), ("5", "mg", "5", "MG", "case-insensitive spelling"),
    ("1", "cc", "1", "mL", "invalid cc"), ("1", "mg", "1", "mcg", "invalid mcg"),
]
OPS = ["=", "~", "<", ">"]

# toQuantity / convertsToQuantity: (value, unit, target)
TOQ = [
    ("1", "g", "mg"), ("500", "mg", "g"), ("150", "[lb_av]", "kg"), ("70", "[in_i]", "cm"), ("37", "Cel", "[degF]"),
    ("98.6", "[degF]", "Cel"), ("120", "mm[Hg]", "kPa"), ("5.5", "mmol/L", "umol/L"), ("4.5", "10*3/uL", "10*9/L"),
    ("6.5", "%", "1"), ("1", "mg", "ug"), ("0.4", "kg", "[lb_av]"), ("1", "mL", "uL"), ("2", "h", "min"),
    ("140", "meq/L", "mmol/L"),
    ("1", "g", "mL"), ("100", "mg/dL", "mmol/L"), ("10", "[IU]", "mg"), ("37", "Cel", "1"),
    ("1", "mg", "mcg"), ("1", "mg", "MG"), ("1", "Cel", "[degC]"),
]


def toq_expect(v, u, t):
    rel_q = (qual(u), qual(t))
    if "ambiguous" in rel_q:
        return {"ambiguous": True, "ambiguity": "ambiguous unit", "expected": None, "accept": [], "severity": {}, "rule": "R9"}
    if "invalid" in rel_q:
        return {"expected": "empty", "accept": ["empty", "error"], "q_from": [v, u], "severity": {"quantity-relabelled": "S2"},
                "rule": "R6"}
    r = U.convert(v, u, t)
    rs = U.convert(v, u, t, arbitrary="strict")
    if r["ok"] != rs["ok"]:
        return {"ambiguous": True, "ambiguity": "arbitrary unit", "expected": None, "accept": [], "severity": {}, "rule": "R9"}
    if not r["ok"]:
        return {"expected": "empty", "accept": ["empty", "error"], "q_from": [v, u],
                "severity": {"quantity-relabelled": "S2", "quantity-unchanged": "S4"}, "rule": "R6"}
    return {"expected": "quantity", "q_value_exact": fstr(r["value"]), "q_exact": r.get("exact", True), "q_unit": t, "q_from": [v, u],
            "accept": ["quantity"], "severity": {"quantity-wrong-value": "S1", "empty": "S3", "error": "S3"}, "rule": "R5"}


def ctq_expect(v, u, t):
    e = toq_expect(v, u, t)
    if e.get("ambiguous"):
        return e
    if e["expected"] == "quantity":
        # N1 5.5.7: implementations "may return false when the unit argument is used and it is different" -> false tolerated
        return {"expected": "true", "accept": ["true", "false"], "severity": {"empty": "S3", "error": "S3"}, "rule": "R7"}
    return {"expected": "false", "accept": ["false"], "severity": {"true": "S2", "empty": "S4", "error": "S4"}, "rule": "R7"}


def obs_fields(v, u, mode):
    f = {"obs_value": v}
    if mode == "code":
        f.update(obs_unit=u, obs_system=UCUM, obs_code=u)
    elif mode == "nocode":
        f.update(obs_unit=u, obs_system=UCUM)
    elif mode == "bare":
        pass
    return f


def nocode_adjust(e):
    """R8: FHIR R4 2.9.1.3 -- without a UCUM code, the FHIR Quantity does not map to System.Quantity.
    Preferred answer: empty (or error). An engine that reads `unit` as UCUM and answers correctly is tolerated."""
    if e.get("ambiguous"):
        return e
    e = dict(e)
    acc = set(e["accept"]) | {"empty", "error"}
    if e["expected"] in ("true", "false", "empty") and any(op in e.get("_op", "") for op in "=~"):
        # FHIR.Quantity without code vs System.Quantity are different types: N1 6.1.1/6.1.2 equality of
        # different types is false, so `false` is conformant for = and ~ (comparison of different types: error)
        acc.add("false")
    sev = {k: v for k, v in e["severity"].items() if k not in acc}
    e.pop("_op", None)
    e.update(expected="empty", accept=sorted(acc), severity=sev, rule=e["rule"] + "+R8")
    return e


def build_fhirpath():
    cases, exps = [], []

    def add(cid, expr, exp, note, obs=None, variant="literal"):
        if exp.get("expected") in ("true", "false"):
            # an engine that cannot answer a well-defined boolean question fails a valid comparison (S3)
            for k in ("empty", "error"):
                if k not in exp["accept"]:
                    exp["severity"].setdefault(k, "S3")
        c = {"id": cid, "op": "fhirpath", "expr": expr}
        if obs:
            c.update(obs)
        cases.append(c)
        exps.append({"id": cid, "op": "fhirpath", "expr": expr, "variant": variant, "note": note,
                     "ambiguous": exp.pop("ambiguous", False), "ambiguity": exp.pop("ambiguity", ""),
                     **exp, **({"obs": obs} if obs else {}), "category": "fhirpath-" + variant, "corpus": "fhirpath"})

    n = 0
    for v1, u1, v2, u2, note in PAIRS:
        rel = relation(v1, u1, v2, u2)
        for op in OPS:
            n += 1
            add(f"FP{n:03d}", f"({lit(v1, u1)}) {op} ({lit(v2, u2)})", cmp_expect(rel, op), note)
            n += 1
            add(f"FP{n:03d}", f"Observation.value {op} {lit(v2, u2)}", cmp_expect(rel, op), note,
                obs_fields(v1, u1, "code"), "obs-code")
            n += 1
            add(f"FP{n:03d}", f"Observation.value {op} {lit(v2, u2)}", nocode_adjust({**cmp_expect(rel, op), "_op": op}), note,
                obs_fields(v1, u1, "nocode"), "obs-nocode")
    # bare value (no unit/system/code) against a unit literal: must not be treated as that unit
    for v1, v2, u2 in [("500", "500", "mg"), ("37", "37", "Cel")]:
        for op in OPS:
            n += 1
            e = {"expected": "empty", "accept": ["empty", "error", "false"] if op in "=~" else ["empty", "error"],
                 "severity": {"true": "S2"} if op in "=~" else {"true": "S2", "false": "S2"}, "rule": "R8"}
            add(f"FP{n:03d}", f"Observation.value {op} {lit(v2, u2)}", e, "value without any unit", obs_fields(v1, "", "bare"), "obs-bare")
    # calendar durations (N1 6.1.1 / 6.1.2 examples)
    for expr, e in [("1 year = 1 'a'", {"expected": "false", "accept": ["false"], "severity": {"true": "S1"}, "rule": "R1-cal"}),
                    ("1 year ~ 1 'a'", {"expected": "true", "accept": ["true"], "severity": {"false": "S3", "empty": "S3"}, "rule": "R1-cal"}),
                    ("1 second = 1 's'", {"expected": "true", "accept": ["true"], "severity": {"false": "S1", "empty": "S3"}, "rule": "R1-cal"}),
                    ("7 days = 1 'wk'", {"expected": "true", "accept": ["true"], "severity": {"false": "S1", "empty": "S3"}, "rule": "R1-cal"})]:
        n += 1
        add(f"FP{n:03d}", expr, e, "calendar duration (spec example)")
    # decimal precision in ~ (N1 6.1.2: rounded to the least precise operand, here both 3 decimals)
    for expr, e in [("0.001 'mg' ~ 0.009 'mg'", {"expected": "false", "accept": ["false"], "severity": {"true": "S1"}, "rule": "R1-dec"}),
                    ("0.001 'mg' = 0.009 'mg'", {"expected": "false", "accept": ["false"], "severity": {"true": "S1"}, "rule": "R1-dec"}),
                    ("1.0 'g' ~ 1000 'mg'", {"expected": "true", "accept": ["true"], "severity": {"false": "S1", "empty": "S3"}, "rule": "R1"})]:
        n += 1
        add(f"FP{n:03d}", expr, e, "decimal precision")
    # toQuantity / convertsToQuantity
    m = 0
    for v, u, t in TOQ:
        m += 1
        add(f"TQ{m:03d}", f"({lit(v, u)}).toQuantity({ulit(t)})", toq_expect(v, u, t), "toQuantity(unit) literal")
        m += 1
        add(f"TQ{m:03d}", f"Observation.value.toQuantity({ulit(t)})", toq_expect(v, u, t), "toQuantity(unit) on valueQuantity",
            obs_fields(v, u, "code"), "obs-code")
        m += 1
        add(f"TQ{m:03d}", f"({lit(v, u)}).convertsToQuantity({ulit(t)})", ctq_expect(v, u, t), "convertsToQuantity(unit) literal")
        m += 1
        add(f"TQ{m:03d}", f"Observation.value.convertsToQuantity({ulit(t)})", ctq_expect(v, u, t),
            "convertsToQuantity(unit) on valueQuantity", obs_fields(v, u, "code"), "obs-code")
    write("fhirpath", cases, exps)


def build_compare():
    """Native quantity-comparison APIs of UCUM libraries (Fhir.Metrics TryCompare): literal PAIRS, ops = < >."""
    cases, exps = [], []
    n = 0
    for v1, u1, v2, u2, note in PAIRS:
        rel = relation(v1, u1, v2, u2)
        for op in ["=", "<", ">"]:
            n += 1
            cid = f"Q{n:03d}"
            cases.append({"id": cid, "op": "compare", "cmp": op, "from": u1, "value": v1, "to": u2, "value2": v2})
            e = cmp_expect(rel, op)
            # a library API has no "empty": a refusal (status rejected) plays that role
            exps.append({"id": cid, "op": "compare", "cmp": op, "from": u1, "value": v1, "to": u2, "value2": v2, "note": note,
                         "ambiguous": e.pop("ambiguous", False), "ambiguity": e.pop("ambiguity", ""), **e,
                         "category": "compare", "corpus": "compare"})
    write("compare", cases, exps)


if __name__ == "__main__":
    build_functional()
    build_clinical()
    build_canonical()
    build_fhirpath()
    build_compare()
