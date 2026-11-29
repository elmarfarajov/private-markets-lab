"""The endowment digital twin: a 30-year simulation of a whole endowment, and reports that can be reproduced.

An endowment holds liquid assets (public equity, bonds and a hedge-fund sleeve, rebalanced each
quarter), commits each year to a private equity programme, and pays out each year an amount set by a
spending rule. The twin joins the earlier engines into one balance sheet:

- private equity vintages follow the Day 3 stochastic fund model on the scenario's market path,
  valued at reported (lagging) NAV, with commitments paced as on Day 8;
- the hedge-fund sleeve has a market beta and its own risk, as found on Day 9;
- inflation follows an AR(1), so that wealth and spending can be measured in real terms, which is
  what an endowment promises: Tobin's intergenerational equity, the same real support for every
  generation;
- when liquid assets fall below a floor, part of the programme is sold on the secondary market at
  a discount that widens after market falls (Day 8).

Spending rules (:data:`RULES`):

- ``percent``: a fixed share of this year's wealth;
- ``smoothed``: a fixed share of the average wealth of the last twelve quarter-ends;
- ``yale``: the Tobin-Yale hybrid, a weight ``w`` on last year's spending grown with inflation
  and ``1 - w`` on the fixed share of wealth;
- ``real``: last year's spending grown with inflation, whatever happens to wealth.

:func:`simulate` runs the twin, :func:`summary` scores it, :func:`sources` splits the change in
real wealth into where it came from, and :func:`manifest` / :func:`check` write and verify a
report that records every input, the software versions and a digest of the results.
"""

from __future__ import annotations

import hashlib
import json
import platform
from dataclasses import asdict, dataclass, field, replace
from typing import Any

import numpy as np
from numpy.typing import NDArray

from . import __version__
from . import fundmodel as fm
from .allocation import PROGRAMME, _discount

Array = NDArray[np.float64]
RULES = ("percent", "smoothed", "yale", "real")


@dataclass(frozen=True)
class Policy:
    """What the investment committee decides. Liquid weights are shares of liquid assets and must add to one."""

    equity: float = 0.55
    bonds: float = 0.25
    hedge: float = 0.20
    pe_target: float = 0.25  # of reported wealth
    pacing: float = 0.15  # commit pacing x target x W a year ...
    gain: float = 0.25  # ... plus gain x (target x W - NAV), floored at zero
    rule: str = "yale"
    rate: float = 0.05  # spending rate a year
    weight: float = 0.8  # the Yale rule's weight on last year's spending
    floor: float = 0.05  # liquid assets kept at this share of reported wealth or more
    name: str = "base"


@dataclass(frozen=True)
class Economy:
    """Nominal returns a year; equity and bonds log-normal, inflation AR(1) by quarter."""

    mu: float = 0.07  # public equity, expected return a year
    vol: float = 0.16
    bond_mu: float = 0.035
    bond_vol: float = 0.06
    cash: float = 0.025
    hedge_alpha: float = 0.0  # net of fees (Day 9: fees take most of the gross alpha)
    hedge_beta: float = 0.3
    hedge_vol: float = 0.06  # own volatility
    inflation: float = 0.025
    inflation_vol: float = 0.015  # stationary standard deviation of quarterly inflation, annualised
    persistence: float = 0.9  # quarterly AR(1) coefficient
    pe: fm.StochasticSpec = PROGRAMME


@dataclass(frozen=True)
class Shock:
    """A stress: ``crash = (quarter, log shock)`` to the market; ``inflation = (quarter, quarters, level)`` held."""

    crash: tuple[int, float] | None = None
    inflation: tuple[int, int, float] | None = None


