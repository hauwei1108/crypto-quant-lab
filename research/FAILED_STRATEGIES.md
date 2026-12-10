# Failed strategies

每個 FAIL 的 run 都會由 `scripts/research.py` 自動追加一筆（失敗 gate、資料期間、紀錄連結）。
人工 / AI 必須補上 **Analysis**：失敗的根本原因，以及結論是 `dead end` 還是 `retry as V<n+1> because ...`。
NOT VERIFIED（執行失敗、缺資料）不列在這裡，只出現在 `RUNS.md`。

## 20261019-094754_EmaTrendV1 — EmaTrendV1 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H1 baseline rerun: EMA fast/slow cross + EMA200 filter on BTC/ETH 1h, default params, OOS PF at least 1.1 at 0.2% per side
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261019-094754_EmaTrendV1/summary.md](runs/20261019-094754_EmaTrendV1/summary.md)
- Failed gates:
  - oos_profit_factor: 1.0448951700516178 not >= 1.1
  - oos_max_drawdown_account: 0.2637192031781697 not <= 0.25
  - oos_stress_fee_profit_total: -0.17136285718 not > 0.0
  - oos_bootstrap_mean_trade_ci_lower: -0.0038400900162521624 not > 0.0
  - oos_to_is_sharpe_ratio: 0.2038738187954526 not >= 0.3
- Analysis (why it failed, what to try or never retry):
  - **Root cause: fee-sensitive + weak edge even in IS.** OOS 262 trades (0.36/day), win rate 28.6%, PF 1.045 at 0.10%/side. Raising fees to 0.20%/side costs ≈ 262 × 0.2% ≈ 24 pp and turns +7.3% into −17.1% (PF 0.89). Bootstrap 95% CI of mean trade is [−0.38%, +0.66%], so the OOS edge is indistinguishable from zero.
  - IS was not convincing either: +351% vs market +863%, PF 1.30, p-value 0.14, max DD 32%. OOS/IS Sharpe ratio 0.20 shows the IS result mostly came from the 2020–2021 bull run.
  - Exits are almost all `exit_signal` (258/262 OOS); the 8% stoploss rarely triggers, so drawdown (26.4%) comes from many small cross-down losses during chop, not from single crashes.
  - Per pair OOS: ETH +7.3%, BTC −0.05% at base fee; both negative under stress.
  - **Decision: dead end** for EmaTrendV1 on 1h. Do not run hyperopt on V1 to rescue it: the default-parameter IS edge is not significant (p = 0.14), so tuning would mostly fit noise. A trend idea is only worth retrying as a new version that cuts trade count by ~3× or more (e.g. 4h timeframe, or a regime/ADX filter) so that fees are a small share of the average trade; that is a new hypothesis, not a fix of V1.

## 20261019-122649_TurtleRegimeV1 — TurtleRegimeV1 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H4 baseline: 4h close above prior 20-day high with close above 50-day EMA, exit on 10-day low, default params, OOS PF at least 1.1 at 0.2% per side
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261019-122649_TurtleRegimeV1/summary.md](runs/20261019-122649_TurtleRegimeV1/summary.md)
- Failed gates:
  - oos_min_trades: 24 not >= 30
  - oos_bootstrap_mean_trade_ci_lower: -0.012362834776051 not > 0.0
- Analysis (why it failed, what to try or never retry):
  - **Root cause: sample too small, not a disproven edge.** OOS 24 trades (12 per pair), so `oos_min_trades` fails by construction and the bootstrap CI of the mean trade is very wide ([−1.2%, +13.6%]). Point estimates are good: OOS +71.4% (PF 1.96, max DD 23.6%), stress fee only −3.9 pp (+67.5%), OOS/IS Sharpe 0.88, both pairs positive (BTC +45.7%, ETH +25.6%). Fees are no longer the problem (vs EmaTrendV1).
  - IS +842% ≈ buy-and-hold +848% with PF 2.67 on 39 trades; OOS +71% < buy-and-hold +141%. It mostly rides big trends and sits out chop.
  - **Decision: retry only with more independent samples, not by tuning.** Options: more pairs or a longer history (both change `splits.json`, need a human decision), or confirm on the holdout when proposing paper. Do not loosen `oos_min_trades`. Do not hyperopt V1 on IS just to raise trade count.

## 20261019-122817_TrendPullbackV1 — TrendPullbackV1 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H5 baseline: 4h RSI14 pullback below 35 inside uptrend (close and 25d SMA above 50d SMA), exit RSI above 65, default params, OOS PF at least 1.1 at 0.2% per side
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261019-122817_TrendPullbackV1/summary.md](runs/20261019-122817_TrendPullbackV1/summary.md)
- Failed gates:
  - oos_profit_factor: 1.0931146435648804 not >= 1.1
  - oos_max_drawdown_account: 0.26400975177030483 not <= 0.25
  - oos_bootstrap_mean_trade_ci_lower: -0.018728718800494745 not > 0.0
- Analysis (why it failed, what to try or never retry):
  - **Root cause: no edge even in-sample.** IS +7.3% vs buy-and-hold +848%, PF 1.04, max DD 37%, 25 of 58 IS exits were the −10% stoploss. Dips inside a 25d/50d SMA uptrend on 4h kept falling often enough to cancel the rebounds.
  - OOS PF 1.09, +6.3% (stress +2.3%) vs buy-and-hold +141%; BTC +8.6%, ETH −2.3%; bootstrap CI [−1.9%, +2.7%].
  - **Decision: dead end** for RSI-pullback mean reversion on BTC/ETH 4h with this filter. Do not hyperopt RSI thresholds (IS edge is ~0, tuning would fit noise).

## 20261019-123036_TsMomentumV1 — TsMomentumV1 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H6 baseline: 4h hold while 30-day return positive and close above 50d SMA, exit when momentum negative, default params, OOS PF at least 1.1 at 0.2% per side
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261019-123036_TsMomentumV1/summary.md](runs/20261019-123036_TsMomentumV1/summary.md)
- Failed gates:
  - oos_bootstrap_mean_trade_ci_lower: -0.003666048778793466 not > 0.0
- Analysis (why it failed, what to try or never retry):
  - **Closest to passing so far; fails only the bootstrap gate.** OOS 96 trades, +82.8% (PF 1.70, max DD 22.9%), stress fee +66.4% (PF 1.54), OOS/IS Sharpe 0.78, both pairs positive (BTC +42.9%, ETH +39.9%). Bootstrap 95% CI of the mean trade is [−0.37%, +4.46%]: lower bound just below 0.
  - Win rate is low (OOS 24%, IS 37%) with a few large winners. A fat-tailed trade distribution makes the mean-trade CI wide; many small losers come from whipsaws when the 30-day return hovers around 0 (exit as soon as it turns negative, re-enter as soon as it turns positive).
  - IS +1004% beat buy-and-hold (+848%); OOS +83% trailed it (+141%).
  - **Decision: retry as V2 because** the whipsaw mechanism is visible in IS too (139 trades, 37% win). A V2 with hysteresis (e.g. exit only below a negative momentum threshold or after the regime SMA breaks) is a new hypothesis. Caveat: V2 is designed after seeing this OOS result, so its OOS run is no longer a clean test; a V2 PASS would need holdout confirmation before any paper promotion.

## 20261019-125154_TsMomentumV2 — TsMomentumV2 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H7: 180-bar momentum with 3% hysteresis band cuts whipsaw trades and lifts mean trade so bootstrap CI lower bound is above 0 (OOS seen via V1; needs holdout)
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261019-125154_TsMomentumV2/summary.md](runs/20261019-125154_TsMomentumV2/summary.md)
- Failed gates:
  - oos_min_trades: 29 not >= 30
- Analysis (why it failed, what to try or never retry):
  - Missed only `oos_min_trades` by one trade (29 vs 30). Every other gate passed: OOS PF 2.43, +115.4%, +109.6% at 0.2%/side, max DD 18.5%, bootstrap mean-trade CI lower bound +0.1%, OOS/IS Sharpe 1.01.
  - The hysteresis worked as intended: OOS trades fell from 96 (V1) to 29, win rate rose from 24% to 41%, and the CI lower bound moved from -0.37% to just above 0. That is the H7 mechanism, but it also cut the sample below the gate.
  - IS +1055% vs buy-and-hold +848%, but IS max DD 33.3%. OOS +115% still trailed buy-and-hold (+141%) with a smaller drawdown.
  - Caveat: the CI lower bound is barely positive and the design was chosen after seeing V1's OOS, so this OOS is not a clean test.
  - **Decision:** do not shrink the bands to get one more OOS trade (that would be tuning on OOS). Next step is a hyperopt of the band and window parameters on IS only, then the same OOS check; any PASS still needs holdout before paper. Do not loosen `oos_min_trades`.

