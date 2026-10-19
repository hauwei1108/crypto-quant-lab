# paper/ — frozen Paper Trading strategy (human-only)

This directory holds the **single** strategy version that is allowed to run in
Dry-run Paper Trading on EC2 (`/opt/freqtrade`, the FreqUI bot).

- AI agents must not edit anything here (`.claude/settings.json` denies it, CI
  `paper-guard` blocks PRs touching `paper/` without the `paper-promotion-approved`
  label, and `check_safety.py` verifies the file hash against `PAPER_LOCK.json`).
- Research runs never read or write this directory, and never touch `/opt/freqtrade`.

## Promotion procedure (manual, human)

1. Candidate has a **PASS** pipeline run (`research/runs/<id>`).
2. One holdout check: `python3 scripts/research.py backtest <S> --split holdout --params research/runs/<id>/params.json --confirm-holdout`, logged in `research/MEMORY.md`.
3. Human copies `user_data/strategies/<S>.py` → `paper/strategies/<S>.py` and the params file → `paper/strategies/<S>.json`, updates `PAPER_LOCK.json` (strategy, version, sha256 of the `.py`, source_run_id, holdout_run_id, approved_by/at), opens a PR, adds label `paper-promotion-approved`, merges.
4. Human deploys to `/opt/freqtrade/user_data/strategies/` on EC2 and restarts **only** the Freqtrade compose project there, keeping `dry_run: true`. (Manual for now; see `deploy/README.md`.)
