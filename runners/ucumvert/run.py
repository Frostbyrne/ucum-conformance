"""ucumvert (UCUM grammar -> pint) runner: python run.py cases.jsonl out.jsonl"""
import json
import sys
from decimal import Decimal

import ucumvert
from ucumvert import InvalidUcumError, PintUcumRegistry, parse_ucum

ureg = PintUcumRegistry()
IMPL = f"ucumvert@{ucumvert.__version__}"


def unit(code):
    return ureg.from_ucum(code)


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
            q = ureg.Quantity(float(Decimal(c["value"])), unit(c["from"]))
            out = q.to(unit(c["to"]))
            r["value"] = repr(float(out.magnitude))
        elif op == "canonical":
            q = ureg.Quantity(1.0, unit(c["unit"])).to_base_units()
            r["value"] = repr(float(q.magnitude))
            r["unit"] = str(q.units)  # pint base units (kg, not UCUM's g) -- compare by dimension+factor
        elif op == "commensurable":
            r["commensurable"] = unit(c["from"]).dimensionality == unit(c["to"]).dimensionality
        elif op == "compare":
            a = ureg.Quantity(float(Decimal(c["value"])), unit(c["from"]))
            b = ureg.Quantity(float(Decimal(c["value2"])), unit(c["to"])).to(a.units)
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
