# S3 with a model-based baseline: results

**EXPLORATORY.** All of the 2009–2023 seasons have been analysed before. This method was chosen after the existing S3 results, and the two influential games, were known. Nothing here is a confirmatory test.

The plan was fixed in `PRESPEC.md` (17:16–17:17 UTC, 2026-11-17; SHA-256 in `out/PRESPEC_frozen.sha256`, unchanged since) before any model was scored and before any new-method group contrast was computed. Development seasons only; every frame asserts 2009 ≤ season ≤ 2023.

## Bottom line

- **The interval tightened by about half.** Under (b+fixes), the pre-specified primary P (post-hit residual from a cross-fitted model, DIAG − STAY) is **−0.241** (SE 0.056, 95% CI −0.352 to −0.131, Welch p 0.00002, n 43 vs 5,553). The change score on the same games is −0.257 (SE 0.114, CI −0.480 to −0.034, p 0.024). The SE ratio is 0.49, and 0.42 to 0.52 across the four label sets.
- **The estimate moved slightly toward zero under (b+fixes)** (by 0.016). It moved toward zero under (a) (−0.334 → −0.252) and away from zero under (m) (−0.160 → −0.214) and (d-fix) (−0.162 → −0.217). The four label sets now agree within 0.04 (−0.214 to −0.252), where before they spanned 0.17.
- **P is negative with p < 0.05 in all four sets** under the pre-specified reading rule (the Welch, permutation and QB-cluster p must all be below 0.05). The largest of the three is 0.00005 for (a), 0.00005 for (b+fixes), 0.0013 for (m) and 0.0006 for (d-fix).
- **No validity check failed** (V1–V6 pass, V5 not flagged). The pre-hit placebo is near zero: +0.021 (p 0.83) under (b+fixes).
  - **But the placebo is weak.** Its minimum detectable difference is 0.28 EPA per dropback, as large as the estimate itself. It cannot rule out a pre-existing difference of the size of the effect.
- **Dependence on single games fell sharply.** The largest leave-one-game-out shift is 0.027, against 0.065 for the change score under (b+fixes) and 0.096 under (m). Dropping 2023_13_DET_NO now moves (m) by −0.027 instead of −0.096. Dropping 2012_12_PIT_CLE moves (b+fixes) by −0.007 instead of −0.065. This was foreseeable, as PRESPEC.md §1 says: both extreme values sat in 3-dropback pre-windows that P no longer uses.
- **The machine-learning model is not what helped.** Out of fold, the model explains about 1.1% of per-dropback qb_epa variance and about 10% of the game-to-game variance in post-hit means. A no-model comparison of raw post-hit means has almost the same SE: 0.059 against 0.056.
  - **Where the precision comes from.** It comes from no longer subtracting the noisy pre-hit mean. Given the model, that mean carries almost no information about the post-hit residual: the estimated ANCOVA coefficient is 0.025, against the forced 1.
  - **What the model does do.** It pulls the estimate about 0.04 toward zero (raw post-only −0.285 → P −0.241). It does this by recognising that later-diagnosed QB-games were expected to go somewhat worse.
- **Gradient boosting versus a linear model makes no practical difference.** The GBM beats Ridge per dropback (R² 0.0110 against 0.0089), but Ridge explains more game-level variance (0.117 against 0.104). The estimate differs by 0.008 (−0.241 against −0.249).
- **The pre-specified reading rule is met:** V7 ratio < 1, V6 neither FAIL nor CAUTION, V3 and V4 pass. So under that rule the model-based baseline "helps".
- **What changed is the identifying assumption, and that is the main caveat.**
  - The change score removed each QB-game's own level by differencing.
  - P instead assumes that, given pre-snap information, later-diagnosed and undiagnosed QB-games would have played alike after the hit. The pre-hit placebo supports that only weakly.
  - Anything that begins at the hit and depresses post-hit play other than through the concussion is not addressed by either design. Examples: a pass rush that keeps winning, or poor post-hit play prompting the evaluation that produces the diagnosis.

## Main table: four label sets, same games, change score vs model-based

