"""Validation suite: every measure held to a published value, an independent method, or an identity that must hold.

``pmlab validate`` runs it and ``pmlab validate --out docs/VALIDATION.md`` records it.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date

import numpy as np
import pandas as pd
from scipy.stats import norm

from . import allocation as al
from . import fundmodel as fm
from . import gpme as gp
from . import hedgefunds as hf
from . import nowcast as nc
from . import secondary as sec
from . import smoothing as sm
from . import venture as vc
from .carry import carry_closed_form, carry_payoff, single_deal_mc, value
from .cashflows import CashFlows, fund_irr, irr, irr_roots, mirr, multiples, norstrom, periodic_roots, sign_changes
from .pme import direct_alpha, ks_pme, long_nickels, mpme, pme_plus, report
from .synthetic import FundSpec, gbm_market, simulate_fund
from .waterfall import DealModel, Terms, check_conservation, flat_multiples, run, standard_shape


@dataclass
class Check:
    area: str
    check: str
    reference: str
    result: str
    error: str
    passed: bool
    seconds: float


def run_validation(fast: bool = False) -> pd.DataFrame:
    checks: list[Check] = []

    def add(area: str, name: str, fn: Callable[[], tuple[str, str, str, bool]]) -> None:
        start = time.perf_counter()
        reference, result, error, passed = fn()
        checks.append(Check(area, name, reference, result, error, passed, time.perf_counter() - start))

    def xirr_microsoft() -> tuple[str, str, str, bool]:
        # Microsoft's XIRR documentation example; Excel iterates to 1e-8, so its printed ninth digit is not exact
        dates = [date(2008, 1, 1), date(2008, 3, 1), date(2008, 10, 30), date(2009, 2, 15), date(2009, 4, 1)]
        value = fund_irr(CashFlows.from_dates(dates, [-10000, 2750, 4250, 3250, 2750]))
        gap = abs(value - 0.373362535)
        return "0.373362535 (Excel XIRR, documented)", f"{value:.10f}", f"{gap:.1e}", gap < 1e-8

    def mirr_microsoft() -> tuple[str, str, str, bool]:
        flows = [-120000, 39000, 30000, 21000, 37000, 46000]
        five = mirr(np.arange(6), flows, 0.10, 0.12)
        three = mirr(np.arange(4), flows[:4], 0.10, 0.12)
        ok = round(100 * five, 1) == 12.6 and round(100 * three, 1) == -4.8
        return "12.6% and -4.8% (Excel MIRR, documented)", f"{100 * five:.3f}% and {100 * three:.3f}%", "to the printed digit", ok

    def lorie_savage() -> tuple[str, str, str, bool]:
        roots = irr_roots([0, 1, 2], [-1600, 10000, -10000])
        gap = max(abs(roots[0] - 0.25), abs(roots[1] - 4.0)) if len(roots) == 2 else np.inf
        return "25% and 400% (Lorie and Savage, 1955)", ", ".join(f"{100 * r:.6f}%" for r in roots), f"{gap:.1e}", gap < 1e-10

    def irr_vs_numpy_financial() -> tuple[str, str, str, bool]:
        import numpy_financial as npf

        rng = np.random.default_rng(1)
        worst, n = 0.0, 500 if fast else 2000
        for _ in range(n):
            # a conventional investment - one outflow, then inflows - has exactly one IRR by Descartes
            a = np.concatenate([[-rng.uniform(50, 150)], rng.uniform(0, 60, int(rng.integers(2, 15)))])
            worst = max(worst, abs(irr(np.arange(a.size), a) - float(npf.irr(a))))
        return "numpy-financial irr, conventional periodic streams", f"{n} random streams", f"{worst:.1e}", worst < 1e-9

    def norstrom_positive() -> tuple[str, str, str, bool]:
        rng = np.random.default_rng(5)
        tested = violations = with_negative = 0
        for _ in range(500 if fast else 2000):
            a = np.round(rng.normal(0, 100, int(rng.integers(3, 12))), 2)
            if not norstrom(a):
                continue
            tested += 1
            roots = irr_roots(np.arange(a.size), a, lo=-0.99, hi=50.0)
            violations += sum(r > 0 for r in roots) > 1
            with_negative += any(r < 0 for r in roots) and any(r > 0 for r in roots)
        return (
            "Norstrom (1972): at most one positive IRR",
            f"{tested} streams meeting the condition; {with_negative} also have a negative root",
            f"{violations} with two positive roots",
            violations == 0,
        )

    def all_roots() -> tuple[str, str, str, bool]:
        import mpmath as mp

        mp.mp.dps = 50
        rng = np.random.default_rng(2)
        worst, over, n, found = 0.0, 0, 200 if fast else 600, 0
        for _ in range(n):
            a = np.round(rng.normal(0, 100, int(rng.integers(3, 9))), 2)
            ours = irr_roots(np.arange(a.size), a, lo=-0.95, hi=20.0)
            coeffs = [mp.mpf(str(x)) for x in a[::-1]]  # highest power of v first
            exact = sorted(
                float(1 / r.real - 1)
                for r in mp.polyroots(coeffs, maxsteps=200, extraprec=200)
                if abs(r.imag) < 1e-30 and r.real > 0 and -0.95 < float(1 / r.real - 1) < 20.0
            )
            over += len(ours) > sign_changes(a)
            if len(ours) != len(exact):
                worst = np.inf
                continue
            found += len(ours)
            worst = max([worst, *(abs(x - y) for x, y in zip(ours, exact, strict=True))])
        return (
            "every root, from mpmath polynomial roots at 50 digits",
            f"{n} random streams, {found} roots; above Descartes' bound: {over}",
            f"{worst:.1e}",
            worst < 1e-9 and over == 0,
        )

    def periodic_route() -> tuple[str, str, str, bool]:
        rng = np.random.default_rng(3)
        worst = 0.0
        for _ in range(300):
            a = np.round(rng.normal(0, 100, int(rng.integers(3, 8))), 2)
            scan = irr_roots(np.arange(a.size), a, lo=-0.9, hi=10.0)
            poly = [r for r in periodic_roots(a) if -0.9 < r < 10.0]
            if len(scan) == len(poly):
                worst = max([worst, *(abs(x - y) for x, y in zip(scan, poly, strict=True))])
            else:
                worst = np.inf
        return "numpy polynomial roots in v = 1/(1 + r)", "300 random streams, every root", f"{worst:.1e}", worst < 1e-8

    def index_fund() -> tuple[str, str, str, bool]:
        worst = 0.0
        for seed in range(10):
            m = gbm_market(15.0, seed=seed)
            f = simulate_fund(m, FundSpec(alpha=0.0, seed=seed))
            for horizon in (6.0, float(f.times[-1])):
                t, a, nav, idx, navs = f.until(horizon)
                r = report(t, a, idx, nav, navs)
                assert r.mpme_irr is not None
                worst = max(
                    worst,
                    abs(r.ks_pme - 1),
                    abs(r.direct_alpha),
                    abs(r.ln_irr - r.fund_irr),
                    abs(r.pme_plus_irr - r.fund_irr),
                    abs(r.mpme_irr - r.fund_irr),
                )
        return (
            "a fund that is the index: PME 1, alpha 0, index IRRs = fund IRR",
            "10 funds, at year 6 (with NAV) and at the end; all five methods",
            f"{worst:.1e}",
            worst < 1e-10,
        )

    def single_deal() -> tuple[str, str, str, bool]:
        # one investment at 0 growing at r, an index growing at g, sold at T
        r, g, horizon = 0.15, 0.07, 6.0
        t = np.array([0.0, horizon])
        a = np.array([-1.0, (1 + r) ** horizon])
        idx = np.array([1.0, (1 + g) ** horizon])
        ks = ks_pme(a, idx)
        da = direct_alpha(t, a, idx)
        ln = long_nickels(t, a, idx)
        gaps = [abs(ks - ((1 + r) / (1 + g)) ** horizon), abs(da - np.log((1 + r) / (1 + g))), abs(ln.index_irr - g)]
        return (
            "closed forms: PME ((1+r)/(1+g))^T, alpha ln((1+r)/(1+g)), LN IRR g",
            "single deal, r = 15%, g = 7%, six years",
            f"{max(gaps):.1e}",
            max(gaps) < 1e-12,
        )

    def alpha_recovered() -> tuple[str, str, str, bool]:
        worst = 0.0
        for seed, alpha in enumerate((-0.04, 0.0, 0.03, 0.08)):
            f = simulate_fund(gbm_market(15.0, seed=10 + seed), FundSpec(alpha=alpha, beta=1.0, idio=0.0, seed=seed))
            worst = max(worst, abs(direct_alpha(f.times, f.amounts, f.index) - alpha))
        return "the alpha built into noise-free beta-one funds", "alphas -4%, 0, 3%, 8%", f"{worst:.1e}", worst < 1e-10

    def ks_and_alpha_agree() -> tuple[str, str, str, bool]:
        rng = np.random.default_rng(4)
        disagree = 0
        n = 100 if fast else 300
        for i in range(n):
            spec = FundSpec(alpha=float(rng.normal(0, 0.04)), beta=float(rng.uniform(0.6, 1.6)), idio=0.3, seed=i)
            f = simulate_fund(gbm_market(15.0, seed=500 + i), spec)
            ks = ks_pme(f.amounts, f.index)
            da = direct_alpha(f.times, f.amounts, f.index)
            disagree += (ks > 1) != (da > 0)
        return "KS-PME > 1 exactly when Direct Alpha > 0", f"{n} random funds", f"{disagree} disagreements", disagree == 0

    def pme_plus_scale() -> tuple[str, str, str, bool]:
        f = simulate_fund(gbm_market(15.0, seed=7), FundSpec(alpha=0.05, idio=0.2, seed=7))
        t, a, nav, idx, navs = f.until(8.0)
        _, scale = pme_plus(t, a, idx, nav)
        c, d = np.where(a < 0, -a, 0.0), np.where(a > 0, a, 0.0)
        account = float(np.sum((c - scale * d) * idx[-1] / idx))
        gap = abs(account - nav)
        return "PME+ index account ends at the fund's NAV", f"scale {scale:.4f}", f"{gap:.1e}", gap < 1e-9

    def multiples_identity() -> tuple[str, str, str, bool]:
        f = simulate_fund(gbm_market(15.0, seed=8), FundSpec(alpha=0.02, idio=0.25, fee=0.015, seed=8))
        t, a, nav, _, navs = f.until(7.0)
        m = multiples(CashFlows(t, a, nav))
        gap = abs(m.tvpi - m.dpi - m.rvpi) + abs(m.paid_in - float(-a[a < 0].sum()))
        mpme(t, a, f.index[: t.size], navs)  # computable mid-life
        return "TVPI = DPI + RVPI; PIC = calls", f"TVPI {m.tvpi:.4f} at year 7", f"{gap:.1e}", gap < 1e-12

    def waterfall_conservation() -> tuple[str, str, str, bool]:
        shape = standard_shape()
        m = DealModel(mu=0.10, sigma=0.5, rho=0.3, seed=21).draw(shape, 2000)
        gaps = []
        for t in (
            Terms(),
            Terms(waterfall="american"),
            Terms(waterfall="american", clawback_recovery=0.4),
            Terms(catch_up=0.8, hurdle=0.06),
        ):
            gaps.append(check_conservation(run(shape, m, t)))
        gap = max(gaps)
        return "LP + GP flows = the deals' flows, every fund", "2,000 funds x 4 sets of terms", f"{gap:.1e}", gap < 1e-9

    def carry_closed_form_vs_quadrature() -> tuple[str, str, str, bool]:
        from scipy import integrate

        worst = 0.0
        r, years = 0.04, 5.0
        for t in (Terms(), Terms(catch_up=0.8), Terms(catch_up=0.0), Terms(hurdle=0.0, carry=0.3)):
            for sigma in (0.2, 0.5):

                def f(z: float, sigma: float = sigma, t: Terms = t) -> float:
                    v = 100 * np.exp((r - 0.5 * sigma**2) * years + sigma * np.sqrt(years) * z)
                    return float(carry_payoff(v, 100, years, t)) * float(np.exp(-0.5 * z * z)) / float(np.sqrt(2 * np.pi))

                quad = integrate.quad(f, -12, 12, limit=400, points=[0.0])[0] * np.exp(-r * years)
                worst = max(worst, abs(quad - carry_closed_form(100, years, r, sigma, t)))
        return (
            "the payoff integrated against the lognormal density",
            "4 sets of terms x 2 volatilities",
            f"{worst:.1e}",
            worst < 1e-6,
        )

    def carry_engine_vs_formula() -> tuple[str, str, str, bool]:
        n = 50000 if fast else 200000
        zs = []
        for k, (t, sigma) in enumerate(
            ((Terms(), 0.3), (Terms(catch_up=0.8), 0.5), (Terms(catch_up=0.0), 0.4), (Terms(hurdle=0.0), 0.6))
        ):
            mc, se = single_deal_mc(5.0, 0.04, sigma, t, funds=n, seed=100 + k)
            zs.append((mc - carry_closed_form(100, 5.0, 0.04, sigma, t)) / se)
        worst = float(np.max(np.abs(zs)))
        return (
            "Black-Scholes call spread against Monte Carlo through the waterfall",
            f"4 cases, {n:,} paths each",
            f"max |z| {worst:.2f}",
            worst < 4.0,
        )

    def catch_up_identity() -> tuple[str, str, str, bool]:
        shape = standard_shape()
        worst = 0.0
        for g in (0.18, 0.25, 0.35):
            out = run(shape, flat_multiples(shape, g), Terms())
            profit = out.gross.sum() - out.contributions.sum()
            worst = max(worst, abs(float(out.carry.sum()) - 0.2 * profit))
        return "full catch-up: carry = 20% of profit above the catch-up", "gross IRR 18%, 25%, 35%", f"{worst:.1e}", worst < 1e-9

    def clawback_bounds() -> tuple[str, str, str, bool]:
        shape = standard_shape()
        m = DealModel(mu=0.08, sigma=0.6, rho=0.2, seed=22).draw(shape, 5000)
        am = run(shape, m, Terms(waterfall="american"))
        profit = np.maximum(am.gross_profit() - am.fees.sum(), 0.0)
        kept = am.carry_kept
        paid = am.carry.sum(axis=1)
        gap1 = float(np.max(kept - 0.2 * profit))  # never above 20% of net profit
        gap2 = float(np.max(np.abs(kept - np.minimum(paid, am.entitlement))))  # full recovery returns exactly the excess
        worst = max(gap1, gap2)
        return "kept carry = min(paid, entitlement) <= 20% of profit", "5,000 American funds", f"{worst:.1e}", worst < 1e-9

    def risk_neutral_identity() -> tuple[str, str, str, bool]:
        v = value(standard_shape(), Terms(), DealModel(sigma=0.4, rho=0.3, seed=23), 0.04, 20000 if fast else 60000)
        total = v.lp + v.fees + v.carry
        z = total / v.lp_se
        return (
            "zero alpha: LP value = -(fees + carry)",
            f"LP {v.lp:.2f}, fees {v.fees:.2f}, carry {v.carry:.2f}",
            f"z {z:.2f}",
            abs(z) < 4.0,
        )

    def ta_identity() -> tuple[str, str, str, bool]:
        worst = 0.0
        for g in (0.05, 0.13, 0.2):
            for b in (1.0, 2.5, 5.0):
                p_ = fm.takahashi_alexander(fm.TAParams(growth=g, bow=b))
                worst = max(worst, abs(p_.irr() - g), abs(p_.nav[-1]), abs(p_.calls.sum() - 100))
        return (
            "Takahashi-Alexander: IRR = G, NAV ends at 0, calls sum to commitment",
            "9 parameter sets",
            f"{worst:.1e}",
            worst < 1e-9,
        )

    def ta_recovery() -> tuple[str, str, str, bool]:
        true = fm.TAParams(rc=(0.3, 0.4, 0.5, 1.0), growth=0.09, bow=3.0)
        f = fm.takahashi_alexander(true).frame()
        fit = fm.calibrate(f["cum_calls"], f["cum_distributions"], f["nav"], rc_years=3)
        gap = max(
            abs(fit.params.growth - 0.09),
            abs(fit.params.bow - 3.0),
            max(abs(a - b) for a, b in zip(fit.params.rc, true.rc, strict=True)),
        )
        return (
            "calibration recovers known parameters from noise-free curves",
            "rc 30/40/50/100%, G 9%, B 3",
            f"{gap:.1e}",
            gap < 1e-5,
        )

    def stochastic_mean() -> tuple[str, str, str, bool]:
        spec = fm.StochasticSpec(call_noise=0.0, dist_noise=0.0, smoothing=1.0)
        paths = fm.simulate(spec, 40000 if not fast else 15000, seed=41)
        t, c, d = fm.expected_path(spec, 0.0, 100.0, 0.0)
        mc = paths.distributions.mean(axis=0)
        z = float(
            np.max(np.abs(mc - d) / (paths.distributions.std(axis=0, ddof=1) / np.sqrt(paths.distributions.shape[0]) + 1e-12))
        )
        conserve = float(np.max(np.abs(paths.calls.sum(axis=1) - 100.0)))
        return (
            "simulated mean distributions = expected path; calls sum to commitment",
            "48 quarters",
            f"max |z| {z:.2f}, calls {conserve:.1e}",
            z < 4.5 and conserve < 1e-9,
        )

    def secondary_fair_at_mu() -> tuple[str, str, str, bool]:
        spec = fm.StochasticSpec()
        worst = max(abs(sec.discount(spec, sec.expected_state(spec, a), spec.mu)) for a in (0.5, 2, 4, 7, 10))
        return "required return = fund's expected return gives zero discount", "ages 0.5-10", f"{worst:.1e}", worst < 1e-9

    def secondary_mc() -> tuple[str, str, str, bool]:
        spec = fm.StochasticSpec()
        zs = []
        for a, r in ((2.0, 0.15), (5.0, 0.13)):
            st = sec.expected_state(spec, a)
            m, se = sec.monte_carlo_value(spec, st, r, 20000 if not fast else 8000, seed=int(10 * a))
            zs.append((m - sec.value(spec, st, r)) / se)
        w = float(np.max(np.abs(zs)))
        return "expected-path value against full Monte Carlo", "2 states", f"max |z| {w:.2f}", w < 4.0

    def decomposition_adds_up() -> tuple[str, str, str, bool]:
        spec = fm.StochasticSpec()
        worst = 0.0
        for a in (1.0, 3.0, 6.0):
            d = sec.decompose(spec, sec.expected_state(spec, a), 0.16)
            worst = max(worst, abs(d.assets + d.unfunded + d.staleness - d.total))
        return "discount = assets + unfunded + staleness", "3 ages, up-to-date NAV", f"{worst:.1e}", worst < 1e-12

    def vc_conservation() -> tuple[str, str, str, bool]:
        rng = np.random.default_rng(51)
        worst = 0.0
        for _ in range(40 if not fast else 15):
            t = vc.random_company(rng)
            for v in rng.uniform(0, 3 * t.post_money(), 8):
                worst = max(worst, abs(float(vc.payoff(t, float(v))[0].sum()) - v) / max(v, 1.0))
        return "waterfall pays out exactly the exit value", "random cap tables, 8 exits each", f"{worst:.1e}", worst < 1e-10

    def vc_equilibrium() -> tuple[str, str, str, bool]:
        rng = np.random.default_rng(52)
        worst = 0.0
        for _ in range(30 if not fast else 10):
            t = vc.random_company(rng)
            for v in rng.uniform(0, 3 * t.post_money(), 6):
                pay, conv = vc.payoff(t, float(v))
                for i, sec_ in enumerate(t.securities):
                    if sec_.preferred:
                        flipped = list(conv)
                        flipped[i] = not flipped[i]
                        worst = max(worst, float(vc._distribute(t, float(v), flipped)[i] - pay[i]) / max(float(v), 1.0))
        return "no class gains by switching its conversion choice", "random cap tables", f"best gain {worst:.1e}", worst < 1e-9

    def vc_closed_form() -> tuple[str, str, str, bool]:
        # common 80m and one 1x preferred class of 20m shares at $5: payoff V - C(100) + 0.2 C(500)
        t = vc.CapTable((vc.Security("Common", 80.0), vc.Security("Pref", 20.0, 5.0, seniority=1)))
        v0, sig, yrs, r = 400.0, 0.8, 5.0, 0.03

        def call(k: float) -> float:
            f, s = v0 * np.exp(r * yrs), sig * np.sqrt(yrs)
            d1 = (np.log(f / k) + 0.5 * s * s) / s
            return float(np.exp(-r * yrs) * (f * norm.cdf(d1) - k * norm.cdf(d1 - s)))

        exact = v0 - call(100.0) + 0.2 * call(500.0)
        opm = float(vc.Payoffs.build(t, points=3000).value(v0, sig, yrs, r)[1])
        gap = abs(opm / exact - 1)
        return f"{exact:.4f} (Black-Scholes: V - C(100) + 0.2 C(500))", f"{opm:.4f}", f"{gap:.1e}", gap < 1e-4

    def vc_common_limit() -> tuple[str, str, str, bool]:
        # with no preference at all every share is common and worth v0 / shares
        t = vc.example({n: {"multiple": 0.0} for n in ("Series A", "Series B", "Series C", "Series D")})
        vals = vc.Payoffs.build(t, points=800).value(1000.0, 0.9, 4.0, 0.04)
        shares = np.array([s.shares for s in t.securities])
        gap = float(np.max(np.abs(vals / shares - 10.0)))
        return "no preferences: every share worth company / shares", "$10.00 a share", f"{gap:.1e}", gap < 1e-6

    def vc_backsolve() -> tuple[str, str, str, bool]:
        t = vc.example()
        f = vc.backsolve(t)
        price_gap = abs(f.per_share[-1] - 30.0)
        sum_gap = abs(float(f.values.sum()) / f.company - 1)
        return (
            "latest class worth its price; class values add to the company",
            f"${f.per_share[-1]:.6f}; ${f.company:,.1f}m",
            f"{price_gap:.1e}, {sum_gap:.1e}",
            price_gap < 1e-6 and sum_gap < 1e-4,
        )

    def vc_monte_carlo() -> tuple[str, str, str, bool]:
        t = vc.example()
        f = vc.backsolve(t)
        m, se = vc.monte_carlo(t, f.company, 0.9, 4.0, 0.04, paths=20000 if not fast else 6000, seed=53)
        z = float(np.max(np.abs((m - f.values) / se)))
        return "exact OPM integral against Monte Carlo", "6 classes", f"max |z| {z:.2f}", z < 4.0

    def nc_exact_limit() -> tuple[str, str, str, bool]:
        spec = fm.StochasticSpec()
        p = fm.simulate(spec, 300, seed=61)
        d = nc.Data.from_paths(p, a=1.0, noise=0.0, seed=62)
        par = replace(nc.Params.from_spec(spec), a=1.0, obs=1e-9)
        v = p.value[:, : d.shape[1]]
        gap = float(np.nanmax(np.abs(nc.errors(nc.kalman(d, par).mean, v, skip=0))))
        return "no smoothing, no noise: the filter returns the true value", "300 funds", f"{gap:.1e}", gap < 1e-6

    def nc_coverage() -> tuple[str, str, str, bool]:
        spec = fm.StochasticSpec()
        p = fm.simulate(spec, 1500 if not fast else 500, seed=63)
        d = nc.Data.from_paths(p, seed=64)
        fl = nc.kalman(d, nc.Params.from_spec(spec))
        v = p.value[:, : d.shape[1]]
        z = ((v - fl.mean) / np.sqrt(fl.var))[:, 4:]
        z = z[np.isfinite(z)]
        cover = float(np.mean(np.abs(z) < 1.6449))
        return (
            "90% filter intervals cover the true value 90% of the time",
            f"{z.size:,} fund-quarters",
            f"{100 * cover:.1f}%",
            0.88 < cover < 0.92,
        )

    def nc_recovery() -> tuple[str, str, str, bool]:
        spec = fm.StochasticSpec()
        p = fm.simulate(spec, 200, seed=65, market_shocks=np.random.default_rng(66).standard_normal(48))
        e = nc.estimate(nc.Data.from_paths(p, seed=67)).params
        ok = abs(e.a - 0.4) < 0.05 and abs(e.beta - 1.2) < 0.15 and abs(e.obs - 0.05) < 0.01
        return (
            "maximum likelihood recovers a = 0.4, beta = 1.2, noise 5%",
            "200 funds, one market path",
            f"a {e.a:.3f}, beta {e.beta:.3f}, noise {e.obs:.3f}",
            ok,
        )

    def nc_smoother() -> tuple[str, str, str, bool]:
        spec = fm.StochasticSpec()
        p = fm.simulate(spec, 1000 if not fast else 300, seed=68)
        d = nc.Data.from_paths(p, seed=69)
        fl = nc.kalman(d, nc.Params.from_spec(spec))
        ms, _ = nc.smooth(fl)
        v = p.value[:, : d.shape[1]]
        end = float(np.max(np.abs(ms[:, -1] - fl.mean[:, -1])))
        ef, es = nc.rmse(nc.errors(fl.mean, v)), nc.rmse(nc.errors(ms, v))
        return (
            "smoother equals the filter at the end and is more accurate before",
            "RTS smoother",
            f"RMSE {100 * es:.1f}% vs {100 * ef:.1f}%; end gap {end:.0e}",
            bool(end < 1e-12 and es < ef),
        )

    def gp_ks_special_case() -> tuple[str, str, str, bool]:
        worst = 0.0
        for seed in range(5):
            f = simulate_fund(gbm_market(13, seed=80 + seed), FundSpec(beta=1.0 + 0.3 * seed, idio=0.25, seed=seed))
            worst = max(
                worst, abs(gp.pme_ratio(f.times, f.amounts, f.index, gp.SDF.kaplan_schoar()) - ks_pme(f.amounts, f.index))
            )
        return "SDF a = 0, b = 1 gives pme.ks_pme", "5 funds", f"{worst:.1e}", worst < 1e-12

    def gp_sdf_prices_market_and_bond() -> tuple[str, str, str, bool]:
        mu, sig, r = 0.08, 0.16, 0.02
        sd = gp.SDF.lognormal(mu, sig, r)
        z, w = np.polynomial.hermite_e.hermegauss(80)
        w = w / w.sum()
        x = (mu - 0.5 * sig**2) + sig * z  # one year of log returns
        m = np.exp(-sd.a - sd.b * x)
        gap = max(abs(float(w @ (m * np.exp(x))) - 1.0), abs(float(w @ m) - np.exp(-r)))
        rng = np.random.default_rng(81)
        lv = 100 * np.exp(np.cumsum((mu - 0.5 * sig**2) / 12 + sig / np.sqrt(12) * rng.standard_normal(20_000)))
        fit = gp.SDF.fit(np.r_[100.0, lv], 1 / 12, r)
        ok = gap < 1e-12 and abs(fit.b - sd.b) < 0.5  # standard error of b about 0.15 in 1,667 years
        return f"E[MR] = 1, E[M] = exp(-r); b = {sd.b:.3f}", f"fitted b {fit.b:.3f} (20,000 months)", f"{gap:.1e}", ok

    def gp_fair_alpha_monte_carlo() -> tuple[str, str, str, bool]:
        mu, sig, r = 0.08, 0.16, 0.02
        sd = gp.SDF.lognormal(mu, sig, r)
        rng = np.random.default_rng(82)
        x = (mu - 0.5 * sig**2) * 5 + sig * np.sqrt(5) * rng.standard_normal(2_000_000)
        worst = 0.0
        for beta in (0.5, 2.0):
            a = gp.fair_alpha(beta, sd, mu, sig)
            price = float(np.mean(np.exp(-5 * sd.a - sd.b * x + beta * x + 5 * a)))
            worst = max(worst, abs(price - 1.0))
        return "a fairly priced power payoff costs one", "beta 0.5 and 2, 2m draws", f"{worst:.4f}", worst < 0.01

    def gp_cashflow_beta_recovery() -> tuple[str, str, str, bool]:
        funds = []
        for s in range(40):
            f = simulate_fund(gbm_market(13, seed=900 + s), FundSpec(beta=1.5, alpha=0.0, idio=0.0, seed=s))
            funds.append((f.times, f.amounts, f.index))
        est = gp.cashflow_beta(funds, 0.02)
        return "planted beta 1.5, no own risk", "40 funds", f"{est.beta:.3f}", abs(est.beta - 1.5) < 0.05

    def al_liquid_only_closed_form() -> tuple[str, str, str, bool]:
        p = al.simulate_programme(al.Pacing(rate=0.0), years=5, scenarios=50, seed=90, spending=0.0)
        mk = al.Market()
        rng = np.random.default_rng(90)
        z = rng.standard_normal((50, 20 + 48))[:, :20]
        eq = np.exp((mk.mu - 0.5 * mk.vol**2) / 4 + mk.vol * 0.5 * z)
        g = np.cumprod(mk.equity_share * eq + (1 - mk.equity_share) * np.exp(mk.r / 4), axis=1)
        gap = float(np.max(np.abs(p.liquid - g)))
        return "no commitments, no spending: liquid = compounded 70/30 return", "50 histories, 5 years", f"{gap:.1e}", gap < 1e-12

    def al_floor_restored() -> tuple[str, str, str, bool]:
        p = al.simulate_programme(al.Pacing(rate=0.14), years=20, scenarios=300, seed=91, floor=0.2)
        hit = p.sold > 0
        ratio = (p.liquid / p.wealth_reported)[hit]
        gap = float(np.max(np.abs(ratio - 0.2))) if ratio.size else float("nan")
        return (
            "after a forced sale liquid assets = 20% of reported wealth",
            f"{int(hit.sum())} sales",
            f"{gap:.1e}",
            bool(ratio.size) and gap < 1e-12,
        )

    def al_merton_share() -> tuple[str, str, str, bool]:
        d = al.DPSpec(alphas=101, nodes=(15, 5))
        s = al.solve_dp(d, 1.0)
        merton = (d.mu_m - d.r) / (d.gamma * d.vol_m**2)
        return (
            f"Merton share (mu - r) / (gamma sigma^2) = {merton:.3f}",
            "no illiquid asset, 1% grid",
            f"{s.alpha[0]:.2f}",
            abs(s.alpha[0] - merton) < 0.03,
        )

    def al_mean_variance_brute_force() -> tuple[str, str, str, bool]:
        mu, cov = np.array([0.07, 0.10]), np.array([[0.0256, 0.03], [0.03, 0.047]])
        w = al.mean_variance(mu, cov, 0.02, 5.0)
        g = np.linspace(-2, 3, 1001)
        a, b = np.meshgrid(g, g, indexing="ij")
        obj = a * 0.05 + b * 0.08 - 2.5 * (a * a * cov[0, 0] + 2 * a * b * cov[0, 1] + b * b * cov[1, 1])
        i, j = np.unravel_index(np.argmax(obj), obj.shape)
        gap = max(abs(g[i] - w[0]), abs(g[j] - w[1]))
        return "maximum of mean - gamma/2 variance on a 0.005 grid", "two assets", f"{gap:.4f}", gap <= 0.005

    def sm_geltner_exact() -> tuple[str, str, str, bool]:
        rng = np.random.default_rng(71)
        true = pd.Series(rng.normal(0.02, 0.1, 400))
        obs = true.copy()
        for t in range(1, 400):
            obs.iloc[t] = 0.3 * true.iloc[t] + 0.7 * obs.iloc[t - 1]
        g, _ = sm.geltner(obs, a=0.3)
        gap = float((g - true.iloc[1:]).abs().max())
        return "Geltner with the true a inverts partial adjustment exactly", "400 periods, a = 0.3", f"{gap:.1e}", gap < 1e-12

    def sm_glm_recovery() -> tuple[str, str, str, bool]:
        rng = np.random.default_rng(72)
        n = 4000 if not fast else 2000
        e = rng.normal(0.0, 0.1, n + 2)
        theta = np.array([0.5, 0.3, 0.2])
        obs = pd.Series(0.01 + theta[0] * e[2:] + theta[1] * e[1:-1] + theta[2] * e[:-2])
        fit = sm.glm(obs, 2)
        gap = float(np.max(np.abs(fit.theta - theta)))
        return (
            "GLM recovers planted weights 0.5, 0.3, 0.2",
            f"{n} periods",
            f"{', '.join(f'{x:.3f}' for x in fit.theta)}",
            gap < 0.03 and abs(fit.sigma - 0.1) < 0.005,
        )

    def sm_index_identity() -> tuple[str, str, str, bool]:
        ix = sm.build_index(vintages=12, funds=10, a=1.0, noise=0.0, seed=73)
        gap = float((ix.true - ix.reported).abs().max())
        return "no smoothing and no noise: reported index = true index", "12 vintages", f"{gap:.1e}", gap < 1e-12

    def sm_glm_identity() -> tuple[str, str, str, bool]:
        ix = sm.build_index(seed=74)
        fit = sm.glm(ix.reported, 2)
        e = fit.true.to_numpy() - fit.mu
        rebuilt = fit.mu + fit.theta[0] * e + fit.theta[1] * np.r_[0.0, e[:-1]] + fit.theta[2] * np.r_[0.0, 0.0, e[:-2]]
        gap = float(np.max(np.abs(rebuilt - ix.reported.to_numpy())))
        ok = gap < 1e-12 and abs(fit.theta.sum() - 1.0) < 1e-12
        return "GLM weights sum to one and re-smooth to the reported series", "model index", f"{gap:.1e}", ok

    def hf_lookback_hull() -> tuple[str, str, str, bool]:
        c = float(hf.lookback_call(50, 50, 0.25, 0.10, 0.40))
        p = float(hf.lookback_put(50, 50, 0.25, 0.10, 0.40))
        ok = round(c, 2) == 8.04 and round(p, 2) == 7.79
        ref = "8.04 and 7.79 (Hull, floating lookback call and put, S = 50, sigma 40%, r 10%, 3 months)"
        return ref, f"{c:.4f} and {p:.4f}", "to the printed digit", ok

    def hf_lookback_mc() -> tuple[str, str, str, bool]:
        cf = float(hf.lookback_straddle(0.25, 0.03, 0.2))
        mc, se = hf.lookback_mc(0.25, 0.03, 0.2, steps=250, paths=40_000 if fast else 200_000, seed=7)
        disc = float(hf.lookback_straddle(1 / 12, 0.03, 0.2, dt=1 / 252))
        dm, _ = hf.lookback_mc(1 / 12, 0.03, 0.2, steps=21, paths=40_000 if fast else 200_000, seed=8, shift=False)
        z = (mc - cf) / se
        ok = abs(z) < 4 and abs(disc / dm - 1) < 0.01
        ref = "continuous: shifted Monte Carlo; daily: unshifted Monte Carlo within 1%"
        return ref, f"z = {z:.2f}; daily {disc:.4f} vs {dm:.4f}", f"{disc / dm - 1:.2%}", ok

    def hf_fee_closed_form() -> tuple[str, str, str, bool]:
        g = (1.12) ** (1 / 12) - 1
        f = hf.two_and_twenty(np.full((1, 36), g))
        year = ((1 + g) * (1 - 0.02 / 12)) ** 12
        want = 1 + 0.8 * (year - 1)
        got = np.prod(1 + f.net[0].reshape(3, 12), axis=1)
        gap = float(np.max(np.abs(got - want)))
        return "constant 12% gross: each year 1 + 0.8 ((1+g)(1-m/12))^12 - 0.8", "3 years", f"{gap:.1e}", gap < 1e-12

    def hf_clone_recovery() -> tuple[str, str, str, bool]:
        rng = np.random.default_rng(95)
        idx = pd.date_range("2000-01-31", periods=240, freq="ME")
        x = pd.DataFrame(rng.normal(0.004, 0.04, (240, 4)), idx, list("abcd"))
        w = np.array([0.5, -0.3, 0.2, 0.0])
        c = hf.linear_clone(x @ w, x, renormalise=False)
        gap = float(np.max(np.abs(c.weights.to_numpy() - w)))
        return "a target that is a fixed mix of the factors", "240 months, no noise", f"{gap:.1e}", gap < 1e-10

    # ------------------------------------------------------------------ the endowment twin
    from . import twin as tw

    calm = tw.Economy(vol=0.0, bond_vol=0.0, hedge_vol=0.0, inflation_vol=0.0)

    def _quarter_growth(e: tw.Economy, p: tw.Policy) -> float:
        dt = 0.25
        eq = np.exp(e.mu * dt)
        hedge = np.exp((e.cash + e.hedge_alpha) * dt) * (1 + e.hedge_beta * (eq - np.exp(e.cash * dt)))
        return float(p.equity * eq + p.bonds * np.exp(e.bond_mu * dt) + p.hedge * hedge)

    def tw_closed_form() -> tuple[str, str, str, bool]:
        p = tw.Policy(pe_target=0.0, rule="percent", rate=0.05)
        t = tw.simulate(p, calm, years=30, scenarios=2, seed=1)
        g = _quarter_growth(calm, p)
        annual = g**4 - p.rate / 4 * (g**3 + g**2 + g + 1)
        want = annual**30 / np.exp(calm.inflation * 30)
        gap = float(np.max(np.abs(t.real_wealth[:, -1] - want)))
        return (
            "W(y+1) = W(y) [G^4 - s/4 (G^3 + G^2 + G + 1)], deflated",
            "no risk, no private equity, 5% of wealth",
            f"{gap:.1e}",
            gap < 1e-12,
        )

    def tw_yale_steady_state() -> tuple[str, str, str, bool]:
        p = tw.Policy(pe_target=0.0, rule="yale", rate=0.05, weight=0.8)
        t = tw.simulate(p, calm, years=150, scenarios=2, seed=1)
        g = _quarter_growth(calm, p)
        x = p.rate
        for _ in range(500):  # x = S / W solves x = (1 - w) s / (1 - w e^pi / Gamma), Gamma = G^4 - x/4 (G^3 + ... + 1)
            gamma = g**4 - x / 4 * (g**3 + g**2 + g + 1)
            x = (1 - p.weight) * p.rate / (1 - p.weight * np.exp(calm.inflation) / gamma)
        w = t.wealth[:, 4 * 149 - 1]
        got = float(t.spending[0, 149] / w[0])
        return f"fixed point S/W = {x:.6f}", "Yale rule, 80% weight, 5%, year 150", f"{abs(got - x):.1e}", abs(got - x) < 1e-9

    def tw_sources_add_up() -> tuple[str, str, str, bool]:
        p = tw.Policy(pe_target=0.5, rule="real")
        t = tw.simulate(p, years=30, scenarios=300 if fast else 1000, seed=5, shock=tw.Shock(crash=(40, -0.4)))
        s = tw.sources(t)
        gap = float(np.max(np.abs(sum(v for k, v in s.items() if k != "total") - s["total"])))
        sales = float(np.mean(t.sold.sum(axis=1) > 0))
        return (
            "liquid + PE + spending + secondary + inflation = change in real wealth",
            f"50% target, crash; forced sales in {sales:.0%} of histories",
            f"{gap:.1e}",
            gap < 1e-10 and sales > 0,
        )

    def tw_reproducible() -> tuple[str, str, str, bool]:
        a = tw.manifest(scenarios=200, seed=3)
        same = tw.manifest(scenarios=200, seed=3)["digest"] == a["digest"]
        ok, _ = tw.check(a)
        other = tw.manifest(scenarios=200, seed=4)["digest"] != a["digest"]
        forged = dict(a, metrics=dict(a["metrics"], real_wealth_median=a["metrics"]["real_wealth_median"] + 1e-6))
        caught = not tw.check(forged)[0]
        good = same and ok and other and caught
        return (
            "same inputs, same SHA-256; another seed or an edited result fails",
            "200 scenarios",
            "all four hold" if good else "failed",
            good,
        )

    add("IRR", "XIRR, published example", xirr_microsoft)
    add("IRR", "MIRR, published examples", mirr_microsoft)
    add("IRR", "Two IRRs: the pump problem", lorie_savage)
    add("IRR", "Against numpy-financial", irr_vs_numpy_financial)
    add("IRR", "Norstrom's condition", norstrom_positive)
    add("IRR", "Every root, 50-digit reference", all_roots)
    add("IRR", "Scan against polynomial roots", periodic_route)
    add("Multiples", "Identities", multiples_identity)
    add("PME", "A fund that is the index", index_fund)
    add("PME", "Closed forms for one deal", single_deal)
    add("PME", "Direct Alpha recovers the true alpha", alpha_recovered)
    add("PME", "Kaplan-Schoar and Direct Alpha agree in sign", ks_and_alpha_agree)
    add("PME", "PME+ scaling", pme_plus_scale)
    add("Waterfall", "Every pound accounted for", waterfall_conservation)
    add("Waterfall", "Catch-up gives exactly the carry share", catch_up_identity)
    add("Waterfall", "Clawback returns exactly the excess", clawback_bounds)
    add("Carry", "Closed form against quadrature", carry_closed_form_vs_quadrature)
    add("Carry", "Closed form against the waterfall engine", carry_engine_vs_formula)
    add("Carry", "LPs lose what the GP gains", risk_neutral_identity)
    add("Fund model", "Takahashi-Alexander identities", ta_identity)
    add("Fund model", "Calibration recovers known parameters", ta_recovery)
    add("Fund model", "Simulation mean matches the expected path", stochastic_mean)
    add("Secondary", "Fair pricing at the fund's expected return", secondary_fair_at_mu)
    add("Secondary", "Expected-path value against Monte Carlo", secondary_mc)
    add("Secondary", "Discount decomposition adds up", decomposition_adds_up)
    add("Venture", "Waterfall pays out the exit value", vc_conservation)
    add("Venture", "Conversion is an equilibrium", vc_equilibrium)
    add("Venture", "One preferred class: closed form", vc_closed_form)
    add("Venture", "No preferences: all shares equal", vc_common_limit)
    add("Venture", "Backsolve prices the latest round", vc_backsolve)
    add("Venture", "OPM integral against Monte Carlo", vc_monte_carlo)
    add("Nowcast", "Exact in the no-smoothing limit", nc_exact_limit)
    add("Nowcast", "Interval coverage", nc_coverage)
    add("Nowcast", "Parameters recovered", nc_recovery)
    add("Nowcast", "Smoother against filter", nc_smoother)
    add("Smoothing", "Geltner inverts partial adjustment", sm_geltner_exact)
    add("Smoothing", "GLM recovers planted weights", sm_glm_recovery)
    add("Smoothing", "Index identity without smoothing", sm_index_identity)
    add("Smoothing", "GLM re-smooths to the data", sm_glm_identity)
    add("SDF", "Kaplan-Schoar is the SDF with b = 1", gp_ks_special_case)
    add("SDF", "Log-normal SDF prices market and bond", gp_sdf_prices_market_and_bond)
    add("SDF", "Fair alpha against Monte Carlo", gp_fair_alpha_monte_carlo)
    add("SDF", "Cash-flow beta recovers a planted beta", gp_cashflow_beta_recovery)
    add("Allocation", "Liquid assets compound exactly without a programme", al_liquid_only_closed_form)
    add("Allocation", "Forced sales restore the liquidity floor", al_floor_restored)
    add("Allocation", "DP recovers Merton's share", al_merton_share)
    add("Allocation", "Mean-variance weights against brute force", al_mean_variance_brute_force)
    add("Hedge funds", "Lookback closed form, published example", hf_lookback_hull)
    add("Hedge funds", "Lookback straddle against Monte Carlo", hf_lookback_mc)
    add("Hedge funds", "2 and 20 with a high-water mark, closed form", hf_fee_closed_form)
    add("Hedge funds", "Clone recovers fixed weights", hf_clone_recovery)
    add("Twin", "Riskless endowment against the closed form", tw_closed_form)
    add("Twin", "Yale rule reaches its steady state", tw_yale_steady_state)
    add("Twin", "Real wealth accounting adds up", tw_sources_add_up)
    add("Twin", "Reports reproduce and detect edits", tw_reproducible)
    return pd.DataFrame([c.__dict__ for c in checks])


def to_markdown(results: pd.DataFrame) -> str:
    results = results.assign(**{c: results[c].astype(str).str.replace("|", "/") for c in ("reference", "result", "error")})
    lines = ["| Area | Check | Reference | Result | Error | Status |", "|---|---|---|---|---|---|"]
    for row in results.itertuples():
        lines.append(
            f"| {row.area} | {row.check} | {row.reference} | {row.result} | {row.error} | {'PASS' if row.passed else 'FAIL'} |"
        )
    return "\n".join(lines)