@dataclass(frozen=True)
class Twin:
    """Quarterly paths, shape (scenarios, quarters), nominal, in units of initial wealth; ``spending`` is (scenarios, years)."""

    times: Array
    liquid: Array
    nav_true: Array
    nav_reported: Array
    unfunded: Array
    calls: Array
    distributions: Array
    sold: Array
    sale_cost: Array
    paid: Array  # spending paid in the quarter
    liquid_gain: Array  # investment gain on liquid assets in the quarter
    price: Array  # price level, 1 at the start
    market: Array  # cumulative public-equity index
    spending: Array = field(repr=False)  # nominal spending set for each year

    @property
    def wealth(self) -> Array:
        return self.liquid + self.nav_reported

    @property
    def real_wealth(self) -> Array:
        return self.wealth / self.price

    @property
    def real_spending(self) -> Array:
        """Each year's spending in start-of-simulation money, deflated by the price level at the start of the year."""
        q = self.liquid.shape[1] // self.spending.shape[1]
        start_price = np.concatenate([np.ones((len(self.price), 1)), self.price[:, q - 1 :: q][:, :-1]], axis=1)
        return np.asarray(self.spending / start_price, dtype=np.float64)

    @property
    def share(self) -> Array:
        return self.nav_reported / self.wealth

    @property
    def share_true(self) -> Array:
        return self.nav_true / (self.liquid + self.nav_true)

    @property
    def coverage(self) -> Array:
        """Liquid assets over unfunded commitments plus a year's spending."""
        q = self.liquid.shape[1] // self.spending.shape[1]
        year_spend = np.repeat(self.spending, q, axis=1)
        return self.liquid / (self.unfunded + year_spend)


def _spend(
    rule: str, rate: float, weight: float, wealth: Array, history: Array, last: Array, growth: Array, first: bool
) -> Array:
    if rule == "percent" or (first and rule in ("yale", "real")):
        return rate * wealth
    if rule == "smoothed":
        return rate * history
    if rule == "yale":
        return weight * last * growth + (1 - weight) * rate * wealth
    if rule == "real":
        return last * growth
    raise ValueError(f"unknown spending rule {rule!r}; choose from {RULES}")


