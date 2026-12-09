# Oracle sources and validation record

Retrieved 2026-12-09. All files are in `oracle/data/`, unmodified.

| File | URL | Version / revision | sha256 |
|---|---|---|---|
| `ucum-essence.xml` | https://raw.githubusercontent.com/ucum-org/ucum/main/ucum-essence.xml | UCUM **2.2**, `revision-date="2024-06-17"`; last commit to the file was ucum-org/ucum `f214f6da4e060690f1dca21873d535c35cd9793` (2024-06-25). GitHub release v2.2 (2024-06-28) is the latest release. Byte-identical to the copy shipped in FHIR/Ucum-java `src/main/resources/ucum-essence.xml` (master, 2026-12-09). | `dfccea1b5dc284245ebae97edd1dc03c45864da4e87df55bc9851797b4fd0b61` |
| `UcumFunctionalTests.xml` (**primary**) | https://raw.githubusercontent.com/FHIR/Ucum-java/master/src/test/resources/UcumFunctionalTests.xml | last changed in FHIR/Ucum-java commit `f4ccc581f49b58945d47d601945731111ce7324a` (2026-12-03, "parser fixes"; added the `g-01..g-28` grammar cases). Newest history entry inside the file is 3-Feb 2021. | `ea52b36f4c1b56630fa3897cbf6355408dc2440abcec563a7530be8feb56c930` |
| `UcumFunctionalTests.2.xml` (older, for comparison only) | https://raw.githubusercontent.com/FHIR/Ucum-java/master/src/test/resources/UcumFunctionalTests.2.xml | last changed 2017-08-21 (commit `98d63158590527d3b226d4958f160cb3e39b411f`) | `9fede7f72f19b3b099a9f2a562b287ca8c14d26d8938d4b49a60cbdf2c2f503c` |
| UCUM specification text (consulted, not stored) | https://ucum.org/ucum | Version 2.2 | `8ef8d48dc7f577405aaa09374934dc6b479c8273025dd1572951d802c0f62106` (HTML as fetched) |

ucum-org/ucum `docs/functional-tests.md` says the functional tests are maintained by Grahame Grieve. The canonical copy is the one in FHIR/Ucum-java. ucum-org/ucum has no copy of the XML itself.

## Files

- `ucum_oracle.py`: the oracle. It uses only the standard library and exact `fractions.Fraction` arithmetic. API: `analyse(unit, mode="cs"|"ci", strict_bnf=False)`, `convert(value, src, dst, arbitrary="pragmatic"|"strict")`, `display(unit)`. CLI: `python3 -I ucum_oracle.py 'mg/dL' '37 Cel->[degF]'`.
- `run_functional_tests.py`: runs the official tests and writes `functional_test_results.json`.
- `selftest.py`: 32 checks against exact definitions from NIST/SI, typed in independently of the essence file.
- `make_clinical_cases.py`: generates `clinical_cases.jsonl`.

## Functional-test results (primary file)

| Section | Pass | Strictly equal |
|---|---|---|
| validation | 557/558 | |
| displayNameGeneration | 9/9 | |
| conversion | 30/30 | 22 equal exactly; 8 equal after rounding the exact value to the digits the file states |
| multiplication | 2/2 | |
| division | 3/3 | 1 equal exactly |

How numbers are compared: the file states each result only to the precision of its inputs. For example, case 3-113 expects 6.3 × 4 s/m = "25", while the exact value is 25.2. Case 3-122 gives 4π×10⁻⁷ to 30 digits. A case therefore passes when the exact oracle value is within half a unit of the last stated digit. Every one of the 8 non-identical cases is the exact value correctly rounded.

### The one remaining failure, a test-file issue

- **g-15 `m99999999999999999999` is expected invalid** ("the exponent is not a valid number"). UCUM §9 and the BNF allow any string of digits as an exponent and set no upper limit. This case tests an implementation limit (a 32/64-bit integer overflow in Ucum-java), not the spec. The oracle accepts it as valid and marks it `exponent_beyond_evaluation_limit`; it does not evaluate exponents with |e| > 1000.

