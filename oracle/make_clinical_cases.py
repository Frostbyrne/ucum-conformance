#!/usr/bin/env python3
"""Generate oracle/clinical_cases.jsonl: clinically relevant UCUM cases with
expected outcomes computed by ucum_oracle.py (exact rational arithmetic).

Each line:
  {"id", "category", "op": "validate"|"convert", "unit" | ("src","dst","value"),
   "note", "trap", "expected": {...}}
"""
import json
import os
import sys
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ucum_oracle as U  # noqa: E402

V = []  # validation cases: (category, unit, note, trap)
C = []  # conversion cases: (category, value, src, dst, note, trap)


def v(cat, units, note="", trap=""):
    for u in (units if isinstance(units, (list, tuple)) else [units]):
        V.append((cat, u, note, trap))


def c(cat, value, src, dst, note="", trap=""):
    C.append((cat, value, src, dst, note, trap))


# ---------------------------------------------------------------- validation
v("lab-valid", ["mg/dL", "mg/dl", "g/dL", "g/L", "mg/L", "ug/L", "ug/dL", "ng/mL", "ng/dL", "ng/L",
                "pg/mL", "pg/L", "mmol/L", "mmol/l", "umol/L", "nmol/L", "pmol/L", "mol/L", "ug/mL",
                "mg/mL", "mosm/kg", "mosm/L", "meq/L", "meq/(24.h)", "mmol/(24.h)", "mg/(24.h)",
                "g/(24.h)", "mL/(24.h)", "mmol/mol", "mg/g", "ug/g", "mg/mmol", "umol/mmol", "fL", "fl",
                "pg", "um3", "mm/h", "s", "min", "h", "d", "wk", "mo", "a", "%", "[ppm]", "[ppb]",
                "kPa", "mm[Hg]", "cm[H2O]", "mbar", "atm", "[psi]", "Cel", "[degF]", "K",
                "kg", "g", "mg", "ug", "ng", "[lb_av]", "[oz_av]", "[in_i]", "[ft_i]", "cm", "m", "mm",
                "kg/m2", "m2", "mL/min", "L/min", "mL/s", "mL/h", "mL/kg", "mL/kg/h", "mL/min/kg",
                "mg/kg", "mg/kg/d", "mg/(kg.d)", "ug/kg/min", "ng/kg/min", "U/kg/h", "mg/m2", "mg/m2/d",
                "[drp]", "[drp]/min", "[tsp_us]", "[tbs_us]", "[foz_us]", "[cup_us]", "[gal_us]",
                "kcal", "kcal/d", "[Cal]", "kJ", "J", "W", "mV", "uV", "Ohm", "dyn.s/cm5",
                "dyn.s.cm-5", "[wood'U]", "L/(min.m2)", "mL/{beat}", "{beats}/min", "/min",
                "{breaths}/min", "Hz", "ng/mL/h", "ug/m3", "mm2", "cm2", "[ft_i]2", "[sft_i]",
                "mmol/kg{H2O}", "mosm/kg{H2O}", "[pH]", "B", "dB", "[MET]", "bit", "ar"],
  "common lab / clinical UCUM codes, expected valid")
v("count", ["10*3/uL", "10*9/L", "10*6/uL", "10*12/L", "/uL", "/L", "/mL", "/nL", "/pL", "10*3/mm3",
            "/mm3", "10*3/L", "10*6/L", "10^3/uL", "10^9/L", "10*3", "10*-3", "10^-3", "10*", "10^",
            "1000/uL", "/[HPF]", "/[LPF]", "[HPF]", "{cells}/uL", "{cells}/[HPF]", "/100{WBC}",
            "/100{cells}", "10*3{copies}/mL", "{copies}/mL", "[CFU]/mL", "{CFU}/mL", "[PFU]/mL"],
  "cell / particle count units")
v("enzyme-arbitrary", ["U/L", "U/mL", "mU/L", "mU/mL", "kU/L", "ukat/L", "nkat/L", "kat", "U",
                       "[IU]/L", "[iU]/L", "[IU]/mL", "m[IU]/L", "m[iU]/mL", "u[IU]/mL", "[IU]/kg",
                       "[IU]/d", "k[IU]/L", "[arb'U]/mL", "[USP'U]", "[USP'U]/mL", "[anti'Xa'U]/mL",
                       "[beth'U]", "[BAU]/mL", "[AU]/mL", "[Lf]", "[tb'U]", "[iU]", "[IU]"],
  "enzyme activity (U, kat) vs arbitrary/international units ([IU], [arb'U] ...)")