Sources: `out/04_main.csv`, `out/04_inference.csv`, `out/04_estimates.log`. The change score is the existing R0, reproduced exactly (`out/01_reproduce.log`). All columns are DIAG − STAY.

| Set | n DIAG vs STAY | Change score: est (SE) | 95% CI | p | **P model-based: est (SE)** | **95% CI** | **p (Welch)** | SE ratio P / change |
|---|---|---|---|---|---|---|---|---|
| (a) | 35 vs 5,561 | −0.334 (0.106) | −0.541 to −0.127 | 0.0016 | **−0.252 (0.055)** | −0.359 to −0.145 | 0.000004 | 0.516 |
| **(b+fixes) main** | 43 vs 5,553 | −0.257 (0.114) | −0.480 to −0.034 | 0.024 | **−0.241 (0.056)** | −0.352 to −0.131 | 0.00002 | **0.495** |
| (m) | 44 vs 5,552 | −0.160 (0.147) | −0.449 to +0.128 | 0.28 | **−0.214 (0.061)** | −0.334 to −0.094 | 0.0005 | 0.417 |
| (d-fix) | 46 vs 5,550 | −0.162 (0.141) | −0.439 to +0.115 | 0.25 | **−0.217 (0.059)** | −0.333 to −0.102 | 0.0002 | 0.416 |

## Validity checks (pass/fail thresholds from PRESPEC.md §6)

| # | Check | Result | Verdict |
|---|---|---|---|
| V1 | Reproduce frame 5,720 and (b+fixes) −0.257, n 43 vs 5,553; every R0, era, DIAG − LOWER and LOO value equals `r2_s3_robustness.csv` to 1e-9 | Asserted (`out/01_reproduce.log`) | PASS |
| V2 | Leakage and symmetry asserts | All hold. Leave-one-season-out: every dropback is predicted only by the model of its own held-out season. No training row comes from the 293 excluded game_ids (the union of every label set plus LOWER games). FORM features are constant within each QB-game and use only earlier-dated games. (`out/03_models.log`, `out/02_features.log`) | PASS |
| V3 | Model beats a constant | Out-of-fold R² +0.0110 against −0.00002 | PASS |
| V4 | Calibration slope in [0.8, 1.2] | 1.005 on eligible dropbacks; 0.980 on eligible frame post-hit dropbacks (band 0.6–1.4) | PASS |
| V5 | \|season mean residual\| ≤ 0.05 | Largest is 2023, at −0.037 | No flag |
| V6 | Pre-hit placebo, (b+fixes): FAIL if p < 0.05, CAUTION if \|placebo\| ≥ 0.5 \|P\| | +0.021 (SE 0.100), p 0.83, \|placebo\|/\|P\| = 0.09 | PASS (low power, see below) |
| V7 | SE ratio | 0.495 under (b+fixes); 0.42–0.52 across sets | Tighter |
| V8 | Single-game dependence vs change score | Smaller largest shift and smaller shift for the named games, under both (b+fixes) and (m) | Less dependent (foreseeable) |

## Pre-hit placebo (V6)

The same contrast as P, computed on the residuals before the first violent hit. Source: `out/04_placebo.csv`.

| Set | Placebo DIAG − STAY (SE) | 95% CI | p | Minimum detectable difference (80% power) | \|placebo\| / \|P\| | Verdict |
|---|---|---|---|---|---|---|
| (a) | +0.091 (0.096) | −0.097 to +0.278 | 0.34 | 0.268 | 0.36 | PASS |
| **(b+fixes)** | **+0.021 (0.100)** | **−0.175 to +0.216** | **0.83** | **0.279** | **0.09** | **PASS** |
| (m) | −0.049 (0.120) | −0.284 to +0.186 | 0.68 | 0.335 | 0.23 | PASS |
| (d-fix) | −0.049 (0.116) | −0.276 to +0.178 | 0.67 | 0.324 | 0.22 | PASS |

**What it shows.** The point estimates give no sign that later-diagnosed QBs were already having a worse day than expected before the first violent hit. Under (b+fixes), their pre-hit residual is +0.107 against +0.086 for STAY. Both are positive because the pre-hit window contains no sacks by construction.

