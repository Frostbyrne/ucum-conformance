## Per implementation

| impl | version | scored | pass | pass % | S1 | S2 | S3 | S4 | unconverted | unsupported | ambiguous (excluded) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| fhir-metrics | Fhir.Metrics@1.4.2.0 | 2048 | 1725 | 84.2 | 29 | 42 | 222 | 30 | 0 | 0 | 70 |
| fhirpath-js | fhirpath.js@6.0.0 | 1112 | 1022 | 91.9 | 12 | 0 | 64 | 14 | 0 | 400 | 44 |
| fhirpathpy | fhirpathpy@3.0.2 | 1112 | 369 | 33.2 | 66 | 0 | 657 | 20 | 0 | 400 | 44 |
| firely-fhirpath | firely-net-sdk@6.10.0.0 | 1112 | 343 | 30.8 | 38 | 0 | 717 | 14 | 0 | 400 | 44 |
| gofhir | gofhir/ucum@v4.5.4 | 1970 | 1958 | 99.4 | 0 | 12 | 0 | 0 | 0 | 0 | 67 |
| hapi-fhirpath-r4 | hapi-FhirPathR4@9.0.0 (org.hl7.fhir.r4 6.10.3, ucum-java 1.0.9) | 1112 | 306 | 27.5 | 9 | 11 | 748 | 38 | 0 | 400 | 44 |
| hapi-ucumutil | hapi-UcumServiceUtil@9.0.0 (ucum-java 1.0.9) | 359 | 313 | 87.2 | 4 | 9 | 1 | 32 | 0 | 0 | 31 |
| hl7core-fhirpath-r5 | hl7-core-FHIRPathEngine-r5@7.0.10 (ucum-java 1.0.11, essence 2.2) | 1112 | 489 | 44.0 | 13 | 0 | 596 | 14 | 0 | 400 | 44 |
| iimos | iimos/ucum@v0.0.4 | 1573 | 1545 | 98.2 | 0 | 10 | 18 | 0 | 0 | 397 | 67 |
| medplum | @medplum/core@5.2.18 | 826 | 468 | 56.7 | 146 | 156 | 0 | 56 | 286 | 400 | 44 |
| mu | mattwiller/mu@v0.3.0 | 1970 | 1947 | 98.8 | 0 | 4 | 19 | 0 | 0 | 0 | 67 |
| octofhir-ucum | octofhir-ucum@0.9.3 (essence 2.2 2024-06-17) | 1970 | 1961 | 99.5 | 0 | 0 | 9 | 0 | 0 | 0 | 67 |
| ucum-java | ucum-java@1.0.12 (essence 2.2) | 1932 | 1861 | 96.3 | 27 | 19 | 3 | 22 | 0 | 0 | 67 |
| ucum-lhc | ucum-lhc@8.0.1 | 1970 | 1904 | 96.6 | 4 | 8 | 25 | 29 | 0 | 0 | 67 |
| ucum-units | ucum-units@0.1.0 | 1965 | 1961 | 99.8 | 0 | 4 | 0 | 0 | 0 | 5 | 67 |
| ucumvert | ucumvert@0.3.3 | 1732 | 1662 | 96.0 | 4 | 26 | 33 | 7 | 0 | 0 | 67 |

## Per implementation and corpus