v("annotation", ["mL/min/{1.73_m2}", "mL/min/{1.73m2}", "mL/s/{1.73_m2}", "%{HbA1c}", "%{saturation}",
                 "g/g{creat}", "mg/g{creat}", "mg/mmol{creat}", "{score}", "{ratio}", "{index}",
                 "{tbl}", "{tablet}", "1{tablet}", "{#}/[HPF]", "mL{total}", "kg{dry_weight}", "{}",
                 "{RBC}/uL", "g/(8.h){shift}", "{a}.{b}", "mg{x}/dL"],
  "annotations (curly braces) carry no semantics (UCUM section 6, 12)")
v("grammar-expected-valid", ["mL/min/(173.10*-2.m2)", "m/s/s", "m.(s/kg)", "((mg))", "/mg", "1/d",
                             "1/2", "2.m", "10*3.5", "m-1", "m+1", "m1", "m0", "1", "mg/kg.d",
                             "g/24.h", "mL/min/1.73.m2", "0.5.mg", "1.5.mg", "(m){a}", "10{a}"],
  "syntactically valid; some have surprising meaning (left-to-right evaluation, '.' is only multiplication)")
v("trap-wrong-meaning", ["u/L", "pH", "C", "F", "K/uL", "Mg/dL", "ML", "Ml", "deg", "mg%", "g%", "Gy", "Pa",
                         "cd", "ft", "10.3/uL", "K/mm3", "N/A", "B[SPL]", "Np", "U/l", "dl", "kL", "Cel/h", "Cel2", "[pH].L"],
  "valid UCUM strings whose UCUM meaning differs from what a clinician probably meant",
  "a library or mapper that 'fixes' these silently, or a human who reads them naively")
v("invalid", ["mcg", "mcg/mL", "mcg/kg/min", "cc", "cc/h", "UG/DL", "MG/DL", "mg/DL", "Mg/DL", "IU/L", "IU",
              "iU", "IU/mL", "mIU/L", "mIU/mL", "uIU/mL", "kIU/L", "KU/L", "units/mL", "unit", "mEq/L",
              "mEQ/L", "MEQ/L", "mOsm/kg", "Osm", "10E3/uL", "10e3/uL", "x10*9/L", "10**3/uL", "10+3/uL",
              "k/uL", "M/uL", "thou/uL", "mmHg", "mm Hg", "mm_Hg", "mm[HG]", "mmhg",
              "cmH2O", "cm[H20]", "cmH20", "degC", "deg C", "°C", "C°", "degF", "F°", "[degC]", "cel",
              "CEL", "Celsius", "mg / dL", " mg/dL", "mg/dL ", "mg\tdL", "µg/L", "μg/L", "µmol/L",
              "mM", "uM", "nM", "M", "mmol/kg[H2O]", "mosm/kg[H2O]", "kg[H2O]", "gm", "gm/dL", "gr",
              "lb", "lbs", "in", "inch", "oz", "kg/m^2", "kg/m**2", "kg/(m^2)", "kg/sq.m",
              "mL/min/1.73m2", "mL/min/1.73 m2", "mL/min/1,73m2", "mL/24h", "g/24h", "mg/12h", "/24h",
              "hr", "hrs", "sec", "secs", "yr", "yrs", "day", "days", "week", "month", "year",
              "bpm", "beats/min", "/hpf", "/HPF", "hpf", "percent", "pct", "ppm", "ppb", "ohm",
              "Torr", "torr", "psi", "kpa", "KPa", "Kpa", "mosmol/kg", "CFU/mL", "copies/mL",
              "log10{copies}/mL", "gtt", "gtt/min", "tsp", "tbsp", "Cal", "kcals", "[iIU]", "mL/(kg.min",
              "mg//dL", "mg..dL", "mg/", "mg.", "(mg", "mg)", "{a}{b}", "mg{x", "mg}", "{", "mg{x}{y}",
              "mg{x y}", "mg{µ}", "[in_i", "in_i]", "[[in_i]]", "2m", "10m", "1e3", "1.5mg", "-1",
              "m-", "m.-2", "(/s)", "mg/(.L)", "%%", "% ", "NULL", "", "mg{a}dL", "rd"],
  "expected INVALID in case-sensitive UCUM (some are valid only in the case-insensitive variant)",
  "a library that accepts these (or guesses a meaning) is non-conformant")