## 20261019-130205_TsMomentumV2 — TsMomentumV2 v1.0.0

- Verdict: FAIL (pipeline)
- Hypothesis: H7 hyperopt: IS-tuned mom_window and hysteresis bands keep OOS edge with 30+ trades and bootstrap CI lower bound above 0 (OOS not clean; needs holdout)
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261019-130205_TsMomentumV2/summary.md](runs/20261019-130205_TsMomentumV2/summary.md)
- Failed gates:
  - oos_bootstrap_mean_trade_ci_lower: -0.001596843861326263 not > 0.0
- Analysis (why it failed, what to try or never retry):
  - First hyperopt of the TsMomentum family (200 epochs, IS only, SharpeHyperOptLossDaily, random_state 42). It picked mom_window 65 (about 11 days, down from 180), entry_band 0.04, exit_band 0.04.
  - OOS now has 35 trades (passes `oos_min_trades`), PF 1.94, +110.5%, +103.5% at 0.2%/side, max DD 18.0%, OOS/IS Sharpe 0.81. It fails only the bootstrap gate: CI lower bound -0.16%, OOS win rate 37%.
  - The default-parameter run `20261019-125154_TsMomentumV2` had the mirror failure: CI lower bound +0.1% but only 29 trades. With two pairs and a two-year OOS, this family sits right at the edge of what the gates can resolve. The point estimates are good, but the mean trade cannot be separated from zero with 30-ish trades.
  - IS-optimized PF fell from 2.45 to 1.87 while IS profit rose, and IS max DD rose to 37.7%. The optimizer traded quality for more trades.
  - **Decision: do not run more hyperopts on V2** (different seeds, epochs or loss would be p-hacking toward a PASS). Getting a real answer needs more independent trades, for example more pairs, which changes the research setup and needs a human decision.

## 20261019-132931_TsMomentumV2 — TsMomentumV2 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H7 on 6 pairs: default-param TsMomentumV2 keeps OOS edge with enough trades for bootstrap CI lower bound above 0 (OOS not clean; needs holdout)
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261019-132931_TsMomentumV2/summary.md](runs/20261019-132931_TsMomentumV2/summary.md)
- Failed gates:
  - oos_bootstrap_mean_trade_ci_lower: -0.0019069711927279728 not > 0.0
- Analysis (why it failed, what to try or never retry):
  - First run on 6 pairs (BTC, ETH, BNB, XRP, ADA, LTC; max_open_trades 6). OOS has 111 trades, PF 1.62, +81.6%, +75.1% at 0.2%/side, max DD 24.9% (just under the 25% gate), OOS/IS Sharpe 0.77. It fails only the bootstrap gate: CI lower bound -0.19%, win rate 32%.
  - Tripling the sample did not tighten the CI above 0. The mean trade is small relative to its spread: many small losers and a few large winners. The alts are highly correlated with BTC, so the 111 trades are not independent and the effective sample is smaller than it looks.
  - OOS buy-and-hold of the same 6 pairs (equal weight) was +151.7%; the strategy made about half of that, with drawdown around 25%.
  - **Decision: stop the TsMomentum family.** Five OOS looks (V1, V2 default 2 pairs, V2 hyperopt, V2 default 6 pairs) all fail the same gate, and none beats buy-and-hold.

## 20261019-134013_TurtleRegimeV1 — TurtleRegimeV1 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H4 on 6 pairs: default-param TurtleRegimeV1 breakout gets 30+ OOS trades and keeps PF above 1.1 with bootstrap CI lower bound above 0
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261019-134013_TurtleRegimeV1/summary.md](runs/20261019-134013_TurtleRegimeV1/summary.md)
- Failed gates:
  - oos_bootstrap_mean_trade_ci_lower: -0.005165127047245759 not > 0.0
- Analysis (why it failed, what to try or never retry):
  - On 6 pairs the sample problem from `20261019-122649_TurtleRegimeV1` is gone: 71 OOS trades, PF 2.16, +103.0%, +98.6% at 0.2%/side, max DD 21.6%, OOS/IS Sharpe 0.68. It fails only the bootstrap gate: CI lower bound -0.52%, win rate 34%.
  - Same pattern as TsMomentum: a high PF from a few large breakout winners, but a per-trade distribution too skewed for the mean-trade CI to clear 0. OOS buy-and-hold (6 pairs, equal weight) was +151.7%.
  - **Decision: no hyperopt.** The failure is the distribution shape, not the parameters. Long-only 4h trend rules on these pairs so far behave like reduced-exposure beta: lower drawdown than holding, lower return, and no statistically separable per-trade edge.

## 20261019-135640_CsMomentumV1 — CsMomentumV1 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H8: holding the top 2 of 6 pairs by 30-day return while BTC is above its 50-day SMA gives OOS mean-trade bootstrap CI lower bound above 0 (needs holdout)
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261019-135640_CsMomentumV1/summary.md](runs/20261019-135640_CsMomentumV1/summary.md)
- Failed gates:
  - oos_bootstrap_mean_trade_ci_lower: -0.002422403302181424 not > 0.0
- Analysis (why it failed, what to try or never retry):
  - 193 OOS trades, PF 1.68, +60.9%, +51.2% at 0.2%/side, max DD 18.2%, OOS/IS Sharpe 0.77. Fails only the bootstrap gate: CI [-0.24%, +4.85%], win rate 29%.
  - The rotation lowered drawdown (IS 16.5%, OOS 18.2%) and had the best Sharpe so far (OOS 0.46), but its OOS return is well below 6-pair buy-and-hold (+151.7%). The per-trade distribution has the same shape as the trend strategies: about 7 in 10 trades lose, a few big winners carry the mean, and the CI is wide even with 193 trades.
  - This is the 4th distinct idea in a row (TsMomentum, Turtle, rotation) to pass every gate except the per-trade bootstrap, and none beats buy-and-hold. Long-only rules that hold coins in up-trends seem to capture part of the market move with less drawdown, not a separate edge.
  - **Decision: no hyperopt.** Next: run the untested 1h mean-reversion and breakout ideas (H2, H3), whose trade distribution should be different (higher win rate, smaller winners).

## 20261019-140255_BollingerMeanReversionV1 — BollingerMeanReversionV1 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H2: 1h close below lower Bollinger band with oversold RSI reverts to the middle band with positive expectancy after costs (6 pairs)
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261019-140255_BollingerMeanReversionV1/summary.md](runs/20261019-140255_BollingerMeanReversionV1/summary.md)
- Failed gates:
  - oos_profit_total: -0.21453707114000004 not > 0.0
  - oos_profit_factor: 0.8891427427009073 not >= 1.1
  - oos_max_drawdown_account: 0.4247927350161359 not <= 0.25
  - oos_stress_fee_profit_total: -0.41097058592 not > 0.0
  - oos_bootstrap_mean_trade_ci_lower: -0.0037538636842108283 not > 0.0
  - oos_to_is_sharpe_ratio: None not >= 0.3
- Analysis (why it failed, what to try or never retry):
  - Dead end. Losses in both periods: IS -75.8% (PF 0.70, max DD 78%) and OOS -21.5% (PF 0.89, max DD 42%), against buy-and-hold +747% / +152%. The win rate is 55-58%, but losers are larger than winners. On 1h, buying a close below the lower Bollinger band with RSI oversold in these trending markets mostly catches falling knives.
  - Frequency is high (872 OOS trades, about 1.2 per day), so costs matter: the stress fee takes the OOS result from -21.5% to -41.1%.
  - **Decision: never retry 1h Bollinger/RSI mean reversion on these pairs**, including with hyperopt. There is no IS edge to tune.

## 20261019-141343_DonchianBreakoutV1 — DonchianBreakoutV1 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H3: 1h close above prior N-candle high with volume expansion leads to follow-through that covers costs (6 pairs)
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261019-141343_DonchianBreakoutV1/summary.md](runs/20261019-141343_DonchianBreakoutV1/summary.md)
- Failed gates:
  - oos_bootstrap_mean_trade_ci_lower: -0.0018802766290210973 not > 0.0
