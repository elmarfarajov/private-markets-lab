# 21. The twin reuses the engines, and its reports carry their inputs and a digest

- **Status:** Accepted
- **Date:** 2026-11-29

## Context

Day 10 joins the engines into one endowment simulated over 30 years and turns the lab into a tool
whose answers others can check. An answer that cannot be reproduced cannot be audited. A
simulation has many inputs (policy, economy, fund model, shock, seed, scenario count), and any of
them can drift silently between a run and its write-up.

## Decision

- **Reuse, not re-implement.** The twin builds each vintage with the Day 3 fund model on the
  scenario's own market shocks, uses Day 8's secondary discount and pacing form, and gives the
  hedge-fund sleeve the beta and fee drag found on Day 9. It adds what an endowment needs on top:
  inflation, real measures and spending rules.
- **Real terms.** Every measure is real, because an endowment's promise is real (Tobin).
- **Reports.** `pmlab twin` writes `report.md` and `manifest.json`. The manifest holds every
  input, the measures rounded to ten significant digits, the library versions, and a SHA-256
  digest of inputs and measures. `pmlab twin --check` rebuilds the objects from the manifest,
  re-runs the simulation and compares digests.
- **CI.** CI checks the committed base report on Linux, although it was written on Windows.
- **Dashboard.** `docs/DASHBOARD.md` is generated from the validation report, the chart registry
  and the manifest, so it cannot disagree with them.

## Consequences

- The twin inherits the engines' assumptions, notably the private equity premium of the Day 3
  model. Conclusions about levels are conditional on them, and the note says so.
- A digest pins one seed. Seed-to-seed variation is measured separately (1.4 points of median real
  wealth at 2,000 scenarios) and sets the smallest difference worth reporting.
- A future numpy may change results in the last digits. `--check` will then fail loudly rather
  than silently.