**What it cannot show.**
- **It is too weak to exclude confounding of the size of the effect.** Its CI reaches −0.175, and P is −0.241. A negative pre-existing difference would enter P in full and would be read as an effect.
- **A post hoc, not pre-specified bound** (`out/05_posthoc_checks.log`):
  - Among STAY games, pre-hit and post-hit residuals barely correlate (r +0.032).
  - That implies a game-level component, constant within a game, with an SD of about 0.083 EPA per dropback.
  - For that component alone to produce −0.241, the 43 DIAG games would have to average about 2.9 SDs below STAY games.
  - This bounds only a level shared by both windows. It says nothing about a difference that starts at the hit.

## Model fit (out of fold, leave one season out)

All rows below are scored on the eligible dropbacks: 278,384 dropbacks in games outside every label set and outside the LOWER games. Source: `out/03_model_fit.csv` and `out/03_models.log`. "Game-level R²" is the share of the variance of the post-hit mean qb_epa, across 5,289 eligible frame QB-games, that the post-hit mean prediction explains.

| Model | R² per dropback | RMSE | R² on frame post-hit dropbacks | Game-level R² | Calibration slope |
|---|---|---|---|---|---|
| R0 constant (training-fold mean) | −0.00002 | 1.5810 | −0.00007 | −0.001 | n/a |
| R1 OLS on nflverse ep only | +0.00009 | 1.5809 | +0.00003 | 0.011 | 0.88 |
| R2 GBM, in-game context only (down, distance, field position, ep, clock, score, timeouts) | 0.0074 | 1.5752 | 0.0073 | 0.076 | 0.96 |
| R3 OLS, QB prior form + opponent defence + league level | 0.0041 | 1.5778 | 0.0039 | 0.067 | 0.98 |
| R4 Ridge\*, all 35 features (alpha 100) | 0.0089 | 1.5739 | 0.0089 | **0.117** | 0.98 |
| **R5 GBM\*, all 35 features: PRIMARY** (leaf 7, min leaf 200, 600 iterations) | **0.0110** | **1.5722** | **0.0113** | 0.104 | 1.005 |
| R6 GBM, pre-game only (no in-game state) | 0.0037 | 1.5780 | 0.0034 | 0.061 | 0.81 |

- **How much of per-dropback qb_epa is predictable at all.** About 1% out of fold: the RMSE falls from 1.581 to 1.572. qb_epa is mostly play-level noise.
  - At the game level, the SD of post-hit mean qb_epa across eligible frame games falls only from 0.438 to 0.415 (GBM\*) or 0.411 (Ridge\*).
  - That is why removing the model barely changes the SE (S7 below).
- **ML against simple regression.**
  - The GBM beats Ridge by 0.21% of MSE per dropback. Most of that gain is within-game situation, which averages out over a post-hit window.
  - The GBM beats the simple linear form + opponent model by 0.007 in R².
  - None of this matters for the estimate. P with Ridge\* (S3) is −0.249 against −0.241.
- **Selection.** GBM\* won the pre-specified grid by out-of-fold MSE. It sits at the grid's edge (the most iterations tried), so a slightly better GBM may exist. All GBM configurations were within 0.003 R² of each other.
- **R6 is a little over-dispersed** (slope 0.81). V4 applies only to the primary.

## Inference check: is the Welch SE adequate?

Sources: `out/04_inference.csv`, independent post hoc check in `out/05_posthoc_checks.log`.