- Analysis (why it failed, what to try or never retry):
  - Closest yet on frequency, still FAIL on the per-trade bootstrap only (CI lower -0.19%). OOS +37.5% (PF 1.18, max DD 21.4%, 666 trades, win rate 34%) against 6-pair buy-and-hold +151.7%; IS +146.6% with PF 1.11 and max DD 64%, so the edge is thin in both periods.
  - Same shape as the 4h trend family: about one winner in three, gains carried by a fat right tail, mean trade too small relative to its spread for the bootstrap to clear 0. Stress fee cuts OOS from +37.5% to +10.7%, so most of the edge is eaten by costs at 0.9 trades/day.
  - **Decision: do not tune this on OOS.** A hyperopt on IS is allowed but unlikely to fix the bootstrap gate given IS PF 1.11; lower priority than a new idea class.

## 20261020-020907_DonchianBreakoutV2 — DonchianBreakoutV2 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H9: Donchian 1h with vol-target sizing (50% annual target, no entry above 100% vol) lifts OOS risk-adjusted return and per-trade CI lower bound above 0 (6 pairs)
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261020-020907_DonchianBreakoutV2/summary.md](runs/20261020-020907_DonchianBreakoutV2/summary.md)
- Failed gates:
  - oos_bootstrap_mean_trade_ci_lower: -0.0018313359047128163 not > 0.0
- Analysis (why it failed, what to try or never retry):
  - As predicted, the per-trade bootstrap barely moved (CI lower −0.19% → −0.18%) because `profit_ratio` does not depend on stake; with the high-vol entry filter OOS has 87 fewer trades (579 vs 666), which did not shift the per-trade mean enough.
  - Sizing did what it is for: vs `20261019-141343_DonchianBreakoutV1`, OOS max DD 21.4% → 9.7%, Sharpe 0.62 → 0.80, profit +37.5% → +45.7%, PF 1.18 → 1.34 (PF uses absolute profit, so it is size-weighted), stress-fee profit +10.7% → +23.9%. IS improved too: max DD 64% → 30%, Sharpe 0.40 → 0.79. Still far below 6-pair buy-and-hold (+151.7%) and below the ~1.4 Sharpe a 2-year OOS needs.
  - **Decision: keep volatility sizing as a building block** (it roughly halves drawdown); do not tune the target or the filter on OOS. The per-trade gate can only move through which trades are taken, so the next step needs a different entry/exit edge, not sizing.

## 20261020-063532_TurtleRegimeV2 — TurtleRegimeV2 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H10: TurtleRegimeV1 + 50% vol-target sizing (4h) lifts OOS daily Sharpe so the daily-mean block bootstrap CI lower bound is above 0 at 0.2%/side
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261020-063532_TurtleRegimeV2/summary.md](runs/20261020-063532_TurtleRegimeV2/summary.md)
- Failed gates:
  - oos_bootstrap_daily_mean_ci_lower: -0.0001332113397878292 not > 0.0
- Analysis (why it failed, what to try or never retry):
  - Closest run so far: daily-mean CI lower −1.33 bp/day (V1 `20261019-134013_TurtleRegimeV1` −2.25), daily Sharpe 1.05 → 1.10, profit +103% → +111%, max DD 21.6% → 20.3%. Same 71 trades as V1. Still below 6-pair buy-and-hold (+151.7%).
  - Sizing barely bound: median OOS stake BTC 189 USDT vs alts 155–190 USDT (slot ≈ equity/6), so the 50% target rarely cut a position in 2023–25. Most of the change vs V1 is the total-equity slot, not volatility scaling (inferred).
  - Only 49 of 731 OOS days have a booked P&L and the 5 largest trades are 111% of total profit; CI lower by mean block 1/5/10/20 days: −0.44 / −0.78 / −1.33 / −2.03 bp. The test has about 50 effective observations, which is the binding limit.
  - **Decision: do not tune the vol target or windows on OOS.**

## 20261020-063657_TurtleRegimeV3 — TurtleRegimeV3 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H11: H10 plus new entries only while BTC closes above its 50-day SMA; daily-mean block bootstrap CI lower bound above 0 at 0.2%/side
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261020-063657_TurtleRegimeV3/summary.md](runs/20261020-063657_TurtleRegimeV3/summary.md)
- Failed gates:
  - oos_bootstrap_daily_mean_ci_lower: -0.00010178060846290638 not > 0.0
- Analysis (why it failed, what to try or never retry):
  - BTC filter removed 4 OOS trades (71 → 67) and 14 IS trades; CI lower −1.33 → −1.02 bp/day, daily Sharpe 1.10 → 1.12, max DD 20.3% → 21.4%. A marginal change, inside noise. Legacy per-trade gate passes (+0.1%) but it is not the verdict.
  - Matches the community finding that a market-regime filter does little for return; here it did not reduce drawdown either, because TurtleRegime already requires the pair above its own 50-day EMA.
  - 46 of 731 OOS days carry P&L; top 5 trades = 107% of profit. CI lower by block 1/5/10/20: −0.21 / −0.68 / −1.02 / −1.98 bp.
  - **Decision: stop the TurtleRegime line.** Four OOS tests (V1 ×2, V2, V3); further variants on the same window are p-hacking.

## 20261020-063915_TsMomentumV3 — TsMomentumV3 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H12: TsMomentumV2 + 50% vol-target sizing (4h); daily-mean block bootstrap CI lower bound above 0 at 0.2%/side
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261020-063915_TsMomentumV3/summary.md](runs/20261020-063915_TsMomentumV3/summary.md)
- Failed gates:
  - oos_bootstrap_daily_mean_ci_lower: -0.00024252944541244134 not > 0.0
- Analysis (why it failed, what to try or never retry):
  - Sizing helped more here than on TurtleRegime: vs `20261019-132931_TsMomentumV2` (6 pairs) daily Sharpe 1.04 → 1.22 (highest so far), profit +81.6% → +106.7%, max DD 24.9% → 16.2%, CI lower −4.40 → −2.43 bp/day. Same 111 trades.
  - Still FAIL on the daily CI. Only 88 of 732 days carry P&L and the top 5 trades are 112% of profit. CI lower by block 1/5/10/20: −0.00 / −1.74 / −2.43 / −3.68 bp, so the result depends on how much cross-day dependence is assumed.
  - **Decision: stop the TsMomentum line** (5 OOS tests). Vol sizing stays as a building block.

## 20261020-070520_TsMomentumLsV1 — TsMomentumLsV1 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H13: TsMomentumV3 long rule plus mirror short side on USDT-M perps 1x isolated; daily-mean block bootstrap CI lower bound above 0 at 0.15%/side plus funding
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261020-070520_TsMomentumLsV1/summary.md](runs/20261020-070520_TsMomentumLsV1/summary.md)
- Failed gates:
  - oos_max_drawdown_account: 0.298647576158109 not <= 0.25
  - oos_bootstrap_daily_mean_ci_lower: -0.00078319901611964 not > 0.0
- Analysis (why it failed, what to try or never retry):
  - The short side lost money out of sample. OOS long leg: 110 trades, +786 USDT (funding −150). Short leg: 134 trades, −360 USDT (funding +33), win rate 31%. In IS the short leg was only +514 USDT against +3,070 for the long leg, so it never carried much edge.
  - Combined OOS: +42.7%, PF 1.25, daily Sharpe 0.66 (TsMomentumV3 on spot: 1.22), daily CI lower −7.57 bp/day, max DD 29.9% (gate 25%). More P&L days (171 vs 88) but each one is worse on average.
  - Funding is material for longs: −1,182 USDT in IS, about 28% of the long leg's gross profit. Longs on perps pay for leverage demand in bull markets, which is a structural cost against spot.
  - **Decision: reject H13; do not tune the short rule on OOS.** Mirror-image trend shorts on these 6 coins lose in 2023–25 and are weak in IS too.

## 20261020-074142_TsMomentumV3 — TsMomentumV3 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H14: TsMomentumV3 unchanged on the 24-pair spot pool (one slot per pair); more independent entry/exit events lift the daily-mean CI lower bound above 0
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261020-074142_TsMomentumV3/summary.md](runs/20261020-074142_TsMomentumV3/summary.md)
- Failed gates:
  - oos_bootstrap_daily_mean_ci_lower: -0.00019364301556632762 not > 0.0
