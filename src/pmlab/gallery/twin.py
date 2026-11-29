"""Day 10 charts: the endowment digital twin.

A model endowment (liquid 55% equity, 25% bonds, 20% hedge funds; a private equity programme paced
to 25% of wealth; the Yale spending rule at 5%) simulated over 30 years. Every number in a title or
subtitle is computed from the simulations drawn.
"""

from __future__ import annotations

from functools import cache

import numpy as np
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter, NullLocator

from .. import twin as T
from .style import PALETTE, caption, new_figure, tidy, title_block

SCEN = 2000  # scenarios per run; the tests lower it
SEED = 11
BASE = T.Policy()
CRASH = T.Shock(crash=(40, -0.4))  # a 33% market fall in the first quarter of year 11
SEVENTIES = T.Shock(inflation=(20, 24, 0.10))  # inflation held at 10% through years 6-11
RATES = (0.03, 0.035, 0.04, 0.045, 0.05, 0.055, 0.06, 0.07)
TARGETS = (0.0, 0.1, 0.2, 0.25, 0.3, 0.4, 0.5)
COL = {"percent": PALETTE["slate"], "smoothed": PALETTE["teal"], "yale": PALETTE["blue"], "real": PALETTE["violet"]}
NAME = {
    "percent": "5% of wealth",
    "smoothed": "5% of 3-year average wealth",
    "yale": "Yale: 80% last year + 20% of 5% of wealth",
    "real": "last year's spending + inflation",
}
MODEL = (
    "Model endowment: liquid 55% equity (7%, vol 16%), 25% bonds (3.5%, vol 6%), 20% hedge funds (cash + 0.3 beta, own vol 6%, no net alpha); "
    "PE programme of Day 3 funds (10%, beta 1.2) paced to 25% of reported wealth; inflation AR(1) around 2.5%; liquidity floor 5%."
)


@cache
def _run(policy: T.Policy = BASE, shock: T.Shock | None = None, scenarios: int = 0, seed: int = SEED) -> T.Twin:
    return T.simulate(policy, scenarios=scenarios or SCEN, seed=seed, shock=shock)


def _rule(rule: str, shock: T.Shock | None = None) -> T.Twin:
    return _run(T.with_policy(BASE, rule=rule), shock)


@cache
def _score(policy: T.Policy = BASE, shock: T.Shock | None = None) -> dict[str, float]:
    return T.summary(_run(policy, shock))


def _fan(ax, t, x, col, label, scale=100.0) -> None:  # type: ignore[no-untyped-def]
    p10, p25, p50, p75, p90 = np.percentile(x, [10, 25, 50, 75, 90], axis=0)
    ax.fill_between(t, scale * p10, scale * p90, color=col, alpha=0.12, lw=0)
    ax.fill_between(t, scale * p25, scale * p75, color=col, alpha=0.22, lw=0)
    ax.plot(t, scale * p50, color=col, lw=2, label=label)


# ------------------------------------------------------------------ 1. the twin


def twin() -> Figure:
    fig = new_figure(14.5, 6.2)
    tw = _run()
    m = _score()
    rs = tw.real_spending
    title_block(
        fig,
        f"At 5% spending the model endowment ends 30 years with {100 * m['real_wealth_median']:.0f}% of its real wealth in the median",
        f"Real wealth and real spending (start = 100), median, 25-75% and 10-90% over {SCEN:,} histories. Real wealth ends below the start in "
        f"{100 * m['p_below_start']:.0f}% of histories and halves at some point in {100 * m['p_halved']:.0f}%. Real spending starts at "
        f"{100 * np.median(rs[:, 0]):.1f} and its median ends at {100 * np.median(rs[:, -1]):.1f}: Tobin's intergenerational equity fails at this rate.",
    )
    a1 = fig.add_axes((0.06, 0.13, 0.42, 0.58))
    a2 = fig.add_axes((0.55, 0.13, 0.42, 0.58))
    t = np.concatenate([[0.0], tw.times])
    rw = np.concatenate([np.ones((len(tw.real_wealth), 1)), tw.real_wealth], axis=1)
    _fan(a1, t, rw, PALETTE["blue"], "real wealth")
    a1.axhline(100, color=PALETTE["ink"], lw=0.8, ls="--")
    _fan(a2, np.arange(rs.shape[1]), rs / rs[:, :1], PALETTE["green"], "real spending")
    a2.axhline(100, color=PALETTE["ink"], lw=0.8, ls="--")
    tidy(a1, title="Real wealth", xlabel="years", ylabel="start = 100")
    tidy(a2, title="Real spending", xlabel="year", ylabel="first year = 100")
    caption(fig, MODEL)
    return fig