| Set | Outcome | Estimate | Welch SE | QB-cluster SE (226 QBs) | QB-cluster bootstrap SE [95% CI] | Welch p | Permutation p (studentised, 20,000) | Cluster p | Largest p |
|---|---|---|---|---|---|---|---|---|---|
| (a) | P | −0.252 | 0.0545 | 0.0595 | 0.0583 [−0.362, −0.133] | 0.000004 | 0.00005 (floor) | 0.00002 | 0.00005 |
| (a) | change | −0.334 | 0.1056 | 0.1052 | 0.1075 [−0.552, −0.121] | 0.0016 | 0.0030 | 0.0015 | 0.0030 |
| (b+fixes) | P | −0.241 | 0.0564 | 0.0593 | 0.0591 [−0.351, −0.122] | 0.00002 | 0.00005 (floor) | 0.00005 | 0.00005 |
| (b+fixes) | change | −0.257 | 0.1140 | 0.1013 | 0.1024 [−0.456, −0.055] | 0.024 | 0.030 | 0.011 | 0.030 |
| (m) | P | −0.214 | 0.0614 | 0.0665 | 0.0661 [−0.337, −0.075] | 0.0005 | 0.0006 | 0.0013 | 0.0013 |
| (m) | change | −0.160 | 0.1471 | 0.1456 | 0.1457 [−0.427, +0.137] | 0.28 | 0.29 | 0.27 | 0.29 |
| (d-fix) | P | −0.217 | 0.0588 | 0.0637 | 0.0633 [−0.336, −0.086] | 0.0002 | 0.0003 | 0.0006 | 0.0006 |
| (d-fix) | change | −0.162 | 0.1414 | 0.1389 | 0.1392 [−0.418, +0.119] | 0.25 | 0.26 | 0.24 | 0.26 |

- **The Welch SE is adequate.** For P, clustering by QB raises the SE by 5–9%: 43 DIAG games come from 36 QBs under (b+fixes). The bootstrap agrees with the clustered SE.
- **The permutation and bootstrap agree too.** The studentised permutation p agrees with Welch, so the heavy tails do no visible harm at these sample sizes.
- **No conclusion changes under any of the three methods.**
- **The permutation code was checked.** A separate full-shuffle permutation, run post hoc, gave matching values: (b+fixes) change score 0.025, (m) change score 0.27, and P at or near the floor.

## Secondary specifications (all pre-specified, all reported)

Source: `out/04_secondary.csv`. All are DIAG − STAY: estimate (SE), with p.

| Spec | (a) | **(b+fixes)** | (m) | (d-fix) |
|---|---|---|---|---|
| **P (primary)** | −0.252 (0.055), p 4e-6 | **−0.241 (0.056), p 2e-5** | −0.214 (0.061), p 5e-4 | −0.217 (0.059), p 2e-4 |
| S1 residual change score (post − pre residual) | −0.343 (0.106), p 0.0012 | −0.262 (0.113), p 0.020 | −0.165 (0.147), p 0.26 | −0.169 (0.141), p 0.23 |
| S2 ANCOVA on model residuals (β on pre-hit residual) | −0.254 (0.055), β 0.025 | −0.242 (0.057), p 2e-5, β 0.025 | −0.213 (0.063), p 7e-4, β 0.024 | −0.216 (0.060), p 3e-4, β 0.024 |
| S2b ANCOVA, raw, no model (β on raw pre mean) | −0.295 (0.051), β 0.075 | −0.283 (0.060), p 2e-6, β 0.074 | −0.251 (0.067), p 2e-4, β 0.074 | −0.259 (0.064), p 5e-5, β 0.074 |
| S3 Ridge\* baseline instead of GBM\* | −0.260 (0.055) | −0.249 (0.057), p 1e-5 | −0.222 (0.062), p 3e-4 | −0.225 (0.059), p 1e-4 |
| S4 pre-game-only baseline (no in-game state) | −0.245 (0.056) | −0.238 (0.058), p 4e-5 | −0.212 (0.062), p 6e-4 | −0.212 (0.060), p 4e-4 |
| S5 expanded frame (≥ 3 post only; 7,078 QB-games) | −0.231 (0.049), n 51 | −0.234 (0.048), p 1e-6, n 62 | −0.215 (0.051), p 2e-5, n 63 | −0.222 (0.048), p 4e-6, n 68 |
| S6 season-centred residuals | −0.247 (0.054) | −0.238 (0.056), p 2e-5 | −0.210 (0.062), p 7e-4 | −0.214 (0.059), p 3e-4 |
| S7 no model (raw post-hit mean) | −0.291 (0.051) | −0.285 (0.059), p 1e-6 | −0.258 (0.064), p 5e-5 | −0.267 (0.061), p 1e-5 |