# ---------------------------------------------------------------- conversion
mass_conc = ["g/L", "g/dL", "mg/dL", "mg/L", "ug/mL", "ug/dL", "ug/L", "ng/mL", "ng/dL", "ng/L", "pg/mL"]
for i, s in enumerate(mass_conc):
    for d in mass_conc[i + 1:]:
        c("mass-concentration", "1", s, d, "mass concentration prefix ladder (exact power of ten)")
amt_conc = ["mol/L", "mmol/L", "umol/L", "umol/mL", "nmol/L", "nmol/mL", "pmol/L", "pmol/mL", "mol/m3"]
for i, s in enumerate(amt_conc):
    for d in amt_conc[i + 1:]:
        c("amount-concentration", "1", s, d, "amount concentration prefix ladder")
for s, d in [("mg/dL", "mmol/L"), ("mmol/L", "mg/dL"), ("umol/L", "mg/dL"), ("ug/dL", "umol/L"),
             ("ng/mL", "nmol/L"), ("pmol/L", "ng/L"), ("mmol/L", "g/L"), ("g/dL", "mmol/L"),
             ("mol", "g"), ("mmol", "mg"), ("mg/(24.h)", "mmol/(24.h)")]:
    c("mass-vs-amount", "100", s, d, "mass <-> amount needs a molar mass: NOT a UCUM conversion",
      "library silently converts with a built-in molar mass, or with factor 1")
for s, d in [("mmol/L", "/L"), ("mmol/L", "10*9/L"), ("mol", "1"), ("mol", "10*23"), ("umol/L", "/mL"),
             ("mmol/L", "mol/m3"), ("meq/L", "mmol/L"), ("meq/L", "mol/L"), ("mosm/kg", "mmol/kg"),
             ("mosm/L", "meq/L"), ("meq", "mol")]:
    c("mol-is-dimensionless", "1", s, d,
      "UCUM: mol = 6.02214076e23 (dimensionless count), eq = osm = mol (valence / osmotic coefficient ignored)",
      "physically meaningless commensurability (mmol/L ~ cells/L), or meq treated as non-convertible")
for s, d in [("10*3/uL", "10*9/L"), ("10*6/uL", "10*12/L"), ("/uL", "10*9/L"), ("/uL", "/L"),
             ("10*3/uL", "/uL"), ("10*3/mm3", "10*9/L"), ("/mm3", "/uL"), ("10*3/uL", "/nL"),
             ("10*9/L", "/nL"), ("10*12/L", "/pL"), ("10*6/uL", "/pL"), ("10^3/uL", "10*9/L"),
             ("1000/uL", "10*9/L"), ("10*3/uL", "10*6/mL"), ("10*9/L", "10*6/mL"), ("{cells}/uL", "/uL"),
             ("{cells}/uL", "10*9/L"), ("10*6/L", "/mL"), ("10*3/uL", "%"), ("/[HPF]", "/[LPF]"),
             ("[CFU]/mL", "/mL"), ("{CFU}/mL", "/mL"), ("10*3{copies}/mL", "{copies}/mL")]:
    c("count", "4.5", s, d, "cell counts: 10*3/uL == 10*9/L etc.")
for s, d in [("%", "1"), ("%", "[ppm]"), ("[ppth]", "%"), ("mmol/mol", "%"), ("%{HbA1c}", "mmol/mol"),
             ("mg/kg", "[ppm]"), ("ug/kg", "[ppb]"), ("g/g{creat}", "mg/g{creat}"), ("mg/mmol{creat}", "mg/mmol"),
             ("%", "{ratio}"), ("mg/dL", "%"), ("g%", "g/dL"), ("mg%", "mg/dL"), ("g/dL", "%")]:
    c("fraction", "6.5", s, d, "dimensionless fractions; annotations ignored")
