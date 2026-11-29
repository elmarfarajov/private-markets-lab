"""The chart gallery: every figure the documentation shows, rebuilt from source with ``pmlab gallery``.

Each chart is an :class:`Item` - the file it writes, what it shows, the function that
draws it, and the day it belongs to - so the gallery page (``docs/GALLERY.md``) and the
images cannot drift apart.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from matplotlib.figure import Figure

from .. import market
from .style import save

DAYS: dict[int, str] = {
    1: "Cash flows and performance measures",
    2: "Fees, waterfalls and carried interest as an option",
    3: "Fund cash-flow models and the secondary market",
    4: "Venture capital: preferred stock as options",
    5: "Nowcasting fund values: the Kalman filter",
    6: "Smoothed returns and hidden risk",
    7: "Risk-adjusted performance with a stochastic discount factor",
    8: "Allocating to illiquid assets",
    9: "Hedge funds and liquid alternatives",
    10: "The endowment digital twin",
}


@dataclass(frozen=True)
class Item:
    filename: str
    title: str
    description: str
    build: Callable[[], Figure]
    day: int
    requires: str | None = None  # "market" or "alts": drawn from local histories (``pmlab market fetch``)

    def available(self) -> bool:
        if self.requires == "alts":
            return market.alts_available()
        return self.requires is None or market.available()


def items() -> tuple[Item, ...]:
    # imported here so that the package imports without the charts' own dependencies being loaded
    from . import allocation as al
    from . import cashflows, fees
    from . import fundmodels as fm
    from . import hedgefunds as hf
    from . import nowcast as nc
    from . import sdfpme as gp
    from . import smoothed as sm
    from . import twin as tw
    from . import venture as vc

    return (
        Item(
            "irr-pathologies.png",
            "An IRR is a root, and a stream can have none, one or several",
            "The NPV against the rate for the pump problem, a refinance-and-repay fund, and a stream with no IRR.",
            cashflows.irr_pathologies,
            1,
        ),
        Item(
            "irr-manipulation.png",
            "Borrowing to delay capital calls raises the IRR",
            "A subscription credit line against the IRR, the TVPI and the Kaplan-Schoar PME.",
            cashflows.irr_manipulation,
            1,
        ),
        Item(
            "j-curve.png",
            "The J-curve",
            "Net cash flow, interim IRR and multiples of 300 stylised funds through their lives.",
            cashflows.j_curve,
            1,
        ),
        Item(
            "pme-family.png",
            "Five public market equivalents of the same funds",
            "Kaplan-Schoar, Direct Alpha, Long-Nickels, PME+ and mPME on funds with a known 3% alpha over the S&P 500.",
            cashflows.pme_family,
            1,
            "market",
        ),
        Item(
            "pme-beta-bias.png",
            "A PME assumes beta is one",
            "Funds with zero alpha and betas from 0.6 to 1.8, measured against the S&P 500, vintage by vintage.",
            cashflows.pme_beta_bias,
            1,
            "market",
        ),
        Item(
            "benchmark-choice.png",
            "The benchmark is half the answer",
            "The same funds' Direct Alpha against four total-return benchmarks.",
            cashflows.benchmark_choice,
            1,
            "market",
        ),
        Item(
            "vintage-irr-vs-pme.png",
            "The IRR measures the market, the PME the manager",
            "Identical managers across 25 vintages: net IRR against net Direct Alpha.",
            cashflows.vintage_irr_vs_pme,
            1,
            "market",
        ),
        Item(
            "waterfall-tiers.png",
            "Four tiers decide who gets each pound",
            "The European waterfall's tiers and the GP's share of profit.",
            fees.waterfall_tiers,
            2,
        ),
        Item(
            "carry-as-options.png",
            "Carried interest is a call spread",
            "The carry payoff as two calls, and its Black-Scholes value.",
            fees.carry_as_options,
            2,
        ),
        Item(
            "gross-to-net.png",
            "From gross to net",
            "Net IRR against gross IRR under six sets of terms.",
            fees.gross_to_net_chart,
            2,
        ),
        Item(
            "gp-share.png",
            "Two and twenty takes more than twenty",
            "The GP's take as a share of gross profit.",
            fees.gp_share_chart,
            2,
        ),
        Item(
            "fee-schedules.png",
            "Fees come out of the commitment",
            "Quarterly fees under four fee bases, and what is left to invest.",
            fees.fee_schedules,
            2,
        ),
        Item(
            "european-vs-american.png",
            "Deal by deal, winners are paid first",
            "Cumulative carry under each waterfall for one fund, and the clawback.",
            fees.european_vs_american,
            2,
        ),
        Item(
            "clawback.png",
            "The clawback is the rule",
            "How often and how much an American waterfall overpays, across 20,000 funds.",
            fees.clawback_distribution,
            2,
        ),
        Item(
            "carry-vega.png",
            "Riskier deals are worth more to the GP",
            "Carry and the LPs' stake against deal volatility.",
            fees.carry_vega,
            2,
        ),
        Item(
            "carry-correlation.png",
            "A portfolio of options",
            "Carry value against the correlation between deals.",
            fees.carry_correlation,
            2,
        ),
        Item(
            "gp-revenue.png",
            "Most of a manager's pay is fixed",
            "Present value of fees and carry per 100 committed (Metrick-Yasuda).",
            fees.gp_revenue,
            2,
        ),
        Item(
            "break-even-alpha.png",
            "Four points a year to break even",
            "The LPs' stake against deal alpha, and the break-even alpha.",
            fees.break_even,
            2,
        ),
        Item(
            "hurdle-catch-up.png",
            "A hurdle with a catch-up is a timing device",
            "Carry value against the hurdle rate for four catch-ups.",
            fees.hurdle_catch_up,
            2,
        ),
        Item(
            "closed-form-check.png",
            "Engine and formula agree",
            "Closed-form carry against Monte Carlo through the waterfall.",
            fees.closed_form_check,
            2,
        ),
        Item(
            "fee-heatmap.png", "The fee costs more than the carry", "Gross minus net IRR by fee and carry.", fees.fee_heatmap, 2
        ),
        Item(
            "net-distribution.png",
            "Fees shift the distribution, carry trims the top",
            "Gross and net IRRs of 4,000 simulated funds.",
            fees.net_distribution,
            2,
        ),
        Item("carry-delta.png", "Carry rewards skill", "Carry and fees against deal alpha.", fees.carry_delta, 2),
        Item("ta-profile.png", "The Yale model", "Takahashi-Alexander flows, NAV and J-curve.", fm.ta_profile, 3),
        Item("ta-sensitivity.png", "Bow, growth and pace", "What each Takahashi-Alexander parameter does.", fm.ta_sensitivity, 3),
        Item(
            "ta-fit-deals.png",
            "Six parameters reproduce a deal-built fund",
            "The model fitted to bottom-up deal funds.",
            fm.ta_fit_deals,
            3,
        ),
        Item(
            "ta-recovery.png",
            "Recovering the parameters from noisy data",
            "Re-estimated growth, bow and call rate.",
            fm.ta_recovery,
            3,
        ),
        Item(
            "stochastic-fan.png",
            "One model, many futures",
            "Fan charts of NAV and cumulative net cash flow.",
            fm.stochastic_fan,
            3,
        ),
        Item(
            "fund-outcomes.png",
            "The market explains much of a fund's outcome",
            "TVPI distribution and IRR against the market.",
            fm.outcomes,
            3,
        ),
        Item("vintage-dispersion.png", "Vintage matters", "IRRs of 25 vintages sharing market paths.", fm.vintage_dispersion, 3),
        Item(
            "capital-calls.png",
            "Plan for the 95th percentile of calls",
            "Annual capital calls and their tail.",
            fm.capital_calls,
            3,
        ),
        Item("nav-smoothing.png", "Reported NAVs lag and understate risk", "True against reported NAV.", fm.smoothing, 3),
        Item(
            "discount-by-age.png",
            "Young funds trade at deep discounts",
            "Secondary discount by fund age and required return.",
            fm.discount_by_age,
            3,
        ),
        Item(
            "discount-heatmap.png",
            "Secondary pricing in one table",
            "Discount by age and required return.",
            fm.discount_heatmap,
            3,
        ),
        Item(
            "discount-decomposition.png",
            "Where the discount comes from",
            "Assets against the unfunded commitment.",
            fm.discount_decomposition,
            3,
        ),
        Item(
            "crash-discount.png",
            "Stale NAVs widen discounts after a fall",
            "Discount to reported and true NAV after a 30% fall.",
            fm.crash_discount,
            3,
        ),
        Item("buyer-irr.png", "Buying at a discount", "Buyer IRR distributions at three prices.", fm.buyer_irr, 3),
        Item(
            "secondary-vs-primary.png",
            "A secondary buyer skips the J-curve",
            "Cumulative cash flow, primary against secondary.",
            fm.secondary_vs_primary,
            3,
        ),
        Item(
            "secondary-mc-check.png",
            "The shortcut prices as simulation does",
            "Expected-path value against Monte Carlo.",
            fm.mc_check,
            3,
        ),
        Item("vc-waterfall.png", "Who gets what at exit", "Payout to each class by exit value.", vc.waterfall, 4),
        Item(
            "vc-conversion.png",
            "Conversion one class at a time",
            "Exit values at which each class converts.",
            vc.conversion_map,
            4,
        ),
        Item(
            "vc-options.png",
            "Series D: a floor plus a call",
            "Option decomposition of Series D and common.",
            vc.option_decomposition,
            4,
        ),
        Item(
            "vc-post-vs-fair.png",
            "Post-money against fair value",
            "Fair company value and value per share by class.",
            vc.post_vs_fair,
            4,
        ),
        Item(
            "vc-sensitivity.png",
            "Volatility and time to exit",
            "Overvaluation against volatility and years to exit.",
            vc.sensitivity,
            4,
        ),
        Item("vc-terms.png", "Investor-friendly terms", "Overvaluation under different Series D terms.", vc.term_effects, 4),
        Item("vc-backsolve.png", "Backsolving the round", "Value per share against company value.", vc.backsolve_curve, 4),
        Item("vc-common.png", "Common stock value", "Fair value of a common share against years to exit.", vc.common_value, 4),
        Item(
            "vc-sample.png",
            "A sample of stylised unicorns",
            "Distribution of overvaluation and common discount.",
            vc.sample_distribution,
            4,
        ),
        Item(
            "vc-drivers.png",
            "What drives the overstatement",
            "Overvaluation by the latest round's terms and size.",
            vc.sample_drivers,
            4,
        ),
        Item("vc-down-round.png", "Up and down rounds", "Post-money and fair value against the round price.", vc.down_round, 4),
        Item("vc-protection.png", "The value of protection", "Series D against its common equivalent.", vc.protection_value, 4),
        Item("vc-opm-check.png", "OPM against Monte Carlo", "Exact integral against simulation.", vc.opm_vs_mc, 4),
        Item("vc-exit-distribution.png", "Different bets", "Exit multiples of Series D and common.", vc.exit_distribution, 4),
        Item("vc-breakpoints.png", "Breakpoints", "Each class's share of the marginal pound.", vc.breakpoint_table, 4),
        Item("nc-one-fund.png", "One fund through a crash", "True value, reported NAV and the Kalman nowcast.", nc.one_fund, 5),
        Item("nc-crash.png", "Errors after a crash", "Mean error of four estimates around a market fall.", nc.crash, 5),
        Item("nc-errors.png", "Error by fund age", "RMSE of four estimates of the true value.", nc.errors_by_age, 5),
        Item("nc-coverage.png", "Coverage", "Actual against nominal coverage of the filter's intervals.", nc.coverage, 5),
        Item("nc-recovery.png", "Parameter recovery", "Maximum-likelihood estimates across panels.", nc.recovery, 5),
        Item("nc-panel-size.png", "How many funds", "Spread of the beta estimate by panel size.", nc.panel_size, 5),
        Item("nc-beta.png", "Beta from reported NAVs", "Naive, Dimson and state-space betas by smoothing.", nc.beta_bias, 5),
        Item(
            "nc-noise-grid.png",
            "When filtering helps",
            "Filter error over reported error by smoothing and noise.",
            nc.noise_grid,
            5,
        ),
        Item("nc-misspecified.png", "Wrong parameters", "Filter error with the wrong smoothing or beta.", nc.misspecified, 5),
        Item("nc-gain.png", "Weight on each report", "The filter's weight on the new reported NAV.", nc.gain, 5),
        Item("sm-paths.png", "True and reported index", "Growth of the index at true value and reported NAV.", sm.paths, 6),
        Item(
            "sm-autocorrelation.png",
            "Autocorrelation",
            "Autocorrelation of true and reported index returns.",
            sm.autocorrelation,
            6,
        ),
        Item("sm-risk.png", "Hidden risk", "Volatility, beta, Sharpe and drawdown four ways.", sm.risk, 6),
        Item("sm-unsmoothed.png", "Unsmoothed paths", "Geltner and GLM unsmoothed index against the true one.", sm.unsmoothed, 6),
        Item(
            "sm-glm-weights.png", "GLM weights", "Estimated GLM smoothing weights against the appraisal rule.", sm.glm_weights, 6
        ),
        Item("sm-speed.png", "Appraisal speed", "Measured volatility by appraisal speed.", sm.speed, 6),
        Item("sm-noise.png", "Appraisal noise", "Geltner volatility by appraisal noise.", sm.noise, 6),
        Item("sm-horizons.png", "Correlation by horizon", "Correlation with the market over longer horizons.", sm.horizons, 6),
        Item("sm-allocation.png", "Allocation", "Maximum-Sharpe weight in private equity four ways.", sm.allocation, 6),
        Item("sm-robustness.png", "Robustness", "Results across many index histories.", sm.robustness, 6),
        Item(
            "gp-sdf.png",
            "The SDF",
            "The discount factor implied by the S&P 500 against Kaplan-Schoar's 1/R.",
            gp.sdf,
            7,
            "market",
        ),
        Item(
            "gp-fair-alpha.png",
            "Break-even drift",
            "The drift a deal needs by market exposure, under GPME and KS-PME.",
            gp.fair_alpha,
            7,
            "market",
        ),
        Item("gp-bias.png", "Bias by beta", "Mean GPME and KS-PME of fairly priced funds by beta.", gp.bias, 7, None),
        Item("gp-dispersion.png", "Dispersion", "How noisy one fund's GPME and KS-PME are.", gp.dispersion, 7, None),
        Item(
            "gp-sensitivity.png",
            "Assumed risk aversion",
            "Apparent NPV of a fair deal by the SDF's risk aversion.",
            gp.sensitivity,
            7,
            None,
        ),
        Item(
            "gp-vintages.png",
            "Vintages on the S&P 500",
            "GPME and KS-PME by vintage on the actual index path.",
            gp.vintages,
            7,
            "market",
        ),
        Item("gp-cf-beta.png", "Cash-flow betas", "Driessen-Lin-Phalippou estimates against planted betas.", gp.cf_beta, 7, None),
        Item("gp-cf-noise.png", "Cash-flow beta noise", "Spread of the beta estimate by number of funds.", gp.cf_noise, 7, None),
        Item("gp-power.png", "Testing for skill", "Rejection rates of no skill, GPME against KS-PME.", gp.power, 7, None),
        Item("gp-fees.png", "Fees", "Mean GPME and KS-PME by management fee.", gp.fees, 7, None),
        Item("al-pacing.png", "Commitment pacing", "Private equity share of wealth under two pacing rules.", al.pacing, 8, None),
        Item(
            "al-commitments.png",
            "Commitments and overcommitment",
            "Annual commitments and the overcommitment ratio.",
            al.commitments,
            8,
            None,
        ),
        Item("al-cashflows.png", "Programme cash flows", "Net cash flow of the programme by year.", al.cashflows, 8, None),
        Item(
            "al-denominator.png",
            "The denominator effect",
            "Reported and true allocation around a crash.",
            al.denominator,
            8,
            None,
        ),
        Item(
            "al-crisis-flows.png",
            "Calls and distributions in a crash",
            "Quarterly calls and distributions with and without a crash.",
            al.crisis_flows,
            8,
            None,
        ),
        Item(
            "al-liquidity.png",
            "Forced sales",
            "Probability of a forced secondary sale by allocation and liquidity floor.",
            al.liquidity,
            8,
            None,
        ),
        Item("al-sale-cost.png", "Cost of forced sales", "Discount paid on forced sales by allocation.", al.sale_cost, 8, None),
        Item(
            "al-mean-variance.png",
            "Mean-variance weights",
            "Optimal weights on reported and true moments.",
            al.mean_variance,
            8,
            None,
        ),
        Item("al-dp-target.png", "Optimal illiquid share", "DP allocation by rebalancing frequency.", al.dp_target, 8, None),
        Item(
            "al-dp-policy.png",
            "Cost of illiquidity and liquid policy",
            "Certainty-equivalent cost and the liquid equity share.",
            al.dp_policy,
            8,
            None,
        ),
        Item(
            "hf-tsmom.png",
            "Trend following",
            "Time-series momentum on ten ETFs against the S&P 500 and DBMF.",
            hf.tsmom,
            9,
            "alts",
        ),
        Item(
            "hf-smile.png",
            "The trend follower's smile",
            "Quarterly TSMOM returns against the market, with a quadratic fit.",
            hf.smile,
            9,
            "alts",
        ),
        Item(
            "hf-straddle-price.png",
            "Pricing the lookback straddle",
            "Closed forms against Monte Carlo, continuous and daily monitoring.",
            hf.straddle_price,
            9,
        ),
        Item(
            "hf-straddle-betas.png",
            "Trend returns on straddle factors",
            "R² and loadings by lookback.",
            hf.straddle_betas,
            9,
            "alts",
        ),
        Item("hf-clones.png", "Linear clones", "Out-of-sample clones of four targets.", hf.clones, 9, "alts"),
        Item(
            "hf-clone-weights.png",
            "Clone quality and weights",
            "Tracking error by target and the QAI clone's weights.",
            hf.clone_weights,
            9,
            "alts",
        ),
        Item(
            "hf-putwrite.png",
            "Writing index puts",
            "The PutWrite index against the S&P 500, with drawdowns.",
            hf.putwrite,
            9,
            "alts",
        ),
        Item(
            "hf-put-factor.png", "The put factor", "PutWrite alpha with and without an option factor.", hf.put_factor, 9, "alts"
        ),
        Item(
            "hf-measures.png",
            "Sharpe against MPPM",
            "Rankings by Sharpe ratio and a manipulation-proof measure.",
            hf.measures,
            9,
            "alts",
        ),
        Item("hf-fees.png", "2 and 20", "Share of gross return taken by fees, with and without a high-water mark.", hf.fees, 9),
        Item(
            "tw-twin.png",
            "Thirty years of an endowment",
            "Real wealth and real spending of the model endowment, median and bands.",
            tw.twin,
            10,
        ),
        Item(
            "tw-rules.png",
            "Four spending rules",
            "Real spending in one history, and each rule's spending volatility against the wealth it leaves.",
            tw.rules,
            10,
        ),
        Item(
            "tw-rate.png",
            "How much can be spent",
            "Real wealth after 30 years and the probability of ending poorer, against the spending rate.",
            tw.rate,
            10,
        ),
        Item(
            "tw-pe-target.png",
            "How much private equity",
            "Real wealth, forced secondary sales and spending volatility against the private equity target.",
            tw.pe_target,
            10,
        ),
        Item(
            "tw-crash.png",
            "A crash, through the spending rule",
            "Median real spending after a 33% market fall under three rules.",
            tw.crash,
            10,
        ),
        Item(
            "tw-inflation.png",
            "A decade of 1970s inflation",
            "Real wealth and spending when inflation is held at 10% for six years.",
            tw.inflation,
            10,
        ),
        Item(
            "tw-liquidity.png",
            "Liquidity coverage",
            "Liquid assets over unfunded commitments plus a year's spending, at 25% and 45% targets.",
            tw.liquidity,
            10,
        ),
        Item(
            "tw-sources.png",
            "Where the money went",
            "Change in real wealth by source over 30 years; the parts add up exactly.",
            tw.sources,
            10,
        ),
        Item(
            "tw-allocation.png",
            "The allocation over time",
            "Reported private equity share under pacing, and reported against true shares around a crash.",
            tw.allocation,
            10,
        ),
        Item(
            "tw-convergence.png",
            "How many scenarios",
            "Spread of the median real wealth across seeds against the number of scenarios.",
            tw.convergence,
            10,
        ),
    )


def build(out_dir: str | Path = "docs/images", only: str | None = None) -> list[Path]:
    """Draw every chart (or the one named, or one day's) into ``out_dir``."""
    written = []
    for item in items():
        if only and only not in (item.filename, str(item.day)):
            continue
        if not item.available():
            print(f"skipped {item.filename}: needs local {item.requires} history (pmlab market fetch)")
            continue
        written.append(save(item.build(), Path(out_dir) / item.filename))
    return written


def markdown(prefix: str = "images") -> str:
    """The gallery page, generated, so it always lists exactly the charts there are."""
    lines = ["# Gallery", "", "Every chart is rebuilt from source with `pmlab gallery`.", ""]
    for day, title in DAYS.items():
        lines += [f"## Day {day}: {title}", ""]
        for item in items():
            if item.day == day:
                lines += [f"**{item.title}** - {item.description}", "", f"![{item.title}]({prefix}/{item.filename})", ""]
    return "\n".join(lines)