### Grammar extensions the primary file requires

The cases `1-117 1{c}`, `g-21 10{a}` and `g-22 (m){a}` put an annotation directly after a number or after `)`. The §2.2 BNF does not allow this, but the test file asks for it explicitly, and UCUM's common-units list uses forms such as `/100{WBC}` and `g/(8.h){shift}`. The oracle accepts them and sets flag `grammar_extension`. With `strict_bnf=True` exactly these 3 cases flip to invalid, along with g-15 above.

### Older `UcumFunctionalTests.2.xml` (2017)

Results: validation 523/525, display 7/8, conversion 27/29, multiplication 2/2. The newer file fixes all five of these failures, which confirms they were errors in the old file:

- `1-103 ""` expected valid. The new file comments this case out: an empty string is not a BNF term.
- `k=1=049 g.m/{hb}m2` expected valid. An annotation followed directly by a symbol is not allowed; the new file changes this case to `g.m/m2{hb}`.
- `2-108` used "Newton"/"Ampère". The essence names are lower-case `newton`/`ampère`.
- `3-111 s/m/mg -> s.m-1.g-1 = 0.0063` was wrong. The correct value is 6300, and the new file has 3-111 = 6300 and 3-111a for the `s/m.mg` reading.
- `3-115 s/4.m` was not commensurable with s/m. The new file uses `s/4/m`.

## Oracle decisions, traced to the spec

- Prefix split follows §4.4 to the letter: take the longest prefix whose remainder is a **metric** atom, otherwise the whole symbol. With the 2.2 tables there are no case-sensitive or case-insensitive collisions between atom names and prefix+atom splits (checked programmatically).
- A run of digits that a symbol character follows is one symbol (§8). So `12h`, `2m` and `1e3` are unknown symbols, not number+unit.
- Special units (§21–23): conversion goes through f / f⁻¹ with the §22.4 scale α, which comes from a prefix or a numeric factor, e.g. `mCel` or `2.Cel`. Cel, [degF] and [degRe] are converted exactly. Log, tan and sqrt functions use 60-digit decimal arithmetic and are marked `exact:false`. When a special atom is combined algebraically (`Cel/h`, `Cel2`, `[pH].L`) the oracle still parses the expression, but reports `special_in_algebra`, which has no semantics (§22.1), and refuses to convert it.
- Arbitrary units (§24–26) get two readings:
  - *pragmatic*: each arbitrary atom is its own dimension, so `[IU]/mL -> [IU]/L` = 1000.
  - *strict* §25: "any term involving arbitrary units is itself an arbitrary unit and is not comparable with any other arbitrary unit or term". Here only identical units convert.
- Empty string: the BNF makes it invalid. HL7 v3/FHIR usage sometimes means "1".
- Case-insensitive mode (`mode="ci"`) uses the `CODE` columns. It is reported separately as `valid_case_insensitive` and never mixed with the case-sensitive form.

## Essence/spec inconsistencies found

1. **`%[slope]`**: `<function name="100tan" value="1" Unit="deg"/>` contradicts its own definition text `100tan(1 rad)` and the spec table (`100tan(1 rad)`). The oracle uses rad. An implementation that reads the `<function>` attributes would be off by a factor of 180/π inside tan().
2. **`[degR]` and `[degRe]`** have case-insensitive `CODE` values `[degR]` and `[degRe]`, which are not upper case. Every other CODE is upper case.
3. **§9 prose against the BNF**: §9 says "`2+10` means 2¹⁰ = 1024", but in the BNF a factor cannot carry an exponent. The functional test 1-108 (`10+3/ul` invalid) follows the BNF.
4. **`[IU]` and `[iU]`** share the case-insensitive code `[IU]`. The essence defines `[IU] := 1 [iU]`, so the two are commensurable with each other, even though §24 says arbitrary units are never comparable.
5. **The essence has no ronna/quetta/ronto/quecto prefixes** (R, Q, r, q; SI 2022), so `Qg` and `rg` are invalid in UCUM 2.2.