for s, d in [("U/L", "ukat/L"), ("U/L", "nkat/L"), ("ukat/L", "U/L"), ("mU/L", "U/L"), ("U", "umol/min"),
             ("U/L", "umol/(min.L)"), ("kU/L", "U/mL"), ("U", "kat"), ("U/L", "[IU]/L"), ("[IU]/L", "U/L"),
             ("[IU]/L", "/L"), ("[IU]", "1"), ("[IU]/L", "[iU]/L"), ("[IU]/mL", "[IU]/L"), ("m[IU]/L", "[IU]/L"),
             ("u[IU]/mL", "m[IU]/L"), ("m[IU]/mL", "[IU]/L"), ("k[IU]/L", "[IU]/mL"), ("[IU]/kg", "[IU]/g"),
             ("[arb'U]/mL", "[IU]/mL"), ("[USP'U]", "[IU]"), ("[USP'U]/mL", "[USP'U]/L"),
             ("[anti'Xa'U]/mL", "[IU]/mL"), ("[IU]", "ug"), ("[IU]/L", "mU/L"), ("[CFU]/mL", "[PFU]/mL"),
             ("[BAU]/mL", "[AU]/mL")]:
    c("enzyme-arbitrary", "250", s, d,
      "U is a proper unit (umol/min); [IU]/[iU] and *'U are arbitrary (section 24): never commensurable with U or with each other",
      "library treats IU as U (or as dimensionless), or converts between different arbitrary units")
for s, d in [("mm[Hg]", "kPa"), ("kPa", "mm[Hg]"), ("mm[Hg]", "Pa"), ("cm[H2O]", "mm[Hg]"), ("cm[H2O]", "kPa"),
             ("[psi]", "kPa"), ("atm", "mm[Hg]"), ("atm", "kPa"), ("bar", "kPa"), ("mbar", "cm[H2O]"),
             ("mm[Hg]", "[in_i'Hg]"), ("m[Hg]", "mm[Hg]"), ("mm[Hg]", "cm[H2O]")]:
    c("pressure", "120", s, d, "UCUM mm[Hg] := 133.322 Pa exactly (so 1 atm != 760 mm[Hg] exactly)")
for val in ["37", "0", "-40", "100", "38.5", "36.6", "41"]:
    c("temperature", val, "Cel", "[degF]", "affine special-unit conversion (section 21-23)",
      "library applies factor 9/5 without offset")
for val in ["98.6", "102.2", "32", "-40", "212"]:
    c("temperature", val, "[degF]", "Cel", "affine special-unit conversion")
for s, d, val in [("Cel", "K", "37"), ("K", "Cel", "310.15"), ("[degF]", "K", "98.6"), ("Cel", "[degRe]", "37"),
                  ("[degF]", "[degR]", "0"), ("[degR]", "K", "491.67"), ("mCel", "Cel", "37000"),
                  ("Cel", "mCel", "1"), ("Cel/h", "K/h", "1"), ("K/h", "Cel/h", "1"), ("Cel", "K/h", "1"),
                  ("Cel", "deg", "37"), ("[degF]", "Cel", "1"), ("Cel", "[degF]", "1"), ("2.Cel", "K", "1")]:
    c("temperature", val, s, d, "special units: affine; Cel/h has no UCUM semantics (section 22.1)",
      "temperature DIFFERENCES or rates converted affinely, or Cel treated as K")
for s, d in [("[in_i]", "cm"), ("[ft_i]", "m"), ("[in_i]", "[ft_i]"), ("[lb_av]", "kg"), ("[oz_av]", "g"),
             ("[lb_av]", "[oz_av]"), ("kg", "[lb_av]"), ("kg/m2", "[lb_av]/[in_i]2"), ("[lb_av]/[in_i]2", "kg/m2"),
             ("[ft_i]2", "m2"), ("[sft_i]", "[ft_i]2"), ("[mi_i]", "km"), ("[in_us]", "[in_i]"),
             ("[lb_av]", "[lb_tr]"), ("[gr]", "mg"), ("[stone_av]", "kg"), ("kg/m2", "g/cm2")]:
    c("anthropometric", "70", s, d, "international customary units (exact definitions)")