| impl | corpus | scored | pass | S1 | S2 | S3 | S4 | unconverted | unsupported | ambiguous |
|---|---|---|---|---|---|---|---|---|---|---|
| fhir-metrics | canonical | 370 | 300 | 1 | 6 | 37 | 26 | 0 | 0 | 31 |
| fhir-metrics | clinical | 989 | 860 | 0 | 19 | 106 | 4 | 0 | 0 | 32 |
| fhir-metrics | compare | 105 | 47 | 28 | 12 | 18 | 0 | 0 | 0 | 3 |
| fhir-metrics | functional | 584 | 518 | 0 | 5 | 61 | 0 | 0 | 0 | 4 |
| fhirpath-js | clinical | 589 | 562 | 2 | 0 | 25 | 0 | 0 | 400 | 32 |
| fhirpath-js | fhirpath | 523 | 460 | 10 | 0 | 39 | 14 | 0 | 0 | 12 |
| fhirpathpy | clinical | 589 | 96 | 0 | 0 | 493 | 0 | 0 | 400 | 32 |
| fhirpathpy | fhirpath | 523 | 273 | 66 | 0 | 164 | 20 | 0 | 0 | 12 |
| firely-fhirpath | clinical | 589 | 90 | 0 | 0 | 499 | 0 | 0 | 400 | 32 |
| firely-fhirpath | fhirpath | 523 | 253 | 38 | 0 | 218 | 14 | 0 | 0 | 12 |
| gofhir | canonical | 397 | 394 | 0 | 3 | 0 | 0 | 0 | 0 | 31 |
| gofhir | clinical | 989 | 986 | 0 | 3 | 0 | 0 | 0 | 0 | 32 |
| gofhir | functional | 584 | 578 | 0 | 6 | 0 | 0 | 0 | 0 | 4 |
| hapi-fhirpath-r4 | clinical | 589 | 90 | 0 | 0 | 499 | 0 | 0 | 400 | 32 |
| hapi-fhirpath-r4 | fhirpath | 523 | 216 | 9 | 11 | 249 | 38 | 0 | 0 | 12 |
| hapi-ucumutil | canonical | 359 | 313 | 4 | 9 | 1 | 32 | 0 | 0 | 31 |
| hl7core-fhirpath-r5 | clinical | 589 | 90 | 0 | 0 | 499 | 0 | 0 | 400 | 32 |
| hl7core-fhirpath-r5 | fhirpath | 523 | 399 | 13 | 0 | 97 | 14 | 0 | 0 | 12 |
| iimos | canonical | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 397 | 31 |
| iimos | clinical | 989 | 966 | 0 | 5 | 18 | 0 | 0 | 0 | 32 |
| iimos | functional | 584 | 579 | 0 | 5 | 0 | 0 | 0 | 0 | 4 |
| medplum | clinical | 333 | 243 | 0 | 48 | 0 | 42 | 256 | 400 | 32 |
| medplum | fhirpath | 493 | 225 | 146 | 108 | 0 | 14 | 30 | 0 | 12 |
| mu | canonical | 397 | 378 | 0 | 1 | 18 | 0 | 0 | 0 | 31 |
| mu | clinical | 989 | 987 | 0 | 1 | 1 | 0 | 0 | 0 | 32 |
| mu | functional | 584 | 582 | 0 | 2 | 0 | 0 | 0 | 0 | 4 |
| octofhir-ucum | canonical | 397 | 390 | 0 | 0 | 7 | 0 | 0 | 0 | 31 |
| octofhir-ucum | clinical | 989 | 987 | 0 | 0 | 2 | 0 | 0 | 0 | 32 |
| octofhir-ucum | functional | 584 | 584 | 0 | 0 | 0 | 0 | 0 | 0 | 4 |
| ucum-java | canonical | 359 | 349 | 4 | 2 | 1 | 3 | 0 | 0 | 31 |
| ucum-java | clinical | 989 | 932 | 22 | 17 | 2 | 16 | 0 | 0 | 32 |
| ucum-java | functional | 584 | 580 | 1 | 0 | 0 | 3 | 0 | 0 | 4 |
| ucum-lhc | canonical | 397 | 362 | 2 | 4 | 0 | 29 | 0 | 0 | 31 |
| ucum-lhc | clinical | 989 | 958 | 2 | 4 | 25 | 0 | 0 | 0 | 32 |
| ucum-lhc | functional | 584 | 584 | 0 | 0 | 0 | 0 | 0 | 0 | 4 |
| ucum-units | canonical | 392 | 391 | 0 | 1 | 0 | 0 | 0 | 5 | 31 |
| ucum-units | clinical | 989 | 988 | 0 | 1 | 0 | 0 | 0 | 0 | 32 |
| ucum-units | functional | 584 | 582 | 0 | 2 | 0 | 0 | 0 | 0 | 4 |
| ucumvert | canonical | 159 | 152 | 0 | 3 | 4 | 0 | 0 | 0 | 31 |
| ucumvert | clinical | 989 | 932 | 4 | 19 | 28 | 6 | 0 | 0 | 32 |
| ucumvert | functional | 584 | 578 | 0 | 4 | 1 | 1 | 0 | 0 | 4 |
