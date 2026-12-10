# 逐日盯市重新打分

由 `python scripts/mtm_rescore.py` 產生，不要手改。事先登記：`research/proposals/2026-12-10-mtm-rescore.md`。

**這是資訊，不是判定。** 各 run 的 verdict、`validation_gates.json` 都沒有變。「舊」= 損益記在平倉日（現行量尺）；「盯市」= 持倉每天 00:00 UTC 用 Binance 封存站 1h K 線開盤價估值。
「盯市讀數」= 把日均 CI 下界、OOS/IS 日 Sharpe 比、最大回撤三關換成盯市值，其餘四關照 `run.json`。

| Run | 正式判定 | OOS 日 Sharpe 舊 → 盯市 | IS 日 Sharpe 舊 → 盯市 | OOS/IS 舊 → 盯市 | 日均 CI 下界 bp 舊 → 盯市 | OOS 最大回撤 紀錄 → 盯市 | OOS 有損益天數 舊 → 盯市 | 沒盯到的跨午夜交易 / 全部交易 | 盯市讀數 |
|---|---|---|---|---|---|---|---|---|---|
| 20261019-094754_EmaTrendV1 | FAIL | 0.26 → 0.26 | 1.30 → 1.34 | 0.20 → 0.19 | -7.97 → -8.14 | 26.4% → 27.4% | 191 → 413 | 0 / 683 | FAIL（oos_profit_factor；oos_stress_fee_profit_total；oos_max_drawdown_account；oos_bootstrap_daily_mean_ci_lower；oos_to_is_daily_sharpe_ratio） |
| 20261019-122649_TurtleRegimeV1 | FAIL | 0.85 → 1.03 | 1.26 → 1.62 | 0.67 → 0.64 | -4.47 → -4.76 | 23.6% → 33.3% | 23 → 383 | 0 / 63 | FAIL（oos_min_trades；oos_max_drawdown_account；oos_bootstrap_daily_mean_ci_lower） |
| 20261019-122817_TrendPullbackV1 | FAIL | 0.26 → 0.26 | 0.20 → 0.21 | 1.29 → 1.24 | -5.79 → -5.35 | 26.4% → 28.3% | 35 → 224 | 0 / 97 | FAIL（oos_profit_factor；oos_max_drawdown_account；oos_bootstrap_daily_mean_ci_lower） |
| 20261019-123036_TsMomentumV1 | FAIL | 0.94 → 1.03 | 1.34 → 1.62 | 0.70 → 0.64 | -5.52 → -4.65 | 22.9% → 32.1% | 69 → 478 | 0 / 235 | FAIL（oos_max_drawdown_account；oos_bootstrap_daily_mean_ci_lower） |
| 20261019-125154_TsMomentumV2 | FAIL | 1.19 → 1.25 | 1.26 → 1.62 | 0.94 → 0.77 | -1.89 → -2.35 | 18.5% → 29.2% | 27 → 472 | 0 / 79 | FAIL（oos_min_trades；oos_max_drawdown_account；oos_bootstrap_daily_mean_ci_lower） |
| 20261019-130205_TsMomentumV2 | FAIL | 1.12 → 1.31 | 1.65 → 1.77 | 0.68 → 0.74 | -3.35 → -2.95 | 18.0% → 25.6% | 32 → 428 | 0 / 108 | FAIL（oos_max_drawdown_account；oos_bootstrap_daily_mean_ci_lower） |
| 20261019-132931_TsMomentumV2 | FAIL | 1.04 → 0.96 | 1.58 → 1.65 | 0.66 → 0.58 | -4.40 → -7.36 | 24.9% → 40.0% | 88 → 611 | 0 / 285 | FAIL（oos_max_drawdown_account；oos_bootstrap_daily_mean_ci_lower） |
| 20261019-134013_TurtleRegimeV1 | FAIL | 1.05 → 1.19 | 1.66 → 1.61 | 0.63 → 0.74 | -2.25 → -4.21 | 21.6% → 35.0% | 49 → 495 | 0 / 188 | FAIL（oos_max_drawdown_account；oos_bootstrap_daily_mean_ci_lower） |
| 20261019-135640_CsMomentumV1 | FAIL | 0.99 → 1.04 | 1.63 → 1.72 | 0.61 → 0.60 | -3.89 → -5.08 | 18.2% → 29.6% | 111 → 483 | 0 / 406 | FAIL（oos_max_drawdown_account；oos_bootstrap_daily_mean_ci_lower） |
| 20261019-140255_BollingerMeanReversionV1 | FAIL | -0.43 → -0.49 | -1.28 → -1.20 | n/a → n/a | -10.39 → -10.46 | 42.5% → 39.7% | 274 → 371 | 0 / 2540 | FAIL（oos_profit_total；oos_profit_factor；oos_stress_fee_profit_total；oos_max_drawdown_account；oos_bootstrap_daily_mean_ci_lower；oos_to_is_daily_sharpe_ratio） |
| 20261019-141343_DonchianBreakoutV1 | FAIL | 0.69 → 0.67 | 0.91 → 0.83 | 0.76 → 0.81 | -6.25 → -6.33 | 21.4% → 24.6% | 311 → 574 | 0 / 1865 | FAIL（oos_bootstrap_daily_mean_ci_lower） |
| 20261020-020907_DonchianBreakoutV2 | FAIL | 0.92 → 1.00 | 1.06 → 0.81 | 0.87 → 1.24 | -3.12 → -3.21 | 9.7% → 13.3% | 286 → 555 | 0 / 1475 | FAIL（oos_bootstrap_daily_mean_ci_lower） |
| 20261020-063532_TurtleRegimeV2 | FAIL | 1.10 → 1.31 | 1.72 → 1.55 | 0.64 → 0.85 | -1.33 → -3.13 | 20.3% → 33.2% | 49 → 495 | 0 / 188 | FAIL（oos_max_drawdown_account；oos_bootstrap_daily_mean_ci_lower） |
| 20261020-063657_TurtleRegimeV3 | FAIL | 1.12 → 1.34 | 1.73 → 1.57 | 0.65 → 0.85 | -1.02 → -2.96 | 21.4% → 34.1% | 46 → 466 | 0 / 170 | FAIL（oos_max_drawdown_account；oos_bootstrap_daily_mean_ci_lower） |
| 20261020-063915_TsMomentumV3 | FAIL | 1.21 → 1.18 | 1.64 → 1.60 | 0.74 → 0.74 | -2.43 → -4.96 | 16.2% → 32.0% | 88 → 611 | 0 / 285 | FAIL（oos_max_drawdown_account；oos_bootstrap_daily_mean_ci_lower） |
| 20261020-070520_TsMomentumLsV1 | FAIL | 0.66 → 0.65 | 1.27 → 1.21 | 0.52 → 0.54 | -7.83 → -10.34 | 29.9% → 37.6% | 171 → 732 | 4 / 610 | FAIL（oos_max_drawdown_account；oos_bootstrap_daily_mean_ci_lower） |
| 20261020-074142_TsMomentumV3 | FAIL | 1.61 → 0.99 | 2.45 → 1.42 | 0.66 → 0.69 | -1.94 → -6.69 | 17.4% → 38.2% | 208 → 706 | 1 / 1180 | FAIL（oos_max_drawdown_account；oos_bootstrap_daily_mean_ci_lower） |
| 20261020-074339_TurtleRegimeV2 | FAIL | 1.32 → 1.00 | 1.92 → 1.22 | 0.69 → 0.82 | -1.33 → -5.97 | 15.2% → 29.9% | 117 → 700 | 0 / 763 | FAIL（oos_max_drawdown_account；oos_bootstrap_daily_mean_ci_lower） |
| 20261020-081355_CsMomentumLsV1 | FAIL | 0.02 → -0.01 | 0.27 → 0.27 | 0.07 → -0.02 | -10.39 → -9.19 | 31.8% → 28.5% | 447 → 732 | 5 / 1814 | FAIL（oos_profit_total；oos_profit_factor；oos_stress_fee_profit_total；oos_max_drawdown_account；oos_bootstrap_daily_mean_ci_lower；oos_to_is_daily_sharpe_ratio） |
| 20261020-094704_FundingCarryLsV1 | FAIL | 0.15 → 0.13 | 0.71 → 0.92 | 0.21 → 0.14 | -6.92 → -4.17 | 22.8% → 18.0% | 454 → 732 | 6 / 1930 | FAIL（oos_profit_factor；oos_stress_fee_profit_total；oos_bootstrap_daily_mean_ci_lower；oos_to_is_daily_sharpe_ratio） |
| 20261021-074918_VolumeCapitulationV1 | FAIL | 0.04 → 0.01 | -0.13 → -0.13 | n/a → n/a | -6.83 → -6.79 | 33.7% → 29.5% | 352 → 448 | 0 / 5759 | FAIL（oos_profit_total；oos_profit_factor；oos_stress_fee_profit_total；oos_max_drawdown_account；oos_bootstrap_daily_mean_ci_lower；oos_to_is_daily_sharpe_ratio） |
| 20261021-081139_LowVolLsV1 | FAIL | 0.78 → 1.19 | 0.62 → 0.68 | 1.26 → 1.76 | -2.64 → +0.72 | 18.7% → 8.8% | 180 → 732 | 6 / 660 | PASS |
| 20261021-124426_FundingSqueezeV1 | FAIL | 0.57 → 0.49 | -0.93 → -0.44 | n/a → n/a | -9.14 → -7.97 | 39.6% → 42.2% | 180 → 707 | 4 / 1375 | FAIL（oos_max_drawdown_account；oos_bootstrap_daily_mean_ci_lower；oos_to_is_daily_sharpe_ratio） |
| 20261021-124752_BtcLeadLagV1 | FAIL | 0.30 → 0.29 | 0.36 → 0.35 | 0.83 → 0.82 | -1.04 → -1.05 | 4.2% → 4.2% | 129 → 148 | 0 / 4154 | FAIL（oos_stress_fee_profit_total；oos_bootstrap_daily_mean_ci_lower） |
| 20261021-134722_CsReversalLsV1 | FAIL | 0.30 → 0.32 | -0.61 → -0.86 | n/a → n/a | -5.61 → -4.69 | 19.2% → 17.9% | 681 → 732 | 7 / 4630 | FAIL（oos_profit_factor；oos_stress_fee_profit_total；oos_bootstrap_daily_mean_ci_lower；oos_to_is_daily_sharpe_ratio） |
| 20261021-135032_IdioJumpFadeV1 | FAIL | 0.95 → 0.90 | -0.18 → -0.19 | n/a → n/a | -0.09 → -0.08 | 6.5% → 6.8% | 204 → 227 | 0 / 2046 | FAIL（oos_bootstrap_daily_mean_ci_lower；oos_to_is_daily_sharpe_ratio） |
| 20261021-174409_TimeOfDayV1 | FAIL | -0.75 → -0.73 | -0.26 → -0.23 | n/a → n/a | -28.42 → -28.61 | 67.7% → 68.2% | 731 → 732 | 0 / 48144 | FAIL（oos_profit_total；oos_profit_factor；oos_stress_fee_profit_total；oos_max_drawdown_account；oos_bootstrap_daily_mean_ci_lower；oos_to_is_daily_sharpe_ratio） |
| 20261021-194910_TurnOfMonthV1 | FAIL | -0.50 → -0.58 | 1.20 → 1.28 | -0.42 → -0.45 | -15.71 → -15.56 | 45.2% → 46.3% | 39 → 117 | 0 / 1584 | FAIL（oos_profit_total；oos_profit_factor；oos_stress_fee_profit_total；oos_max_drawdown_account；oos_bootstrap_daily_mean_ci_lower；oos_to_is_daily_sharpe_ratio） |
| 20261021-234731_FreqaiReturnV1 | FAIL | -0.66 → -0.70 | -0.53 → -0.52 | n/a → n/a | -19.07 → -19.28 | 59.2% → 56.9% | 727 → 730 | 5 / 38372 | FAIL（oos_profit_total；oos_profit_factor；oos_stress_fee_profit_total；oos_max_drawdown_account；oos_bootstrap_daily_mean_ci_lower；oos_to_is_daily_sharpe_ratio） |
| 20261022-050724_BreadthThrustV1 | FAIL | 0.59 → 0.81 | 0.94 → 1.07 | 0.63 → 0.76 | -8.82 → -7.25 | 22.7% → 29.3% | 32 → 242 | 0 / 1875 | FAIL（oos_max_drawdown_account；oos_bootstrap_daily_mean_ci_lower） |
| 20261022-052841_VolTimingV1 | FAIL | -0.45 → -0.40 | 0.38 → 0.41 | -1.19 → -0.97 | -18.49 → -18.34 | 52.2% → 52.3% | 59 → 403 | 0 / 2948 | FAIL（oos_profit_total；oos_profit_factor；oos_stress_fee_profit_total；oos_max_drawdown_account；oos_bootstrap_daily_mean_ci_lower；oos_to_is_daily_sharpe_ratio） |
| 20261022-070442_QuickRevertV1 | FAIL | -0.64 → -0.58 | 0.24 → 0.23 | -2.61 → -2.48 | -7.34 → -7.33 | 30.5% → 30.9% | 443 → 631 | 0 / 5743 | FAIL（oos_profit_total；oos_profit_factor；oos_stress_fee_profit_total；oos_max_drawdown_account；oos_bootstrap_daily_mean_ci_lower；oos_to_is_daily_sharpe_ratio） |
| 20261104-092205_TsMomentumEqV1 | FAIL | 0.37 → 0.27 | 1.98 → 1.25 | 0.19 → 0.21 | -4.33 → -6.55 | 19.3% → 30.1% | 124 → 611 | 1 / 791 | FAIL（oos_max_drawdown_account；oos_bootstrap_daily_mean_ci_lower；oos_to_is_daily_sharpe_ratio） |
| 20261104-092645_TsMomentumMlV1 | FAIL | 1.18 → 0.69 | 2.10 → 1.28 | 0.56 → 0.54 | -1.94 → -4.50 | 9.4% → 21.6% | 154 → 674 | 1 / 781 | FAIL（oos_bootstrap_daily_mean_ci_lower） |
| 20261104-123316_WickReboundV1 | FAIL | 0.39 → 0.50 | 0.61 → 1.17 | 0.65 → 0.43 | -7.27 → -15.88 | 30.0% → 59.6% | 20 → 732 | 0 / 215 | FAIL（oos_max_drawdown_account；oos_bootstrap_daily_mean_ci_lower） |
| 20261105-012841_WickReboundV2 | FAIL | 0.91 → 0.83 | -0.36 → -0.39 | n/a → n/a | -0.74 → -0.68 | 15.9% → 7.8% | 200 → 281 | 0 / 3918 | FAIL（oos_bootstrap_daily_mean_ci_lower；oos_to_is_daily_sharpe_ratio） |