How to read these:

- **S1 is the change score, model-adjusted.** It is almost identical to the change score: −0.262 against −0.257, with the same SE. The model does not fix the change score. Its noise is sampling noise in the short pre-hit windows, not differences in game situation between the windows.
- **S2: when the pre-hit coefficient is estimated, it is 0.025, not 1.** The data say the pre-hit window predicts almost nothing about the post-hit residual. The ANCOVA estimate therefore equals P. The raw ANCOVA (S2b) puts 0.074 on the raw pre-hit mean and lands near the raw post-only value.
- **S4: dropping in-game state changes P by 0.003.** So conditioning on down, distance and score after the hit (possible mediators) is not driving anything.
- **S5: adding the QB-games with fewer than 3 pre-hit dropbacks gives the same answer** with a smaller SE: 19 more DIAG games under (b+fixes).
- **S7: no model gives roughly the same SE** and an estimate about 0.04 further from zero. The model's adjustment is real but modest. It says later-diagnosed QB-games were expected, from QB form, opponent, line and situation, to be about 0.04 EPA per dropback worse after the hit.

## Leave one DIAG game out

Source: `out/04_loo.csv` and `out/04_estimates.log`. The change-score rows match `explore_bigscreen/out/r2_s3_robustness.txt`.

| Set | Design | Full | LOO range (game dropped) | Largest \|shift\| | Without 2023_13_DET_NO | Without 2012_12_PIT_CLE | Largest LOO p |
|---|---|---|---|---|---|---|---|
| (a) | change | −0.334 | −0.366 (2019_04_NE_BUF) to −0.292 (2022_16_GB_MIA) | 0.042 | not in set | not in set | 0.0036 |
| (a) | P | −0.252 | −0.271 (2013_03_OAK_DEN) to −0.233 (2010_14_GB_DET) | 0.019 | not in set | not in set | < 0.0001 |
| (b+fixes) | change | −0.257 | −0.322 (2012_12_PIT_CLE) to −0.221 (2022_16_GB_MIA) | 0.065 | not in set | −0.322 (shift −0.065) | 0.046 |
| **(b+fixes)** | **P** | **−0.241** | **−0.268 (2009_11_ARI_STL) to −0.225 (2010_14_GB_DET)** | **0.027** | not in set | **−0.248 (shift −0.007)** | < 0.0001 |
| (m) | change | −0.160 | −0.256 (2023_13_DET_NO) to −0.123 (2022_16_GB_MIA) | 0.096 | −0.256 (shift −0.096) | −0.222 (shift −0.061) | 0.40 |
| (m) | P | −0.214 | −0.241 (2023_13_DET_NO) to −0.198 (2010_14_GB_DET) | 0.027 | −0.241 (shift −0.027) | −0.220 (shift −0.006) | 0.0011 |
| (d-fix) | change | −0.162 | −0.254 (2023_13_DET_NO) to −0.127 (2022_16_GB_MIA) | 0.092 | −0.254 (shift −0.092) | −0.221 (shift −0.059) | 0.37 |
| (d-fix) | P | −0.217 | −0.243 (2023_13_DET_NO) to −0.202 (2010_14_GB_DET) | 0.026 | −0.243 (shift −0.026) | −0.223 (shift −0.006) | 0.0005 |

- **The two named games.** 2023_13_DET_NO is still the single most influential game under (m) and (d-fix), but its pull falls to about a quarter: its post-hit residual is still well above average. 2012_12_PIT_CLE becomes ordinary: its post-hit mean was −0.136.
- **S1 and S2 follow the same pattern.** S1's LOO range is as wide as the change score's: (m) −0.261 to −0.126. S2's is as narrow as P's: (m) −0.242 to −0.197.

## DIAG − LOWER and the era split (P)

Source: `out/04_lower_era.csv`.

