## Summary

<!-- What changed and why. -->

## Research impact

- Strategies added/changed (new version? never edit a version with recorded runs):
- Run records included (`research/runs/<run_id>`), with verdicts:
- MEMORY.md / FAILED_STRATEGIES.md updated: yes / no / n.a.

## Test results (PASS / FAIL / NOT VERIFIED)

| Check | Result | Evidence |
|---|---|---|
| `python scripts/check_safety.py` | | |
| `pytest` (synthetic data) | | |
| `ruff check .` | | |
| Real-data backtest on EC2 | | |

## Safety checklist

- [ ] All configs `dry_run: true`, spot or 1x isolated futures, no exchange keys
- [ ] No secrets / `.env` committed
- [ ] `paper/` untouched (or: human promotion PR with label `paper-promotion-approved`)
- [ ] No published ports except `127.0.0.1`
- [ ] Nothing touches `/opt/freqtrade` or AI Quant Lab
- [ ] Gates/splits unchanged (or justified in MEMORY.md decision log)
