# Roadmap

Ten days, one area of private markets a day. Each day is a GitHub issue, a branch, a series of
small commits, a pull request with its rationale, green CI and a release (Day N is v0.N.0; Day 10
is v1.0.0). Every day holds its measures to references they share no code with: published worked
examples, independent methods, identities that must hold, and funds whose truth is known.

| Day | Area | Issue | Release | Status |
|---|---|---|---|---|
| 1 | Cash flows and performance measures: every IRR, MIRR, multiples, the PME family, the J-curve | #1 | v0.1.0 | ✅ Done |
| 2 | Fees, waterfalls and carried interest as an option: European and American carry, hurdle, catch-up, clawback, Metrick-Yasuda | #2 | v0.2.0 | ✅ Done |
| 3 | Stochastic fund cash-flow models and secondary pricing: Takahashi-Alexander, calibration, discounts to NAV | #3 | v0.3.0 | ✅ Done |
| 4 | Venture capital: preferred stock as a portfolio of options (OPM, Gornall-Strebulaev), post-money valuations | #4 | v0.4.0 | ✅ Done |
| 5 | Nowcasting private equity NAVs: state-space models and the Kalman filter on reported values | #5 | v0.5.0 | ✅ Done |
| 6 | Smoothed returns and hidden risk: Geltner and GLM unsmoothing, appraisal indices against listed proxies | #6 | v0.6.0 | ✅ Done |
| 7 | Risk-adjusted performance with stochastic discount factors: Korteweg-Nagel GPME, cash-flow betas | #7 | v0.7.0 | ✅ Done |
| 8 | Optimal allocation with illiquid assets: commitment pacing, liquidity constraints, dynamic programming | #8 | v0.8.0 | ✅ Done |
| 9 | Hedge funds and liquid alternatives: factor replication, trend following, tail risk | #9 | v0.9.0 | ✅ Done |
| 10 | The endowment digital twin: a 30-year simulator, dashboard and reproducible reports | #10 | v1.0.0 | ✅ Done |

The plan was revised on Day 2 to make room for option-based valuation (carry, venture preferred stock),
NAV nowcasting and stochastic discount factors; the issues were retitled to match.