| Set | Contrast | Years | P: est (SE) | 95% CI | p | n | Change score (p) |
|---|---|---|---|---|---|---|---|
| (a) | DIAG − LOWER | 2009–23 | −0.184 (0.068) | −0.317 to −0.052 | 0.006 | 35 vs 124 | −0.268 (0.027) |
| **(b+fixes)** | **DIAG − LOWER** | 2009–23 | **−0.173 (0.069)** | −0.309 to −0.038 | **0.012** | 43 vs 124 | −0.191 (0.14) |
| (m) | DIAG − LOWER | 2009–23 | −0.146 (0.073) | −0.290 to −0.003 | 0.046 | 44 vs 124 | −0.095 (0.55) |
| (d-fix) | DIAG − LOWER | 2009–23 | −0.149 (0.071) | −0.289 to −0.010 | 0.036 | 46 vs 124 | −0.097 (0.53) |
| **(b+fixes)** | DIAG − STAY | 2009–12 | −0.274 (0.165) | −0.598 to +0.050 | 0.098 | 11 vs 1,416 | −0.040 (0.89) |
| **(b+fixes)** | DIAG − STAY | 2013–23 | −0.230 (0.052) | −0.333 to −0.127 | 0.00001 | 32 vs 4,137 | −0.332 (0.004) |
| **(b+fixes)** | DIAG − LOWER | 2009–12 | −0.292 (0.173) | −0.632 to +0.047 | 0.091 | 11 vs 46 | +0.044 (0.89) |
| **(b+fixes)** | DIAG − LOWER | 2013–23 | −0.107 (0.076) | −0.256 to +0.042 | 0.16 | 32 vs 78 | −0.268 (0.058) |

The other sets' eras are in the CSV. (m): 2009–12 −0.274, 2013–23 −0.194. (d-fix): −0.284 and −0.194. (a): −0.314 (n 5) and −0.239.

- **The era contrast the paper reports mostly disappears under P:** −0.27 against −0.23. The change score's near-zero for 2009–12 was largely 2012_12_PIT_CLE's 3-dropback pre-window.
- **DIAG − LOWER now has p < 0.05 in all four sets.** Within 2013–23, however, it is only −0.107 (p 0.16) under (b+fixes). That leaves room for part of the DIAG − STAY gap being "was hurt or under pressure" rather than concussion-specific. LOWER is small (124 QB-games), and its injury need not have happened in that game.

## Deviations from PRESPEC.md

- **No deviation from the primary or any secondary specification.** Everything pre-specified is reported above.
- **One implementation fix.** One dropback (2013_19_NO_SEA, play 4113) has no nflverse ep and no qb_epa. The first run of `03_models.py` stopped there when predicting with the OLS references, after printing only the constant model's fit line.
  - Fix: the linear models now fill that single missing ep with the training median.
  - The script was then rerun from the start. That row's prediction is never used, because its qb_epa is missing.
- **PRESPEC.md timestamp.** Its header first said "finished at about 17:25 UTC". I corrected it to the actual 17:16–17:17 before freezing; the hash and copy are in `out/`. No content changed after the freeze.
- **`05_posthoc_checks.py` is not pre-specified.** It holds a permutation code check and the game-level-component bound quoted above, and it is labelled POST HOC in its output.

## What I am unsure about

1. **The design change is the result.** Most of the gain comes from dropping the pre-hit window, not from the model. That swaps the change score's assumption (within-game differencing removes the QB-game's level) for a new one: no pre-existing difference after adjusting for pre-snap information. The placebo supports the new assumption only weakly (minimum detectable difference about 0.28).
2. **Differences that begin at the hit are untouched by any check here.** Examples: a pass rush that keeps winning, or a hit severe enough to concuss marking a game the offence was losing at the line. These bias P and the change score alike, in the hypothesis direction.
3. **Diagnosis may depend on post-hit play.** A QB who looks bad after a hit is more likely to be evaluated and listed. This ascertainment bias would inflate both designs. It is unchanged by this work.
4. **The anchor is the first violent dropback**, which need not be the hit that caused the concussion. This is unchanged from the existing S3.
5. **The GBM\* configuration sits at the edge of the pre-specified grid.** Given how little the model matters (S3, S7), I do not expect this to change anything, but it was not checked.
6. **Exploratory status.** These seasons have been analysed many times, the method was chosen with the existing results in view, and the reduced dependence on the two influential games was predictable in advance.

