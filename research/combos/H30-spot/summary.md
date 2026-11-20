# H30-spot

- **Verdict:** FAIL
- **Members (equal weight, daily rebalance):**
  - `20261020-074142_TsMomentumV3` (TsMomentumV3, original verdict FAIL)
  - `20261020-074339_TurtleRegimeV2` (TurtleRegimeV2, original verdict FAIL)

## Stages

| Stage | Trades | Profit | PF | Max DD | Daily Sharpe |
|---|---|---|---|---|---|
| is | 1242 | 304.44% | 2.080 | 20.88% | 2.951 |
| oos | 701 | 80.32% | 1.987 | 16.22% | 2.057 |
| oos_stress | 701 | 76.60% | 1.929 | 16.73% | 1.991 |

## Gates

| Gate | Value | Rule | Result |
|---|---|---|---|
| oos_min_trades | 701 | >= 30 | PASS |
| oos_profit_total | 0.8031906753698947 | > 0.0 | PASS |
| oos_profit_factor | 1.9874274274273898 | >= 1.1 | PASS |
| oos_max_drawdown_account | 0.16221700133774886 | <= 0.25 | PASS |
| oos_stress_fee_profit_total | 0.7659500513870736 | > 0.0 | PASS |
| oos_bootstrap_daily_mean_ci_lower | -2.8620485435703025e-05 | > 0.0 | FAIL |
| oos_to_is_daily_sharpe_ratio | 0.6971901420860791 | >= 0.3 | PASS |

OOS daily mean 95% CI (block bootstrap): [-2.8620485435703025e-05, 0.0019387675143874652]

CI lower bound, mean block 1 days: 0.0003235936755282169
CI lower bound, mean block 5 days: 7.696100950947796e-05
CI lower bound, mean block 20 days: -0.00015312726204764026

## OOS daily return correlation

- 20261020-074142_TsMomentumV3~20261020-074339_TurtleRegimeV2: 0.001