def simulate(
    policy: Policy | None = None,
    economy: Economy | None = None,
    years: int = 30,
    scenarios: int = 1000,
    seed: int = 0,
    shock: Shock | None = None,
) -> Twin:
    """Run the endowment for ``years``, quarter by quarter.

    Each year starts by setting spending (paid in four equal instalments, capped at half of wealth)
    and the year's commitment. Each quarter liquid assets earn their return, receive distributions,
    pay calls and spending, and, below the floor, are topped up by selling programme NAV.
    """
    p = policy or Policy()
    e = economy or Economy()
    s = shock or Shock()
    if abs(p.equity + p.bonds + p.hedge - 1.0) > 1e-9:
        raise ValueError("liquid weights must add to one")
    if p.rule not in RULES:
        raise ValueError(f"unknown spending rule {p.rule!r}; choose from {RULES}")
    rng = np.random.default_rng(seed)
    spec = e.pe
    q = spec.steps_per_year
    dt = 1.0 / q
    life_q = spec.ta.life * q
    n_q = years * q
    z = rng.standard_normal((scenarios, n_q + life_q))
    if s.crash is not None:
        z[:, s.crash[0]] += s.crash[1] / (e.vol * np.sqrt(dt))
    zb, zh, zp = (rng.standard_normal((scenarios, n_q)) for _ in range(3))
    eq = np.exp((e.mu - 0.5 * e.vol**2) * dt + e.vol * np.sqrt(dt) * z[:, :n_q])
    bond = np.exp((e.bond_mu - 0.5 * e.bond_vol**2) * dt + e.bond_vol * np.sqrt(dt) * zb)
    hedge = np.exp((e.cash + e.hedge_alpha) * dt) * (
        1 + e.hedge_beta * (eq - np.exp(e.cash * dt)) + e.hedge_vol * np.sqrt(dt) * zh
    )
    infl = np.empty((scenarios, n_q))
    sigma_q = e.inflation_vol * np.sqrt(1 - e.persistence**2)
    prev = np.full(scenarios, e.inflation)
    for k in range(n_q):
        prev = e.inflation + e.persistence * (prev - e.inflation) + sigma_q * zp[:, k]
        if s.inflation is not None and s.inflation[0] <= k < s.inflation[0] + s.inflation[1]:
            prev = np.full(scenarios, s.inflation[2])
        infl[:, k] = prev
    price = np.exp(np.cumsum(infl * dt, axis=1))
    growth = p.equity * eq + p.bonds * bond + p.hedge * hedge
    unit = spec.ta.commitment
    vint = (
        [
            fm.simulate(spec, funds=scenarios, seed=seed * 1000 + v + 1, market_shocks=z[:, v * q : v * q + life_q])
            for v in range(years)
        ]
        if p.pe_target > 0
        else []
    )
    names = (
        "liquid",
        "nav_true",
        "nav_reported",
        "unfunded",
        "calls",
        "distributions",
        "sold",
        "sale_cost",
        "paid",
        "liquid_gain",
    )
    out = {k: np.zeros((scenarios, n_q)) for k in names}
    held = np.ones((scenarios, years))
    commit = np.zeros((scenarios, years))
    spending = np.zeros((scenarios, years))
    liquid = np.ones(scenarios)
    nav_r = np.zeros(scenarios)
    ends: list[Array] = []  # reported wealth at past quarter-ends, for the smoothed rule
    index = np.cumprod(eq, axis=1)
    for k in range(n_q):
        y, qi = divmod(k, q)
        if qi == 0:
            w = liquid + nav_r
            hist = np.mean(np.vstack(ends[-12:]), axis=0) if ends else w
            last = spending[:, y - 1] if y else np.zeros(scenarios)
            grow = price[:, k - 1] / (price[:, k - 1 - q] if k > q else np.ones(scenarios)) if y else np.ones(scenarios)
            spending[:, y] = np.clip(_spend(p.rule, p.rate, p.weight, w, hist, last, grow, y == 0), 0.0, 0.5 * np.maximum(w, 0.0))
            if p.pe_target > 0:
                commit[:, y] = np.maximum(0.0, p.pacing * p.pe_target * w + p.gain * (p.pe_target * w - nav_r))
        calls = np.zeros(scenarios)
        dists = np.zeros(scenarios)
        nav_t = np.zeros(scenarios)
        nav_r = np.zeros(scenarios)
        unfunded = np.zeros(scenarios)
        for v in range(min(y + 1, len(vint))):
            j = k - v * q
            if j >= life_q:
                continue
            sv = commit[:, v] * held[:, v] / unit
            pv = vint[v]
            calls += sv * pv.calls[:, j]
            dists += sv * pv.distributions[:, j]
            nav_t += sv * pv.value[:, j]
            nav_r += sv * pv.reported[:, j]
            unfunded += sv * (unit - pv.calls[:, : j + 1].sum(axis=1))
        gain = liquid * (growth[:, k] - 1.0)
        paid = spending[:, y] * dt
        liquid = liquid + gain + dists - calls - paid
        sold = np.zeros(scenarios)
        cost = np.zeros(scenarios)
        short = liquid < p.floor * (liquid + nav_r)
        if short.any() and len(vint):
            past = index[:, k] / index[:, k - q] - 1.0 if k >= q else np.zeros(scenarios)
            disc = _discount(past)
            need = np.maximum(p.floor * (liquid + nav_r) - liquid, 0.0) / (1 - disc + p.floor * disc)
            frac = np.where(short, np.minimum(1.0, need / np.maximum(nav_r, 1e-12)), 0.0)
            sold = frac * nav_r
            cost = sold * disc
            liquid = liquid + sold * (1 - disc)
            held[:, : y + 1] *= (1.0 - frac)[:, None]
            nav_t, nav_r, unfunded = nav_t * (1 - frac), nav_r * (1 - frac), unfunded * (1 - frac)
        for name, val in zip(names, (liquid, nav_t, nav_r, unfunded, calls, dists, sold, cost, paid, gain), strict=True):
            out[name][:, k] = val
        ends.append(liquid + nav_r)
    times = np.asarray(np.arange(1, n_q + 1) * dt, dtype=np.float64)
    return Twin(times, price=price, market=index, spending=spending, **out)


