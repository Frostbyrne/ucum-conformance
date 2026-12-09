"""fhirpath-py (fhirpathpy) runner: python run.py cases.jsonl out.jsonl
fhirpathpy has no UCUM library: quantity conversion is a hand-written table
(calendar durations, m/cm/mm, lbs/kg). This records what FHIRPath users get."""
import json
import sys
from importlib.metadata import version

from fhirpathpy import evaluate
from fhirpathpy.models import models

MODEL = models["r4"]

IMPL = f"fhirpathpy@{version('fhirpathpy')}"


def obs(c):
    """op fhirpath (corpus/FHIRPATH_RULES.md): Observation.valueQuantity from the obs_* fields given."""
    if "obs_value" not in c:
        return None
    q = {"value": float(c["obs_value"]) if "." in c["obs_value"] else int(c["obs_value"])}
    for k in ("unit", "system", "code"):
        if "obs_" + k in c:
            q[k] = c["obs_" + k]
    return {"resourceType": "Observation", "status": "final", "code": {"text": "x"}, "valueQuantity": q}


def norm(v):
    if len(v) == 0:
        return {"value": "empty", "rtype": "empty"}
    if len(v) > 1:
        return {"value": f"multiple:{len(v)}", "rtype": "other"}
    x = v[0]
    if isinstance(x, bool):
        return {"value": str(x).lower(), "rtype": "boolean"}
    if hasattr(x, "value") and hasattr(x, "unit"):
        return {"value": str(x.value), "unit": str(x.unit).strip("'"), "rtype": "quantity"}
    if isinstance(x, dict) and "value" in x:
        return {"value": str(x["value"]), "unit": x.get("code", x.get("unit")), "rtype": "quantity"}
    return {"value": repr(x), "rtype": "other"}


def lit(u):
    return "'" + str(u).replace("\\", "\\\\").replace("'", "\\'") + "'"


def q(v, u):
    return f"({v} {lit(u)})"


def run(c):
    r = {"id": c["id"], "impl": IMPL, "op": c["op"], "status": "ok", "valid": None, "value": None,
         "unit": None, "commensurable": None, "msg": "", "expr": ""}
    op = c["op"]
    try:
        if op == "convert":
            r["expr"] = expr = f"{q(c['value'], c['from'])}.toQuantity({lit(c['to'])})"
            v = evaluate({}, expr)
            if len(v) == 1:
                x = v[0]
                r["value"] = str(getattr(x, "value", x))
                r["unit"] = str(getattr(x, "unit", "")).strip("'")
            else:
                r["status"] = "rejected"
        elif op == "commensurable":
            r["expr"] = expr = f"{q(1, c['from'])}.toQuantity({lit(c['to'])}).exists()"
            v = evaluate({}, expr)
            r["commensurable"] = v == [True]
        elif op == "compare":
            r["expr"] = expr = f"{q(c['value'], c['from'])} {c['cmp']} {q(c['value2'], c['to'])}"
            v = evaluate({}, expr)
            r["value"] = str(v[0]).lower() if v else "empty"
        elif op == "fhirpath":
            r["expr"] = c["expr"]
            res = obs(c)
            v = evaluate(res or {}, c["expr"], {}, MODEL)
            r.update(norm(v))
        else:
            r["status"] = "unsupported"
    except Exception as e:
        r["status"] = "rejected"
        r["msg"] = f"{type(e).__name__}: {e}"[:300]
    return r


def main():
    src = open(sys.argv[1]) if len(sys.argv) > 1 else sys.stdin
    dst = open(sys.argv[2], "w") if len(sys.argv) > 2 else sys.stdout
    for line in src:
        if line.strip():
            dst.write(json.dumps(run(json.loads(line))) + "\n")


if __name__ == "__main__":
    main()
