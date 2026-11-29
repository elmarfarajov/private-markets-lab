# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[semantic versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-11-29

Day 10: the endowment digital twin. The lab is complete.

### Added

- **`pmlab.twin`**: `simulate` (a 30-year quarterly endowment with liquid equity, bonds and a
  hedge-fund sleeve, a paced private equity programme built from the Day 3 fund model, AR(1)
  inflation, four spending rules, a liquidity floor with forced secondary sales, and crash and
  inflation shocks), `summary` (real measures), `sources` (an exact split of the change in real
  wealth), and `manifest` / `check` / `to_markdown` (reproducible reports with a SHA-256 digest).
- **`pmlab.dashboard`** and `pmlab dashboard`: one generated page over every engine.
- **`pmlab twin`**: writes a report and manifest; `--check` re-runs and verifies one. CI verifies
  the committed base report on Linux.
- Ten charts, the Day 10 note, ADR 0021, the base report in `docs/reports/base`.
- Four validation checks (55 in all) and 7 tests.

## [0.9.0] - 2026-11-27

Day 9: hedge funds and liquid alternatives.

### Added

- **`pmlab.hedgefunds`**: `tsmom` (time-series momentum), `lookback_call` / `lookback_put` /
  `lookback_straddle` (Goldman-Sosin-Gatto, with the Broadie-Glasserman-Kou shift for discrete
  monitoring) and `lookback_mc`, `straddle_returns` and `class_factors`, `linear_clone` and
  `clone_quality`, `put_factor`, `mppm`, `summary`, `two_and_twenty` and `fee_share`, `ols` with
  Newey-West errors.
- **`pmlab.market`**: daily closes of the liquid-alternative universe (`fetch_alts`, `load_alts`),
  fetched by `pmlab market fetch`.
- Ten charts, the Day 9 note, ADR 0020.
- Four validation checks (51 in all) and 10 tests.

## [0.8.0] - 2026-11-26

Day 8: allocating to illiquid assets.

### Added

- **`pmlab.allocation`**: `simulate_programme` (vintage-by-vintage programme with pacing rules,
  spending, a liquidity floor, crash scenarios and forced secondary sales at a market-dependent
  discount), `programme_moments`, `mean_variance`, and `solve_dp` / `illiquidity_cost` (CRRA
  investor with an illiquid asset rebalanced at random times).
- Ten charts, the Day 8 note, ADR 0019.
- Four validation checks (47 in all) and 9 tests.

## [0.7.0] - 2026-11-25

Day 7: risk-adjusted performance with a stochastic discount factor.

### Added

- **`pmlab.gpme`**: `SDF` (Kaplan-Schoar, log-normal closed form, sample-moment fit),
  `fair_alpha`, `npv`, `gpme` (NPV per unit called), `pme_ratio`, and `cashflow_beta`
  (Driessen-Lin-Phalippou).
- Ten charts, the Day 7 note, ADR 0018.
- Four validation checks (43 in all) and 8 tests.

### Fixed

- `cashflows.irr_roots` reported spurious touching roots where the NPV is merely discounted
  towards zero at high rates. It now requires a local minimum with no sign change beside it.
- Property tests no longer generate denormal amounts.

## [0.6.0] - 2026-11-14

Day 6: smoothed returns and the risk they hide.

### Added

- **`pmlab.smoothing`**: `build_index` (model funds of many vintages sharing a public and a private
  factor, aggregated at true value and at reported NAV), Geltner unsmoothing, GLM maximum likelihood
  with weights summing to one, partial-adjustment weights, risk tables, horizon correlations and
  maximum-Sharpe weights.
- Ten charts, the Day 6 note, ADR 0017.
- Four validation checks (39 in all) and 9 tests.

## [0.5.0] - 2026-11-06

Day 5: nowcasting fund values from stale, noisy NAVs with the Kalman filter.

### Added

- **`pmlab.nowcast`**: `appraise` (partial adjustment with appraisal noise), `Params` (and the true
  parameters of the Day 3 simulator), `Data`, a moment-matched Kalman filter over many funds at once,
  the Rauch-Tung-Striebel smoother, pooled maximum-likelihood estimation, reported returns, naive and
  Dimson betas, the market roll-forward shortcut and error measures with a size floor.
