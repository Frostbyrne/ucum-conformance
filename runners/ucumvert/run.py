"""ucumvert (UCUM grammar -> pint) runner: python run.py cases.jsonl out.jsonl"""
import json
import sys
from decimal import Decimal

import ucumvert
from ucumvert import InvalidUcumError, PintUcumRegistry, parse_ucum

ureg = PintUcumRegistry()
IMPL = f"ucumvert@{ucumvert.__version__}"


def unit(code):
    # NB: from_ucum returns a pint *Quantity* (documented), whose magnitude carries UCUM numeric factors
    # ("g/(24.h)" -> 0.04166 g/h, "1000/uL" -> 1000 /uL). Never pass it as a bare unit.
    return ureg.from_ucum(code)


def qty(value, code):
    """value (decimal string) of the UCUM unit `code` as a pint Quantity, keeping from_ucum's magnitude."""
    q = unit(code)
    v = float(Decimal(value))
    if q.magnitude == 1:
        return ureg.Quantity(v, q.units)  # also valid for offset units (degC), where v * q would raise
    return v * q


def value_in(q, code):
    """magnitude of Quantity q expressed in UCUM unit `code` (dividing out from_ucum's magnitude)."""
    d = unit(code)
    return q.to(d.units).magnitude / d.magnitude


def run(c):
    r = {"id": c["id"], "impl": IMPL, "op": c["op"], "status": "ok", "valid": None, "value": None,
         "unit": None, "commensurable": None, "msg": ""}
    op = c["op"]
    try:
        if op == "validate":
            try:
                parse_ucum(c["unit"])  # grammar check
                unit(c["unit"])        # every atom must also map to a pint definition
                r["valid"] = True
            except InvalidUcumError as e:
                r["valid"] = False
                r["msg"] = str(e).splitlines()[0][:300]
        elif op == "convert":
            r["value"] = repr(float(value_in(qty(c["value"], c["from"]), c["to"])))
        elif op == "canonical":
            q = qty(c.get("value", "1"), c["unit"]).to_base_units()
            r["value"] = repr(float(q.magnitude))
            r["unit"] = str(q.units)  # pint base units (kg, not UCUM's g) -- compare by dimension+factor
        elif op == "commensurable":
            r["commensurable"] = unit(c["from"]).dimensionality == unit(c["to"]).dimensionality
        elif op == "compare":
            a = qty(c["value"], c["from"])
            b = qty(c["value2"], c["to"]).to(a.units)
            x, y = a.magnitude, b.magnitude
            r["value"] = str({"=": x == y, "~": abs(x - y) <= 1e-9 * max(abs(x), abs(y)), "<": x < y, ">": x > y}[c["cmp"]]).lower()
        else:
            r["status"] = "unsupported"
    except Exception as e:  # pint DimensionalityError, OffsetUnitCalculusError, lark errors, ...
        r["status"] = "rejected"
        r["msg"] = f"{type(e).__name__}: {str(e).splitlines()[0] if str(e) else ''}"[:300]
    return r


def main():
    src = open(sys.argv[1]) if len(sys.argv) > 1 else sys.stdin
    dst = open(sys.argv[2], "w") if len(sys.argv) > 2 else sys.stdout
    for line in src:
        if line.strip():
            dst.write(json.dumps(run(json.loads(line))) + "\n")


if __name__ == "__main__":
    main()
