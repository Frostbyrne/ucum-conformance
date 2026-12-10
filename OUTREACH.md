# Outreach

Policy: one report per project, filed only for findings reproduced by an independent verifier with a standalone
snippet against the latest release. Search for duplicates first, check the venue's AI-contribution policy, and disclose AI authorship.
Not reported: behaviour that follows a documented spec choice. Example: fhirpath.js and the core engine evaluate `~` in the least granular unit,
as the FHIRPath 3.1.0 ballot specifies. Issues another report already covers (Ucum-java #41 and #21, Fhir.Metrics #1 and #7, ucum-lhc PR #61) are cross-referenced instead.

## Filed (2026-12-09)

| Project | Issue |
|---|---|
| Medplum | https://github.com/medplum/medplum/issues/11740 |
| org.hl7.fhir.core | https://github.com/hapifhir/org.hl7.fhir.core/issues/2949 |
| Ucum-java | https://github.com/FHIR/Ucum-java/issues/68 |
| Fhir.Metrics | https://github.com/FirelyTeam/Fhir.Metrics/issues/52 |
| fhirpath-py | https://github.com/beda-software/fhirpath-py/issues/122 |
| ucum-lhc (also covers fhirpath.js) | https://github.com/LHNCBC/ucum-lhc/issues/63 |
| ucumvert | https://github.com/dalito/ucumvert/issues/90 (**FIXED** 2026-12-09 in #91 for items 1-4; Np kept on ISO 80000-3 deliberately, documented) |

## Not filed: needs a human (HAPI FHIR)

hapifhir/hapi-fhir `AI_POLICY.md` forbids fully autonomous agents and AI-written issue text, so this project does
not post there. A human who has checked the repro can report it in their own words. The facts:

- HAPI 9.0.0 `FhirContext.forR4().newFhirPath()`: every quantity `=`, `~` and `<` throws
  `UnsupportedOperationException` HAPI-0274, because `HapiWorkerContext.getUcumService()` throws.
- `>`, `>=` and `<=` on two UCUM quantity literals compare the numbers only, so `(500 'mg') > (1 'g')` is true.
  The cause is in org.hl7.fhir.r4 6.10.3, where `opGreater` checks `.unit` rather than `.code`. Core 7.0.x already
  fixes this (PR #2759); HAPI still pins 6.10.3 (see #8940).
- `UcumServiceUtil`, which does quantity search normalisation, inherits the ucum-java temperature and log-unit
  errors (Ucum-java #68 / #41).
- Full verifier notes: `results/verify_results.json` (key `hapi`).

### Ready-to-adapt summary for HAPI FHIR (for the repository owner to rewrite in their own words)

HAPI's `AI_POLICY.md` requires issues to describe the problem in the reporter's own words, to name the AI tool and
how much it was used, and to put any AI text in a short quote block with human commentary. So do not paste this
as is. Before filing, re-run the snippet yourself.

- **Problem 1:** in HAPI 9.0.0, `FhirContext.forR4().newFhirPath()` cannot compare quantities with `=`, `~` or
  `<`. Each throws `UnsupportedOperationException` (HAPI-0274), because `HapiWorkerContext.getUcumService()` is not
  implemented.
- **Problem 2:** `>`, `>=` and `<=` between two UCUM quantity literals compare only the numbers. For example,
  `(500 'mg') > (1 'g')` evaluates to true. The cause is in org.hl7.fhir.r4 6.10.3 (`opGreater` reads `.unit`, which is
  null for UCUM literals, instead of `.code`). It is already fixed in org.hl7.fhir.core 7.0.x (PR #2759), but HAPI 9.0.0
  still depends on 6.10.3 (related: #8940).
- **Suggested ask:** move to a core version with the fix (or backport it), and have `getUcumService()` return a
  `UcumEssenceService` instead of throwing.
- **Minimal check** (Java, hapi-fhir-structures-r4 9.0.0):
  `FhirContext.forR4().newFhirPath().evaluate(new Patient(), "(500 'mg') > (1 'g')", BooleanType.class)`
  returns true. `"(1 'g') = (1000 'mg')"` throws HAPI-0274.
- **Disclosure line to adapt:** "I found this using an AI-assisted audit (Claude Code, by Anthropic, did the testing
  and drafting); I re-ran the snippet myself."

| 2026-12-09 | dalito/ucumvert#90: maintainer fixed items 1-4 in PR #91 ([Cal]=1 kcal_th, [LPF]=100 [HPF], [in_i'Hg]/[in_i'H2O], arbitrary units get own dimensions); item 5 (Np) kept as ISO 80000-3 by design | fixed upstream (4/5) |
| 2026-12-10 | LHNCBC/ucum-lhc#63: acknowledged by NLM maintainer (yuriy-sedinkin), will look into it | acknowledged |
