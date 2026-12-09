#!/usr/bin/env python3
"""Independent sanity checks: oracle factors vs exact definitions from NIST SP 811 /
SI Brochure (values typed in here independently of ucum-essence.xml)."""
import os
import sys
from fractions import Fraction as F

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ucum_oracle as U  # noqa: E402

CHECKS = [  # (src, dst, exact factor)
    ("[in_i]", "m", F("0.0254")), ("[ft_i]", "m", F("0.3048")), ("[mi_i]", "m", F("1609.344")),
    ("[lb_av]", "kg", F("0.45359237")), ("[oz_av]", "g", F("28.349523125")), ("[gr]", "mg", F("64.79891")),
    ("[gal_us]", "L", F("3.785411784")), ("[foz_us]", "mL", F("29.5735295625")),
    ("atm", "Pa", F(101325)), ("bar", "Pa", F(100000)), ("mm[Hg]", "Pa", F("133.322")),
    ("cm[H2O]", "Pa", F("98.0665")), ("[psi]", "Pa", F("6894.757293168361336722673445346890693781")),
    ("cal", "J", F("4.184")), ("eV", "J", F("1.602176634e-19")), ("mol", "1", F("6.02214076e23")),
    ("h", "s", F(3600)), ("d", "s", F(86400)), ("a", "d", F("365.25")), ("L", "m3", F("0.001")),
    ("U", "kat", F(1, 60) * F("1e-6")), ("[ly]", "m", F(299792458) * F("365.25") * 86400),
    ("Gy", "J/kg", F(1)), ("Sv", "J/kg", F(1)), ("Bq", "/s", F(1)), ("Ci", "Bq", F("3.7e10")),
    ("[stone_av]", "[lb_av]", F(14)), ("[degR]", "K", F(5, 9)), ("Ao", "m", F("1e-10")),
]


def main():
    bad = 0
    for s, d, f in CHECKS:
        r = U.convert("1", s, d)
        if not r["ok"]:
            print("FAIL", s, d, r["reason"]); bad += 1; continue
        if s == "[psi]":  # lbf/in2 is not a terminating decimal; compare exactly to lbf/in2 derivation
            f = F("0.45359237") * F("9.80665") / F("0.0254") ** 2
        if r["factor"] != f:
            print("FAIL", s, d, r["factor"], "!=", f); bad += 1
    temps = [("37", "Cel", "[degF]", F("98.6")), ("-40", "[degF]", "Cel", F(-40)), ("0", "Cel", "K", F("273.15"))]
    for v, s, d, want in temps:
        r = U.convert(v, s, d)
        if r["value"] != want:
            print("FAIL", v, s, d, r["value"]); bad += 1
    print(f"selftest: {len(CHECKS) + len(temps) - bad}/{len(CHECKS) + len(temps)} pass")
    return bad


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
