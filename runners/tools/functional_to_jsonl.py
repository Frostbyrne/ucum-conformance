"""Convert the official UCUM functional tests (UcumFunctionalTests.xml, as shipped in
FHIR/Ucum-java src/test/resources and ucum-org) to the runner JSONL protocol, plus an
expectations file. Usage: python -I functional_to_jsonl.py UcumFunctionalTests.xml cases.jsonl expected.jsonl
Only validation (section 1) and conversion (section 3) map onto runner ops; display names
(2), multiplication (4) and division (5) are kept in expected.jsonl with op 'skip'."""
import json
import sys
import xml.etree.ElementTree as ET


def main(src, cases_out, exp_out):
    root = ET.parse(src).getroot()
    n = {"validate": 0, "convert": 0, "skip": 0}
    seen = {}
    with open(cases_out, "w") as fc, open(exp_out, "w") as fe:
        for section in root:
            tag = section.tag
            for case in section.iter("case"):
                a = case.attrib
                # the XML reuses some ids (e.g. "k=1=010" three times): make them unique
                seen[a["id"]] = seen.get(a["id"], 0) + 1
                cid = "ft-" + a["id"] + ("" if seen[a["id"]] == 1 else f"#{seen[a['id']]}")
                if tag == "validation":
                    c = {"id": cid, "op": "validate", "unit": a["unit"]}
                    e = {"id": cid, "valid": a["valid"] == "true", "reason": a.get("reason", "")}
                elif tag == "conversion":
                    c = {"id": cid, "op": "convert", "from": a["srcUnit"], "to": a["dstUnit"], "value": a["value"]}
                    e = {"id": cid, "value": a["outcome"]}
                else:
                    n["skip"] += 1
                    fe.write(json.dumps({"id": cid, "op": "skip", "section": tag, **a}) + "\n")
                    continue
                n[c["op"]] += 1
                fc.write(json.dumps(c) + "\n")
                fe.write(json.dumps({"op": c["op"], **e}) + "\n")
    print(n, file=sys.stderr)


if __name__ == "__main__":
    main(*sys.argv[1:4])
