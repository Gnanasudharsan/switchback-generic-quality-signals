# ADR 0002: Shrinkage IC as the primary disproportionality method; published test oracles

- Status: accepted
- Date: 2026-12-08
- Related: [`docs/protocol.md`](../protocol.md) signals S2 and S3b, sensitivity analysis SA8;
  [`docs/literature.md`](../literature.md) D1, D6, D9, M2

## Context
The spec asks for empirical Bayes disproportionality (MGPS or BCPNN), "implemented and unit-tested
against published worked examples", plus MaxSPRT and CUSUM. The literature review checked which
sources actually print numbers that can serve as test oracles:
- **Norén, Hopstadius & Bate (2013):** read in full. It gives the shrinkage IC with exact Gamma
  credibility limits and closed-form approximations (§3.1, Eq. 11–14). These are checkable.
- **DuMouchel (1999), MGPS:** paywalled, so its tables could not be read. The common EB05 ≥ 2
  threshold could not be traced to a primary source that was read. The openEBGM R package prints
  fitted hyperparameters on its bundled data, but that is a second implementation, not a published
  worked example.
- **Kulldorff & Silva (2017):** read in full. Table 1 lists exact Poisson MaxSPRT critical values.

## Decision
1. **Primary S2 = shrinkage information component** (BCPNN-type, α₁ = α₂ = ½): signal when
   IC025 > 0 and O ≥ 3. Unit tests compare exact Gamma quantiles with Norén 2013 Eq. 13–14 and
   reproduce the O/E arithmetic in its Table 1.
2. **MGPS (EB05 ≥ 2)** is implemented as sensitivity analysis SA8. Its tests compare against frozen
   openEBGM outputs and are labeled *second-implementation check* everywhere, never "published
   example".
3. **MaxSPRT** critical values are computed exactly, and unit tests reproduce Kulldorff & Silva 2017
   Table 1 to 1e-5.
4. **Poisson CUSUM** decision limits are calibrated by seeded simulation to a target in-control ARL.
   Tests check the simulated ARL against its target within Monte Carlo error.

## Consequences
- Every primary signal has a test against numbers published by someone else.
- If MGPS and the shrinkage IC disagree in the backtest, SA8 shows that openly. No method is swapped
  after results are seen.
- The protocol's S2 definition depends on this ADR, so changing it after `protocol-v1` requires a
  logged deviation.
