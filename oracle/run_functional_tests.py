#!/usr/bin/env python3
"""Run the official UCUM functional tests against ucum_oracle.py.

Numeric comparison: the files state outcomes at the precision of the inputs
("6.3 * 4 s/m -> 25"), so a numeric case PASSES when the exact oracle value is
within half a unit of the last stated digit of the expected outcome
(tolerant).  We also count how many are EXACTLY equal (exact).
Usage: run_functional_tests.py [tests.xml ...]  (writes results JSON next to this file)
"""
import decimal
import json
import os
import sys
import xml.etree.ElementTree as ET
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ucum_oracle as U  # noqa: E402


def half_ulp(s: str) -> Fraction:
    d = decimal.Decimal(s)
    return Fraction(1, 2) * Fraction(10) ** d.as_tuple().exponent if d.as_tuple().exponent < 0 \
        else Fraction(1, 2) * Fraction(10) ** d.as_tuple().exponent


def num_match(got, expected: str):
    exp = U.frac(expected)
    if isinstance(got, decimal.Decimal):
        got = Fraction(got)
    return abs(got - exp) <= half_ulp(expected), got == exp


def run(path):
    root = ET.parse(path).getroot()
    res = {}
    fails = []
    for section in root:
        tag = section.tag
        if tag == "history":
            continue
        st = res.setdefault(tag, {"total": 0, "pass": 0, "exact": 0})
        for c in section.findall("case"):
            st["total"] += 1
            cid = c.get("id")
            ok, exact, detail = False, False, ""
            if tag == "validation":
                a = U.analyse(c.get("unit"))
                ok = a["valid"] == (c.get("valid") == "true")
                exact = ok
                detail = a.get("error", "valid " + ",".join(a.get("flags", [])))
            elif tag == "displayNameGeneration":
                try:
                    got = U.display(c.get("unit"))
                except U.UcumError as e:
                    got = "ERROR " + str(e)
                ok = exact = got == c.get("display")
                detail = got
            elif tag == "conversion":
                r = U.convert(c.get("value"), c.get("srcUnit"), c.get("dstUnit"))
                if r["ok"]:
                    ok, exact = num_match(r["value"], c.get("outcome"))
                    detail = U.frac_to_str(Fraction(r["value"])) if r["ok"] else r["reason"]
                else:
                    detail = r["reason"]
            elif tag in ("multiplication", "division"):
                v1, v2 = U.frac(c.get("v1")), U.frac(c.get("v2"))
                a1, a2, ar = U.analyse(c.get("u1")), U.analyse(c.get("u2")), U.analyse(c.get("uRes") or "1")
                if all(x["valid"] and x.get("kind") in ("proper", "arbitrary") for x in (a1, a2, ar)):
                    if tag == "multiplication":
                        val, dims = v1 * v2 * a1["factor"] * a2["factor"], U.dims_mul(a1["dims"], a2["dims"])
                    else:
                        val, dims = v1 / v2 * a1["factor"] / a2["factor"], U.dims_mul(a1["dims"], a2["dims"], -1)
                    if dims == ar["dims"]:
                        got = val / ar["factor"]
                        ok, exact = num_match(got, c.get("vRes"))
                        detail = U.frac_to_str(got) + " " + c.get("uRes")
                    else:
                        detail = f"dims {U.dims_str(dims)} != {ar['canonical_units']}"
                else:
                    detail = "unit not proper/valid"
            st["pass"] += ok
            st["exact"] += exact
            if not ok:
                fails.append({"section": tag, "id": cid, "case": dict(c.attrib), "oracle": detail})
    return res, fails


if __name__ == "__main__":
    paths = sys.argv[1:] or [os.path.join(HERE, "data", "UcumFunctionalTests.xml")]
    allres = {}
    for p in paths:
        res, fails = run(p)
        allres[os.path.basename(p)] = {"summary": res, "failures": fails}
        print(os.path.basename(p))
        for k, v in res.items():
            print(f"  {k:24s} {v['pass']}/{v['total']} pass (exact-equal {v['exact']})")
        for f in fails:
            print("  FAIL", f["section"], f["id"], json.dumps(f["case"]), "->", f["oracle"])
    with open(os.path.join(HERE, "functional_test_results.json"), "w") as fh:
        json.dump(allres, fh, indent=1, default=str)