# ------------------------------------------------------------------ 2. spending rules


def rules() -> Figure:
    fig = new_figure(14.5, 6.2)
    s = {r: _score(T.with_policy(BASE, rule=r)) for r in T.RULES}
    base = _rule("yale")
    ten = base.market[:, 39]
    pick = int(np.argsort(ten)[len(ten) // 10])  # the history at the 10th percentile of the first decade's market
    title_block(
        fig,
        f"Smoothing cuts spending volatility from {100 * s['percent']['spending_vol']:.0f}% to {100 * s['yale']['spending_vol']:.0f}%; spending a fixed real amount runs the fund down",
        f"Left: real spending in one history (the 10th percentile of the first decade's market). Right: each rule's median volatility of yearly real spending changes against "
        f"median real wealth after 30 years. Worst one-year cut, median: percent {100 * s['percent']['worst_cut']:.0f}%, smoothed {100 * s['smoothed']['worst_cut']:.0f}%, "
        f"Yale {100 * s['yale']['worst_cut']:.0f}%. The real rule does not cut until the fund runs dry (a cut over 10% in {100 * s['real']['p_cut_10']:.0f}% of histories), ends with {100 * s['real']['real_wealth_median']:.0f}% of real wealth and forces secondary sales "
        f"in {100 * s['real']['p_forced_sale']:.0f}% of histories.",
    )
    a1 = fig.add_axes((0.06, 0.13, 0.42, 0.56))
    a2 = fig.add_axes((0.56, 0.13, 0.41, 0.56))
    for r in T.RULES:
        rs = _rule(r).real_spending[pick]
        a1.plot(np.arange(rs.size), 100 * rs / rs[0], color=COL[r], lw=2, label=NAME[r])
        a2.scatter(100 * s[r]["spending_vol"], 100 * s[r]["real_wealth_median"], s=70, color=COL[r], zorder=3)
        a2.annotate(r, (100 * s[r]["spending_vol"], 100 * s[r]["real_wealth_median"]), xytext=(6, 4), textcoords="offset points")
    a1.legend(frameon=False, fontsize=8, loc="lower left")
    tidy(a1, title="Real spending, one history", xlabel="year", ylabel="first year = 100")
    tidy(
        a2,
        title="Stability against the future",
        xlabel="volatility of real spending changes, %",
        ylabel="median real wealth at 30 years, %",
    )
    caption(fig, MODEL)
    return fig


# ------------------------------------------------------------------ 3. the spending rate


def rate() -> Figure:
    fig = new_figure(14.5, 6.2)
    s = [_score(T.with_policy(BASE, rate=r)) for r in RATES]
    med = np.array([x["real_wealth_median"] for x in s])
    below = np.array([x["p_below_start"] for x in s])
    growth = np.array([x["spending_growth"] for x in s])
    keep = float(np.interp(1.0, med[::-1], np.array(RATES)[::-1]))
    title_block(
        fig,
        f"The model endowment can spend about {100 * keep:.1f}% a year and keep its real value in the median",
        f"Yale rule at spending rates of {100 * RATES[0]:.0f}-{100 * RATES[-1]:.0f}%. At {100 * RATES[0]:.0f}% real wealth ends below the start in {100 * below[0]:.0f}% of histories "
        f"and real spending grows {100 * growth[0]:.1f}% a year in the median; at 5% the figures are {100 * below[4]:.0f}% and {100 * growth[4]:.1f}%. Even at the rate that "
        "keeps the median, about half of histories end poorer: a rule cannot remove the risk of the assets.",
    )
    a1 = fig.add_axes((0.06, 0.13, 0.42, 0.56))
    a2 = fig.add_axes((0.56, 0.13, 0.41, 0.56))
    x = 100 * np.array(RATES)
    a1.plot(x, 100 * med, "o-", color=PALETTE["blue"], lw=2, label="median")
    a1.plot(x, [100 * v["real_wealth_p10"] for v in s], "o--", color=PALETTE["slate"], lw=1.5, label="10th percentile")
    a1.axhline(100, color=PALETTE["ink"], lw=0.8, ls="--")
    a1.axvline(100 * keep, color=PALETTE["accent"], lw=1)
    a2.plot(x, 100 * below, "o-", color=PALETTE["violet"], lw=2, label="real wealth ends below the start")
    a2.plot(x, [100 * v["p_halved"] for v in s], "o-", color=PALETTE["teal"], lw=2, label="real wealth halves at some point")
    a1.legend(frameon=False, fontsize=8)
    a2.legend(frameon=False, fontsize=8)
    tidy(a1, title="Real wealth at 30 years, %", xlabel="spending rate, % a year", ylabel="start = 100")
    tidy(a2, title="Probability, %", xlabel="spending rate, % a year", ylabel="% of histories")
    caption(fig, MODEL)
    return fig


# ------------------------------------------------------------------ 4. how much private equity


def pe_target() -> Figure:
    fig = new_figure(14.5, 6.2)
    s = [_score(T.with_policy(BASE, pe_target=g)) for g in TARGETS]
    x = 100 * np.array(TARGETS)
    sale = np.array([v["p_forced_sale"] for v in s])
    title_block(
        fig,
        f"More private equity raises real wealth by its assumed premium; forced sales stay rare ({100 * sale[-1]:.1f}% of histories) even at a {100 * TARGETS[-1]:.0f}% target",
        f"Private equity target from 0 to {x[-1]:.0f}% of reported wealth (Yale rule, 5%). Median real wealth after 30 years rises from {100 * s[0]['real_wealth_median']:.0f}% "
        f"to {100 * s[-1]['real_wealth_median']:.0f}%, because the Day 3 funds are given a 10% expected return at beta 1.2, an alpha the data on Day 7 do not guarantee. "
        f"Forced secondary sales: {100 * sale[3]:.1f}% of histories at 25%, {100 * sale[-1]:.1f}% at {x[-1]:.0f}%; real spending volatility rises from "
        f"{100 * s[0]['spending_vol']:.1f}% to {100 * s[-1]['spending_vol']:.1f}%.",
    )
    a1 = fig.add_axes((0.06, 0.13, 0.27, 0.56))
    a2 = fig.add_axes((0.39, 0.13, 0.27, 0.56))
    a3 = fig.add_axes((0.72, 0.13, 0.26, 0.56))
    a1.plot(x, [100 * v["real_wealth_median"] for v in s], "o-", color=PALETTE["blue"], lw=2)
    a1.plot(x, [100 * v["pe_share"] for v in s], "o--", color=PALETTE["slate"], lw=1.5, label="reported PE share reached, %")
    a2.plot(x, 100 * sale, "o-", color=PALETTE["violet"], lw=2)
    a3.plot(x, [100 * v["spending_vol"] for v in s], "o-", color=PALETTE["teal"], lw=2)
    a1.legend(frameon=False, fontsize=8)
    tidy(a1, title="Median real wealth at 30 years, %", xlabel="PE target, %")
    tidy(a2, title="Forced secondary sale, % of histories", xlabel="PE target, %")
    tidy(a3, title="Real spending volatility, %", xlabel="PE target, %")
    caption(fig, MODEL)
    return fig


# ------------------------------------------------------------------ 5. a crash


def crash() -> Figure:
    fig = new_figure(14.5, 6.2)
    names = ("percent", "smoothed", "yale")
    # the same histories with and without the crash: the ratio isolates the crash from the drift of spending
    rel = {r: np.median(_rule(r, CRASH).real_spending / _rule(r).real_spending, axis=0) for r in names}
    first = {r: rel[r][11] - 1 for r in names}
    worst = {r: rel[r].min() - 1 for r in names}
    when = {r: int(np.argmin(rel[r])) + 1 for r in names}
    title_block(
        fig,
        f"After a 33% crash the percent rule cuts spending {-100 * first['percent']:.0f}% the next year; the Yale rule cuts {-100 * first['yale']:.0f}% at first but {-100 * worst['yale']:.0f}% by year {when['yale']}",
        f"Real spending with a 33% market fall in the first quarter of year 11, divided by real spending in the same history without it (median). Year 12: percent "
        f"{100 * first['percent']:.0f}%, smoothed {100 * first['smoothed']:.0f}%, Yale {100 * first['yale']:.0f}%. Largest shortfall: percent {100 * worst['percent']:.0f}% "
        f"(year {when['percent']}), smoothed {100 * worst['smoothed']:.0f}% (year {when['smoothed']}), Yale {100 * worst['yale']:.0f}% (year {when['yale']}). Smoothing delays the cut; it does not avoid it.",
    )
    ax = fig.add_axes((0.06, 0.13, 0.9, 0.56))
    for r in names:
        ax.plot(np.arange(1, 31), 100 * rel[r], color=COL[r], lw=2, label=NAME[r])
    ax.axvline(11, color=PALETTE["accent"], lw=1)
    ax.axhline(100, color=PALETTE["ink"], lw=0.8, ls="--")
    ax.legend(frameon=False, fontsize=8, loc="lower left")
    tidy(ax, xlabel="year", ylabel="real spending with the crash / without, %")
    caption(fig, MODEL)
    return fig


# ------------------------------------------------------------------ 6. inflation


def inflation() -> Figure:
    fig = new_figure(14.5, 6.2)
    yrs = np.arange(30)
    rules_ = ("percent", "yale", "real")
    shocked = {r: _rule(r, SEVENTIES) for r in rules_}
    calm = {r: _rule(r) for r in rules_}
    loss = {r: np.median(shocked[r].real_wealth[:, -1]) / np.median(calm[r].real_wealth[:, -1]) - 1 for r in rules_}
    sp = {r: np.median(shocked[r].real_spending[:, 11]) / np.median(shocked[r].real_spending[:, 5]) - 1 for r in rules_}
    title_block(
        fig,
        f"Six years of 10% inflation cost the model endowment {-100 * loss['yale']:.0f}% of its real wealth at the horizon",
        f"Inflation held at 10% through years 6-11, nominal returns unchanged (a stress, not a forecast). Median real wealth after 30 years against the same histories without the "
        f"shock: percent {100 * loss['percent']:.0f}%, Yale {100 * loss['yale']:.0f}%, real {100 * loss['real']:.0f}%. Real spending, year 12 against year 6: percent "
        f"{100 * sp['percent']:.0f}%, Yale {100 * sp['yale']:.0f}%, real {100 * sp['real']:.0f}%: the rule that protects today's spending leaves the loss to later generations.",
    )
    a1 = fig.add_axes((0.06, 0.13, 0.42, 0.56))
    a2 = fig.add_axes((0.56, 0.13, 0.41, 0.56))
    t = shocked["yale"].times
    for r in rules_:
        a1.plot(t, 100 * np.median(shocked[r].real_wealth, axis=0), color=COL[r], lw=2, label=NAME[r])
        a1.plot(t, 100 * np.median(calm[r].real_wealth, axis=0), color=COL[r], lw=1, ls=":")
        a2.plot(yrs, 100 * np.median(shocked[r].real_spending, axis=0), color=COL[r], lw=2, label=NAME[r])
    for a in (a1, a2):
        a.axvspan(5, 11, color=PALETTE["band"], zorder=0)
    a1.legend(frameon=False, fontsize=8)
    tidy(a1, title="Median real wealth (dotted: no shock)", xlabel="years", ylabel="start = 100")
    tidy(a2, title="Median real spending", xlabel="year", ylabel="% of initial wealth x 100")
    caption(fig, MODEL)
    return fig


# ------------------------------------------------------------------ 7. liquidity


def liquidity() -> Figure:
    fig = new_figure(14.5, 6.2)
    low, high = _run(), _run(T.with_policy(BASE, pe_target=0.45))
    cl, ch = np.median(low.coverage[:, 40:]), np.median(high.coverage[:, 40:])
    bad = np.mean((high.coverage[:, 40:] < 0.5).any(axis=1))
    title_block(
        fig,
        f"At a 45% target liquid assets cover commitments and a year's spending {ch:.1f} times, against {cl:.1f} at 25%",
        f"Liquid assets / (unfunded commitments + a year's spending), median and bands, years 10-30. At 45% the ratio falls below 0.5 at some point in {100 * bad:.0f}% "
        f"of histories, and forced secondary sales occur in {100 * T.summary(high)['p_forced_sale']:.0f}% (25% target: {100 * T.summary(low)['p_forced_sale']:.1f}%).",
    )
    ax = fig.add_axes((0.06, 0.13, 0.9, 0.56))
    _fan(ax, low.times, low.coverage, PALETTE["blue"], "25% private equity target", 1.0)
    _fan(ax, high.times, high.coverage, PALETTE["violet"], "45% target", 1.0)
    ax.axhline(1, color=PALETTE["ink"], lw=0.8, ls="--")
    ax.set_ylim(0, 6)
    ax.legend(frameon=False, fontsize=8)
    tidy(ax, xlabel="years", ylabel="coverage ratio")
    caption(fig, MODEL)
    return fig


# ------------------------------------------------------------------ 8. where the money went


def sources() -> Figure:
    fig = new_figure(14.5, 6.2)
    keys = ("liquid", "private_equity", "spending", "secondary", "inflation", "total")
    labels = ("liquid assets", "private equity", "spending", "secondary discounts", "inflation", "change in real wealth")
    runs = {
        "no private equity": _run(T.with_policy(BASE, pe_target=0.0)),
        "25% target": _run(),
        "45% target": _run(T.with_policy(BASE, pe_target=0.45)),
    }
    means = {k: {s: float(np.mean(v)) for s, v in T.sources(t).items()} for k, t in runs.items()}
    b = means["25% target"]
    title_block(
        fig,
        f"Over 30 years the model endowment spends {-100 * b['spending']:.0f}% of its starting wealth in real terms and inflation takes {-100 * b['inflation']:.0f}%",
        f"Mean change in real wealth by source, % of initial wealth, flows deflated when they happen (the parts add up exactly; means, not medians, so that they do). "
        f"With a 25% target: liquid assets earn {100 * b['liquid']:.0f}, private equity {100 * b['private_equity']:.0f}, secondary discounts cost {-100 * b['secondary']:.1f}; "
        f"real wealth changes by {100 * b['total']:.0f}. Without private equity: {100 * means['no private equity']['total']:.0f}.",
    )
    ax = fig.add_axes((0.06, 0.13, 0.9, 0.56))
    width = 0.27
    cols = (PALETTE["slate"], PALETTE["blue"], PALETTE["violet"])
    for i, (name, m) in enumerate(means.items()):
        ax.bar(np.arange(len(keys)) + (i - 1) * width, [100 * m[k] for k in keys], width, color=cols[i], label=name)
    ax.axhline(0, color=PALETTE["ink"], lw=0.8)
    ax.set_xticks(np.arange(len(keys)), labels)
    ax.legend(frameon=False, fontsize=8)
    tidy(ax, ylabel="% of initial wealth, real")
    caption(fig, MODEL)
    return fig


# ------------------------------------------------------------------ 9. the allocation over time


def allocation() -> Figure:
    fig = new_figure(14.5, 6.2)
    tw, cr = _run(), _run(shock=CRASH)
    q = 40
    jump = np.median(cr.share[:, q]) - np.median(cr.share[:, q - 1])
    true_ = np.median(cr.share_true[:, q]) - np.median(cr.share_true[:, q - 1])
    med = np.median(tw.share, axis=0)
    peak = int(np.argmax(med))
    title_block(
        fig,
        f"Pacing overshoots the 25% target to {100 * med[peak]:.0f}% in year {tw.times[peak]:.0f}; in a crash the reported share moves {100 * jump:+.1f} points, the true {100 * true_:+.1f}",
        f"Left: reported private equity share, median and bands, base policy: early vintages are committed before any NAV exists, so commitments steered on reported NAV "
        f"overshoot and then undershoot to {100 * med[peak:].min():.0f}%; it is {100 * med[-1]:.0f}% at year 30. Right: reported and true shares when the market falls 33% at year 11: the reported share moves {100 * jump:+.1f} points in the quarter, the true share "
        f"{100 * true_:+.1f}, the denominator effect of Day 8 inside a whole endowment.",
    )
    a1 = fig.add_axes((0.06, 0.13, 0.42, 0.56))
    a2 = fig.add_axes((0.56, 0.13, 0.41, 0.56))
    _fan(a1, tw.times, tw.share, PALETTE["blue"], "reported")
    a1.axhline(25, color=PALETTE["ink"], lw=0.8, ls="--")
    a2.plot(cr.times, 100 * np.median(cr.share, axis=0), color=PALETTE["blue"], lw=2, label="reported")
    a2.plot(cr.times, 100 * np.median(cr.share_true, axis=0), color=PALETTE["ink"], lw=2, label="true")
    a2.axvline(10, color=PALETTE["accent"], lw=1)
    a2.set_xlim(5, 20)
    a2.legend(frameon=False, fontsize=8)
    tidy(a1, title="Reported private equity share, %", xlabel="years")
    tidy(a2, title="Median share around a crash, %", xlabel="years")
    caption(fig, MODEL)
    return fig


# ------------------------------------------------------------------ 10. how many scenarios


def convergence() -> Figure:
    fig = new_figure(14.5, 6.2)
    sizes = (125, 250, 500, 1000, 2000) if SCEN >= 1000 else (25, 50, 100)
    seeds = range(100, 110)
    est = np.array([[T.summary(_run(scenarios=n, seed=s))["real_wealth_median"] for s in seeds] for n in sizes])
    sd = est.std(axis=1, ddof=1)
    slope = float(np.polyfit(np.log(sizes), np.log(sd), 1)[0])
    title_block(
        fig,
        f"With {sizes[-1]:,} scenarios the median real wealth is known to within {100 * sd[-1]:.1f} points",
        f"Median real wealth after 30 years estimated from {len(seeds)} independent seeds at each number of scenarios. The spread between seeds falls with slope {slope:.2f} "
        f"on log scales (Monte Carlo theory: -0.5), from {100 * sd[0]:.1f} points at {sizes[0]} scenarios. A report's digest pins one seed exactly; this chart is what a "
        "different seed would change.",
    )
    a1 = fig.add_axes((0.06, 0.13, 0.42, 0.56))
    a2 = fig.add_axes((0.56, 0.13, 0.41, 0.56))
    for i, n in enumerate(sizes):
        a1.scatter(np.full(len(seeds), n), 100 * est[i], color=PALETTE["blue"], s=18, alpha=0.7)
    a1.set_xscale("log")
    a1.xaxis.set_minor_locator(NullLocator())
    a1.set_xticks(sizes, [f"{n:,}" for n in sizes])
    a2.loglog(sizes, 100 * sd, "o-", color=PALETTE["blue"], lw=2, label="spread between seeds")
    a2.loglog(sizes, 100 * sd[0] * np.sqrt(sizes[0] / np.array(sizes)), "--", color=PALETTE["slate"], label="1 / sqrt(scenarios)")
    a2.xaxis.set_minor_locator(NullLocator())
    a2.yaxis.set_minor_locator(NullLocator())
    a2.set_xticks(sizes, [f"{n:,}" for n in sizes])
    a2.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    a2.set_yticks([1, 2, 3, 5])
    a2.legend(frameon=False, fontsize=8)
    tidy(a1, title="Estimates by seed", xlabel="scenarios", ylabel="median real wealth at 30 years, %")
    tidy(a2, title="Standard deviation across seeds, points", xlabel="scenarios")
    caption(fig, MODEL)
    return fig
