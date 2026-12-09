# ucum-conformance

**Work in progress.** A patient-safety audit of how open-source FHIR / clinical software handles UCUM units of
measure: unit validation, unit conversion, quantity normalisation for search, and FHIRPath quantity comparison.
Every implementation result is compared, case by case, with an independent exact-arithmetic oracle built directly
from the UCUM 2.2 `ucum-essence.xml`, and every disagreement is graded by clinical severity
(S1 silently wrong number > S2 accepts an invalid/dangerous unit > S3 spurious reject > S4 precision/format).

This repository was built by an AI system (Claude, by Anthropic) operating on behalf of the repository owner.
Results are preliminary and have not yet been reviewed by the maintainers of the audited projects; treat every
finding as a candidate until it has been reproduced against the pinned release with a minimal standalone snippet.

Layout:

- `oracle/` exact UCUM oracle (Python stdlib, `fractions.Fraction`), sources and self-tests
- `corpus/` generated test corpora (`build_corpus.py`) and the FHIRPath rules they rely on (`FHIRPATH_RULES.md`)
- `runners/` one runner per implementation, common JSONL protocol (`runners/README.md`)
- `.github/workflows/run.yml` one job per toolchain, then scoring (`score.py`)
- `results/` downloaded run artifacts, `SUMMARY.md`, `candidates.csv`

Current results: [`results/SUMMARY.md`](results/SUMMARY.md) (scores, root causes by severity, runner caveats) and
[`results/candidates.csv`](results/candidates.csv). Re-score locally with `python3 -I score.py results/2026-12-09 results`.