- Analysis (why it failed, what to try or never retry):
  - Closest run so far: daily-mean CI lower bound −1.94 bp/day (mean +8.66 bp/day), daily Sharpe 1.61 vs 1.22 on 6 pairs (`20261020-063915_TsMomentumV3`). First strategy to beat buy-and-hold of its pool (OOS +81.7% vs +50.7%). Legacy per-trade gates PASS. 427 OOS trades, 208 days with booked P&L (6 pairs: 88).
  - Block sensitivity of the lower bound (bp/day): block 1 +1.77, 5 −0.96, 10 −1.94, 20 −3.27. It passes only when days are treated as independent.
  - Why the extra coins did not fix it: the profit is clustered in time, not in pairs. 2024H1 +450 and 2024H2 +320 USDT; 2023H2 +47, 2025H1 +4. Top 10 of 427 trades = 91% of profit. The 18 new coins (+538) move with the 6 old ones (+279) in the same alt rallies, so they add events in the same weeks, and a 10-day block bootstrap sees a handful of episodes, not 427 trades.
  - **Decision: reject H14; do not tune on this OOS.** More long-only coins raise Sharpe but cannot add independent market episodes inside a fixed 2-year window.

## 20261020-074339_TurtleRegimeV2 — TurtleRegimeV2 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H15: TurtleRegimeV2 unchanged on the 24-pair spot pool; control for H14 to separate the pool effect from the signal family
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261020-074339_TurtleRegimeV2/summary.md](runs/20261020-074339_TurtleRegimeV2/summary.md)
- Failed gates:
  - oos_bootstrap_daily_mean_ci_lower: -0.0001334767474307494 not > 0.0
- Analysis (why it failed, what to try or never retry):
  - Daily-mean CI lower bound −1.33 bp/day, the same as on 6 pairs (`20261020-063532_TurtleRegimeV2`, −1.33); daily Sharpe 1.32 vs 1.10; 274 trades, 117 P&L days (6 pairs: 49). Block 1 +0.43, 5 −1.03, 20 −2.36 bp/day.
  - Same time clustering as H14: 2023H2 −54, 2024H1 +431, 2024H2 +354, 2025H1 −5 USDT; top 10 trades > 100% of profit.
  - **Decision: reject H15.** Confirms H14: the pool effect is real for Sharpe in both signal families but does not move the significance gate.

## 20261020-081355_CsMomentumLsV1 — CsMomentumLsV1 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H16: market-neutral cross-sectional momentum on 20 USDT-M perps, long top 4 / short bottom 4 by 30-day return, daily rebalance, 1x; spread PnL lifts the daily-mean CI lower bound above 0
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261020-081355_CsMomentumLsV1/summary.md](runs/20261020-081355_CsMomentumLsV1/summary.md)
- Failed gates:
  - oos_profit_total: -0.05093753831999999 not > 0.0
  - oos_profit_factor: 0.9767704582711977 not >= 1.1
  - oos_max_drawdown_account: 0.3182765850659281 not <= 0.25
  - oos_stress_fee_profit_total: -0.12639023754 not > 0.0
  - oos_bootstrap_daily_mean_ci_lower: -0.0010388955270350297 not > 0.0
  - oos_to_is_daily_sharpe_ratio: 0.07262075273992463 not >= 0.3
- Analysis (why it failed, what to try or never retry):
  - No edge in either sample. IS +13.5% over 3.5 years with 48% drawdown (daily Sharpe 0.27); OOS −5.1%, PF 0.98, daily mean +0.14 bp/day with a 95% CI of about −10 to +13 bp/day (10-day blocks). Fails 6 of 7 gates.
  - The short leg loses in both samples: IS −807 USDT (funding +297 received), OOS −277 (funding +56). The long leg earns IS +941 (funding −419) and OOS +226. The bottom-4 losers by 30-day return keep rebounding against the shorts, so there is no long-minus-short spread to harvest on these 20 coins.
  - By half-year the two legs move against each other (2021H1 long +963 / short −609; 2022H1 long −593 / short +212), i.e. the book still carries market direction through the long leg's beta, and the short leg cancels it rather than adding spread.
  - What did change as intended: P&L is spread over time (447 OOS days with booked P&L vs 208 for H14). Time clustering was the right diagnosis for H14, but removing it here also removed the return.
  - **Decision: reject H16; do not tune lookback, top_k or rebalance on this OOS.** Cross-sectional momentum is documented on broad universes of hundreds of coins; 20 large, old coins that all survived to 2026 do not show it at 30 days.

## 20261020-094704_FundingCarryLsV1 — FundingCarryLsV1 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H17 pre-registered: market-neutral funding carry on 20 USDT-M perps, short top-4 7d funding, long bottom-4, 1x; single run
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261020-094704_FundingCarryLsV1/summary.md](runs/20261020-094704_FundingCarryLsV1/summary.md)
- Failed gates:
  - oos_profit_factor: 1.0075575402795165 not >= 1.1
  - oos_stress_fee_profit_total: -0.09582475996999999 not > 0.0
  - oos_bootstrap_daily_mean_ci_lower: -0.0006915375190497482 not > 0.0
  - oos_to_is_daily_sharpe_ratio: 0.20842165421647552 not >= 0.3
- Analysis (why it failed, what to try or never retry):
  - Pre-registered single run (`research/proposals/2026-10-20-h17-funding-carry.md`). OOS +1.75%, PF 1.01, daily Sharpe 0.15 (IS 0.71), daily-mean CI [−6.92, +8.93] bp/day, −9.6% at stress costs. Fails 4 of 7 gates; passes trades (705), profit > 0 and max DD (22.8%).
  - Mechanism checks as registered: M1 OOS funding +119 USDT (supports), M2 IS funding +368 (supports), M3 OOS short-leg funding +87 (supports), M5 454 P&L days > 208 (supports). M4 not meaningful: total OOS profit is ~0 (top 10 trades +382 vs total +17.5).
  - The carry is real and about the size predicted: +1.6 bp/day OOS, +2.9 bp/day IS (registered estimate +1 to +5). It is eaten by price: the short leg (high-funding coins) loses on price in both samples (IS −515, OOS −165 USDT ex funding) — crowded coins kept rising more than the funding they paid. The book's price P&L dominates daily variance, as the pre-registration warned.
  - This is the "FAIL with M1–M3 supporting" row: funding spread exists on these 20 perps but is too small against price noise. **Decision: reject H17, stop this line; no other window, top_k, exit rank or median rule.** Same OOS, 20th test.

## 20261021-074918_VolumeCapitulationV1 — VolumeCapitulationV1 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H18 pre-registered, run once: 1h drop of 3 sigma on 3x median volume, buy, exit at 24h mean or 48h; OOS daily-mean CI lower above 0 at 0.2% per side
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261021-074918_VolumeCapitulationV1/summary.md](runs/20261021-074918_VolumeCapitulationV1/summary.md)
- Failed gates:
  - oos_profit_total: -0.027678719160000014 not > 0.0
  - oos_profit_factor: 0.9832705902069648 not >= 1.1
  - oos_max_drawdown_account: 0.33722313654828423 not <= 0.25
  - oos_stress_fee_profit_total: -0.18187690076000002 not > 0.0
  - oos_bootstrap_daily_mean_ci_lower: -0.0006834831762685695 not > 0.0
  - oos_to_is_daily_sharpe_ratio: None not >= 0.3
- Analysis (why it failed, what to try or never retry):
  - **Root cause: no edge in IS or OOS; knife-catching shape like H2.** IS 3,663 trades −24.3% (daily Sharpe −0.13, max DD 54%); OOS 2,096 trades −2.8%, PF 0.98, max DD 33.7%, daily Sharpe 0.04; −18.2% under 0.2%/side stress. Win rate 65%, but the average loss (−2.26 USDT) is about twice the average win (+1.19).
  - Trades that ended below −8% (mostly the −10% stop): IS 781 trades, −3,065 USDT; OOS 303 trades, −1,304 USDT. The rebounds pay, but the shocks that keep falling cost more.
  - Entries cluster on market-wide crash days (IS 2020-03-13: 76 entries, 2021-05-19: 64; OOS 2025-02-03: 47, 2024-08-05: 42), so the 24 pairs act as one bet on those days.
  - Mechanism checks from the pre-registration: M1 (IS Sharpe > 0) fails; M2/M3 moot.
  - **Decision: dead end** (pre-registered: no V2 on the same OOS). Short-term reversal after hourly shocks on these 24 spot pairs is now rejected twice (H2, H18), with and without a volume condition.

## 20261021-081139_LowVolLsV1 — LowVolLsV1 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H19 pre-registered, run once: 20 perps, daily long 4 lowest 30d vol, short 4 highest, risk-balanced 1x; OOS daily-mean CI lower above 0 at 0.15% per side
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261021-081139_LowVolLsV1/summary.md](runs/20261021-081139_LowVolLsV1/summary.md)
- Failed gates:
  - oos_bootstrap_daily_mean_ci_lower: -0.00026363645638778876 not > 0.0
