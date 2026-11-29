# The endowment digital twin

*Day 10 of 10 · private-markets-lab v1.0.0*

## Summary

The first nine days each built one engine: cash-flow measures, waterfalls and carry, a stochastic
fund model, venture preferred stock, NAV nowcasting, unsmoothing, SDF-based performance, programme
pacing and hedge funds. An endowment meets all of them at once. It holds liquid assets and a private
equity programme, pays out every year to the institution it supports, and must do so for ever.

This note joins the engines into one balance sheet, the **endowment twin**. It is simulated quarter
by quarter for 30 years, and it is used to answer the questions an investment committee actually
argues about:

1. **How much can be spent?** What spending rate keeps the endowment's real value: Tobin's
   *intergenerational equity*, the same real support for every generation?
2. **Which spending rule?** How much do smoothing rules steady the budget, and what do they cost
   later generations?
3. **How much private equity?** What does the programme add, and when does it force sales?
4. **What breaks it?** A market crash, a decade of 1970s inflation, a liquidity squeeze.

The day also turns the lab into a finished tool. Each twin run writes a **report that records its
inputs, the software versions and a SHA-256 digest of the results**, and `pmlab twin --check`
re-runs a report and verifies it; CI does so on Linux for a report written on Windows. A generated
**dashboard** (`docs/DASHBOARD.md`) puts every engine on one page with the checks that hold it.

Findings, on a stylised model endowment (assumptions below; every number is computed):

1. **5% is too much for these return assumptions.** At a 5% Yale rule the median endowment ends
   30 years with 51% of its real wealth, and 78% of histories end poorer than they started. The rate
   that keeps the median whole is about **3.2%**. Even there almost half of histories end poorer: a
   rule chooses where the risk lands, not whether it exists.
2. **Smoothing steadies the budget, not the endowment.** The volatility of yearly real spending
   changes is 10.8% under a fixed percentage of wealth, 6.3% on a three-year average and 3.2% under
   the Yale rule. Median real wealth after 30 years is 60%, 60% and 51%. The Yale rule's
   stability is paid for by later generations.
3. **A crash is cut either now or later.** After a 33% market fall the percent rule cuts spending
   24% the next year and then holds. The Yale rule cuts 5% at first, but because it kept spending
   from a smaller fund, the shortfall reaches 32% by year 30.
4. **Spending a fixed real amount runs the fund down.** The "real" rule never cuts until it must.
   It ends with 10% of real wealth in the median and forces secondary sales in 42% of histories.
5. **Inflation is the stress that hurts most.** Six years of 10% inflation, with nominal returns
   unchanged, cost 59% of the Yale endowment's median real wealth at the horizon.
6. **Private equity adds what it is assumed to add.** Raising the target from 0 to 50% lifts median
   real wealth from 38% to 66%. This is the 10% expected return, at beta 1.2, given to the Day 3
   funds, not a finding about private equity. Forced secondary sales stay rare at 0.9% of
   histories at 50%, because distributions fund calls once the programme matures.
7. **Pacing overshoots.** Steering commitments on reported NAV builds the 25% target too fast. The
   median share peaks at 35% in year 6, undershoots to 17%, and settles at 25% only by year 30.

## 1. The model

The twin is `pmlab.twin.simulate`. Each quarter:

- **Liquid assets** (55% public equity, 25% bonds, 20% hedge funds, rebalanced each quarter) earn
  their return:
  - **Public equity** is log-normal: 7% a year, 16% volatility.
  - **Bonds** earn 3.5%, with 6% volatility.
  - **Hedge funds** earn cash (2.5%) plus 0.3 times the equity excess return, with 6% volatility
    of their own and no net alpha. That reflects Day 9: fees take most of the gross alpha, and
    hedge-fund indices have betas near 0.3.
- **Private equity.** Each year's vintage follows the Day 3 stochastic fund model: Takahashi-
  Alexander calls and distributions with noise, an expected asset return of 10%, beta 1.2 on the
  scenario's own market shocks, 10% volatility of its own, and appraisals that close 40% of the
  gap to true value each quarter. Calls are paid from liquid assets, and distributions are added
  to them.
- **Spending.** Spending is set at the start of each year and paid in four instalments, capped at
  half of wealth.
- **Liquidity floor.** If liquid assets fall below 5% of reported wealth, enough of the programme
  is sold on the secondary market to restore the floor. The discount is 5%, widening by 0.8 times
  the past year's market fall, as on Day 8.
- **Inflation** is an AR(1) by quarter around 2.5%, with persistence 0.9 and a stationary standard
  deviation of 1.5%. Wealth and spending are deflated by the resulting price level.