# ------------------------------------------------------------------ scoring


LABELS = {
    "real_wealth_median": "Real wealth at the horizon, median (start = 1)",
    "real_wealth_p10": "Real wealth at the horizon, 10th percentile",
    "p_below_start": "Probability real wealth ends below the start",
    "p_halved": "Probability real wealth halves at some point",
    "spending_growth": "Real spending growth a year, median",
    "spending_vol": "Volatility of real spending changes, median",
    "worst_cut": "Worst one-year real spending cut, median",
    "p_cut_10": "Probability of a real spending cut over 10% in a year",
    "mean_spending": "Average real spending a year (start = 1)",
    "pe_share": "Reported private equity share, years 10-30, median",
    "p_forced_sale": "Probability of a forced secondary sale",
    "sale_cost": "Secondary discounts paid, mean, real (start = 1)",
}


def summary(t: Twin) -> dict[str, float]:
    rw = t.real_wealth
    rs = t.real_spending
    final = rw[:, -1]
    years = rs.shape[1]
    with np.errstate(divide="ignore", invalid="ignore"):
        growth = (rs[:, -1] / rs[:, 0]) ** (1 / (years - 1)) - 1
        changes = rs[:, 1:] / rs[:, :-1] - 1
    q = rw.shape[1] // years
    late = t.share[:, 10 * q - 1 :] if years > 10 else t.share
    return {
        "real_wealth_median": float(np.median(final)),
        "real_wealth_p10": float(np.percentile(final, 10)),
        "p_below_start": float(np.mean(final < 1)),
        "p_halved": float(np.mean(rw.min(axis=1) < 0.5)),
        "spending_growth": float(np.nanmedian(growth)),
        "spending_vol": float(np.nanmedian(np.nanstd(changes, axis=1))),
        "worst_cut": float(np.nanmedian(np.nanmin(changes, axis=1))),
        "p_cut_10": float(np.mean(np.nanmin(changes, axis=1) < -0.10)),
        "mean_spending": float(np.mean(rs)),
        "pe_share": float(np.nanmedian(late)),
        "p_forced_sale": float(np.mean(t.sold.sum(axis=1) > 0)),
        "sale_cost": float(np.mean((t.sale_cost / t.price).sum(axis=1))),
    }


def sources(t: Twin) -> dict[str, Array]:
    """Change in real wealth over the run, split by source, per scenario; the parts add to ``total`` exactly.

    Each quarter's flows are deflated at that quarter's price level; ``inflation`` is the loss of
    purchasing power on wealth held, ``sum_k W_(k-1) (1 / P_k - 1 / P_(k-1))``.
    """
    w = t.wealth
    prev_w = np.concatenate([np.ones((len(w), 1)), w[:, :-1]], axis=1)
    prev_p = np.concatenate([np.ones((len(w), 1)), t.price[:, :-1]], axis=1)
    pe_gain = (
        t.nav_reported
        - np.concatenate([np.zeros((len(w), 1)), t.nav_reported[:, :-1]], axis=1)
        - t.calls
        + t.distributions
        + t.sold
    )
    parts = {
        "liquid": t.liquid_gain / t.price,
        "private_equity": pe_gain / t.price,
        "spending": -t.paid / t.price,
        "secondary": -t.sale_cost / t.price,
        "inflation": prev_w * (1 / t.price - 1 / prev_p),
    }
    out = {k: v.sum(axis=1) for k, v in parts.items()}
    out["total"] = t.real_wealth[:, -1] - 1.0
    return out


# ------------------------------------------------------------------ reproducible reports


def _round(x: float) -> float:
    return float(f"{x:.10g}")


def _inputs(policy: Policy, economy: Economy, years: int, scenarios: int, seed: int, shock: Shock) -> dict[str, Any]:
    return {
        "policy": asdict(policy),
        "economy": asdict(economy),
        "shock": asdict(shock),
        "years": years,
        "scenarios": scenarios,
        "seed": seed,
    }


