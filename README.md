# ucum-conformance

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25012455.svg)](https://doi.org/10.5281/zenodo.25012455)

A patient-safety audit of how open-source FHIR / clinical software handles UCUM units of
measure: unit validation, unit conversion, quantity normalisation for search, and FHIRPath quantity comparison.
Every implementation result is compared, case by case, with an independent exact-arithmetic oracle built directly
from the UCUM 2.2 `ucum-essence.xml`, and every disagreement is graded by clinical severity
(S1 silently wrong number > S2 accepts an invalid/dangerous unit > S3 spurious reject > S4 precision/format).

This repository was built by an AI system (Claude, by Anthropic) operating on behalf of the repository owner.
Findings have not yet been reviewed by the maintainers of the audited projects.

## Verified findings (2026-12-09)

Results page: https://frostbyrne.github.io/ucum-conformance/

| Project | What happens | Report |
|---|---|---|
| Medplum (@medplum/core 5.2.18) | FHIRPath quantity =, ~, <, > ignore units: 1 'g' = 1000 'mg' is false, 1 'kg' = 1 'L' is true, 500 'mg' > 1 'g' is true; fixed 0.01 tolerance (0.001 'mg' = 0.009 'mg' is true) | https://github.com/medplum/medplum/issues/11740 |
| HAPI FHIR 9.0.0 (R4 FHIRPath, org.hl7.fhir.r4 6.10.3) | >, >=, <= on UCUM quantity literals ignore units ((500 'mg') > (1 'g') is true); every quantity =, ~, < throws HAPI-0274 | not filed (HAPI AI policy); see OUTREACH.md |
| fhirpathpy 3.0.2 | Hard-coded conversion table rounds to integers: 500 'mg' = 1 'g' is true, 1 'L' = 1000 'mL' is false, 150 [lb_av] -> 69 kg; < and > raise TypeError | https://github.com/beda-software/fhirpath-py/issues/122 |
| Fhir.Metrics 1.4.2 (.NET) | TryCompare compares canonical strings, not values: 1 g vs 1000 mg unequal, -5 g > -1 g, g vs mL ordered; arbitrary units treated as dimensionless; bundles UCUM 1.9 (2013) | https://github.com/FirelyTeam/Fhir.Metrics/issues/52 |
| ucum-java 1.0.12 (HAPI, FHIR validator, CQL engine) | 37 Cel -> 98.33 [degF] at default precision (38 Cel -> 100.33, below a 100.4 fever cut-off); log units converted linearly (7.4 [pH] -> 7.4 mol/L); arbitrary units interconvertible ([IU]/L -> /L) | https://github.com/FHIR/Ucum-java/issues/68 |
| org.hl7.fhir.core 7.0.10 (R5 FHIRPath) | A UCUM Quantity with no code is read as unit '1' (6.5 '%' becomes 650 %); 37 'Cel' ~ 98.6 '[degF]' is false; toQuantity(unit) rejected at parse | https://github.com/hapifhir/org.hl7.fhir.core/issues/2949 |
| ucum-lhc 8.0.1 (fhirpath.js, cql-execution, LHC-Forms) | [LPF] converts as 1 [HPF] instead of 100 [HPF] (4.5 /[HPF] -> 4.5 /[LPF], exact 450); bundled data is UCUM 2.1, so [NTU]/[FNU] are rejected | https://github.com/LHNCBC/ucum-lhc/issues/63 |
| ucumvert 0.3.3 (Python, pint) | [Cal] is the small calorie (2000 [Cal] -> 2 kcal), [LPF] = 1, [in_i'Hg] +0.28 %, Np off by 2x, arbitrary units 1:1 | https://github.com/dalito/ucumvert/issues/90 |

Each finding was reproduced by an independent verifier with a standalone snippet against the latest release (`results/verify_results.json`).
Behaviour that follows a documented spec choice is not reported (for example, `~` in the least granular unit per the FHIRPath 3.1.0 ballot). See [`OUTREACH.md`](OUTREACH.md).

Layout:

- `oracle/` exact UCUM oracle (Python stdlib, `fractions.Fraction`), sources and self-tests
- `corpus/` generated test corpora (`build_corpus.py`) and the FHIRPath rules they rely on (`FHIRPATH_RULES.md`)
- `runners/` one runner per implementation, common JSONL protocol (`runners/README.md`)
- `.github/workflows/run.yml` one job per toolchain, then scoring (`score.py`)
- `results/` downloaded run artifacts, `SUMMARY.md`, `candidates.csv`

Current results: [`results/SUMMARY.md`](results/SUMMARY.md) (scores, root causes by severity, runner caveats) and
[`results/candidates.csv`](results/candidates.csv). Re-score locally with `python3 -I score.py results/2026-12-09 results`.