for s, d in [("mL/min/{1.73_m2}", "mL/min"), ("mL/min/{1.73_m2}", "mL/s"), ("mL/min/{1.73_m2}", "mL/s/{1.73_m2}"),
             ("mL/min/(173.10*-2.m2)", "mL/min/m2"), ("mL/min/1.73.m2", "mL/min"), ("mL/min/1.73.m2", "mL/min/m2"),
             ("mL/min/m2", "mL/min"), ("mL/min", "L/d"), ("mL/s", "mL/min")]:
    c("egfr", "60", s, d, "eGFR: {1.73_m2} is an annotation (no effect); '1.73' in a term is 1 x 73",
      "library interprets {1.73_m2} or 1.73.m2 as division by 1.73 m2")
for s, d in [("mg/kg/d", "mg/(kg.d)"), ("mg/kg/d", "mg/kg.d"), ("ug/kg/min", "mg/kg/h"), ("mg/kg/d", "ug/kg/min"),
             ("g/24.h", "g/d"), ("g/(24.h)", "g/d"), ("mg/(24.h)", "mg/d"), ("mL/h", "mL/min"), ("[drp]/min", "mL/h"),
             ("[drp]", "mL"), ("[tsp_us]", "mL"), ("[tbs_us]", "mL"), ("[foz_us]", "mL"), ("[cup_us]", "mL"),
             ("[gal_us]", "L"), ("[pt_us]", "mL"), ("L/min", "mL/s"), ("mL", "cm3"), ("mm3", "uL"), ("fL", "um3"),
             ("L", "dm3"), ("l", "L"), ("dL", "mL"), ("U/kg/h", "mU/kg/min"), ("mg/m2/d", "mg/m2/h"),
             ("ng/kg/min", "ug/kg/h"), ("mL/kg/h", "mL/kg/min"), ("[MET]", "mL/min/kg")]:
    c("dosing-rate", "2", s, d, "UCUM terms evaluate strictly left to right (section 7.4)",
      "mg/kg/d read as mg/(kg/d); g/24.h read as g/(24.h)")
for s, d in [("h", "min"), ("d", "h"), ("wk", "d"), ("mo", "d"), ("a", "d"), ("mo", "wk"), ("a", "mo"),
             ("/min", "Hz"), ("{beats}/min", "/min"), ("{beats}/min", "/s"), ("mm/h", "um/s")]:
    c("time", "1", s, d, "mo = mo_j = a_j/12 = 30.4375 d (mean Julian month), a = Julian year (365.25 d)",
      "month taken as 30 d or year as 365 d")
for s, d in [("kcal", "kJ"), ("[Cal]", "kcal"), ("cal", "J"), ("kcal/d", "W"), ("J", "W.s")]:
    c("energy", "2000", s, d, "cal = cal_th = 4.184 J")
for s, d, val in [("[pH]", "mol/L", "7.4"), ("[pH]", "nmol/L", "7.4"), ("[pH]", "mol/L", "7"), ("nmol/L", "[pH]", "40"),
                  ("Np", "B", "1"), ("B", "dB", "1"), ("dB", "B", "10"), ("B[SPL]", "Pa", "1")]:
    c("log-special", val, s, d, "logarithmic special units via their functions; not exact in general")
for s, d in [("MG/DL", "mg/dL"), ("Mg/dL", "mg/dL"), ("ML", "mL"), ("Ml", "mL"), ("u/L", "U/L"), ("pH", "[pH]"),
             ("mEq/L", "mmol/L"), ("mcg/mL", "ug/mL"), ("cc", "mL"), ("IU/L", "[IU]/L"), ("mmHg", "kPa"),
             ("degC", "K"), ("C", "K"), ("K/uL", "10*3/uL"), ("10^3/uL", "10*3/uL"), ("mg/dl", "mg/dL"),
             ("ug/dl", "ug/dL"), ("UG/DL", "ug/dL")]:
    c("trap", "1", s, d, "invalid or wrong-meaning source strings",
      "library accepts and converts these as if they meant the clinical unit")


