"""Side-by-side view of several runner outputs for one case file.
Usage: python -I compare_results.py cases.jsonl out1.jsonl out2.jsonl ... [--diff-only]"""
import json
import sys


def cell(c, x):
    if x is None:
        return "-"
    if x["status"] != "ok":
        return x["status"][:3].upper()
    v = {"validate": x["valid"], "convert": x["value"], "canonical": f"{x['value']} {x['unit']}",
         "commensurable": x["commensurable"], "compare": x["value"]}.get(c["op"])
    return str(v)[:26]


def main(argv):
    diff_only = "--diff-only" in argv
    argv = [a for a in argv if a != "--diff-only"]
    cases = [json.loads(l) for l in open(argv[0]) if l.strip()]
    res = [{json.loads(l)["id"]: json.loads(l) for l in open(f) if l.strip()} for f in argv[1:]]
    names = [next(iter(r.values()))["impl"].split(" ")[0] if r else "?" for r in res]
    print("id\top\tcase\t" + "\t".join(names))
    for c in cases:
        desc = repr(c["unit"]) if "unit" in c else f"{c.get('value', '')} {c['from']} {c.get('cmp', '->')} {c.get('value2', '')} {c['to']}"
        cells = [cell(c, r.get(c["id"])) for r in res]
        if diff_only and len({x for x in cells if x not in ("UNS", "-")}) <= 1:
            continue
        print(f"{c['id']}\t{c['op']}\t{desc}\t" + "\t".join(cells))


if __name__ == "__main__":
    main(sys.argv[1:])
