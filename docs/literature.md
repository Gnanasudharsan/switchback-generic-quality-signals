# Methods literature

Compiled 2026-12-08. Every entry's bibliographic record was checked against PubMed and/or Crossref,
and each DOI was resolved. **Basis** says what was actually read:
- **full text**: the paper itself was read;
- **abstract**: the PubMed abstract was read;
- **metadata**: only the citation was confirmed. These are flagged; their description is standard
  background and is not relied on for any number.

Summaries are paraphrased.

## 1. Switching and switchback studies of generic drugs

| Ref | Citation | Method and finding | How Switchback uses it | Basis |
|---|---|---|---|---|
| S1 | Andermann F, Duh MS, Gosselin A, Paradis PE. Compulsory generic switching of antiepileptic drugs: high switchback rates to branded compounds compared with other drug classes. *Epilepsia* 48(3):464–469, 2007. [doi:10.1111/j.1528-1167.2007.01007.x](https://doi.org/10.1111/j.1528-1167.2007.01007.x) | Payer claims: switchback to brand was far higher for antiepileptics than for lipid-lowering drugs and antidepressants | Switchback as a measurable claims endpoint; the need for a comparison class | abstract |
| S2 | Hansen RA, Qian J, Berg R, et al. Comparison of generic-to-brand switchback rates between generic and authorized generic drugs. *Pharmacotherapy* 37(4):429–437, 2017. [doi:10.1002/phar.1908](https://doi.org/10.1002/phar.1908) | Cox models of time to switchback; no difference between generics and authorized generics | Template for time-to-switchback survival models; authorized generics as an appearance and nocebo control | abstract |
| S3 | Gagne JJ, Popovic JR, Nguyen M, et al. Evaluation of switching patterns in FDA's Sentinel System: a new tool to assess generic drugs. *Drug Saf* 41(12):1313–1323, 2018. [doi:10.1007/s40264-018-0709-4](https://doi.org/10.1007/s40264-018-0709-4) | Manufacturer-level utilization and switching tool in the Sentinel common data model | Closest analogue to Switchback's behavioral signals | abstract |
| S4 | Perez-Vilar S, Kempner ME, Dutcher SK, et al. Switching patterns of immediate-release forms of generic mixed amphetamine salts products … 2013–2019. *Pharmacoepidemiol Drug Saf* 32(10):1178–1183, 2023. [doi:10.1002/pds.5661](https://doi.org/10.1002/pds.5661) | Products grouped by ANDA; switch-away and switch-back measured after lack-of-effect reports; no excess found | Grouping products at the application level; a descriptive design triggered by spontaneous reports | abstract |
| S5 | Kesselheim AS, Bykov K, Gagne JJ, Wang SV, Choudhry NK. Switching generic antiepileptic drug manufacturer not linked to seizures: a case-crossover study. *Neurology* 87(17):1796–1801, 2016. [doi:10.1212/WNL.0000000000003259](https://doi.org/10.1212/WNL.0000000000003259) | Refilling raised the odds of seizure-related visits; switching manufacturer added nothing once refills were accounted for | **The refill is a confounder.** Compare switch refills with same-manufacturer refills | abstract |
| S6 | Gagne JJ, Avorn J, Shrank WH, Schneeweiss S. Refilling and switching of antiepileptic drugs and seizure-related events. *Clin Pharmacol Ther* 88(3):347–353, 2010. [doi:10.1038/clpt.2010.90](https://doi.org/10.1038/clpt.2010.90) | Case-crossover; introduces the refill-adjusted contrast | Precedent for S5's design | abstract |
| S7 | Kesselheim AS, Bykov K, Avorn J, et al. Burden of changes in pill appearance for patients receiving generic cardiovascular medications after myocardial infarction. *Ann Intern Med* 161(2):96–103, 2014. [doi:10.7326/M13-2381](https://doi.org/10.7326/M13-2381) | Changes in pill color or shape preceded discontinuation | Non-quality cause of discontinuation after a manufacturer switch; the simulator must include appearance effects | abstract |
| S8 | Kesselheim AS, Misono AS, Shrank WH, et al. Variations in pill appearance of antiepileptic drugs and the risk of nonadherence. *JAMA Intern Med* 173(3):202–208, 2013. [doi:10.1001/2013.jamainternmed.997](https://doi.org/10.1001/2013.jamainternmed.997) | Same appearance confounder in antiepileptics | Supports S7 | abstract |
| S9 | Desai RJ, Sarpatwari A, Dejene S, et al. Comparative effectiveness of generic and brand-name medication use: a database study of US health insurance claims. *PLoS Med* 16(3):e1002763, 2019. [doi:10.1371/journal.pmed.1002763](https://doi.org/10.1371/journal.pmed.1002763) | Authorized generics as a comparator free of perception bias; outcomes comparable | Active-comparator design | abstract |
| S10 | Brito JP, Deng Y, Ross JS, et al. Association between generic-to-generic levothyroxine switching and thyrotropin levels among US adults. *JAMA Intern Med* 182(4):418–425, 2022. [doi:10.1001/jamainternmed.2022.0045](https://doi.org/10.1001/jamainternmed.2022.0045) | Propensity-matched comparison of generic-to-generic switches with a lab outcome; null | Within-ingredient manufacturer comparison; most switches are benign | abstract |
| S11 | Woodcock J, Khan M, Yu LX. Withdrawal of generic budeprion for nonbioequivalence. *N Engl J Med* 367:2463–2465, 2012. [doi:10.1056/NEJMp1212969](https://doi.org/10.1056/NEJMp1212969) | FDA account of a generic withdrawn after patient complaints and a bioequivalence study | Motivating case (2012, before the backtest index period) | metadata |
| S12 | Momper JD, Ridenour TA, Schonder KS, et al. The impact of conversion from Prograf to generic tacrolimus in liver and kidney transplant recipients with stable graft function. *Am J Transplant* 11(9):1861–1867, 2011. [doi:10.1111/j.1600-6143.2011.03615.x](https://doi.org/10.1111/j.1600-6143.2011.03615.x) | Pre/post exposure (trough concentration/dose) after conversion in a narrow-therapeutic-index drug | Dose changes and added monitoring as behavioral signals | abstract |

## 2. Sequence and treatment-pattern analyses

| Ref | Citation | Method | Use | Basis |
|---|---|---|---|---|
| Q1 | Hallas J. Evidence of depression provoked by cardiovascular medication: a prescription sequence symmetry analysis. *Epidemiology* 7(5):478–484, 1996. [PubMed 8862977](https://pubmed.ncbi.nlm.nih.gov/8862977/) | Prescription sequence symmetry: asymmetry in the order A→B vs B→A, adjusted for prescribing trends | Add-on-therapy signal: "product X, then add-on Y" per manufacturer | abstract |
| Q2 | Tsiropoulos I, Andersen M, Hallas J. Adverse events with use of antiepileptic drugs: a prescription and event symmetry analysis. *Pharmacoepidemiol Drug Saf* 18(6):483–491, 2009. [doi:10.1002/pds.1736](https://doi.org/10.1002/pds.1736) | Sequence symmetry extended to diagnoses | ER/inpatient event sequences | abstract |
| Q3 | Lai EC, Pratt N, Hsieh CY, et al. Sequence symmetry analysis in pharmacovigilance and pharmacoepidemiologic studies. *Eur J Epidemiol* 32(7):567–582, 2017. [doi:10.1007/s10654-017-0281-8](https://doi.org/10.1007/s10654-017-0281-8) | Methods review: null-effect sequence ratio, pitfalls | Checklist for the sequence-symmetry implementation | abstract |
| Q4 | Pratt N, Chan EW, Choi NK, et al. Prescription sequence symmetry analysis: assessing risk, temporality, and consistency for adverse drug reactions across datasets in five countries. *Pharmacoepidemiol Drug Saf* 24(8):858–864, 2015. [doi:10.1002/pds.3780](https://doi.org/10.1002/pds.3780) | Consistency of sequence symmetry across datasets | Background | metadata |

## 3. Self-controlled designs

| Ref | Citation | Method | Use | Basis |
|---|---|---|---|---|
| C1 | Farrington CP. Relative incidence estimation from case series for vaccine safety evaluation. *Biometrics* 51(1):228–235, 1995. [PubMed 7766778](https://pubmed.ncbi.nlm.nih.gov/7766778/) | Self-controlled case series (SCCS): conditional Poisson, cases only | Relative incidence of ER visits after a switch, within person | abstract |
| C2 | Whitaker HJ, Farrington CP, Spiessens B, Musonda P. Tutorial in biostatistics: the self-controlled case series method. *Stat Med* 25(10):1768–1797, 2006. [doi:10.1002/sim.2302](https://doi.org/10.1002/sim.2302) | SCCS tutorial with a worked example and companion data | Candidate regression test for an SCCS implementation (companion site not yet checked) | abstract |
| C3 | Maclure M. The case-crossover design: a method for studying transient effects on the risk of acute events. *Am J Epidemiol* 133(2):144–153, 1991. [doi:10.1093/oxfordjournals.aje.a115853](https://doi.org/10.1093/oxfordjournals.aje.a115853) | Case-crossover; Mantel-Haenszel rate ratios | "Switched just before the ER visit" design | abstract |
| C4 | Ryan PB, Schuemie MJ. Evaluating performance of risk identification methods through a large-scale simulation of observational data. *Drug Saf* 36(Suppl 1):S171–S180, 2013. [doi:10.1007/s40264-013-0110-2](https://doi.org/10.1007/s40264-013-0110-2) | Simulated data with injected effects; methods discriminated well only for relative risk ≥ 2 | Precedent for Phase 6 Monte Carlo evaluation with planted defects; report small-effect failure honestly | abstract |

## 4. Disproportionality analysis

| Ref | Citation | Method | Use | Basis |
|---|---|---|---|---|
| D1 | DuMouchel W. Bayesian data mining in large frequency tables, with an application to the FDA spontaneous reporting system. *Am Stat* 53(3):177–190, 1999. [doi:10.1080/00031305.1999.10474456](https://doi.org/10.1080/00031305.1999.10474456) | MGPS: Poisson cells, two-component gamma-mixture prior, EBGM and EB05 | Sensitivity analysis SA8 | metadata (content confirmed via the openEBGM paper) |
| D2 | DuMouchel W, Pregibon D. Empirical Bayes screening for multi-item associations. *Proc. KDD* 2001:67–76. [doi:10.1145/502512.502526](https://doi.org/10.1145/502512.502526) | Computational shortcuts for MGPS | Background | metadata |
| D3 | Szarfman A, Machado SG, O'Neill RT. Use of screening algorithms and computer systems to efficiently signal higher-than-expected combinations of drugs and events in the US FDA's spontaneous reports database. *Drug Saf* 25(6):381–392, 2002. [doi:10.2165/00002018-200225060-00001](https://doi.org/10.2165/00002018-200225060-00001) | FDA use of MGPS | Often cited for the EB05 ≥ 2 convention, **not verified here** | metadata |
| D4 | Bate A, Lindquist M, Edwards IR, et al. A Bayesian neural network method for adverse drug reaction signal generation. *Eur J Clin Pharmacol* 54(4):315–321, 1998. [doi:10.1007/s002280050466](https://doi.org/10.1007/s002280050466) | BCPNN and the information component (IC) | Origin of IC | abstract |
| D5 | Norén GN, Bate A, Orre R, Edwards IR. Extending the methods used to screen the WHO drug safety database towards analysis of complex associations and improved accuracy for rare events. *Stat Med* 25(21):3740–3757, 2006. [doi:10.1002/sim.2473](https://doi.org/10.1002/sim.2473) | More accurate IC credibility intervals; stratification | Background for IC intervals | abstract |
| **D6** | Norén GN, Hopstadius J, Bate A. Shrinkage observed-to-expected ratios for robust and transparent large-scale pattern discovery. *Stat Methods Med Res* 22(1):57–69, 2013. [doi:10.1177/0962280211403604](https://doi.org/10.1177/0962280211403604) | Shrunk log₂ O/E with Gamma credibility limits, plus closed-form approximations (§3.1, Eq. 11–14) | **Primary S2 method.** Unit tests: exact gamma limits vs Eq. 13–14 (agree to ~0.01 when O + α₁ > 1); Table 1 O/E values | **full text** |
| D7 | Evans SJW, Waller PC, Davis S. Use of proportional reporting ratios (PRRs) for signal generation from spontaneous adverse drug reaction reports. *Pharmacoepidemiol Drug Saf* 10(6):483–486, 2001. [doi:10.1002/pds.677](https://doi.org/10.1002/pds.677) | PRR with minimum criteria: ≥ 3 cases, PRR ≥ 2, χ² ≥ 4 | Transparent baseline in SA8 | abstract |
| D8 | Bate A, Evans SJW. Quantitative signal detection using spontaneous ADR reporting. *Pharmacoepidemiol Drug Saf* 18(6):427–436, 2009. [doi:10.1002/pds.1742](https://doi.org/10.1002/pds.1742) | Review of PRR, ROR, IC, EBGM | Background | metadata |
| D9 | Canida T, Ihrie J. openEBGM: an R implementation of the Gamma-Poisson Shrinker data mining model. *R Journal* 9(2):499–519, 2017. [doi:10.32614/RJ-2017-063](https://doi.org/10.32614/RJ-2017-063) | Reference MGPS implementation; the vignette prints fitted hyperparameters on its bundled data | Second-implementation check for MGPS (not a published worked example) | partial full text + vignette |

## 5. Sequential monitoring

| Ref | Citation | Method | Use | Basis |
|---|---|---|---|---|
| M1 | Kulldorff M, Davis RL, Kolczak M, et al. A maximized sequential probability ratio test for drug and vaccine safety surveillance. *Seq Anal* 30(1):58–78, 2011. [doi:10.1080/07474946.2011.539924](https://doi.org/10.1080/07474946.2011.539924) | MaxSPRT | Origin of S3b and of Phase 6 sequential monitoring | metadata (method confirmed via M2) |
| **M2** | Kulldorff M, Silva IR. Continuous post-market sequential safety surveillance with minimum events to signal. *REVSTAT* 15(3):373–394, 2017. [PubMed 34393695](https://pubmed.ncbi.nlm.nih.gov/34393695/) | Poisson MaxSPRT log-likelihood ratio; exact critical values by surveillance length T and minimum events M (Table 1) | **Unit tests:** the critical-value solver must reproduce Table 1 (e.g., α = 0.05, M = 1: T = 1 → 2.853937; T = 10 → 3.467952) | **full text** |
| M3 | Lieu TA, Kulldorff M, Davis RL, et al. Real-time vaccine safety surveillance for the early detection of adverse events. *Med Care* 45(10 Suppl 2):S89–S95, 2007. [doi:10.1097/MLR.0b013e3180616c0a](https://doi.org/10.1097/MLR.0b013e3180616c0a) | Weekly MaxSPRT in the Vaccine Safety Datalink | Operational template for weekly monitoring | abstract |
| M4 | Page ES. Continuous inspection schemes. *Biometrika* 41(1–2):100–115, 1954. [doi:10.1093/biomet/41.1-2.100](https://doi.org/10.1093/biomet/41.1-2.100) | CUSUM | Origin of S3 | metadata |
| M5 | Lucas JM. Counted data CUSUMs. *Technometrics* 27(2):129–144, 1985. [doi:10.1080/00401706.1985.10488030](https://doi.org/10.1080/00401706.1985.10488030) | Poisson CUSUM | S3 design. ARL₀ calibration is done by simulation in code, not from this paper's tables | metadata |

## 6. Biases in spontaneous reporting

| Ref | Citation | Finding | Use | Basis |
|---|---|---|---|---|
| B1 | Hoffman KB, Demakas AR, Dimbil M, Tatonetti NP, Erdman CB. Stimulated reporting: the impact of US FDA-issued alerts on FAERS. *Drug Saf* 37(11):971–980, 2014. [doi:10.1007/s40264-014-0225-0](https://doi.org/10.1007/s40264-014-0225-0) | Real and sham alert dates produced similar increases in reports for many drugs | Sham-date negative control (protocol SA9) | abstract |
| B2 | Pariente A, Gregoire F, Fourrier-Reglat A, et al. Impact of safety alerts on measures of disproportionality in spontaneous reporting databases: the notoriety bias. *Drug Saf* 30(10):891–898, 2007. [doi:10.2165/00002018-200730100-00007](https://doi.org/10.2165/00002018-200730100-00007) | Alerts alone produced disproportionality signals | Why only reports received before *t₀* count, and why SA3 exists | abstract |
| B3 | Hartnell NR, Wilson JP. Replication of the Weber effect using postmarketing adverse event reports voluntarily submitted to the US FDA. *Pharmacotherapy* 24(6):743–749, 2004. [doi:10.1592/phco.24.8.743.36068](https://doi.org/10.1592/phco.24.8.743.36068) | Reporting peaks early after approval | Time-matched baselines; product age as a confounder | abstract |
| B4 | Norén GN, Orre R, Bate A, Edwards IR. Duplicate detection in adverse drug reaction surveillance. *Data Min Knowl Disc* 14(3):305–328, 2007. [doi:10.1007/s10618-006-0052-8](https://doi.org/10.1007/s10618-006-0052-8) | Probabilistic de-duplication | Known limitation: Switchback relies on openFDA's latest-version rule only | metadata |
| B5 | openFDA. *Drug adverse event overview* (responsible use and disclaimer). [open.fda.gov](https://open.fda.gov/apis/drug/event/) | Reports do not establish causation and cannot estimate incidence; publicity affects reporting | Source of the FAERS caveat shown on the site | page |

## 7. Negative controls and multiplicity

| Ref | Citation | Method | Use | Basis |
|---|---|---|---|---|
| N1 | Lipsitch M, Tchetgen Tchetgen E, Cohen T. Negative controls: a tool for detecting confounding and bias in observational studies. *Epidemiology* 21(3):383–388, 2010. [doi:10.1097/EDE.0b013e3181d61eeb](https://doi.org/10.1097/EDE.0b013e3181d61eeb) | Negative-control exposures and outcomes | Backtest controls (no-recall firms); Phase 6 negative-control outcomes | abstract |
| N2 | Benjamini Y, Hochberg Y. Controlling the false discovery rate: a practical and powerful approach to multiple testing. *JRSS-B* 57(1):289–300, 1995. [doi:10.1111/j.2517-6161.1995.tb02031.x](https://doi.org/10.1111/j.2517-6161.1995.tb02031.x) | FDR step-up procedure | Phase 6 multiplicity across many manufacturer-outcome tests | abstract |
| N3 | Schuemie MJ, Ryan PB, DuMouchel W, Suchard MA, Madigan D. Interpreting observational studies: why empirical calibration is needed to correct p-values. *Stat Med* 33(2):209–218, 2014. [doi:10.1002/sim.5925](https://doi.org/10.1002/sim.5925) | Empirical null from negative controls | Phase 6 calibrated p-values alongside uncalibrated ones | abstract |

## 8. Time-series anomaly and change-point methods

| Ref | Citation | Note | Use | Basis |
|---|---|---|---|---|
| T1 | Google Cloud. *The CREATE MODEL statement for ARIMA_PLUS models.* [docs](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-create-time-series) | auto.ARIMA with decomposition. Spike/dip cleaning and step-change adjustment are **on by default** | S1. Settings are fixed in the protocol, and SA10 turns cleaning off | page |
| T2 | Google Cloud. *The ML.DETECT_ANOMALIES function.* [docs](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-detect-anomalies) | Default probability threshold 0.95; outputs bounds and probability | S1 threshold fixed at 0.99 (SA1: 0.95, 0.999) | page |
| T3 | Killick R, Fearnhead P, Eckley IA. Optimal detection of changepoints with a linear computational cost. *JASA* 107(500):1590–1598, 2012. [doi:10.1080/01621459.2012.737745](https://doi.org/10.1080/01621459.2012.737745) | PELT; implemented in `ruptures` | Phase 6 change points. The penalty is pre-specified before use | metadata + library docs |

## 9. Implications adopted in the protocol

1. **Thresholds are fixed in advance, not tuned:** IC025 > 0 (primary S2), PRR ≥ 2 with ≥ 3 cases and
   χ² ≥ 4 (Evans 2001), and EB05 ≥ 2 (a widely used convention that is not primary-sourced here,
   used only in SA8).
2. **Stimulated reporting is a confounder** (B1, B2). Only reports received before *t₀* count, the
   post-recall window is descriptive only, publicity exclusions apply in SA3, and sham dates in SA9.
3. **Comparisons are within ingredient** across manufacturers. This holds indication and reporting
   environment roughly fixed, and same-calendar-window controls absorb product age and secular
   trends (B3).
4. **Behavioral signals (Phase 6)** use self-controlled and sequence designs (C1–C3, Q1–Q3). They
   adjust for the refill itself (S5, S6) and for pill-appearance changes (S7, S8), and they separate
   pharmacy-driven from patient-driven switches.
5. **Multiplicity:** Holm correction for the 5 backtest signal tests. Benjamini-Hochberg FDR and
   empirical calibration for the many Phase 6 tests (N2, N3).
6. **Test oracles:** the shrinkage IC is checked against Norén 2013 and MaxSPRT critical values
   against Kulldorff & Silva 2017 (both read in full). MGPS is checked against openEBGM as a second
   implementation, and is labeled as such.
7. **Expect small effects to be missed** (C4). Phase 6 reports power curves, and Phase 5 reports the
   minimum detectable difference.

## Not yet verified
DuMouchel 1999 worked tables; Bate 1998 and Norén 2006 worked examples; a primary source for
EB05 ≥ 2; Lucas 1985 ARL tables; the contents of Page 1954, DuMouchel & Pregibon 2001, Norén 2007,
Bate & Evans 2009 and Pratt 2015; the text of Woodcock 2012; and a primary self-controlled cohort
paper. Nothing in the protocol depends on these for a number.