「沒盯到的跨午夜交易」= 持倉跨過至少一個 00:00 UTC、卻因為找不到進場價或某個午夜的價格而退回平倉日記帳的筆數（IS 加 OOS）。同一根 K 線內開倉又平倉的交易沒有午夜可盯，兩種記法相同，不計入。

盯市日均 CI 下界對區塊長度的敏感度（bp/天，2,000 次）：

| Run | 區塊 1 天 | 5 天 | 10 天（判讀用） | 20 天 |
|---|---|---|---|---|
| 20261019-094754_EmaTrendV1 | -8.01 | -8.58 | -8.14 | -7.67 |
| 20261019-122649_TurtleRegimeV1 | -2.81 | -4.87 | -4.76 | -4.54 |
| 20261019-122817_TrendPullbackV1 | -5.74 | -5.34 | -5.35 | -5.54 |
| 20261019-123036_TsMomentumV1 | -2.88 | -4.24 | -4.65 | -5.24 |
| 20261019-125154_TsMomentumV2 | -1.25 | -1.95 | -2.35 | -2.90 |
| 20261019-130205_TsMomentumV2 | -0.13 | -2.48 | -2.95 | -3.57 |
| 20261019-132931_TsMomentumV2 | -4.22 | -6.19 | -7.36 | -7.60 |
| 20261019-134013_TurtleRegimeV1 | -1.70 | -3.72 | -4.21 | -4.43 |
| 20261019-135640_CsMomentumV1 | -2.23 | -4.22 | -5.08 | -5.99 |
| 20261019-140255_BollingerMeanReversionV1 | -10.47 | -10.80 | -10.46 | -10.01 |
| 20261019-141343_DonchianBreakoutV1 | -5.54 | -5.92 | -6.33 | -5.92 |
| 20261020-020907_DonchianBreakoutV2 | -1.54 | -3.01 | -3.21 | -3.01 |
| 20261020-063532_TurtleRegimeV2 | -0.75 | -2.58 | -3.13 | -3.18 |
| 20261020-063657_TurtleRegimeV3 | -0.41 | -2.40 | -2.96 | -2.96 |
| 20261020-063915_TsMomentumV3 | -1.82 | -3.73 | -4.96 | -5.40 |
| 20261020-070520_TsMomentumLsV1 | -8.00 | -9.61 | -10.34 | -9.73 |
| 20261020-074142_TsMomentumV3 | -3.60 | -5.68 | -6.69 | -6.38 |
| 20261020-074339_TurtleRegimeV2 | -3.68 | -5.16 | -5.97 | -5.66 |
| 20261020-081355_CsMomentumLsV1 | -8.41 | -9.01 | -9.19 | -8.90 |
| 20261020-094704_FundingCarryLsV1 | -4.72 | -4.23 | -4.17 | -4.20 |
| 20261021-074918_VolumeCapitulationV1 | -6.33 | -6.98 | -6.79 | -6.17 |
| 20261021-081139_LowVolLsV1 | -0.20 | +0.15 | +0.72 | +1.25 |
| 20261021-124426_FundingSqueezeV1 | -9.85 | -7.58 | -7.97 | -7.29 |
| 20261021-124752_BtcLeadLagV1 | -1.12 | -0.94 | -1.05 | -1.10 |
| 20261021-134722_CsReversalLsV1 | -5.48 | -5.03 | -4.69 | -4.20 |
| 20261021-135032_IdioJumpFadeV1 | -0.92 | -0.27 | -0.08 | +0.19 |
| 20261021-174409_TimeOfDayV1 | -25.15 | -27.54 | -28.61 | -29.36 |
| 20261021-194910_TurnOfMonthV1 | -14.62 | -15.56 | -15.56 | -14.76 |
| 20261021-234731_FreqaiReturnV1 | -19.90 | -19.85 | -19.28 | -19.02 |
| 20261022-050724_BreadthThrustV1 | -4.95 | -6.78 | -7.25 | -7.10 |
| 20261022-052841_VolTimingV1 | -18.67 | -19.74 | -18.34 | -17.07 |
| 20261022-070442_QuickRevertV1 | -7.10 | -7.41 | -7.33 | -7.01 |
| 20261104-092205_TsMomentumEqV1 | -7.72 | -6.22 | -6.55 | -6.06 |
| 20261104-092645_TsMomentumMlV1 | -4.85 | -4.39 | -4.50 | -3.97 |
| 20261104-123316_WickReboundV1 | -13.63 | -15.88 | -15.88 | -16.02 |
| 20261105-012841_WickReboundV2 | -1.50 | -1.01 | -0.68 | -0.28 |