- Analysis (why it failed, what to try or never retry):
  - **Root cause: significance only, and the profit is long-side beta, not the low-volatility anomaly.** 6 of 7 gates pass: OOS 234 trades +47.8%, PF 1.33, max DD 18.7%, +44.0% under 0.15%/side stress, daily Sharpe 0.78 (IS 0.62, ratio 1.26). Only the daily-mean CI lower bound fails (−2.6 bp/day, CI [−2.6, +17.7] bp/day).
  - Pre-registered M4 (sides) rejects the mechanism: OOS long 67 trades +483 USDT (funding −53), short 167 trades −4.5 USDT (funding +19); IS long +1,171 (funding −519), short −548. Shorting the most volatile coins earned nothing in OOS and lost in IS; the long book of the calmest coins (TRX alone +343 OOS) is a net-long market position.
  - M2 fails: OOS top 10 trades are 158% of total profit (IS 186%). M3 fails: 180 OOS days with realized P&L (H14 had 208).
  - The OOS edge over IS is consistent with the already-known 2023–25 BTC/large-cap outperformance that the pre-registration flagged as contamination.
  - **Decision: dead end** (pre-registered: PASS-without-mechanism would not count either; no V2 on the same OOS). The low-volatility short leg is the part that would make this market-neutral, and it does not work on this pool.

## 20261021-124426_FundingSqueezeV1 — FundingSqueezeV1 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H20 pre-registered, run once: perps, long when own 3-day funding below 0, short above 0.27%, exit near 0.09%, 1x; OOS daily-mean CI lower above 0 at 0.15% per side
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261021-124426_FundingSqueezeV1/summary.md](runs/20261021-124426_FundingSqueezeV1/summary.md)
- Failed gates:
  - oos_max_drawdown_account: 0.3963598027869934 not <= 0.25
  - oos_bootstrap_daily_mean_ci_lower: -0.0009143769073188056 not > 0.0
  - oos_to_is_daily_sharpe_ratio: None not >= 0.3
- Analysis (why it failed, what to try or never retry):
  - Pre-registered checks: M1 FAIL (IS daily Sharpe −0.93, IS −81% with 93% drawdown); M2 FAIL (top 10 OOS trades = 169% of OOS profit); M3 FAIL (IS short side −1250 USDT even after collecting +516 USDT funding; OOS short side +12 USDT, −7 under stress).
  - Shorting pairs with very high funding loses on price: crowded longs in 2020–21 kept running far longer than the funding they paid. Same lesson as H17's short leg, now on absolute levels instead of ranks.
  - The long side (own 3-day funding < 0) was positive in both periods (IS +437, OOS +250 USDT, 240 OOS trades), but OOS profit is concentrated in a few squeezes. Seen only after this run on the same OOS: any long-only follow-up must be pre-registered as a new hypothesis and would still need the holdout to mean anything.
  - **Decision: dead end** for the two-sided version; no V2 on the same OOS.

## 20261021-124752_BtcLeadLagV1 — BtcLeadLagV1 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H21 pre-registered, run once: spot 1h, buy alts lagging a BTC hour of +1.5% or more, exit on catch-up or 6h; OOS daily-mean CI lower above 0 at 0.2% per side
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261021-124752_BtcLeadLagV1/summary.md](runs/20261021-124752_BtcLeadLagV1/summary.md)
- Failed gates:
  - oos_stress_fee_profit_total: -0.04155697300999999 not > 0.0
  - oos_bootstrap_daily_mean_ci_lower: -0.00010420540276164334 not > 0.0
- Analysis (why it failed, what to try or never retry):
  - Pre-registered checks: M1 PASS (IS daily Sharpe 0.36, +11.5%); M2 FAIL (top 10 OOS trades = 150% of OOS profit; IS 81%); M3 FAIL (average gross trade 0.27% OOS, 0.29% IS, below the 0.4% needed).
  - The catch-up effect looks real and stable (gross ~0.27–0.29% per trade in both periods, ~51–53% win rate, 3392 IS / 762 OOS trades), but it is smaller than taker costs: at 0.1%/side it nets +2% OOS, at 0.2%/side it loses 4%.
  - Only lower costs (maker fills, fee discounts) could change this, and at stress costs it is negative; not something to tune on this OOS.
  - **Decision: dead end** at retail taker costs. Note for the future: the edge exists but is about 0.1% per trade too thin.

## 20261021-134722_CsReversalLsV1 — CsReversalLsV1 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H22 pre-registered, run once: perps 4h, daily long 4 worst and short 4 best 7-day returns, exit past rank 6, 1x; OOS daily-mean CI lower above 0 at 0.15% per side
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261021-134722_CsReversalLsV1/summary.md](runs/20261021-134722_CsReversalLsV1/summary.md)
- Failed gates:
  - oos_profit_factor: 1.0210082492324226 not >= 1.1
  - oos_stress_fee_profit_total: -0.17466580768 not > 0.0
  - oos_bootstrap_daily_mean_ci_lower: -0.0005605914155261317 not > 0.0
  - oos_to_is_daily_sharpe_ratio: None not >= 0.3
- Analysis (why it failed, what to try or never retry):
  - Pre-registered checks: M1 FAIL (IS −54.4%, daily Sharpe −0.61, max DD 61%); M2 FAIL (top 10 OOS trades = 352% of OOS profit); M3 FAIL (IS short side −670 USDT; OOS short side +10.5 at base cost, −124 under stress).
  - Long side (buy 7-day losers) was mildly positive in both periods (gross ~0.26% per trade, IS +126, OOS +81 USDT at base cost) but does not survive stress costs (OOS −51). Shorting 7-day winners lost heavily in 2020–21 when winners kept running.
  - Third time a short leg on this 20-perp pool fails (H16 momentum, H17 funding, H22 reversal; H19's short side also lost IS). Cross-sectional long-short on these coins is not market neutral in practice: the short side carries the bull-market squeeze risk.
  - **Decision: dead end**; no V2 on the same OOS.

## 20261021-135032_IdioJumpFadeV1 — IdioJumpFadeV1 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H23 pre-registered, run once: perps 1h, fade a coin 1h move of 4% or more while BTC moves 0.5% or less, exit at half retrace or 12h, 1x; OOS daily-mean CI lower above 0 at 0.15% per side
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261021-135032_IdioJumpFadeV1/summary.md](runs/20261021-135032_IdioJumpFadeV1/summary.md)
- Failed gates:
  - oos_bootstrap_daily_mean_ci_lower: -9.373961737166149e-06 not > 0.0
  - oos_to_is_daily_sharpe_ratio: None not >= 0.3
- Analysis (why it failed, what to try or never retry):
  - Closest run so far on OOS: 5 of 7 gates pass (489 trades, +13.2%, PF 1.15, max DD 6.5%, daily Sharpe 0.95, +4.5% under 0.15%/side stress), the daily-mean CI lower bound is −0.09 bp/day (essentially 0). But IS loses: −7.8%, daily Sharpe −0.18, so the OOS/IS gate fails automatically.
  - Pre-registered checks: M1 FAIL (IS daily Sharpe < 0); M2 FAIL (top 10 OOS trades = 79% of OOS profit); M3 PASS in OOS only (long +49, short +84 USDT; average gross 0.42% > 0.3%), but in IS both sides lost (long −56, short −22; gross 0.05%).
  - Trade count fell from 1,557 IS to 489 OOS: 4% coin-specific hours were common in 2020–22 and rarer after. The fade worked in the calmer 2023–25 market and not in the wilder one; nothing in the rule tells the two apart in advance.
  - OOS profit spread over many pairs (ONT +43, ZEC +32, QTUM +27 … NEO −58, TRX −28), so it is not one coin.
  - **Decision: FAIL, no V2 on this OOS** (pre-registered). The IS loss means the effect is not established; a regime-conditioned version would be fitted to this OOS. If revisited, only as a fresh pre-registration judged on data after 2026-10-01 (forward), never on this OOS.

## 20261021-174409_TimeOfDayV1 — TimeOfDayV1 v1.0.0

- Verdict: FAIL (pipeline)
- Hypothesis: H24 pre-registered, run once: spot 1h, hold all 24 pairs in one UTC window picked by IS hyperopt only; OOS daily-mean CI lower above 0 at 0.2% per side
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261021-174409_TimeOfDayV1/summary.md](runs/20261021-174409_TimeOfDayV1/summary.md)
- Failed gates:
  - oos_profit_total: -0.5779362370500001 not > 0.0
  - oos_profit_factor: 0.8975286665096599 not >= 1.1
  - oos_max_drawdown_account: 0.6768418654104982 not <= 0.25
  - oos_stress_fee_profit_total: -0.8980504874 not > 0.0
  - oos_bootstrap_daily_mean_ci_lower: -0.002842054579254927 not > 0.0
  - oos_to_is_daily_sharpe_ratio: None not >= 0.3
