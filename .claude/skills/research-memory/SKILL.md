---
name: research-memory
description: Read and update crypto-quant-lab research memory (research/MEMORY.md, research/FAILED_STRATEGIES.md, research/RUNS.md). Use at the start of any research task, after every run, and whenever recording a decision, failure analysis, or holdout use.
---

# Research memory

Three files, three purposes:

| File | Written by | Content |
|---|---|---|
| `research/RUNS.md` | `research.py` only (`index`) | one row per run; never hand-edit |
| `research/FAILED_STRATEGIES.md` | `research.py` appends; you fill **Analysis** | every FAIL with failed gates + why |
| `research/MEMORY.md` | you, via commit | durable knowledge: facts, hypotheses, decisions, holdout log |

## Rules of evidence

- A **fact** in MEMORY.md must cite at least one `run_id` with verdict PASS or FAIL from real data. No run_id → it is a hypothesis, not a fact.
- Synthetic-data CI results never become facts.
- NOT VERIFIED runs (crash, missing data, single backtest) prove nothing; list them only to explain gaps.
- Write negative results as plainly as positive ones ("EMA crossover V1 does not survive 0.2% fees in OOS 2023-07→2025-07, run X").

## Updating after a run

1. `python3 scripts/research.py index` (pipeline already does this).
2. FAIL → in `FAILED_STRATEGIES.md` replace `_pending_` with: root cause (too few trades / fee-sensitive / overfit IS→OOS / regime-dependent / drawdown), and a decision: `dead end` or `retry as V<n+1> because ...`.
3. MEMORY.md:
   - add/adjust **Established facts** (with run_ids),
   - move the hypothesis in **Hypothesis queue** to done/rejected,
   - add a **Decision log** line for any change to splits, gates, costs, pairs or timeframe,
   - add a **Holdout log** line whenever `--split holdout` is used (date, strategy, version, run_id, why).
4. Update the "Last updated" date at the top.

## Before proposing new work

Scan FAILED_STRATEGIES.md for the same idea family, check the hypothesis queue, and say explicitly which prior run_ids the new idea builds on or differs from.