def _digest(inputs: dict[str, Any], metrics: dict[str, float]) -> str:
    blob = json.dumps({"inputs": inputs, "metrics": metrics}, sort_keys=True, default=list)
    return hashlib.sha256(blob.encode()).hexdigest()


def from_inputs(inputs: dict[str, Any]) -> tuple[Policy, Economy, Shock]:
    """Rebuild the objects a manifest records."""
    eco = dict(inputs["economy"])
    pe = dict(eco.pop("pe"))
    ta = dict(pe.pop("ta"))
    ta["rc"] = tuple(ta["rc"])
    economy = Economy(**eco, pe=fm.StochasticSpec(ta=fm.TAParams(**ta), **pe))
    sh = inputs.get("shock") or {}
    shock = Shock(
        crash=tuple(sh["crash"]) if sh.get("crash") else None,
        inflation=tuple(sh["inflation"]) if sh.get("inflation") else None,
    )
    return Policy(**inputs["policy"]), economy, shock


def manifest(
    policy: Policy | None = None,
    economy: Economy | None = None,
    years: int = 30,
    scenarios: int = 1000,
    seed: int = 0,
    shock: Shock | None = None,
) -> dict[str, Any]:
    """Run the twin and record everything needed to reproduce it, with a SHA-256 digest of inputs and results."""
    p, e, s = policy or Policy(), economy or Economy(), shock or Shock()
    inputs = _inputs(p, e, years, scenarios, seed, s)
    metrics = {k: _round(v) for k, v in summary(simulate(p, e, years, scenarios, seed, s)).items()}
    return {
        "inputs": inputs,
        "metrics": metrics,
        "environment": {"pmlab": __version__, "numpy": np.__version__, "python": platform.python_version()},
        "digest": _digest(inputs, metrics),
    }


def check(record: dict[str, Any]) -> tuple[bool, dict[str, tuple[float, float]]]:
    """Re-run a manifest's inputs; True if the digest matches, with any metrics that differ (recorded, now)."""
    p, e, s = from_inputs(record["inputs"])
    i = record["inputs"]
    fresh = manifest(p, e, i["years"], i["scenarios"], i["seed"], s)
    diff = {k: (v, fresh["metrics"].get(k, float("nan"))) for k, v in record["metrics"].items() if fresh["metrics"].get(k) != v}
    honest = _digest(record["inputs"], record["metrics"]) == record["digest"]
    return honest and fresh["digest"] == record["digest"], diff


def to_markdown(record: dict[str, Any]) -> str:
    i = record["inputs"]
    pol = i["policy"]
    lines = [
        f"# Endowment twin report: {pol['name']}",
        "",
        f"Generated by `pmlab twin` (pmlab {record['environment']['pmlab']}, numpy {record['environment']['numpy']}, "
        f"Python {record['environment']['python']}). Re-run and verify with `pmlab twin --check manifest.json`.",
        "",
        f"- **Policy:** liquid {pol['equity']:.0%} equity / {pol['bonds']:.0%} bonds / {pol['hedge']:.0%} hedge funds; "
        f"private equity target {pol['pe_target']:.0%}; spending rule `{pol['rule']}` at {pol['rate']:.1%}; "
        f"liquidity floor {pol['floor']:.0%}.",
        f"- **Run:** {i['years']} years, {i['scenarios']:,} scenarios, seed {i['seed']}.",
        f"- **Digest (SHA-256 of inputs and results):** `{record['digest']}`",
        "",
        "| Measure | Value |",
        "|---|---|",
    ]
    for k, v in record["metrics"].items():
        pct = k.startswith("p_") or k in ("spending_growth", "spending_vol", "worst_cut", "pe_share")
        lines.append(f"| {LABELS.get(k, k)} | {100 * v:.1f}% |" if pct else f"| {LABELS.get(k, k)} | {v:.3f} |")
    return "\n".join(lines) + "\n"


def with_policy(policy: Policy, **changes: Any) -> Policy:
    return replace(policy, **changes)
