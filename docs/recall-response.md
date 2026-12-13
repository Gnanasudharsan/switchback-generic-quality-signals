# Phase 7: recall response, FHIR, CDS Hooks and outreach drafts

**Everything on this page is a synthetic demo.** The members, pharmacies, fills, NDCs and recall are
synthetic. The manufacturers are fictional (Halden Labs, Mireva Pharma, Ostrava Generics, Pellwick
Labs). Nothing is sent to anyone: every outreach draft waits for human approval. This is not medical
advice.

Results files: `results/recall/catalog_check.json`, `results/recall/demo_response.json`,
`results/recall/fhir_hapi_roundtrip.json`, `results/recall/llm_drafts.json`. Each one records its
git commit and whether the tree was clean (`switchback/provenance.py`).

## 1. Synthetic catalog

- 8 products: metformin 500 mg and amlodipine 5 mg tablets, each from the four fictional
  manufacturers (`sim/catalog/products.json`).
- Synthetic NDC labeler codes 99901–99904. They were checked against 7,301 real labeler codes
  (openFDA NDC directory and Medicaid SDUD NDCs 2012–2025): **no clash** (`catalog_check.json`).
- Therapeutic-equivalence code "AB" for both molecules, read from the Orange Book (metformin: 36
  ANDA products; amlodipine: 40).

## 2. Recall drill

Command: `switchback recall demo` (CLI) or `POST /recall-response` (FastAPI, `switchback/recall/api.py`).

Input: a recall record (`SYN-RCL-0001`, Class II, NDC `99902-0101-30`, Mireva Pharma metformin
500 mg, initiation at synthetic week 60). Data: 19,984 synthetic members, 50 pharmacies and 430,813
fills from one simulator replicate.

| Step | Result (`demo_response.json`, clean tree) |
|---|---|
| Affected members (filled the recalled NDC in the look-back window) | 1,132 |
| Affected pharmacies | 45 |
| Same-TE-code alternatives (same molecule, strength, form, TE code; other manufacturers) | 3: Halden Labs, Ostrava Generics, Pellwick Labs (all AB) |
| Time to list affected members and pharmacies | 0.010 s (one process, laptop) |
| Outreach drafts queued, by preferred language | 1,132: en 863, es 160, zh 61, vi 48 |
| Status of every draft | `pending_human_approval` |
| English template readability | Flesch Reading Ease 45.4, Flesch–Kincaid grade 10.0 |

The listing time is a single run on a laptop and depends on the machine; it shows the drill is fast
enough for interactive use, not a benchmark.

### Translations

The Spanish, Chinese and Vietnamese templates are **unreviewed translations - demo only, not for
member use** (owner decision R-049, U-35). Every non-English draft carries that label as a field and
as its bracketed first line until a fluent speaker has checked the template. Readability formulas
are English-only, so for other languages only word and sentence counts are reported.

## 3. Outreach drafts from a local model

D-034: English drafts from `qwen3:14b` on Ollama (pinned digest `bdbd181c33f2`, temperature 0,
fixed seed), one per synthetic product, run after the v2 simulation. Every draft goes through the
same guardrails as the templates (no medical advice, the "talk to your pharmacist or prescriber"
referral, no accusation) and would fall back to the template if it failed.

| | Model drafts | Templates |
|---|---|---|
| Pass guardrails | 8 / 8 | 8 / 8 |
| Flesch–Kincaid grade | 8.1–12.7 | 10.0–10.2 |
| Flesch Reading Ease | 37.1–60.7 | 45.4–46.1 |

**Finding:** the model drafts are safe by our checks but **not more readable** than the templates;
7 of 8 have a higher grade level. **Templates stay the default** (U-39). Model drafts stay an option,
and they also need human approval.

## 4. FHIR R4 bundle and the HAPI round trip

`switchback fhir-export` writes `sim/fhir/synthetic_bundle.json`, a FHIR R4 `collection` bundle with
61 resources: 20 Patient (id and preferred language only: no name, birth date or address), 21
Organization (pharmacies and fictional manufacturers), 20 MedicationDispense (NDC coding, quantity,
days supply, date). Every resource is tagged synthetic. `validate_bundle` checks structure in the
unit tests.

Round trip (`infra/audit/fhir_hapi_roundtrip.py`): official `hapiproject/hapi` image (HAPI FHIR
9.0.0, FHIR 4.0.1) in local Docker, bound to 127.0.0.1, container removed afterwards.

| Check | First run | After the D-035 fix |
|---|---|---|
| `Bundle/$validate` errors | 61 (one per entry: `urn:uuid` held a non-UUID id) | **0** |
| `$validate` warnings | 81 (61 no narrative, 20 NDC code system unknown) | 20 (NDC code system unknown to a server without terminology services; expected) |
| Transaction (entries re-packed as POST) | accepted, 61 × `201 Created` | accepted, 61 × `201 Created` |
| Resources on the server per type | — | 20 / 21 / 20, equal to the bundle |
| MedicationDispense references resolving on the server | — | 40 / 40 |

**D-035 (bug):** `fullUrl` and references were `urn:uuid:SYN-M000001`. FHIR requires a real
lowercase UUID after `urn:uuid:`. Our own validator only checked that fullUrl matched the id, so it
missed this. Fix: `fullUrl` is a name-based UUID (v5) of `"<resourceType>/<id>"`, stable across runs;
the readable synthetic id stays in `resource.id`; each resource gets a one-line generated narrative.
`validate_bundle` now rejects a non-UUID fullUrl, with a regression test.

## 5. CDS Hooks service

`switchback/cdshooks/service.py` (FastAPI, CDS Hooks 2.0):

- `GET /cds-services` lists one service, `switchback-generic-quality`, on the `order-select` hook
  (there is no standard dispense hook).
- `POST /cds-services/switchback-generic-quality` reads the NDCs of draft MedicationRequests and
  returns:
  - a warning card "Under recall (synthetic demo)" with same-TE-code alternatives; the card says
    any change is the pharmacist's and prescriber's decision;
  - an info card "Open review signal (synthetic demo)", labelled "signal for review, not evidence of
    a quality defect".
- Unit tests cover discovery, both cards, the summary length limit, a product with
  no recall or signal (no card) and a request on another hook (400).

**Not yet done:** the test against the public CDS Hooks sandbox. It needs a public URL for the
service, so it moves to Phase 8 after the Hugging Face Space deploy (R-049, U-34).

## Failed or changed steps

| # | Step | What happened | Outcome |
|---|---|---|---|
| 1 | Cache flag in the model-draft script | Read `cached` instead of `from_cache` | Fixed (aa00033) before the results run |
| 2 | FHIR `urn:uuid` fullUrls | HAPI `$validate`: 61 errors | Fixed (D-035); 0 errors on rerun |
| 3 | First round trip count check | HAPI caches search totals for about a minute, so counts read 0 | Count query now uses `_total=accurate` and `Cache-Control: no-cache` |
| 4 | Public CDS Hooks sandbox | Needs a public service URL | Moved to Phase 8 |