- Analysis (why it failed, what to try or never retry):
  - Hyperopt (100 epochs, IS only) picked entry 19:00 UTC, hold 12 h (overnight in UTC, Asia morning). Even that best IS window loses: IS −68.9%, daily Sharpe −0.26 (defaults 00:00 / 6 h: −89.7%). OOS −57.8%, PF 0.90, DD 68%; −89.8% under 0.2%/side stress.
  - Pre-registered checks: M1 FAIL (IS daily Sharpe < 0 even after hyperopt). M2 n/a (OOS is a loss). M3 PASS in a weak sense: average gross per trade 0.157% IS and 0.107% OOS, above the pool's buy-and-hold drift for 12 h (about 0.05% IS, 0.03% OOS, estimated from the Market column). So the 19:00–07:00 UTC window does carry slightly more than its share of drift, but only about 0.05–0.1% per day.
  - That is well under the 0.2% round trip at base fees (0.4% at stress). Same lesson as H21: a real but tiny intraday effect cannot pay a daily round trip on spot.
  - **Decision: FAIL, no V2** (pre-registered). Do not retry daily-round-trip time-of-day strategies on this pool and cost model; a gross edge under 0.2% per round trip cannot pass.
  - Infra: first full pipeline on the research box. The first attempt (`20261021-170239_TimeOfDayV1`) was OOM-killed at the old 1.5 GiB container cap (NOT VERIFIED, no numbers); PR #80 raised the cap on the research box to 8 GiB / 2 CPU and this re-run took about 80 minutes.

## 20261021-194910_TurnOfMonthV1 — TurnOfMonthV1 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H25 pre-registered, run once: spot 4h, hold all 24 pairs from last day of month to day 3, no tuning; OOS daily-mean CI lower above 0 at 0.2% per side
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261021-194910_TurnOfMonthV1/summary.md](runs/20261021-194910_TurnOfMonthV1/summary.md)
- Failed gates:
  - oos_profit_total: -0.33161975929000004 not > 0.0
  - oos_profit_factor: 0.620053925024113 not >= 1.1
  - oos_max_drawdown_account: 0.4516923683599998 not <= 0.25
  - oos_stress_fee_profit_total: -0.36295389999 not > 0.0
  - oos_bootstrap_daily_mean_ci_lower: -0.0015707591304239517 not > 0.0
  - oos_to_is_daily_sharpe_ratio: -0.41848186425787137 not >= 0.3
- Analysis (why it failed, what to try or never retry):
  - IS looked strong: +164%, PF 1.88, DD 17%, daily Sharpe 1.20, average 2.6% net per trade. OOS reversed: −33.2%, PF 0.62, DD 45%, only 6 of 24 months positive (IS: 24 of 42).
  - Pre-registered checks: M1 PASS (IS Sharpe 1.20). M2 FAIL already in IS: the top 3 months (2021-10, 2021-06, 2022-03) are 60% of IS profit (limit 50%); OOS is a loss. M3 FAIL in OOS: the held days averaged −1.07% gross per trade while the pool rose about 51% buy-and-hold over the same period.
  - Reading: the IS result was a few big turn-of-month rallies in the 2021–22 bull and bear swings, i.e. market beta landing on those dates, not a repeatable month-end flow. 42 IS months are too few independent events to separate the two, which the proposal flagged.
  - **Decision: FAIL, no V2** (pre-registered). Calendar effects with one event per month cannot be validated on 2 years of OOS (24 events); do not retry turn-of-month variants (other windows, other pools) on this OOS.

## 20261021-234731_FreqaiReturnV1 — FreqaiReturnV1 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H27 FreqAI walk-forward LightGBM 24h return forecast; buy if prediction above 0.6%; daily CI lower bound above 0 after 0.2% stress fees (pre-registered, run once)
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261021-234731_FreqaiReturnV1/summary.md](runs/20261021-234731_FreqaiReturnV1/summary.md)
- Failed gates:
  - oos_profit_total: -0.47562070341999996 not > 0.0
  - oos_profit_factor: 0.9121512396607203 not >= 1.1
  - oos_max_drawdown_account: 0.5917944016702531 not <= 0.25
  - oos_stress_fee_profit_total: -0.8214430871799999 not > 0.0
  - oos_bootstrap_daily_mean_ci_lower: -0.0019069719179163475 not > 0.0
  - oos_to_is_daily_sharpe_ratio: None not >= 0.3
- Analysis (why it failed, what to try or never retry):
  - **Root cause: no edge at all, then fee-sensitive.** Walk-forward predictions (every model trained only on the 90 days before the 30 days it trades) lose in both segments: IS (actually 2020-02-11 → 2023-07-01, shifted by the 90-day training window + startup as pre-registered) 25,273 trades −84.3%, PF 0.94, daily Sharpe −0.53, while 24-pair buy & hold made +126%; OOS 13,099 trades −47.6%, PF 0.91, max DD 59%, daily Sharpe −0.66 (buy & hold +50%). 6 of 7 gates FAIL, only the trade count passes.
  - Win rate 53–55% but losses larger; ~18–20 trades/day, so the stress fee alone moves OOS from −48% to −82%. A model prediction above 0.6% does not translate into a realised 24h return above the 0.2% round trip: with 90 days of overlapping 24h labels per pair (~90 independent samples) the model fits noise. Exits: 60% prediction < 0, 36% time stop, 4% stop loss (OOS).
  - No pair stands out (best OOS ALGO/XRP/FET +2–3% of the account each, worst ATOM/ETC/KAVA −5–6%).
  - **Decision: FAIL, no V2** (pre-registered: no feature/threshold/model/window tweaks). Generic per-pair return forecasting from price/volume features is a dead end on this pool and these costs. FreqAI gets at most one more, materially different, separately pre-registered hypothesis (e.g. a model that only filters entries of an existing simple signal such as H14).

## 20261022-050724_BreadthThrustV1 — BreadthThrustV1 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H28 breadth thrust: share of 24 pairs above 20d SMA goes from 25% or less to 75% or more within 10 days, hold all pairs up to 20 days; daily CI lower bound above 0 after 0.2% stress fees
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261022-050724_BreadthThrustV1/summary.md](runs/20261022-050724_BreadthThrustV1/summary.md)
- Failed gates:
  - oos_bootstrap_daily_mean_ci_lower: -0.0008815631567547957 not > 0.0
- Analysis (why it failed, what to try or never retry):
  - **Root cause: the profit is a handful of market rallies, i.e. long beta with a fat right tail.** Six of seven gates PASS (OOS 768 trades +52.7%, PF 1.40, max DD 22.7%, stress +43.3%, OOS/IS daily Sharpe 0.63); only the daily-mean CI lower bound fails (−8.8 bp/day). But 24-pair buy & hold made about the same (IS +260% vs +272%, OOS +52.7% vs +50.7%).
  - Mechanism checks (pre-registered): M1 PASS (IS daily Sharpe 0.94). **M2 FAIL**: OOS has only 27 thrust events and 6 winners; the single 2024-11-06 event (US election rally, +65% per pair over 20 days) is 139% of OOS profit, i.e. without it OOS loses; IS top event 42%, top 3 events 118%. M3 nominally PASS (mean event +2.9% over 7.1 days vs ~0.4% buy-and-hold drift) but only because of that one event; the median event loses 2–4% (exit when breadth falls back below 50%, typically within 2–5 days).
  - The pre-registered "only the CI fails" path to a Bitget dry-run needs the mechanism to hold; it does not (M2), so no proposal.
  - **Decision: FAIL, no V2** (pre-registered). Breadth thrust = "buy the pool after a broad rally starts"; on 2 years of OOS it is ~25 independent bets dominated by one. Do not retry breadth variants (other thresholds, windows, SMA lengths) on this OOS.

## 20261022-052841_VolTimingV1 — VolTimingV1 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H29 vol timing: hold all 24 pairs only while equal-weight market 7d vol is below its 30d median, flat otherwise, checked daily at 20:00 UTC; daily CI lower bound above 0 after 0.2% stress fees
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261022-052841_VolTimingV1/summary.md](runs/20261022-052841_VolTimingV1/summary.md)
- Failed gates:
  - oos_profit_total: -0.36932427210999996 not > 0.0
  - oos_profit_factor: 0.7878346644533644 not >= 1.1
  - oos_max_drawdown_account: 0.5222951288500146 not <= 0.25
  - oos_stress_fee_profit_total: -0.41562021095 not > 0.0
  - oos_bootstrap_daily_mean_ci_lower: -0.0018487760255217903 not > 0.0
  - oos_to_is_daily_sharpe_ratio: -1.1943979017646227 not >= 0.3