def fs(f):
    return None if f is None else f"{f.numerator}/{f.denominator}" if f.denominator != 1 else str(f.numerator)


def val_expect(u):
    a = U.analyse(u)
    ci = U.analyse(u, mode="ci")
    e = {"valid": a["valid"], "valid_case_insensitive": ci["valid"]}
    if not a["valid"]:
        e["error"] = a["error"]
        return e
    e["flags"] = a.get("flags", [])
    e["kind"] = a.get("kind")
    e["annotations"] = a.get("annotations", [])
    if a.get("kind") in ("proper", "arbitrary"):
        e["canonical_units"] = a["canonical_units"]
        e["factor"] = fs(a["factor"])
        e["factor_decimal"] = U.frac_to_str(a["factor"])
        e["arbitrary_atoms"] = a["arbitrary_atoms"]
        e["display"] = a["display"]
    elif a.get("kind") == "special":
        e.update({k: a[k] for k in ("special_atom", "special_function", "special_scale", "canonical_units")})
    else:
        e["note"] = a.get("note")
    return e


def conv_expect(val, s, d):
    sa, da = U.analyse(s), U.analyse(d)
    e = {"src_valid": sa["valid"], "dst_valid": da["valid"]}
    if not (sa["valid"] and da["valid"]):
        e["convertible_pragmatic"] = e["convertible_strict"] = False
        e["reason"] = U.convert(val, s, d)["reason"]
        e["src_valid_case_insensitive"] = U.analyse(s, mode="ci")["valid"]
        return e
    for k, a in (("src", sa), ("dst", da)):
        e[k + "_canonical"] = a.get("canonical_units")
        e[k + "_kind"] = a.get("kind")
    e["commensurable"] = (sa.get("dims") is not None and sa.get("dims") == da.get("dims")
                          and "special_in_algebra" not in (sa["kind"], da["kind"]))
    rp = U.convert(val, s, d, arbitrary="pragmatic")
    rs = U.convert(val, s, d, arbitrary="strict")
    e["convertible_pragmatic"] = rp["ok"]
    e["convertible_strict"] = rs["ok"]
    if not rp["ok"]:
        e["reason"] = rp["reason"]
        return e
    if not rs["ok"]:
        e["reason_strict"] = rs["reason"]
    e["linear"] = rp["linear"]
    e["value_in"] = val
    if rp["linear"]:
        e["factor"] = fs(rp["factor"])
        e["factor_decimal"] = U.frac_to_str(rp["factor"])
    if isinstance(rp["value"], Fraction):
        e["value_out"] = U.frac_to_str(rp["value"])
        e["value_out_exact"] = fs(rp["value"])
        e["exact"] = True
    else:
        e["value_out"] = "~" + format(rp["value"].normalize(), "f")[:40]
        e["exact"] = False
    return e


def main():
    out = []
    seen = set()
    n = 0
    for cat, u, note, trap in V:
        if ("v", u) in seen:
            continue
        seen.add(("v", u))
        n += 1
        out.append({"id": f"V{n:03d}", "category": cat, "op": "validate", "unit": u, "note": note, "trap": trap,
                    "expected": val_expect(u)})
    n = 0
    for cat, val, s, d, note, trap in C:
        if ("c", val, s, d) in seen:
            continue
        seen.add(("c", val, s, d))
        n += 1
        out.append({"id": f"C{n:03d}", "category": cat, "op": "convert", "value": val, "src": s, "dst": d,
                    "note": note, "trap": trap, "expected": conv_expect(val, s, d)})
    with open(os.path.join(HERE, "clinical_cases.jsonl"), "w") as fh:
        for o in out:
            fh.write(json.dumps(o, ensure_ascii=False) + "\n")
    nv = sum(o["op"] == "validate" for o in out)
    print(f"{len(out)} cases: {nv} validate, {len(out) - nv} convert")
    print("validate valid:", sum(o["expected"]["valid"] for o in out if o["op"] == "validate"))
    print("convert ok pragmatic:", sum(o["expected"]["convertible_pragmatic"] for o in out if o["op"] == "convert"),
          "strict:", sum(o["expected"]["convertible_strict"] for o in out if o["op"] == "convert"))


if __name__ == "__main__":
    main()