The deal-level leveraged buyout - operating model, debt schedule, value bridge, exit waterfall -
is not repeated here; it is [lbo-returns-engine](https://github.com/elmarfarajov/lbo-returns-engine).

## Day 1 - cash flows and performance measures ✅

**Issue #1, release v0.1.0.**

- **Every IRR.** The NPV is scanned in `ln(1 + r)` and each root refined. The count is bounded by
  Descartes' rule, and the scan agrees with polynomial roots and with mpmath at 50 digits.
  Norstrom's condition guarantees one *positive* IRR only: 216 of 606 random streams meeting it
  also had a negative one.
- **Published examples reproduced.** Excel's XIRR to its own tolerance, MIRR to the printed
  digit, and Lorie and Savage's pump to 9e-16.
- **The IRR managed.** A subscription line delaying calls by a year lifts the IRR from 10.5% to
  11.5% while the TVPI falls from 1.80 to 1.70.
- **Five PMEs, one identity.** Kaplan-Schoar, Direct Alpha, Long-Nickels, PME+ and mPME agree to
  1e-15 on a fund that replicates the index. On real S&P 500 paths:
  - a beta of 1.8 is credited as 3 to 15 points of alpha;
  - the benchmark moves Direct Alpha by 6 points;
  - identical managers' IRRs span 1% to 20% across vintages.

**Notes:** [cash flows and performance measures](notes/cash-flows-and-performance.md).


## Day 2 - fees, waterfalls and carried interest as an option ✅

**Issue #2, release v0.2.0.**

- **The waterfall engine** (`pmlab.waterfall`). European and American waterfalls, fee bases,
  compounded hurdle, partial catch-up, interim carry, clawback with partial recovery; vectorised
  over funds. Every pound accounted for to 1e-13.
- **Gross to net.** 15% gross becomes 10.2% net under 2 and 20; the GP's take is 34% of gross
  profit. The catch-up pins 6% of simulated funds at exactly the hurdle.
- **Carry as an option** (`pmlab.carry`). Closed form `cu C(H) - (cu - c) C(V*)`, matched by Monte
  Carlo through the waterfall and by quadrature. In present value 83% of the GP's revenue is
  fixed fees; the break-even alpha is 4.0% a year.
- **American waterfalls.** The clawback is owed by 82% of funds. A portfolio of options is worth
  4.9 against 0.7 for an option on a portfolio of independent deals.
- **Sixteen charts, six validation checks, ADRs 0006-0008.**

## Day 3 - fund cash-flow models and the secondary market ✅

**Issue #3, release v0.3.0.**

- **`pmlab.fundmodel`.** Takahashi-Alexander (IRR = G by identity), least-squares calibration, a
  quarterly stochastic model with market beta, own risk, cash-flow noise and smoothed NAVs, and a
  vintage study (46% of IRR variance between vintages).
- **`pmlab.secondary`.** LP interests valued at the buyer's required return; discount zero at the
  fund's expected return; decomposition into assets, unfunded commitment and staleness; crash
  dynamics with stale NAVs; buyer IRR distributions.
- **Sixteen charts, six validation checks, ADRs 0009-0011.**

## Day 4 - venture capital: preferred stock as options ✅

**Issue #4, release v0.4.0.**

- **`pmlab.venture`.** Securities with preference multiples, seniority, participation, caps and
  cumulative dividends; the exit waterfall with conversion as a best-response equilibrium; the OPM
  integrated exactly over the piecewise-linear payoff; the backsolve; Monte Carlo with a control
  variate; random cap tables.
- **Findings.** The stylised $3.0bn company is worth $1.80bn (66.6% overstated); common is worth 56%
  of the round price. Terms move the overstatement from 51% (all pari passu) to 218% (2x). It does
  not depend on the round price when the latest class is senior. 200 random companies: median 61%.
- **Fifteen charts, six validation checks, ADRs 0012-0014.**

## Day 5 - nowcasting fund values with the Kalman filter ✅

**Issue #5, release v0.5.0.**

- **`pmlab.nowcast`.** Noisy partial-adjustment appraisals; a moment-matched Kalman filter for a
  fund's true value driven by the market and its cash flows; the RTS smoother; pooled maximum
  likelihood; the naive, Dimson and roll-forward shortcuts.
- **Findings.** Error 14.2% (reported) against 10.5% (filter) and 8.1% (smoother); honest 90%
  intervals; parameters recovered from panels, not from single funds; reported-NAV betas biased
  to about a x beta.
- **Ten charts, four validation checks, ADRs 0015-0016.**

## Day 6 - smoothed returns and hidden risk ✅

**Issue #6, release v0.6.0.**

- **`pmlab.smoothing`.** A model index of funds across vintages with a public and a private factor;
  Geltner and GLM unsmoothing; risk tables, horizon correlations and maximum-Sharpe weights.
- **Findings.** Reported volatility half the truth, beta 0.41 against 0.90, Sharpe 1.12 against
  0.66; Geltner restores the risk; GLM(2) finds the weights but understates volatility; GLM(4) is
  not identified on 25 years.
- **Ten charts, four validation checks, ADR 0017.**

## Day 7 - risk-adjusted performance with a stochastic discount factor ✅

**Issue #7, release v0.7.0.**

- **`pmlab.gpme`.** The exponential-affine SDF (closed form and sample-moment fit), break-even
  drifts, GPME as NPV per pound called, and Driessen-Lin-Phalippou cash-flow betas.
- **Findings.** KS-PME rewards leverage (+17.5% at beta 2 on fair funds); GPME is neutral at every
  beta but noisy for a single fund; cash-flow betas need hundreds of funds.
- **Fix.** `cashflows.irr_roots` no longer reports spurious touching roots at high rates.
- **Ten charts, four validation checks, ADR 0018.**

## Day 8 - allocating to illiquid assets ✅

**Issue #8, release v0.8.0.**

- **`pmlab.allocation`.** An endowment's private equity programme simulated vintage by vintage with
  pacing rules, spending, a liquidity floor and forced secondary sales; programme moments;
  mean-variance; a DP with rebalancing at random times.
- **Findings.** Constant pacing holds a 20% target; the denominator effect is an appraisal lag;
  forced sales are rare below a 50% allocation; reported risk misleads mean-variance four-fold;
  illiquidity itself costs about 0.05% a year.
- **Ten charts, four validation checks, ADR 0019.**

## Day 9 - hedge funds and liquid alternatives ✅

**Issue #9, release v0.9.0.**

- **`pmlab.hedgefunds`.** Time-series momentum; lookback straddles priced in closed form, with the
  Broadie-Glasserman-Kou shift for daily monitoring, and straddle factors; rolling linear clones;
  an at-the-money put factor from the VIX; the manipulation-proof performance measure; 2 and 20
  with a high-water mark.
- **Data.** Daily closes of ten ETFs, QAI, DBMF, the CBOE PutWrite index, the VIX and the T-bill
  yield (`pmlab market fetch`, stored locally).
- **Findings.** Trend following earned equity-like returns with a negative beta; one-month straddle
  factors explain little of it; clones fail on non-linear strategies; put-writing alpha is an
  option premium; fees take over half of a Sharpe-0.5 fund's gross return.
- **Ten charts, four validation checks, ADR 0020.**

## Day 10 - the endowment digital twin ✅

**Issue #10, release v1.0.0.**

- **`pmlab.twin`.** A 30-year quarterly endowment: liquid assets, a paced private equity programme
  built from the Day 3 fund model, a hedge-fund sleeve, inflation, four spending rules, a liquidity
  floor with forced secondary sales, and stresses. Every measure is real.
- **Reproducible reports.** Each manifest holds every input, the library versions and a SHA-256
  digest; `pmlab twin --check` re-runs and verifies it, in CI too.
- **Dashboard.** `pmlab dashboard` writes one page over every engine.
- **Findings.** A 5% rate loses half the model endowment's real value in the median over 30 years,
  and about 3.2% keeps it. Smoothing rules steady the budget at the cost of later generations.
  Inflation is the stress that hurts most. Private equity adds what its assumed premium adds.