- Analysis (why it failed, what to try or never retry):
  - **Root cause: in crypto low volatility does not mean better returns; it is the calm before the drops.** In the market half the time (as designed), IS 2,029 trades +27.4% with max DD 74% while buy & hold made +272%; OOS 919 trades −36.9%, PF 0.79, max DD 52%, while buy & hold made +50.7%. 6 of 7 gates FAIL.
  - Mechanism: the pool is held when 7-day vol is below its 30-day median, so it is in the market when a crash starts and only exits a day or more after vol has jumped, i.e. after the drop (215 IS and 91 OOS trades hit the −20% stop). The strong up-legs come with high volatility (2020–21, 2023-10, 2024-11), exactly when the rule is flat. Moreira & Muir's equity result relies on vol being persistent and unrelated to future mean return; in crypto high vol is two-sided and the upside is in it.
  - M1 PASS only nominally (IS daily Sharpe 0.38, far below buy & hold); M3 FAIL (worse return and, in IS, a deeper drawdown than buy & hold). OOS: 37 switches, 7 of 22 months positive.
  - **Decision: FAIL, no V2** (pre-registered). Do not retry market vol-timing of a long-only pool (other windows, thresholds, vol-scaled sizing) on this OOS.

## 20261022-070442_QuickRevertV1 — QuickRevertV1 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H31 high win rate: 24 pairs 4h, buy RSI(2) under 10 above SMA200, take profit 3%, stop loss 6%, 5 day time stop; net expectancy per trade and daily CI lower bound above 0 after 0.2% stress fees
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261022-070442_QuickRevertV1/summary.md](runs/20261022-070442_QuickRevertV1/summary.md)
- Failed gates:
  - oos_profit_total: -0.161523364 not > 0.0
  - oos_profit_factor: 0.9000035034676066 not >= 1.1
  - oos_max_drawdown_account: 0.3052291882992435 not <= 0.25
  - oos_stress_fee_profit_total: -0.2738038104200001 not > 0.0
  - oos_bootstrap_daily_mean_ci_lower: -0.0007344558089104491 not > 0.0
  - oos_to_is_daily_sharpe_ratio: -2.6109439851286194 not >= 0.3
- Analysis (why it failed, what to try or never retry):
  - **Root cause: a high win rate, but not high enough for the payoff.** The fixed +3% / −6% payoff needs a 67.3% win rate to break even (realised: avg win +3.0%, avg loss −6.17% after fees). OOS won 64.9% of 1,774 trades (1,151 take-profits, 623 stop-losses, the 5-day time stop almost never fired), so the net expectancy is −0.22% per trade (−0.42% under stress fees): OOS −16.2%, PF 0.90, max DD 30.5%, while 24-pair buy & hold made +50.7%. IS won 68.0% for +0.07% per trade (+8.9% over 3.5 years vs buy & hold +272%), i.e. it was at break-even even in-sample. 6 of 7 gates FAIL.
  - User-requested criteria (pre-registered): W1 win rate FAIL (64.9% < 65% and below the 67.3% break-even); W2 expectancy FAIL (both fee levels negative); W3 drawdown FAIL (30.5%); W4 worst day PASS (−4.9% of equity on 2024-10-01; up to 22 stop-losses closed the same day); W5 longest losing streak FAIL (21 trades in a row); W6 monthly FAIL (10 of 24 months positive); M1 nominal PASS (IS 68.0% vs 67.3% break-even).
  - The "small wins, occasional big loss" profile is exactly what was produced; the problem is that a 3-point drop in win rate (68% → 65%) between IS and OOS flips the sign, and RSI(2) dips in an uptrend do not bounce +3% often enough on this pool.
  - **Decision: FAIL, no V2** (pre-registered, outcome "high win rate but expectancy ≤ 0"). Together with H2 and H5 this closes the dip-buying family on this pool: different entries (Bollinger, RSI(14), RSI(2)) and exits (indicator, fixed TP/SL) all land at or below break-even after 0.1%/side fees. Do not retry other TP/SL ratios or RSI thresholds on this OOS.

## H32 stage 1 — Coinbase Premium event study (in-sample only, no strategy run)

- Verdict: FAIL (stage 1, pre-registered in `research/proposals/2026-11-04-h32-coinbase-premium.md`)
- Hypothesis: extreme daily Coinbase BTC-USD vs Binance BTC/USDT premium (|z| ≥ 2 vs prior 90-day median/MAD) predicts the 24-pair basket's 1/3/7-day excess return after 0.2%/side stress cost.
- Data: IS 20200101-20230701 only (Coinbase public API + data.binance.vision); OOS and holdout never downloaded.
- Record: [studies/h32-stage1/summary.md](studies/h32-stage1/summary.md)
- Result: no cell of 6 had a 99% one-sided lower bound > 0. Best: discount → 1 day, mean excess +0.37%, lower bound −0.97% (57 events). Premium cells were negative (7 days −2.79%), usable only short.
- Analysis: the cross-exchange premium carries no long-side signal for this basket that survives costs in-sample; 29–76 events per cell are too few for a weak effect. **Decision: dead end, no V2.** Do not retry other z thresholds, windows, exchanges' premium on BTC, or short-side versions on this data.

## 20261104-092205_TsMomentumEqV1 — TsMomentumEqV1 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H33 H14 plus equity-curve switch: no new entries while realized equity is below its 30-day average; daily CI lower bound above 0 after 0.2% stress fees
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261104-092205_TsMomentumEqV1/summary.md](runs/20261104-092205_TsMomentumEqV1/summary.md)
- Failed gates:
  - oos_bootstrap_daily_mean_ci_lower: -0.00043310566869297044 not > 0.0
  - oos_to_is_daily_sharpe_ratio: 0.1871108230796423 not >= 0.3
- Analysis (why it failed, what to try or never retry):
  - **Root cause: the switch cut H14's winners, not its losers.** Against H14 (`20261020-074142_TsMomentumV3`, same rules, same pairs): IS +394% → +228%, OOS +81.7% → +7.4%, OOS PF 1.96 → 1.15, OOS daily Sharpe 1.61 → 0.37, trades 753/427 → 540/251. 2022 improved only slightly (−17.6%, H14 about −20%), and OOS max drawdown got worse (17.4% → 19.3%).
  - Why: realized equity drops after a cluster of stop-outs, which is often right before a new trend starts; with H14's 9-day holds the switch reacts late and then blocks the first entries of the next up-move (2024: H14's best year, here +19%).
  - **Decision: dead end, no V2** (pre-registered). Do not retry other equity windows, drawdown thresholds or equity-based sizing on H14/H15 on this OOS.

## 20261104-092645_TsMomentumMlV1 — TsMomentumMlV1 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H35 H14 entries filtered by FreqAI LightGBM 9-day return forecast above 0.4%; daily CI lower bound above 0 after 0.2% stress fees
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261104-092645_TsMomentumMlV1/summary.md](runs/20261104-092645_TsMomentumMlV1/summary.md)
- Failed gates:
  - oos_bootstrap_daily_mean_ci_lower: -0.00019411380328934622 not > 0.0
- Analysis (why it failed, what to try or never retry):
  - **Root cause: the model filter cut risk and return together; the daily CI did not move.** Against H14: OOS +81.7% → +31.8%, max drawdown 17.4% → 9.4%, PF 1.96 → 1.76, daily Sharpe 1.61 → 1.18, and the daily-mean CI lower bound stayed at −1.94 bp/day (H14 −1.94). IS 2022 −10.8% (H14 about −20%), so in-sample the veto did skip part of the bad year, but OOS it mostly removed winners as well.
  - The model behaves like a smaller position size, not like a skill at telling winning from losing H14 entries. Together with H27 (model generating trades, FAIL), price/volume features with LightGBM add nothing usable on this pool.
  - **Decision: dead end, FreqAI direction closed** (pre-registered: H35 was the last FreqAI attempt). Lower drawdown alone is not a reason to switch the live candidates; if wanted, H14 at a smaller stake gives the same effect without a model.

