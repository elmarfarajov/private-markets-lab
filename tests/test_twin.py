"""The endowment twin: spending rules, liquidity, accounting, reproducible reports, the CLI and the dashboard."""

from __future__ import annotations

import json

import numpy as np
import pytest

from pmlab import twin as T
from pmlab.cli import main

CALM = T.Economy(vol=0.0, bond_vol=0.0, hedge_vol=0.0, inflation_vol=0.0)


def test_spending_rules_in_a_riskless_economy():
    real = T.simulate(T.Policy(pe_target=0.0, rule="real"), CALM, years=10, scenarios=2)
    assert np.allclose(real.real_spending, real.real_spending[:, :1], rtol=1e-12)
    pct = T.simulate(T.Policy(pe_target=0.0, rule="percent"), CALM, years=10, scenarios=2)
    yale0 = T.simulate(T.Policy(pe_target=0.0, rule="yale", weight=0.0), CALM, years=10, scenarios=2)
    assert np.allclose(pct.spending, yale0.spending)
    w0 = np.r_[1.0, pct.wealth[0, 3::4][:-1]]
    assert np.allclose(pct.spending[0], 0.05 * w0)
    smooth = T.simulate(T.Policy(pe_target=0.0, rule="smoothed"), CALM, years=10, scenarios=2)
    assert smooth.spending[0, 0] == pytest.approx(0.05)
    assert smooth.spending[0, 5] == pytest.approx(0.05 * np.mean(smooth.wealth[0, 8:20]), rel=1e-12)


def test_the_liquidity_floor_is_restored_by_secondary_sales():
    t = T.simulate(T.Policy(pe_target=0.5, rule="real"), years=20, scenarios=200, seed=2, shock=T.Shock(crash=(40, -0.4)))
    hit = t.sold > 0
    assert hit.any()
    floor_ok = t.liquid[hit] >= 0.05 * t.wealth[hit] - 1e-9
    emptied = t.nav_reported[hit] < 1e-9
    assert np.all(floor_ok | emptied)
    assert np.all(t.sale_cost[hit] >= 0.05 * t.sold[hit] - 1e-12)


def test_real_wealth_sources_add_up_exactly():
    t = T.simulate(scenarios=100, seed=3, shock=T.Shock(inflation=(10, 8, 0.1)))
    s = T.sources(t)
    parts = sum(v for k, v in s.items() if k != "total")
    assert np.max(np.abs(parts - s["total"])) < 1e-11


def test_summary_is_sane_and_inputs_are_checked():
    m = T.summary(T.simulate(scenarios=200, seed=1))
    assert set(m) == set(T.LABELS)
    assert 0 <= m["p_below_start"] <= 1 and 0.15 < m["pe_share"] < 0.35
    with pytest.raises(ValueError):
        T.simulate(T.Policy(equity=0.9), scenarios=2)
    with pytest.raises(ValueError):
        T.simulate(T.Policy(rule="tontine"), scenarios=2)


def test_a_manifest_reproduces_and_catches_edits():
    rec = T.manifest(scenarios=100, seed=9, shock=T.Shock(crash=(8, -0.2)))
    p, e, s = T.from_inputs(json.loads(json.dumps(rec["inputs"])))
    assert p == T.Policy() and e == T.Economy() and s.crash == (8, -0.2)
    ok, diff = T.check(json.loads(json.dumps(rec)))
    assert ok and not diff
    forged = dict(rec, metrics=dict(rec["metrics"], p_halved=0.0))
    assert not T.check(forged)[0]
    assert "Digest" in T.to_markdown(rec)


def test_cli_twin_writes_and_checks_a_report(tmp_path, capsys):
    cfg = tmp_path / "policy.json"
    cfg.write_text(json.dumps({"rule": "smoothed", "rate": 0.04, "name": "trial"}), encoding="utf-8")
    out = tmp_path / "rep"
    main(["twin", "--config", str(cfg), "--scenarios", "80", "--years", "12", "--out", str(out)])
    assert (out / "report.md").read_text(encoding="utf-8").startswith("# Endowment twin report: trial")
    main(["twin", "--check", str(out / "manifest.json")])
    assert "reproduced" in capsys.readouterr().out
    rec = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    rec["inputs"]["seed"] = 1
    (out / "manifest.json").write_text(json.dumps(rec), encoding="utf-8")
    with pytest.raises(SystemExit):
        main(["twin", "--check", str(out / "manifest.json")])


def test_the_dashboard_covers_every_day(tmp_path):
    from pmlab import dashboard

    docs = tmp_path / "docs"
    (docs / "reports" / "base").mkdir(parents=True)
    (docs / "VALIDATION.md").write_text(
        "| Area | Check | Reference | Result | Error | Status |\n|---|---|---|---|---|---|\n| Twin | a | b | c | d | PASS |\n| IRR | a | b | c | d | FAIL |\n",
        encoding="utf-8",
    )
    (docs / "reports" / "base" / "manifest.json").write_text(json.dumps(T.manifest(scenarios=50, years=12)), encoding="utf-8")
    page = dashboard.build(docs)
    assert "1 of 2 validation checks pass" in page
    assert all(f"| {d} |" in page for d in range(1, 11))
    assert "The endowment twin, base policy" in page and "tw-twin.png" in page
