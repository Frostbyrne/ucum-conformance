"""Score runner output against expected.jsonl from functional_to_jsonl.py.
Conversion outcomes in the official tests are written to a stated precision ("0.160", "16.0", "25"):
a result passes if it equals the outcome after rounding to the outcome's significant digits.
Usage: python -I score_functional.py expected.jsonl result1.jsonl [result2.jsonl ...]"""
import json
import sys
from decimal import Decimal, ROUND_HALF_EVEN, InvalidOperation


def sig_digits(s):
    d = Decimal(s)
    return len(d.as_tuple().digits) if d != 0 else 1


def matches(got, want):
    try:
        g, w = Decimal(str(got)), Decimal(want)
    except (InvalidOperation, TypeError):
        return False
    if w == 0:
        return abs(g) < Decimal("1e-12")
    if sig_digits(want) > 15:
        # outcome written beyond binary64 precision (e.g. 30 digits of 4.pi.1e-7): relative 1e-12
        return abs(g - w) <= abs(w) * Decimal("1e-12")
    # quantize the result to the expected outcome's exponent (its last significant place)
    return g.quantize(Decimal(1).scaleb(w.as_tuple().exponent), rounding=ROUND_HALF_EVEN) == w


def main(exp_file, *results):
    exp = {}
    for line in open(exp_file):
        e = json.loads(line)
        if e.get("op") != "skip":
            exp[e["id"]] = e
    for f in results:
        tally = {"validate": [0, 0], "convert": [0, 0]}
        fails, impl = [], "?"
        for line in open(f):
            r = json.loads(line)
            e = exp.get(r["id"])
            if e is None:
                continue
            impl = r["impl"]
            op = e["op"]
            tally[op][1] += 1
            ok = (r["status"] == "ok" and r["valid"] == e["valid"]) if op == "validate" else (r["status"] == "ok" and matches(r["value"], e["value"]))
            tally[op][0] += ok
            if not ok:
                fails.append(r["id"])
        print(f"{impl:48s} validate {tally['validate'][0]}/{tally['validate'][1]}  convert {tally['convert'][0]}/{tally['convert'][1]}  fails: {' '.join(fails[:12])}{' ...' if len(fails) > 12 else ''}")


if __name__ == "__main__":
    main(*sys.argv[1:])