## 20261104-123316_WickReboundV1 — WickReboundV1 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H34 1h wick rebound: low 3% below open and lower wick at least 60% of range, buy next open, hold 12h; daily CI lower bound above 0 after 0.2% stress fees
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261104-123316_WickReboundV1/summary.md](runs/20261104-123316_WickReboundV1/summary.md)
- Failed gates:
  - oos_max_drawdown_account: 0.30025654711999994 not <= 0.25
  - oos_bootstrap_daily_mean_ci_lower: -0.0007273383476090728 not > 0.0
- Analysis (why it failed, what to try or never retry):
  - **Invalid test: the registered 12-hour exit never fired.** The strategy sets `use_exit_signal = False`, and Freqtrade 2026.9 only calls `custom_exit` when `use_exit_signal` is True (`IStrategy.should_exit`). Every trade therefore stayed open until the −20% stoploss or the end of the backtest: IS trades lasted up to 28,834 hours (VET, ADA, FET bought in March 2020 and held into 2021 for +10,000% ROI exits), OOS top trades are XRP, XLM, BTC held from 2023–2024 to the end. The +637% IS and +26% OOS are buy-and-hold-after-a-wick with a −20% stop, not H34.
  - The verdict FAIL stands for the code that ran, but **H34 itself (buy the wick, hold 12h) is NOT VERIFIED**. The unit test called `custom_exit` directly, so it passed without checking that Freqtrade would reach it.
  - Same bug in `QuickRevertV1` (H31): its 5-day time stop never fired; 148 of 1,774 OOS trades ran past 5 days (longest 34 days, summed profit ratio −2.16). H31 still had its +3% / −6% exits and failed on win rate (64.9% vs 67.3% break-even), so its conclusion likely holds, but the run did not test the exact registered rule.
  - Guard added: `tests/test_strategies.py::test_custom_exit_is_reachable` fails any new strategy that overrides `custom_exit` with `use_exit_signal = False`.
  - Decision: whether to run a corrected version once is the user's call (it would be another use of the same OOS window).

## 20261105-012841_WickReboundV2 — WickReboundV2 v1.0.0

- Verdict: FAIL (pipeline-no-hyperopt)
- Hypothesis: H34 (V2, exit bug fixed) 1h wick rebound: low 3% below open and lower wick at least 60% of range, buy next open, hold 12h; daily CI lower bound above 0 after 0.2% stress fees
- Data: IS 20200101-20230701, OOS 20230701-20250701
- Record: [runs/20261105-012841_WickReboundV2/summary.md](runs/20261105-012841_WickReboundV2/summary.md)
- Failed gates:
  - oos_bootstrap_daily_mean_ci_lower: -7.400819315806657e-05 not > 0.0
  - oos_to_is_daily_sharpe_ratio: None not >= 0.3
- Analysis (why it failed, what to try or never retry):
  - Valid test this time: 2,875 of 3,006 IS trades and 889 of 912 OOS trades closed at exactly 12 hours (`time_12h`); the rest were stopped out or ended earlier.
  - **Root cause: no edge in-sample; the OOS gain is one regime.** IS −36.4% (PF 0.89, every year 2020–2022 negative, mean −0.26% per trade, win rate 50%) while OOS +18.2% (+9.6% at 0.2%/side stress, PF 1.28, DD 15.9%). Five of seven gates pass, but the daily-mean CI lower bound is −0.74 bp/day and the OOS/IS Sharpe ratio is undefined because IS Sharpe is negative. An effect that loses for three and a half years and then works for two is not evidence of a rebound edge; it matches the 2023–2025 market being kinder to dip buys.
  - Fourth failure of the "buy the plunge" family on this pool (H18, H23 long side, H31, H34). Requiring the recovery inside the candle did not change the in-sample result.
  - **Decision: dead end, family closed.** No V3, no other thresholds or holding times.

## H37 stage 1 — token unlock event study (in-sample only, no strategy run)

- 事先登記：`research/proposals/2026-11-11-h37-token-unlock.md`；結果：`research/studies/h37-stage1/`（2026-11-11，沙箱，只跑一次）。
- 規則：DefiLlama 解鎖資料集裡團隊或投資人的一次性解鎖（≥ 1% 最大供給量），做空該代幣 Binance 永續、做多等額 BTC 永續，0.15%/邊 × 4 邊，含資金費。4 格：解鎖前 30、14、7 天到解鎖日，解鎖後 7 天。
- 判定：**FAIL**。4 格事件數 50–54，平均淨報酬 −12.4%、−4.8%、−1.4%、−2.0%，99% 下界 −63.5%、−25.9%、−12.0%、−6.0%，平均超額全部 ≤ 0。OOS 未使用。
- 為什麼失敗：
  - 多數時候是賺的（前 30 天中位數 +9.5%、勝率 68%），但 1 倍空單的虧損沒有上限。2021-01 山寨幣大漲時的兩筆（ALPHA −726%、AVAX −297%）就把其他全部吃掉。這是「賣出尾部風險」的形狀，不是穩定的優勢。
  - 樣本很集中：213 筆事件有 111 筆的代號在 Binance 沒有永續，另有約 50 筆是當時合約還沒上市；剩下 16–17 個代幣，AVAX、IMX、HBAR 三個佔一半。
  - 同一批代幣平常對 BTC 做空就是虧的（無條件平均 −1.2% 到 −7.4%），解鎖前並沒有比較好。
- 不做的事：不加停損、不改規模門檻或窗口重試。規模 ≥ 5% 的子集 8 筆看起來是正的（前 30 天 +21%），但樣本太少、又是事後才看到，要做必須另外登記，而且只能用 OOS 之後的新資料。
- 已知限制：時間表是現行版本（偏樂觀的方向），結果仍然是負的，所以這個偏誤不影響結論。

## H38 stage 0 + 1 — broad survivor-free universe, weekly long-only tilts (in-sample only, no strategy run)

- 事先登記：`research/proposals/2026-12-10-h38-broad-universe.md`；結果：`research/studies/h38-coverage/`、`research/studies/h38-stage1/`（2026-12-10，筆電，各只跑一次）。
- 規則：Binance 現貨 USDT、官方封存站（含已下架的交易對）。每週一依前 30 天成交額取前 100 名（上市滿 60 天），只做多、等權重持有 1/5、週一開盤進出。4 格：28 天動能最高、7 天動能最高、7 天跌最多、30 天波動最低。量尺是對幣池等權重的每週超額，成本 0.2%/邊 × 換手。
- 判定：**FAIL**。181 週、幣池 74 到 100 個。平均週超額與 99% 下界：MOM28 +0.205% / −0.762%、MOM7 +0.199% / −0.831%、REV7 −0.828% / −1.583%、LOWVOL30 −0.034% / −0.970%。沒有一格過。OOS 未使用。
- 為什麼失敗：
  - 兩個動能格的平均超額是正的，但全部來自前半（2020-01 到 2021-09：+0.810%、+0.973%），後半是負的（−0.407%、−0.584%）；逐年看 MOM28 是 2020 +1.412%、2021 +0.148%、2022 −0.826%、2023 −0.040%。超額為正的週只有 45%、41%：是 2020–21 多頭裡少數幾週的大漲，和 H14 的「獲利集中在單一行情段」同一個形狀。
  - MOM7 每週換手 1.54，0.2%/邊時成本約 0.31%/週，0.4%/邊時超額變成 −0.110%。
  - REV7（買上週跌最多的）兩半都虧，−0.828%/週。H22 在 20 個倖存老幣上「買 7 天跌最多」是小賺的；換成含下架幣的幣池後變成明顯虧損。
  - LOWVOL30 的超額約等於 0（−0.034%/週），57% 的週為正但幅度很小。
  - 只取成交額前 50 名也沒有一格過（MOM7 +0.427%/週，但後半 −0.610%）。
- 看過結果才注意到的（沒有登記，不算證據）：動能排序的分位表裡，最高減最低每週 +0.944%（毛），主要來自最低那一組偏弱（+0.982%，幣池 +1.576%），不是最高那一組偏強（+1.926%）。也就是效果在「避開或做空最弱的」那一邊；做空在這個專案已經敗過三次，而且這些幣多數沒有永續。
- 結論：**dead end，橫截面家族結案**（H8、H16、H19、H22、H38）。在不挑倖存者的 Binance 前 100 大幣池上，這 4 個多頭傾斜扣成本後沒有贏過幣池。
- 不做的事：不換視窗、分位數、幣池大小、調倉頻率或排除清單重試；不把「避開最弱一組」另做一版在同一段 IS 上測。
- 已知限制：UST 被當成穩定幣排除；封存站若漏掉某些已下架交易對，無法從外部核對；成本用統一的 0.2%/邊，小幣實際價差沒有量測。
