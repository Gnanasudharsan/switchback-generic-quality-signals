# Landscape: what exists, and the gap Switchback fills

Compiled 2026-12-08. Each source was opened and read. The *Verified* column says what was read
(full page, abstract only, PDF extract), and the closing section lists what could not be verified.
Summaries are paraphrased.

## 1. FDA Sentinel and FDA-funded generic-switching research

| # | Source | What it does | Relation to Switchback | Verified |
|---|---|---|---|---|
| 1a | Gagne JJ, Popovic JR, Nguyen M, … Dutcher SK. *Evaluation of switching patterns in FDA's Sentinel System: a new tool to assess generic drugs.* **Drug Safety** 41(12):1313–1323, 2018. [doi:10.1007/s40264-018-0709-4](https://doi.org/10.1007/s40264-018-0709-4) | A reusable Sentinel tool that tracks utilization and switching by manufacturer (NDC labeler). It reports brand-to-generic switchback for lamotrigine ER and a fall in metoprolol ER starts during generic-manufacturer recalls. | The closest existing work on manufacturer-level switchback. It is descriptive, runs only inside FDA's distributed claims network, and is not combined with regulatory evidence or scored. | Abstract (Europe PMC) |
| 1b | Popovic JR, Dutcher S, Nguyen M, et al. *Methods development project: identify and evaluate manufacturer-level drug utilization and switching patterns in Sentinel.* Sentinel Initiative, 2016. [PDF](https://www.sentinelinitiative.org/sites/default/files/Methods/Sentinel_Methods_Manufacturer-Level-Drug-Utilization-Switching-Patterns.pdf) | The protocol behind 1a. It states that switching or switchback may be a proxy marker of possible bioequivalence problems with a specific generic, and it focuses on modified-release products. | FDA's own rationale for treating behavioral signals as signals for review. | PDF text |
| 1c | FDA Office of Generic Drugs. *FYs 2013–2017 regulatory science report: analysis of generic drug utilization and substitution.* 2018. [fda.gov](https://www.fda.gov/drugs/generic-drugs/fys-2013-2017-regulatory-science-report-analysis-generic-drug-utilization-and-substitution) | A summary of OGD-funded projects: switchback analyses, authorized-generic comparisons, FAERS mining, and ineffectiveness signal detection. Patients were generally not more likely to switch back than for control drugs. | An important caution: switchback evidence is mixed, so signals need controls and uncertainty, never conclusions. | Page |

## 2. FDA quality-surveillance programs

| # | Source | What it does | Relation to Switchback | Verified |
|---|---|---|---|---|
| 2a | FDA CDER. *MAPP 5014.1 Rev. 1: Understanding CDER's risk-based site selection model.* 2018, revised 2023. [PDF](https://www.fda.gov/media/116004/download) | Ranks manufacturing sites for routine CGMP inspections using the risk factors in FD&C Act §510(h)(4): compliance and recall history, inherent product risk, inspection history, and others. | FDA already scores sites by risk, but the model and scores are internal and used for inspection planning. The pages read list no dispensing or patient-behavior inputs. | Pages 1–5 |
| 2b | FDA CDER. *CDER Quality Management Maturity (QMM).* [fda.gov](https://www.fda.gov/drugs/pharmaceutical-quality-resources/cder-quality-management-maturity) | A voluntary program that assesses quality practices beyond CGMP: pilots in 2020–2022, prototype assessment cohorts from 2024, and a further cohort announced in 2026. | FDA's path toward rating sites. It is voluntary, small and based on site assessments, and the page does not say whether scores will be public. | Page |
| 2c | FDA CDER OPQ. *Report on the State of Pharmaceutical Quality, FY2024.* [PDF](https://www.fda.gov/media/188236/download) | Aggregate trends across catalogued sites: inspections, postmarket defects, import alerts, recalls, warning letters, and sampling. | FDA's public quality summary. It is aggregated by sector and region, not per manufacturer-product, and does not use behavioral signals. | Introduction and contents only |
| 2d | FDA Drug Shortages Task Force. *Drug shortages: root causes and potential solutions.* 2019, updated 2020. [fda.gov](https://www.fda.gov/drugs/drug-shortages/report-drug-shortages-root-causes-and-potential-solutions) | Names the market's failure to reward mature quality systems as a root cause, and recommends a rating system for quality management maturity at manufacturing facilities. | The official statement that purchasers cannot see quality. Its proposed fix is facility-level, not based on real-world use. | Landing page |

## 3. Commercial and nonprofit site-risk / supplier-quality products

| # | Source | What it claims (from its own materials) | Relation to Switchback | Verified |
|---|---|---|---|---|
| 3a | Valisure. [valisure.com](https://www.valisure.com/) | An independent ISO/IEC 17025 lab offering product testing, certification and supplier validation to pharmacies, health systems and purchasers. | Direct chemical evidence per batch, but it costs money for each test and does not use real-world use or outcomes. | Page |
| 3b | Redica Systems. *Site Intelligence.* [redica.com](https://redica.com/site-intelligence/) | A 0–100 composite site-risk score from global inspection and enforcement data, with "leading risk indicators", for quality and procurement teams. | A commercial, site-level score built on regulatory data. It is not open, its method is described only in marketing terms, and the page describes no behavioral inputs. | Vendor page (claims unverified) |
| 3c | U.S. Pharmacopeia. *Medicine Supply Map*, as reported by CIDRAP News, 2022. [cidrap.umn.edu](https://www.cidrap.umn.edu/supply-map-created-predict-drug-shortages-find-solutions-part-1-2) | Combines more than 40 data sets to predict shortage risk from price, quality, competition, complexity and geography. | It predicts shortages, not product-quality signals, and does not use patient behavior. | Secondary report (USP page returned 403) |

## 4. Consumer and journalist factory-lookup tools

| # | Source | What it does | Relation to Switchback | Verified |
|---|---|---|---|---|
| 4a | ProPublica. *Rx Inspector.* 2025. [projects.propublica.org](https://projects.propublica.org/rx-inspector/) | Enter a generic drug and the labeler on the bottle to see the likely factory, its other products, and its FDA inspection record. It carries caveats against stopping medication. | Answers "where was it made, and what is its record?" It gives no score, no behavioral signal and no uncertainty. | Page |
| 4b | Roberts B, McMillan N, Talbot R, et al. *How we created a tool that tells you where your generic drugs were made.* ProPublica, 2025. [propublica.org](https://www.propublica.org/article/rx-inspector-fda-generic-drug-tool-methodology). Data release: [propublica.org](https://www.propublica.org/article/rx-inspector-generic-drugs-data) | Joins the NDC directory, ANDA filters, DailyMed SPL, registration and listing data, facility lists, the inspection dashboard, Form 483s, warning letters and import alerts. It matches most generics to a facility and says this is probably an undercount. | A strong model for Switchback's Phase 3 identity resolution. The linked data is under a non-commercial license, so check it before any reuse. | Both pages |
| 4c | Hatton RC, Leighton G, Englander L. *Countries manufacturing pharmaceuticals for the US market: a 10-year analysis of public data.* **Annals of Pharmacotherapy** 56(10):1106–1112, 2022. [doi:10.1177/10600280211069540](https://doi.org/10.1177/10600280211069540) | Uses FDA public data to show how US-market generic manufacturing shifted between countries over 2011–2020. | Shows that public-data mapping is feasible, at country level, with no quality signal. | Abstract |

## 5. Proposals for generic drug quality ratings and scores

| # | Source | What it proposes | Relation to Switchback | Verified |
|---|---|---|---|---|
| 5a | Colvill S, Roades T, Hamilton Lopez M, McClellan M. *Addressing drug shortages through quality management maturity and supply chain reliability programs.* Duke-Margolis, 2023. [healthpolicy.duke.edu](https://healthpolicy.duke.edu/publications/addressing-drug-shortages-through-quality-management-maturity-and-supply-chain) | Purchasers choose mainly on price because they lack quality information. Supports QMM-based ratings for GPOs, PBMs, wholesalers and providers. | Names purchasing and coverage as the use case. Proposes facility-assessment ratings, not use-based signals. | Publication page |
| 5b | *A data-driven quality-score system for rating drug products and its implications for the health care industry.* **J Am Pharm Assoc**, 2022 (co-authors include Valisure staff). Summary: [valisure.com](https://valisure.com/valisure-newsroom/japha-a-data-driven-quality-score-system). Preprint: Dabestani et al., medRxiv 2020, [doi:10.1101/2020.05.22.20110775](https://doi.org/10.1101/2020.05.22.20110775) | A product-level score combining regulatory data with independent chemical testing, for procurement. | The closest existing product-level score. It does not use behavioral or outcome signals, and no uncertainty quantification was found. | Summary page (full text 403; details partly from snippets) |
| 5c | Wosińska ME. *Rethinking manufacturing quality oversight for prescription drugs.* Brookings, 2025. [brookings.edu](https://www.brookings.edu/articles/rethinking-manufacturing-quality-oversight-for-prescription-drugs/) | Proposes batch certification by a US-based qualified person and testing of imported batches. | A fix inside the regulatory system. It does not give purchasers signals. | Page |
| 5d | US Senate Special Committee on Aging, staff report. *Protecting seniors' access to essential medications: securing the foreign generic pharmaceutical supply chain.* About 2025. [aging.senate.gov](https://www.aging.senate.gov/download/senate-aging-american-drugs-report?download=1) | Suggests FDA could publish quality information for large buyers. Cites 5b, and recommends supply-chain mapping and country-of-origin labeling. | Policy-level demand for quality information buyers can use. It is staff work, not committee findings. | PDF keyword search; date from metadata |

## 6. Patient-observed problems with specific generics (motivation and cautions)

| # | Source | What happened / found | Relation to Switchback | Verified |
|---|---|---|---|---|
| 6a | Woodcock J, Khan M, Yu LX. *Withdrawal of generic Budeprion for nonbioequivalence.* **N Engl J Med** 367:2463–2465, 2012. [doi:10.1056/NEJMp1212969](https://doi.org/10.1056/NEJMp1212969). Context: [NEJM Journal Watch](https://clinician.nejm.org/version-generic-wellbutrin-withdrawn-market-FW201210050000004); [RAPS](https://www.raps.org/resource/fda-withdraws-approval-for-impax-s-budeprion-after.html) | Patient reports of reduced effect after switching to one bupropion XL 300 mg generic preceded an FDA study that found non-bioequivalence, followed by withdrawal. | The motivating example: patients noticed first. | Journal Watch and RAPS pages; NEJM citation metadata only |
| 6b | Kesselheim AS, Bykov K, Gagne JJ, Wang SV, Choudhry NK. *Switching generic antiepileptic drug manufacturer not linked to seizures: a case-crossover study.* **Neurology** 87(17):1796–1801, 2016. [doi:10.1212/WNL.0000000000003259](https://doi.org/10.1212/WNL.0000000000003259) | Refilling itself was associated with seizure-related visits. Switching manufacturer added no risk once the refill was accounted for. | A design warning: signals from switch events are confounded by the refill process, so comparisons must be refill-matched. | Abstract |
| 6c | Brito JP, Deng Y, Ross JS, et al. *Association between generic-to-generic levothyroxine switching and thyrotropin levels among US adults.* **JAMA Intern Med**, 2022. [jamanetwork.com](https://jamanetwork.com/journals/jamainternalmedicine/article-abstract/2789278) | Switching between levothyroxine manufacturers was not associated with clinically meaningful TSH changes. | Expect behavioral signals to be null most of the time, which makes false-positive control essential. | Abstract |
| 6d | Noh, Wright, Park, Gray, Ball. **Production and Operations Management**, 2025, as reported by Ohio State News: *All generic drugs are not equal, study finds.* [news.osu.edu](https://news.osu.edu/all-generic-drugs-are-not-equal-study-finds/) | Linked generics to plants through SPL and compared FAERS severe-event reports by country of manufacture. The authors caution against over-interpretation. | Shows that linking FAERS to manufacturers is feasible. Spontaneous reports cannot establish causation. | News release only |

## 7. The gap, stated neutrally

- **FDA has studied behavioral signals.** Sentinel built manufacturer-level switching and switchback
  tools and described switchback as a possible proxy for equivalence problems (1a, 1b). They are
  FDA-internal, run on request, and are descriptive, and FDA's own summary calls the evidence mixed
  (1c).
- **FDA's site scoring and quality reporting are not public product-level signals.** The Site
  Selection Model is internal (2a), QMM is voluntary and small (2b), and the annual report is
  aggregate (2c). None of them uses dispensing behavior.
- **Commercial tools score sites from regulatory data or test batches** (3a–3c). They are paid or
  restricted, their methods are only partly public, and none uses real-world use.
- **Transparency tools answer "where was it made?"** (4a–4c). They give no signal, score or
  uncertainty.
- **Rating proposals** call for information purchasers can use (2d, 5a, 5b, 5d). None of them pairs
  it with real-world-use signals and explicit uncertainty.
- **Clinical evidence is mixed.** There is a clear case of patients noticing first (6a), but large
  studies often find no effect of switching (6b, 6c), and refill confounding is a known trap.

**What Switchback adds.** Nothing found is an open, reproducible system that combines all four of:
1. per drug-manufacturer **behavioral signals** (switchback, early discontinuation, add-on therapy,
   ER use, with pharmacy-driven switches separated from patient-driven ones);
2. **public regulatory evidence** per manufacturer, linked to FDA sources;
3. **explicit uncertainty and false-positive control** against negative controls;
4. output framed **for review**, to support purchasing, coverage and recall response.

**What Switchback does not claim.** Behavioral signals are demonstrated only on synthetic members
with fictional manufacturers, so the project shows a *pipeline and evaluation method*, not that
behavioral signals are valid in real populations. Given 1c, 6b and 6c, most real switching signals
should be expected to be null or confounded. The real-data part of the project is the pre-registered
backtest of *public* signals (`docs/protocol.md`), and it may well find no early signal.

## Not verified, or only partly verified
- 5b: full text blocked (HTTP 403). Scoring details come from the publisher summary and search
  snippets, and the full author list was not obtained.
- 3c: USP's own page blocked (HTTP 403). Details come from 2022 reporting, so current access terms
  may differ.
- 6a: FDA's original 2012 announcement page now returns 404. The NEJM Perspective was confirmed as a
  citation only.
- 1a, 4c, 6b: publisher pages blocked. Verified from Europe PMC abstracts.
- 5d: the report has no printed date. About 2025 comes from the PDF metadata.
- 6d: read through the university news release, not the journal article.
