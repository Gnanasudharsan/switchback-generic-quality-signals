# I tried to catch bad batches of generic drugs before the recall. Public data couldn't.

*Draft for LinkedIn / Medium. Every number comes from a results file in the repository and is
traced in [numbers-trace.md](numbers-trace.md).*

Generic drugs are made by many manufacturers. When one manufacturer's version of a drug has a
quality problem, patients often notice before any recall: they stop taking it, get switched back to
the brand or another manufacturer, need an add-on medication, or end up in the emergency room.
Pharmacies and health plans see those patterns in dispensing data. The FDA publishes recalls,
warning letters, import alerts, inspection outcomes and adverse event report counts. I wanted to
know whether those two kinds of evidence could flag a problem product earlier. I also wanted to
build it so that a pharmacy-quality director, a PBM data scientist and a staff engineer could
all check the work rather than take my word for it.

The project is called Switchback. It is open source and runs on a $0 budget. The site is
<https://switchback-signals.vercel.app>.

## The question I could test with real data

I don't have real dispensing data, and I didn't want any: no real patient data is used anywhere in
the project. So the real-data question was narrower: **do public FDA signals rise before real
recalls more often than they do for comparable products that were not recalled?**

Before looking at any outcome, I wrote the analysis down and tagged it in git (`protocol-v1`). It
covers the recall set, how controls are chosen, the five signals, the time windows, the primary
test and the decision rule. Every later change went into a deviations log first. Some changes were
made after results existed, and those are labeled post hoc.

The study: 684 real Class I and II recalls of multisource oral solid generics, 2014–2024. For each
recall, up to three control products were drawn from other manufacturers of the same ingredient and
dosage form that had no recall, warning letter or import alert around the same date. Sharing the
ingredient and calendar window means ingredient-wide trends and publicity hit cases and controls
alike.

## The answer: no detectable early signal

The composite of five public signals fired in the year before the recall for **14.3%** of recalled
products (95% CI 11.9–17.2). It fired for **15.3%** of the matched products without a recall
(13.8–17.0). The difference is −1.0 percentage points (−7.4 to 6.0), with a matched permutation
p-value of 0.53. Under the decision rule I wrote in advance, that is "no detectable early signal".
The conclusion held in all 26 sensitivity analyses.

One signal, regulatory actions, did look informative, and it would have been easy to headline it.
It doesn't hold up. The protocol excluded controls whose firm had a warning letter or import alert
in the window, so controls could hardly fire that signal at all. A post-hoc comparison without that
asymmetry put it at 4.3% for recalls against 4.6% for controls. I report it as a design artifact,
not a finding.

I also found a bug after the results: one signal could not fire for 380 of the 684 recalls. The
registered result stays the primary one. A labeled, post-hoc corrected version did not change the
conclusion.

## What I could test only in simulation

The behavioral side (switchbacks, early discontinuation, add-on therapy, ER visits) needs member-level
dispensing data. I built it on synthetic members (Synthea plus my own dispensing simulator) and
fictional manufacturers such as "Halden Labs", planted defects of known size, and ran 4,500 Monte
Carlo replicates.

The rule I set in advance: across a year of monitoring with **no** defect, a method may raise a
false alarm somewhere in at most 20% of replicates. Only one method passed: a Cox model that
compares a manufacturer with **concurrent** manufacturers of the same molecule. It had 11.6%
family-wise false alarms (9.6–13.8). It detected a doubling of risk in 47–88% of replicates at
20,000 or more members, and a tripling in 90–100%.

The classic surveillance methods failed that rule on this data:

- CUSUM and MaxSPRT raised a false alarm in 99% of no-defect replicates.
- Empirical Bayes raised one in 48%.
- So did my composite score, in 74%, and it missed its own 80% detection target.

The first version of the simulation had a start-up bug that made baseline switch rates too low.
I fixed it, froze a second plan by hash before running a single replicate, and reported both
versions.

The lesson I'm taking: compare a manufacturer with its peers at the same time, not with its own
past. Switching behavior drifts, and fixed-baseline methods turn that drift into alarms.

## The parts that worked as engineering

- **Warning letters, auto-evaluated.** A local language model extracts the problem categories from
  638 FDA drug-quality warning letters. Each quote must appear verbatim in the letter. FDA's own
  cited regulations served as ground truth, so no human labels were needed. On 510 held-out letters:
  precision 80.4% (77.8–82.8), recall 72.2% (69.4–74.8). 22% of letters were rejected because a
  quote was not verbatim. I kept the rejections rather than loosening the check.
- **Firm names.** The same company appears under many spellings across FDA sources. Resolution
  favors precision: pairwise precision 0.864, recall 0.520. A false link would attach one company's
  record to another.
- **Recall response.** On a synthetic recall, the tool lists 1,132 affected members and 45
  pharmacies in 0.01 seconds. It offers same-TE-code alternatives and queues plain-language
  outreach in four languages, every draft pending human approval. The non-English templates are
  marked as unreviewed translations until a fluent reviewer checks them. Model-written drafts passed
  the guardrails but were not more readable than the templates, so the templates stay the default.
- **Standards.** The same logic produces a FHIR R4 bundle: 61 of 61 resources were created on a
  HAPI FHIR server and 40 of 40 references resolve. It also answers CDS Hooks calls, and the public
  CDS Hooks sandbox shows the expected card.
- **$0 stack.** It runs on a BigQuery sandbox with no billing, so no table update statements and
  every table deleted after 60 days. That pushed me to make every pipeline rebuildable from scratch.
  The site and the CDS Hooks service run on Vercel's free tier. A weekly GitHub Actions job signs in
  without any stored key and warns before tables expire.

## What I'd say to someone building this for real

Public regulatory data alone is not an early-warning system for generic quality problems. At least,
it wasn't one here, with this design. The more promising evidence is behavioral and comparative:
how patients on one manufacturer's product fare against patients on the same molecule from other
manufacturers, over the same weeks. Testing that needs real dispensing data under a proper data use
agreement. Everything I built treats a flag as a signal for review, not evidence of a quality
defect, and that is the right default for anyone who picks it up.

The code, the pre-registered protocol, every deviation and every results file are in the
repository: <https://github.com/Gnanasudharsan/switchback-generic-quality-signals>.

*Not medical advice. No real patient data was used. Real manufacturers appear only through public
FDA records. FAERS reports do not establish causation.*
