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
| ucumvert | https://github.com/dalito/ucumvert/issues/90 |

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
