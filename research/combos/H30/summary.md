# H30

- **Verdict:** PASS
- **Members (equal weight, daily rebalance):**
  - `20261020-074142_TsMomentumV3` (TsMomentumV3, original verdict FAIL)
  - `20261020-074339_TurtleRegimeV2` (TurtleRegimeV2, original verdict FAIL)
  - `20261021-135032_IdioJumpFadeV1` (IdioJumpFadeV1, original verdict FAIL)

## Stages

| Stage | Trades | Profit | PF | Max DD | Daily Sharpe |
|---|---|---|---|---|---|
| is | 2799 | 149.97% | 1.722 | 12.15% | 2.749 |
| oos | 1190 | 55.29% | 1.684 | 11.61% | 2.221 |
| oos_stress | 1190 | 49.09% | 1.615 | 12.77% | 2.025 |

## Gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 1190 | >= 30 | PASS |
| oos_profit_total | 0.5529484644320539 | > 0.0 | PASS |
| oos_profit_factor | 1.6838898489413983 | >= 1.1 | PASS |
| oos_max_drawdown_account | 0.11614864664660962 | <= 0.25 | PASS |
| oos_stress_fee_profit_total | 0.49091828227794676 | > 0.0 | PASS |
| oos_bootstrap_daily_mean_ci_lower | 4.203847890606821e-05 | > 0.0 | PASS |
| oos_to_is_daily_sharpe_ratio | 0.807985006112558 | >= 0.3 | PASS |

OOS daily mean 95% CI (block bootstrap): [4.203847890606821e-05, 0.0013551162214151845]

CI lower bound, mean block 1 days: 0.0002659074811768426
CI lower bound, mean block 5 days: 8.735929717145188e-05
CI lower bound, mean block 20 days: -5.223738701317662e-05

## OOS daily return correlation

- 20261020-074142_TsMomentumV3~20261020-074339_TurtleRegimeV2: 0.001
- 20261020-074142_TsMomentumV3~20261021-135032_IdioJumpFadeV1: -0.039
- 20261020-074339_TurtleRegimeV2~20261021-135032_IdioJumpFadeV1: 0.023
