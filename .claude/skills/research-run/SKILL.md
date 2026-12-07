---
name: research-run
description: Run, plan, or interpret a crypto-quant-lab research run (data download, in-sample backtest, hyperopt, out-of-sample + fee-stress validation, gates, run record). Use whenever the user asks to backtest, optimize, validate, or evaluate a strategy, or to read research results.
---

# Research run

## 0. Where can this run?

| Environment | Real Binance data | What you can do |
|---|---|---|
| EC2 `/opt/crypto-quant-lab` (ap-east-2) | yes | everything below |
| Claude Code Cloud sandbox | **no** (blocked) | write code, run `pytest` (synthetic), read records |
| GitHub Actions | **no** (HTTP 451) | CI on synthetic data only |

If you are not on EC2, do **not** produce or estimate backtest numbers. Report the
real-data steps as **NOT VERIFIED** and give the exact commands for EC2.

## 1. Before running

1. Read `research/MEMORY.md` and `research/FAILED_STRATEGIES.md`. If this idea already failed, say so and stop unless the hypothesis is materially different.
2. Write a one-line falsifiable hypothesis (e.g. "EMA 12/48 cross with EMA200 filter has OOS PF >= 1.1 after 0.2% fees on BTC/ETH 1h").
3. `python3 scripts/check_safety.py` must print PASS (pipeline also runs it).
4. Confirm only one research container is running (shared 4 GiB host): `docker ps --filter label=com.docker.compose.project=cql-research`.

## 2. Commands (EC2, repo root)

```bash
python3 scripts/research.py download                       # first time / to append new candles
python3 scripts/research.py pipeline <Strategy> --hypothesis "<text>" --epochs 200
python3 scripts/research.py pipeline <Strategy> --no-hyperopt --hypothesis "<text>"   # defaults only
```

Pipeline stages (fixed periods from `research/splits.json`):

1. `is_default` – in-sample backtest with default parameters
2. hyperopt on in-sample (`SharpeHyperOptLossDaily`, spaces buy/sell, `--random-state 42`, `-j 1`)
3. `is_optimized` – in-sample with best params
4. `oos` – out-of-sample, base fee 0.1%/side
5. `oos_stress` – out-of-sample, stress fee 0.2%/side
6. gates from `research/validation_gates.json` → PASS / FAIL; any crash → NOT VERIFIED

Outputs: `research/runs/<run_id>/{run.json,summary.md,params.json}`, `research/RUNS.md`,
and for FAIL an entry in `research/FAILED_STRATEGIES.md`.
Raw result zips stay on EC2 in `user_data/backtest_results/<run_id>/` (sha256 in run.json).

## 3. After running

1. Read `summary.md`. Report the verdict exactly as recorded, with the failed gates.
2. For FAIL: fill in the `Analysis` line in `FAILED_STRATEGIES.md` (why, and whether the direction is dead or worth a V2). Use the `research-memory` skill.
3. For PASS: add a fact to `MEMORY.md` citing the run_id. PASS ≠ deploy. Promotion to paper needs a holdout check (`--split holdout --confirm-holdout`) and a human-authored PR to `paper/`.
4. Commit the run directory + memory updates to `main` (no pull request, CLAUDE.md rule 6). Never edit numbers in `run.json` by hand.

## Red flags to call out

- OOS trades < 30, or very few trades driving all profit (check `per_pair`, bootstrap CI).
- `is_optimized` far better than `is_default` while OOS is worse → overfitting.
- Profit vanishes under stress fee → edge is smaller than costs.
- OOS profit below `market_change` (buy & hold) — record it even if gates pass.
- Re-running hyperopt with many seeds/epochs until something passes is p-hacking; record each attempt.