**Pacing.** Each year the twin commits `0.15 × target × W + 0.25 × (target × W − NAV)` at reported
values. These coefficients were calibrated so that the median reported share over years 10-30
matches the target: 24% for a 25% target, 38% for 40%.

**Spending rules** (`RULES`), with `s` the spending rate and `W` reported wealth at the start of the
year:

| Rule | Spending this year | Used by |
|---|---|---|
| `percent` | `s × W` | the textbook benchmark |
| `smoothed` | `s ×` mean of the last 12 quarter-end values of `W` | many US universities |
| `yale` | `0.8 × last year × (1 + inflation) + 0.2 × s × W` | Yale (Tobin's hybrid) and others |
| `real` | `last year × (1 + inflation)` | a fixed real budget |

**Measures** (`summary`): real wealth at the horizon (median and 10th percentile); the probability
that it ends below the start, or halves at some point; median real spending growth; median
volatility of yearly real spending changes; the median worst one-year cut; the probability of a cut
over 10% in a year; the median reported private equity share in years 10-30; the probability of a
forced sale; and the discounts paid.

**Where the money went** (`sources`). The change in real wealth splits exactly into five parts:

- liquid returns;
- private equity gains (the change in NAV, plus distributions, minus calls, plus NAV sold);
- spending;
- secondary discounts;
- inflation, `Σ W_(k−1) (1/P_k − 1/P_(k−1))`.

Each flow is deflated at the price level of its own quarter. A validation check holds the sum
to 1e-14.

## 2. The base case

![The twin](../images/tw-twin.png)

With a 25% private equity target and a 5% Yale rule (2,000 histories, seed 11):

| Measure | Value |
|---|---|
| Real wealth after 30 years, median | 0.51 |
| Real wealth after 30 years, 10th percentile | 0.15 |
| Probability real wealth ends below the start | 78% |
| Probability real wealth halves at some point | 61% |
| Real spending growth a year, median | −1.8% |
| Volatility of real spending changes, median | 3.2% |
| Worst one-year real cut, median | −7.2% |
| Reported private equity share, years 10-30 | 23.7% |
| Forced secondary sale | 0.1% of histories |

The committed report in [`docs/reports/base`](../reports/base/report.md) uses seed 0. There the
median is 0.53: two seeds differ by about the Monte Carlo error measured in section 8.

Why does a 5% rule lose? The liquid portfolio's expected *log* real return is:

- public equity: 7% − ½ × 16%² − 2.5% ≈ 3.2%;
- bonds: about 0.8%;
- hedge funds: about 1%.

At these weights, with a little diversification return, that blends to roughly 2-2.5%. Private equity, with its assumed premium, raises the
whole to a little over 3%. The median path is the log path, and 5% spending exceeds it by about 2%
a year. Thirty years of that is a factor of e^−0.6 ≈ 0.55. The simulation agrees with this rough
arithmetic, and the arithmetic is what an investment committee should check first.

![Where the money went](../images/tw-sources.png)

On average over 30 years:

- the 25%-target endowment spends 129% of its starting wealth in real terms;
- inflation takes 62% (purchasing power lost on wealth held);
- liquid assets earn 107% and private equity 58%.

Real wealth changes by −27% on average and by −52% without private equity. These are means, not
medians, so that the parts add up: a few very good histories pull the mean above the median.

## 3. How much can be spent

![The spending rate](../images/tw-rate.png)

| Spending rate | Median real wealth at 30 years | 10th percentile | Ends below start | Halves at some point | Real spending growth |
|---|---|---|---|---|---|
| 3.0% | 1.07 | 0.41 | 46% | 26% | +0.3% |
| 3.5% | 0.91 | 0.33 | 55% | 35% | −0.2% |
| 4.0% | 0.76 | 0.26 | 63% | 43% | −0.7% |
| 4.5% | 0.63 | 0.20 | 72% | 52% | −1.2% |
| 5.0% | 0.51 | 0.15 | 78% | 61% | −1.8% |
| 6.0% | 0.32 | 0.07 | 89% | 77% | −3.0% |

The rate at which the median keeps its real value is about 3.2%. That is lower than the 4-5% most
endowments spend, because the twin's returns are lower than most endowments assume. With equity at
8% instead of 7%, median real wealth at a 5% rate rises from 0.51 to 0.61, still well short of 1.

The table makes the trade-off explicit:

- every half point of spending costs about 12-16 points of median real wealth after 30 years;
- it adds about 6-9 points to the probability of ending poorer.

The general point: a sustainable rate is the expected *log* return, the geometric mean,
not the arithmetic one. Spending rules set against arithmetic returns are biased up by half the
portfolio variance, about 1% a year here.

## 4. Which spending rule

![Spending rules](../images/tw-rules.png)

| Rule | Median real wealth | Ends below start | Spending volatility | Worst cut (median) | Cut over 10% |
|---|---|---|---|---|---|
| percent | 0.60 | 77% | 10.8% | −20.9% | 100% |
| smoothed (3-year average) | 0.60 | 75% | 6.3% | −12.9% | 81% |
| Yale (80/20) | 0.51 | 78% | 3.2% | −7.2% | 14% |
| real (fixed real budget) | 0.10 | 79% | 0.0%* | 0%* | 47% |

\* *The real rule's yearly changes are zero until the fund runs dry. The median hides the 47% of
histories in which it then has to cut more than 10% in a year.*

What the table shows:

- **Spending volatility.** A fixed percentage of wealth passes all of the portfolio's volatility
  into the budget: in virtually every history there is a year with a real cut of more than 10%.
- **Three-year average.** Averaging over three years halves that.
- **Yale rule.** The rule moves only 20% of the way to the target each year, cutting volatility
  to a third.
- **Cost of stability.** Smoothing has a price. The Yale rule keeps spending high after bad years,
  so wealth recovers less. Median real wealth after 30 years is 0.51 against 0.60 for the other
  two rules.

The "real" rule is the extreme of this trade-off. It is perfectly stable, and it ends with a tenth
of its wealth.

## 5. A crash and a decade of inflation

![A crash](../images/tw-crash.png)

**The crash.** The market falls 33% in the first quarter of year 11, in every history. The chart
divides spending in each history by spending in the *same* history without the crash, which
separates the crash from the drift of spending.

| Rule | Year 12 | Largest shortfall | When |
|---|---|---|---|
| percent | −24% | −26% | year 15 |
| smoothed | −7% | −27% | year 26 |
| Yale | −5% | −32% | year 30 |

The rules differ in *when* the crash reaches the budget, not *whether*. The Yale rule delays the
cut, keeps spending from a smaller fund, and so ends with the largest permanent shortfall.

![Inflation](../images/tw-inflation.png)

**Inflation.** Inflation is held at 10% for years 6-11, with nominal returns unchanged. This is a
stress, not a forecast: in the 1970s nominal returns did not keep up either.

| Rule | Real wealth at 30 years, against no shock | Real spending, year 12 against year 6 |
|---|---|---|
| percent | −46% | −42% |
| Yale | −59% | −27% |
| real | −100% (the fund runs dry) | 0% |

The rule that protects today's budget against inflation leaves the loss to later generations, and
the rule that protects it fully destroys the fund. Real assets were not modelled. This is the
strongest argument the twin offers for holding them, and it is left as a limitation rather than
assumed away.

## 6. How much private equity

![PE target](../images/tw-pe-target.png)

| Target | Median real wealth | Ends below start | Reported share reached | Spending volatility | Forced sale |
|---|---|---|---|---|---|
| 0% | 0.38 | 91% | 0% | 2.8% | 0% |
| 10% | 0.43 | 86% | 9.6% | 2.9% | 0% |
| 25% | 0.51 | 78% | 23.7% | 3.2% | 0.1% |
| 40% | 0.60 | 71% | 37.5% | 3.6% | 0.2% |
| 50% | 0.66 | 66% | 46.5% | 3.8% | 0.9% |

More private equity raises wealth because the model funds are given a premium: 10% at beta 1.2,
against a 7% market and 2.5% cash. That is an alpha of about 2% a year. Day 7 showed that, against
an SDF, this kind of alpha is hard to establish from data. The column is therefore a statement
about the assumption. It shows what the premium is worth over 30 years: about 28 points of median
real wealth between 0% and 50%.

What the twin does show independently of the assumption:

- **The risks are small at these targets.** Spending volatility rises from 2.8% to 3.8%, and
  forced sales stay below 1% of histories.

![Liquidity](../images/tw-liquidity.png)

- **Liquidity tightens but does not fail.** Liquid assets cover unfunded commitments plus a
  year's spending 5.7 times in the median at a 25% target, and 2.9 times at 45%. The sawtooth is
  the annual cycle: commitments and the year's budget are set at the start of each year and
  drained over it. Below 50% the programme is self-funding once mature: distributions pay calls.

- **Pacing on reported NAV overshoots.** Early vintages are committed before any NAV exists, so
  commitments steered on reported NAV overshoot the target. The median share peaks at 35% in
  year 6, undershoots to 17%, and settles at 25% only by year 30. In the crash the reported share
  moves +0.8 points in the quarter while the true share falls 4.7: this is Day 8's denominator
  effect inside a whole endowment.

![Allocation](../images/tw-allocation.png)

**Other sleeves**, at the same seed:

| Change | Median real wealth |
|---|---|
| Hedge-fund sleeve moved into bonds | 0.52 (base 0.51) |
| Hedge-fund sleeve with 2% net alpha | 0.58 |
| Equity expected return 8% | 0.61 |
| No inflation risk | 0.52 |

A hedge-fund sleeve without net alpha is a bond substitute: it adds little and costs little.

## 7. Reproducible reports

A number an investment committee acts on should be reproducible by someone else. `pmlab twin`
writes two files:

- `report.md`: the inputs and the twelve measures;
- `manifest.json`: every input (the policy, the economy including the full fund model, the shock,
  years, scenarios and seed), the measures rounded to ten significant digits, the versions of
  pmlab, numpy and Python, and a SHA-256 digest of the inputs and measures together.

`pmlab twin --check manifest.json` rebuilds the objects from the manifest, re-runs the simulation
and compares digests. It fails if:

- any input was changed (a re-run gives other results);
- any recorded result was edited (the digest no longer matches the record);
- a platform or library change alters a result in its tenth significant digit.

Validation holds all four properties, and the tests check that a changed seed or an edited
measure fails. The committed base report is checked in CI on Linux against a manifest written on
Windows.

The digest pins one seed exactly, but it does not say how much a different seed would move the
answer. That is shown next.

## 8. How many scenarios

![Convergence](../images/tw-convergence.png)

The median real wealth after 30 years was estimated from ten independent seeds at each number of
scenarios:

- the spread between seeds falls with slope −0.50 on log scales, as Monte Carlo theory says it
  should;
- the spread is 5.0 points at 125 scenarios and 1.4 points at 2,000.

The twin runs 1,000 scenarios over 30 years in about 0.4 seconds, so 2,000 is the default, and
differences between policies smaller than about 3 points should not be reported as findings.

## 9. Validation

| Check | Reference | Result |
|---|---|---|
| A riskless endowment, no private equity, 5% of wealth | closed form `W(y+1) = W(y) [G⁴ − s/4 (G³ + G² + G + 1)]`, deflated | 1.2e-15 |
| The Yale rule's steady state | fixed point `x = (1 − w) s / (1 − w e^π / Γ)`, `Γ = G⁴ − x/4 (G³ + G² + G + 1)` | 3.3e-12 at year 150 |
| Real wealth accounting | the five sources add to the change in real wealth, 50% target with a crash, forced sales in 60% of histories | 1.1e-14 |
| Reports | the same inputs give the same digest; a re-run verifies; another seed or an edited result fails | all hold |

The Yale check first failed at year 60, with an error of 1.2e-6. The rule converges geometrically,
by a factor of about 0.87 a year in this economy, so at year 60 it is still converging. The check
now runs 150 years. The tests also caught a bug in the first version of the smoothed rule: it
averaged twelve *year*-ends instead of twelve quarter-ends.

## 10. Limitations

- **Stylised assumptions.** Returns are log-normal, with no regime changes or valuation-dependent
  expected returns. All conclusions about levels (the 3.2% sustainable rate, the value of private
  equity) depend on the assumed expected returns. The tables show how they move.
- **The private equity premium is assumed** (section 6), not estimated. The fund-level data that
  could estimate it are licensed (ADR 0004).
- **Inflation is independent of returns.** No asset hedges it, and there are no real assets or
  index-linked bonds. The inflation stress is therefore a worst case for this portfolio, not for
  a real endowment.
- **No gifts or new money.** Real endowments receive donations, often 1-2% of wealth a year, which
  would raise every wealth path.
- **No credit line.** Liquidity shortfalls go straight to the secondary market. Real endowments
  borrow first, as Harvard and Stanford did in 2008-09.
- **Reproducibility is exact only on the same library versions.** The manifest records them. A
  new numpy could change results in the last digits, and `--check` would then say so.

## References

- Tobin, J. (1974). What is permanent endowment income? *American Economic Review* 64(2), 427-432.
- Dybvig, P. H. (1999). Using asset allocation to protect spending. *Financial Analysts Journal* 55(1), 49-62.
- Merton, R. C. (1993). Optimal investment strategies for university endowment funds. In *Studies of Supply and Demand in Higher Education*, University of Chicago Press.
- Swensen, D. F. (2009). *Pioneering Portfolio Management*, 2nd ed. Free Press.
- Takahashi, D. and Alexander, S. (2002). Illiquid alternative asset fund modeling. *Journal of Portfolio Management* 28(2), 90-100.
- Ang, A., Papanikolaou, D. and Westerfield, M. M. (2014). Portfolio choice with illiquid assets. *Management Science* 60(11), 2737-2761.
- Brown, K. C., Garlappi, L. and Tiu, C. (2010). Asset allocation and portfolio performance: evidence from university endowment funds. *Journal of Financial Markets* 13(2), 268-294.
