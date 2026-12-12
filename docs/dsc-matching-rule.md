# Drug Safety Communication ingredient-matching rule (SA3(b))

Sensitivity analysis SA3(b) (`docs/protocol.md` Section 9) excludes events where FDA issued a
drug safety communication (DSC) naming the ingredient in the detection window W. This page
states how "naming the ingredient" is decided. Code: `switchback/backtest/dsc_match.py`;
tests: `tests/unit/test_dsc.py`; DSC list: `switchback/ingest/sources/dsc.py`, run with
`uv run python infra/scripts/ingest_dsc.py`.

## Source of the DSC list

- The live FDA DSC index (2020 onward; dates `M-D-YYYY`).
- For earlier years, the index links to an archived copy of the older index on the Wayback
  Machine; that copy links FDA's per-year DSC pages (`<YEAR>-drug-safety-communications`),
  which www.fda.gov no longer serves (HTTP 404). They are read from the Wayback Machine.
- Records are deduplicated by URL, and by (date, title) because FDA moved DSC pages between
  two URL paths. Coverage per year and every page fetched are in `results/dsc_coverage.json`.

## The rule

A DSC names a scope ingredient if the ingredient's RxNorm name (`ingredient_name` in
`sb_staging.stg_scope_ingredients`) appears in the **DSC title** as a whole word or phrase:

1. Title and name are Unicode-normalized (NFKC; curly apostrophes made straight) and compared
   case-insensitively.
2. The name must not have a letter or digit immediately before or after it. Spaces,
   punctuation, hyphens, apostrophes and parentheses all count as boundaries, so
   "metformin-containing" and "metformin's" name metformin, while "levamlodipine" does not
   name amlodipine.
3. One exception: a name directly after `non-` is not matched ("non-aspirin NSAIDs" excludes
   aspirin rather than naming it).
4. Multi-word names must appear as the whole phrase (any whitespace between the words).
5. The RxNorm name is used exactly. No salt word, qualifier or suffix is added or removed;
   plurals are not handled.

Why this rule: it is deterministic, can be checked by reading a title, and errs toward not
matching. Ignoring plurals keeps drug-class words ("statins") from matching; using the exact
RxNorm name avoids guessing which salts or related names (valproate / valproic acid /
divalproex) FDA meant.

## Examples (the same cases are unit tests)

| Title (abridged) | Matches |
|---|---|
| "...the diabetes medicine metformin" | metformin |
| "METFORMIN extended-release tablets..." | metformin (case-insensitive) |
| "Safety of metformin-containing medicines..." | metformin (hyphen is a boundary) |
| "Valproate Anti-seizure Products Contraindicated..." | valproate |
| "Pradaxa (dabigatran etexilate mesylate)..." | dabigatran etexilate |
| "...antacid products containing aspirin" | aspirin |
| "Losartan potassium and amlodipine..." | losartan, amlodipine |
| "A review of metformin's effect..." (curly apostrophe) | metformin |

| Title (abridged) | Does not match | Why |
|---|---|---|
| "Valproic acid and the risk of birth defects" | valproate | different RxNorm name |
| "Levamlodipine label change" | amlodipine | name inside a longer word |
| "Metformins and lactic acidosis" | metformin | plurals not handled |
| "...angiotensin II receptor blockers (ARBs) and sartan impurities" | losartan etc. | class-level title |
| "...non-aspirin NSAIDs can cause heart attacks" | aspirin | `non-` exception |
| "Pradaxa (dabigatran) compared with..." | dabigatran etexilate | full RxNorm name absent |
| "Penicillin allergy testing" | penicillin V | whole phrase required |
| "FDA recommends thyroid monitoring in babies" | thyroid (USP) | exact name, qualifier included |
| "Amphetamine products and abuse" | dextroamphetamine | different ingredient |
| "Synthroid dosing errors" | levothyroxine | brand names not matched |

## Limitations

- **Titles only.** The DSC text and its list of affected products are not read. A DSC whose
  title names only a class or a brand is missed even if its text lists the ingredient.
- **Brand names are not matched.** Most DSC titles give the generic name next to the brand.
- **Class-level DSCs are not matched** (e.g. fluoroquinolones, opioid pain medicines, ARBs,
  SGLT2 inhibitors, benzodiazepines) unless an ingredient name also appears in the title.
- **Naming is not the same as being the subject.** A title naming an ingredient as a
  comparator ("...compared with warfarin") counts as naming it.
- **Exact RxNorm names.** Names with a salt or qualifier ("dabigatran etexilate", "thyroid
  (USP)", "ergoloid mesylates, USP") match only when written exactly that way.
- **DSCs only.** FDA press announcements, other FDA communications and general media coverage
  are not captured, so SA3(b) is a partial control for publicity, not a complete one.
- **FDA's listed dates are used as given.** One archived 2013 entry (Potiga/ezogabine, retinal
  abnormalities) is listed with the date 04/26/2014 on the 2013 page; it is kept as listed and
  flagged in `results/dsc_coverage.json` (`records_dated_outside_their_year_page`).
- **Archived copies.** Pre-2020 pages come from Wayback Machine captures (December 2025 to
  February 2026) of FDA's own pages; each capture time is recorded in the coverage file.