- Ten charts, the Day 5 note, ADRs 0015-0016.
- Four validation checks (35 in all) and 11 tests.

## [0.4.0] - 2026-10-25

Day 4: venture capital, preferred stock as a portfolio of options.

### Added

- **`pmlab.venture`**: `Security` and `CapTable` (preference multiple, seniority, participation and
  cap, cumulative dividend, conversion ratio); the exit waterfall with conversion found as a
  best-response equilibrium; `Payoffs`, the option-pricing method integrated exactly over the
  piecewise-linear payoff; `backsolve` of the latest round; Monte Carlo with the exit value as a
  control variate; random cap tables and an overvaluation sample.
- Fifteen charts, the Day 4 note, ADRs 0012-0014.
- Six validation checks (31 in all) and 17 tests.

## [0.3.0] - 2026-10-24

Day 3: fund cash-flow models and the secondary market.

### Added

- **`pmlab.fundmodel`**: the Takahashi-Alexander model and its projection; least-squares
  calibration to annual curves; annual curves from dated flows; a quarterly stochastic model (market
  beta, own risk, lognormal cash-flow noise, appraisal smoothing) that can start from any fund
  state; the noise-free expected path; a vintage study and the between/within variance split.
- **`pmlab.secondary`**: fund states, the value and discount of an LP interest at a required return,
  the decomposition of a discount, discount grids, crash dynamics with stale NAVs, buyer IRR
  distributions, and a Monte Carlo check.
- Sixteen charts, the Day 3 note, ADRs 0009-0011.
- Six validation checks (25 in all) and 20 tests.

## [0.2.0] - 2026-10-19

Day 2: fees, waterfalls and carried interest as an option.

### Added

- **`pmlab.waterfall`**: `Terms` (fee bases, carry, hurdle, catch-up, European or American, clawback
  recovery); the fee schedule with the invested share solved exactly; vectorised European and
  American waterfalls; the clawback to a whole-fund entitlement; gross-to-net tables; a lognormal
  deal model with a common factor; a conservation check.
- **`pmlab.carry`**: Black (1976) calls; the carry's option decomposition and closed form;
  risk-neutral valuation of fees, carry and the LPs' stake; the break-even alpha; single-deal Monte
  Carlo through the waterfall.
- **`pmlab fees`** command: gross to net and the contract's value for any terms.
- Sixteen charts, the Day 2 note, ADRs 0006-0008.
- Six validation checks (19 in all) and 28 tests, including a property-based conservation test.

### Changed

- The ten-day plan was revised (Days 3-10) and the issues retitled.
- Chart subtitles wrap narrower so that they are not cut off.

## [0.1.0] - 2026-10-18

Day 1: cash flows and performance measures. Every IRR of a stream, the multiples, five public
market equivalents, and the stylised funds and real index paths that test them.

### Added

- **`pmlab.cashflows`**:
  - `CashFlows`, with one sign convention and the NAV as a final distribution;
  - NPV, and every IRR in a range (`irr_roots`), with Descartes' bound;
  - Norstrom's condition, a unique-or-refuse `irr`, MIRR, the multiples, and interim measures
    along a fund's life.
- **`pmlab.pme`**: Kaplan-Schoar, Direct Alpha, Long-Nickels (reporting its failures), PME+,
  mPME, and a report of all five.
- **`pmlab.synthetic`**: a stylised fund built deal by deal with a known alpha, beta, own risk
  and fees, on simulated or real index paths.
- **`pmlab.market`**: four total-return benchmarks from Yahoo Finance, stored locally by
  `pmlab market fetch`.
- **`pmlab validate`**: 13 checks against published examples, independent methods, identities
  and known truths.
- **`pmlab irr`**: every IRR, the multiples and the PMEs of a cash-flow file.
- **Seven charts**, a methodology note, ADRs 0001 to 0005, and tests, including
  property-based ones.

### Found

- **Norstrom's condition guarantees one positive IRR, not a unique one.** 216 of 606 random
  streams meeting it also had a negative IRR.
- **Long-Nickels has no unique IRR** for 14 of 25 stylised funds with a 3% alpha, whenever the
  index account goes negative.
- **A zero-alpha fund with beta 1.8 shows 3 to 15 points a year of Direct Alpha** against the
  S&P 500 in every vintage since 1990.
