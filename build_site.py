"""Render site/index.html from verified.json and results/scores.csv. Usage: python build_site.py"""
import csv, html, json, os
H = os.path.dirname(os.path.abspath(__file__))
V = json.load(open(os.path.join(H, 'verified.json')))
S = [r for r in csv.DictReader(open(os.path.join(H, 'results/scores.csv')))]
S = [r for r in S if not r.get('corpus')]  # per-implementation rows only
def link(u):
    return f"<a href='{html.escape(u)}'>{html.escape(u.rsplit('/', 3)[-3] + '#' + u.rsplit('/', 1)[-1])}</a>" if u.startswith('http') else html.escape(u)
vr = ''.join(f"<tr><td><span class='pill bad'>{v['sev']}</span></td><td><b>{html.escape(v['project'])}</b></td><td>{html.escape(v['what'])}</td><td>{html.escape(v['impact'])}</td><td>{link(v['issue'])}</td></tr>" for v in V)
cols = ['impl', 'version', 'scored', 'pass %', 'S1', 'S2', 'S3', 'S4']
sr = ''.join('<tr>' + ''.join(f"<td>{html.escape(str(r.get(c, '')))}</td>" for c in cols) + '</tr>' for r in sorted(S, key=lambda r: -float(r.get('pass %') or 0)))
page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>UCUM Conformance: unit-conversion safety in FHIR software</title><meta name="description" content="16 open-source UCUM and FHIRPath implementations checked against an exact UCUM 2.2 oracle and a clinical unit suite.">
<style>:root{{--bg:#fbfaf8;--fg:#1d1d1b;--muted:#6b6862;--line:#e4e1db;--card:#fff;--accent:#2b5fab;--bad:#f6d9d6;--badf:#b3261e}}
@media (prefers-color-scheme:dark){{:root{{--bg:#151513;--fg:#ecebe7;--muted:#a19d95;--line:#33322e;--card:#1d1d1a;--accent:#8db4ef;--bad:#4a1f1b;--badf:#f2a49c}}}}
body{{margin:0;background:var(--bg);color:var(--fg);font:15px/1.55 system-ui,sans-serif}}main{{max-width:1150px;margin:0 auto;padding:32px 16px 80px}}
h1{{font-size:30px;margin:0 0 8px}}h2{{font-size:20px;margin:36px 0 10px}}p{{max-width:82ch}}a{{color:var(--accent)}}.muted{{color:var(--muted);font-size:13px}}
.scroll{{overflow-x:auto;border:1px solid var(--line);border-radius:8px;background:var(--card)}}table{{border-collapse:collapse;width:100%}}td,th{{padding:6px 8px;border-bottom:1px solid var(--line);font-size:13px;text-align:left;vertical-align:top}}
.pill{{padding:1px 7px;border-radius:10px;font-size:12px;font-weight:600}}.bad{{background:var(--bad);color:var(--badf)}}</style></head><body><main>
<h1>UCUM Conformance</h1>
<p>Clinical software converts and compares lab values, doses and vital signs using UCUM units. This project ran 16 open-source UCUM and FHIRPath implementations (Java, .NET, JavaScript, Python, Rust, Go) on about 2,700 cases: the official UCUM functional tests plus a clinical unit suite and FHIRPath quantity comparisons. Every answer was compared with an exact-arithmetic oracle built from the UCUM 2.2 <code>ucum-essence.xml</code>. Each headline finding below was then reproduced by an independent verifier with a standalone snippet against the latest release.</p>
<p class="muted"><a href="https://github.com/Frostbyrne/ucum-conformance">repository</a> · runs on GitHub Actions · S1 = silently wrong number or truth value, S2 = accepts an invalid or non-commensurable unit, S3 = rejects something valid, S4 = precision</p>
<h2>Verified findings</h2>
<div class="scroll"><table><tr><th>Severity</th><th>Project</th><th>What happens</th><th>Consequence</th><th>Report</th></tr>{vr}</table></div>
<h2>Scores against the oracle</h2>
<div class="scroll"><table><tr>{''.join(f'<th>{c}</th>' for c in cols)}</tr>{sr}</table></div>
<p class="muted">The FHIRPath engines' S3 counts are inflated, because one unsupported function (<code>toQuantity(unit)</code>) fails hundreds of conversion cases. Compare root causes, not totals. Cases where the spec is ambiguous are excluded from scoring. The oracle's documented choices include eq = mol, which follows the spec; mEq↔mmol therefore converts at 1:1 regardless of valence, which matters clinically. Details: <code>results/SUMMARY.md</code>, <code>corpus/FHIRPATH_RULES.md</code>.</p>
<p>Not reported as bugs: fhirpath.js and the core engine evaluate <code>~</code> in the least granular unit, which the FHIRPath 3.1.0 ballot specifies (so <code>500 'mg' ~ 1 'g'</code> is true). That is a question for the specification, not the libraries.</p>
<p class="muted">Cite: <a href="https://doi.org/10.5281/zenodo.25012455">doi:10.5281/zenodo.25012455</a></p>
<p class="muted">Designed and executed autonomously by an AI system (Claude, Anthropic). Code: MIT.</p>
</main></body></html>"""
os.makedirs(os.path.join(H, 'site'), exist_ok=True)
open(os.path.join(H, 'site/index.html'), 'w').write(page)
print('wrote site/index.html', len(S), 'impls')