## Post hoc check 06: the play that ended the QB's day

**Not pre-specified.** Added by the reviewing session after the results above were seen (`06_posthoc_exitplay.py`, `out/06_posthoc_exitplay.log`). Same frame, groups and primary residual as P.

**The worry.** The anchor is the first violent dropback, which is usually not the injury play. A QB hurt later and pulled has the injury play inside his post-hit window, and the window stops right after it. That play is often a sack or a hit. An undiagnosed QB's window runs to the end of the game. This could lower the diagnosed post-hit mean with no change in how the QB was playing.

**What the data show, (b+fixes).** The last dropback of diagnosed QBs who left early was a sack in 29.6% of games, against 9.7% for undiagnosed QBs. So the worry is real. It explains little of the gap:

| Version | DIAG − STAY | 95% CI | p | n DIAG |
|---|---|---|---|---|
| P as reported | −0.241 | −0.352 to −0.131 | < 0.0001 | 43 |
| Without each QB's last dropback | −0.218 | −0.323 to −0.113 | < 0.0001 | 43 |
| Without his last two dropbacks | −0.191 | −0.294 to −0.088 | 0.0003 | 43 |
| Without violent dropbacks | −0.224 | −0.334 to −0.114 | 0.0001 | 43 |
| Without sacks | −0.212 | −0.324 to −0.100 | 0.0002 | 43 |
| Diagnosed QBs who left (checked labels) | −0.228 | −0.381 to −0.075 | 0.003 | 28 |
| Diagnosed QBs who finished (checked labels) | −0.266 | −0.408 to −0.124 | 0.0002 | 15 |
| Checked finishers, without the last dropback | −0.246 | −0.382 to −0.110 | 0.0004 | 15 |

- Finisher and leaver rows use the paper's checked labels (`explore_headlabels/out/h5_exit_labels.csv`, `news_finished`). Of the 19 checked finishers, 15 are in the performance frame. The mechanical dropback rule gives 16 finishers and −0.246 (p 0.0005).
- The other three label sets give the same pattern: −0.195 to −0.245 without the last dropback, and −0.165 to −0.204 without the last two.
- Finishers have no early exit, so their window is not cut short. Their gap is as large as the leavers'.
- This check does not address the other caveats above: a pass rush that keeps winning after the hit, or diagnosis depending on how the QB looked.

## Files

- **Post hoc check 06.** `06_posthoc_exitplay.py` and `out/06_posthoc_exitplay.log` (reviewing session, not pre-specified).

- **Plan and frozen copy.** `PRESPEC.md`, written first; frozen copy and hash in `out/PRESPEC_frozen_copy.md` and `out/PRESPEC_frozen.sha256`.
- **Shared code.** `mlcommon.py`, with shared helpers. Bytecode writing is off, so nothing is written outside this folder.
- **Scripts:**
  - `01_reproduce.py`: reproduction (V1) and the cached frame.
  - `02_features.py`: pre-snap features.
  - `03_models.py`: cross-fitting, references, selection, V2–V5.
  - `04_estimates.py`: P, placebo, secondaries, inference, LOO, LOWER and eras.
  - `05_posthoc_checks.py`: post hoc checks.
- **Logs and CSVs in `out/`:**
  - logs: `01_reproduce.log`, `02_features.log`, `03_models.log`, `04_estimates.log`, `05_posthoc_checks.log`;
  - results: `01_changescore.csv`, `03_model_fit.csv`, `03_selection.json`, `04_main.csv`, `04_placebo.csv`, `04_secondary.csv`, `04_inference.csv`, `04_loo.csv`, `04_lower_era.csv`, `04_diag_games.csv` (DIAG game-level values; ids only).
- **Cached data in `out/`.** `dropbacks.parquet`, `features.parquet`, `frame.parquet`, `preds.parquet` and `sets.json`. These hold ids and numbers only, with no player names.