## 組合 H30（等權重、每天再平衡）

成員：`20261020-074142_TsMomentumV3`、`20261020-074339_TurtleRegimeV2`、`20261021-135032_IdioJumpFadeV1`

| 量尺 | OOS 報酬 | OOS 日 Sharpe | IS 日 Sharpe | OOS/IS | 日均 CI 下界 bp | OOS 最大回撤 | 讀數 |
|---|---|---|---|---|---|---|---|
| 舊 | 55.3% | 2.22 | 2.75 | 0.81 | +0.42 | 11.6% | PASS |
| 盯市 | 57.3% | 1.12 | 1.36 | 0.83 | -3.69 | 21.3% | FAIL（oos_bootstrap_daily_mean_ci_lower） |

盯市 CI 下界（bp/天）：區塊 1 天 -1.44、5 天 -2.85、20 天 -3.57。

| 成員對 | 日相關 舊 → 盯市 | 月相關 舊 → 盯市 |
|---|---|---|
| TsMomentumV3~TurtleRegimeV2 | 0.001 → 0.940 | 0.793 → 0.989 |
| TsMomentumV3~IdioJumpFadeV1 | -0.039 → -0.181 | -0.231 → 0.817 |
| TurtleRegimeV2~IdioJumpFadeV1 | 0.023 → -0.180 | -0.057 → 0.813 |

## 組合 H30-spot（等權重、每天再平衡）

成員：`20261020-074142_TsMomentumV3`、`20261020-074339_TurtleRegimeV2`

| 量尺 | OOS 報酬 | OOS 日 Sharpe | IS 日 Sharpe | OOS/IS | 日均 CI 下界 bp | OOS 最大回撤 | 讀數 |
|---|---|---|---|---|---|---|---|
| 舊 | 80.3% | 2.06 | 2.95 | 0.70 | -0.29 | 16.2% | FAIL（oos_bootstrap_daily_mean_ci_lower） |
| 盯市 | 77.5% | 1.01 | 1.35 | 0.75 | -6.07 | 33.6% | FAIL（oos_max_drawdown_account；oos_bootstrap_daily_mean_ci_lower） |

盯市 CI 下界（bp/天）：區塊 1 天 -3.22、5 天 -5.13、20 天 -6.02。

| 成員對 | 日相關 舊 → 盯市 | 月相關 舊 → 盯市 |
|---|---|---|
| TsMomentumV3~TurtleRegimeV2 | 0.001 → 0.940 | 0.793 → 0.989 |
