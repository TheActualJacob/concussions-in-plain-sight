# S3 with a model-based baseline: pre-specification

Written 2026-11-17, started 17:16 UTC and finished 17:17 UTC, before any model was scored and before any DIAG, STAY or LOWER quantity was computed with the new method. Development seasons 2009–2023 only. Every load goes through the existing loaders (`explore_bigscreen/r0_common` → `explore_headlabels/hcommon` → `audit/scoreboard_audit/sb_common`; LOWER from `audit/common.lower_body_sets`), which read `data_raw/nflverse/*_{2009..2023}` and assert season ≤ 2023. Every frame here also asserts 2009 ≤ season ≤ 2023. Nothing reads `tables/`, `prereg/` data or any 2024–25 file. **Everything in this folder is exploratory.** All of these seasons have been analysed before, and this method was chosen after the existing S3 results were known.

## 1. What was known when this was written

- **Existing S3 change-score results** (`explore_bigscreen/out/r2_s3_robustness.txt`), DIAG − STAY:

  | Set | Estimate | p | 95% CI | n DIAG vs STAY |
  |---|---|---|---|---|
  | (a) | −0.334 | 0.0016 | −0.541 to −0.127 | 35 vs 5,561 |
  | (b+fixes) | −0.257 | 0.024 | −0.480 to −0.034 | 43 vs 5,553 |
  | (m) | −0.160 | 0.28 | −0.449 to +0.128 | 44 vs 5,552 |
  | (d-fix) | −0.162 | 0.25 | −0.439 to +0.115 | 46 vs 5,550 |

  - DIAG − LOWER under (b+fixes) is −0.191 (p 0.14).
  - Era split under (b+fixes): −0.040 for 2009–12 and −0.332 for 2013–23.
  - Leave-one-DIAG-game-out ranges: (b+fixes) −0.322 to −0.221; (m) −0.256 to −0.123; (a) −0.366 to −0.292; (d-fix) −0.254 to −0.127.
- **The two influential games** (same file):
  - 2023_13_DET_NO, in (m) and (d-fix) but not in (b+fixes): pre −2.932 on 3 dropbacks, post +0.938 on 20, delta +3.871.
  - 2012_12_PIT_CLE, in (b+fixes), (m) and (d-fix) but not in (a): pre −2.513 on 3, post −0.136 on 26, delta +2.377.
  - The same file's decomposition section prints raw pre and post means for about a dozen other DIAG games, so I have seen them.
  - **Foreseeable consequence.** Both extreme values sit in the 3-dropback pre-window. Any design that does not put a coefficient of 1 on the pre-window will therefore depend less on these two games. That part of the result is predictable from the table above and must not be presented as a discovery.
- **Reproduction** (`out/01_reproduce.log`), run before this file was written:
  - The frame has 5,720 QB-games.
  - Every R0, era, DIAG − LOWER and leave-one-out number for (a), (b+fixes), (m), (d) and (d-fix) equals `r2_s3_robustness.csv` to 1e-9.
  - 7,078 QB-games have ≥ 3 post-hit dropbacks when the pre-hit requirement is dropped.
  - 293 game_ids are excluded from training (see §3).
- **Features** (`out/02_features.log`): feature summaries and missingness over all dropbacks, with no group labels. I also timed one GBM fit on one fold and did not look at its error.
- **Not done at the time of writing:**
  - no out-of-fold error for any model;
  - no residual of any kind;
  - no new-method contrast of any group;
  - `explore_bigscreen/out/r2_s3_diag_games.csv` has not been opened.
- **A priori concern, stated before looking.** The primary estimand (post-hit residual only) no longer differences out each QB-game's own level, which the change score does. A game-level "bad day" (for example, a leaky line that day, which also makes a hit and a concussion more likely) would therefore enter the post-only estimate in full. The plausible direction of that bias is negative, which favours the hypothesis. The pre-hit placebo (§6, V6) is the check, and it has a pre-set consequence.

## 2. Estimand and primary specification (P)

- **Frame.** Unchanged from the existing S3:
  - the 5,720 QB-games;
  - dropbacks are rows with qb_dropback = 1 and a passer id;
  - violent = sack, or a QB hit with a defensive roughing-the-passer, unnecessary-roughness or lowering-the-head foul;
  - the anchor is the first violent dropback, and it is excluded;
  - each QB-game needs ≥ 3 dropbacks before the anchor and ≥ 3 after.
- **Groups.** DIAG, LOWER and STAY, exactly as in `r2_s3_robustness.groups()`.
- **Residual.** For each dropback, r = qb_epa − ŷ, where ŷ is the cross-fitted prediction from the primary baseline model (§3). Rows with missing qb_epa (2 dropbacks in total) are skipped, as in the change-score means.
- **Game-level outcome.** post_res = the mean of r over the QB's dropbacks after the anchor. These are the same dropbacks as in the change score's post mean.
- **Estimate.** mean(post_res | DIAG) − mean(post_res | STAY).
- **Inference.** Welch SE on the game-level means, 95% CI = estimate ± 1.96 SE, and a two-sided normal p. This is the same machinery as the existing S3.
- **Hypothesis.** Negative if a concussion effect exists.
- **Label sets.** (a), (b+fixes), (m) and (d-fix). (b+fixes) is the main one.
- **Comparison column.** The change-score estimate on the same games: the existing R0, reproduced. Also the SE ratio, SE(P) / SE(change score).

## 3. Baseline model, cross-fitting and leakage rules

**Training exclusion.** Excluded from every training fold and from all model selection: every game_id that contains a key from the union of all label sets. That union covers:
- `rc.build()["S"]`: a, b_fixes, m, d, d_split, e, d_fix, e_fix;
- `hc.Ctx.sets`: a, b, c, b_fixes, c_fixes, head_all, head_all_fixes;
- every game_id that contains a LOWER key (`lower_body_sets()` strict).

That is 293 game_ids. Exclusion is at the game level, so the other team's dropbacks in those games are excluded too, which is conservative. **Eligible** dropbacks are those in all other games with non-missing qb_epa.

**Cross-fitting: leave one season out (15 folds).** The model for season s is trained on eligible dropbacks from the other 14 seasons. Every dropback of season s, in any group (DIAG, LOWER, STAY, or excluded), is predicted by that model and only that model. So every game is predicted out of sample, by a model built the same way, and no game's own plays are ever in its model.

Why season and not game:
- **Game folds would allow memorising.** With game-level folds, a flexible model could recover a QB-season or defence-season effect from the same season's other games. Game-constant features such as the prior-form values, spread, total and weather nearly identify a team-season.
- **Later games may carry the injury.** Those other games include the diagnosed QB's later games in that season. They may be affected by the injury (worse play) or missing. Learning from them would contaminate the DIAG expectation, and only the DIAG expectation, which is an asymmetry.
- **Season blocks close every same-season path.** A whole held-out season closes all of these paths.
- **The cost is league-level drift.** The model cannot learn season-to-season shifts in the league average directly. The `league_epa` feature (prior 365 days) is meant to carry them. Season-level offsets are checked in V5 and handled by S6.

**Features.** All known before the snap (`02_features.py`):

- **CTX (in-game state).** down, ydstogo, yardline_100, goal_to_go, nflverse ep, qtr, half and game seconds remaining, score_differential, and both teams' timeouts.
- **GAME (pre-game facts).**
  - home (0.5 at a neutral site);
  - the closing spread from the offence's side, the total, and the implied offence points;
  - indoor, temp, wind and grass;
  - postseason, week and divisional game.
- **FORM.** Built only from games on an earlier date than the current game, the same way for every QB-game whatever its group. Each mean is exponentially decayed per game, with an extra decay at each season change, and shrunk toward the league mean:
  - the passer's qb_epa (half-lives of 8 and 32 games) and sack rate;
  - his experience: decayed and career dropbacks since 2009;
  - his share of his team's dropbacks (a starter or backup signal);
  - days since his previous game;
  - the offence's qb_epa and sacks allowed (half-life 8);
  - the opposing defence's qb_epa allowed (half-lives 8 and 24) and sack rate;
  - the league mean qb_epa over the previous 365 days.

  A prior game that is itself a diagnosed game does feed later games' FORM inputs. It is information known before those later snaps, and it is used identically for every group.

**Deliberately excluded:**
- **Play-call and formation features:** shotgun, no_huddle, personnel and formation, and xpass / pass_oe. A team may change play calls for a hurt QB, so conditioning on them could absorb the effect.
- **The QB's or offence's own in-game history**, such as EPA or sacks so far in the game. These are pre-snap, but after the hit they are downstream of the injury.
- **Anything about the play's own outcome.**

**Mediation caveat.** The CTX state after the hit (down and distance, score) is partly downstream of the QB's own post-hit plays. For example, a bad first-down throw leads to a 3rd-and-long, whose expected EPA is lower. This can absorb a little of an effect and bias it toward zero. S4 removes CTX altogether to check.

**Candidate models.** All use squared-error loss and estimate the conditional mean of qb_epa.

- **GBM.** scikit-learn HistGradientBoostingRegressor on CTX + GAME + FORM (35 features; NaN handled natively):
  - fixed settings: learning_rate 0.05, l2_regularization 1.0, no early stopping, random_state 0;
  - grid (12 configurations): max_leaf_nodes ∈ {7, 31} × min_samples_leaf ∈ {200, 2000} × max_iter ∈ {100, 300, 600}.
- **Ridge.** On standardised, lightly transformed CTX + GAME + FORM:
  - transforms: down and qtr one-hot (with missing); log ydstogo; yardline² and ep²; score differential clipped at ±28 plus its interaction with the last 15 minutes;
  - missing temp and wind set to 70 / 0 indoors and to the training median outdoors, with missing indicators;
  - alpha ∈ {1, 100, 10,000}.

**Selection rule** (only pooled leave-one-season-out out-of-fold MSE on eligible dropbacks is used):
- GBM\* is the GBM configuration with the lowest MSE, and Ridge\* is the alpha with the lowest MSE.
- **The primary baseline is GBM\* if MSE(GBM\*) < MSE(Ridge\*); otherwise it is Ridge\*.**
- The final out-of-fold predictions of the chosen model are the ones used. There is no refit and no re-tuning.

**Reference models** (out-of-fold R² and RMSE reported on eligible dropbacks, and on eligible frame-game post-hit dropbacks), all cross-fitted the same way:
- **R0 constant:** the training-fold mean.
- **R1 EP only:** OLS of qb_epa on nflverse ep.
- **R2 context only:** GBM\* settings on CTX alone, so the "expected-points context" with no QB or opponent information.
- **R3 simple linear model:** OLS on QB prior form (qb_epa8, qb_epa32, qb_sack32, qb_logn32, qb_log_career, qb_share) plus opponent (def_epa8, def_epa24, def_sack8) plus league_epa.
- **R4 Ridge\*** and **R5 GBM\***, both on all features.
- **R6 pre-game only:** GBM\* settings on GAME + FORM, with no in-game state.

I also report the game-level R²: across eligible STAY frame games, how much of the variance in the post-window mean qb_epa the post-window mean prediction explains.

## 4. Secondary specifications

All of these are reported for (a), (b+fixes), (m) and (d-fix), with Welch estimate, SE, CI, p and n, whatever they show.

- **S1 Residual change score:** post_res − pre_res per game, where pre_res is the mean of r over the dropbacks before the anchor. Then DIAG − STAY. This is the existing design with a model-adjusted pre and post.
- **S2 ANCOVA (model residuals):** OLS on DIAG ∪ STAY games, post_res = α + γ·DIAG + β·pre_res. Report γ with an HC3 SE, and β. The coefficient on the pre-window is estimated rather than forced to 1.
- **S2b ANCOVA (raw, no model):** OLS of raw post mean = α + γ·DIAG + β·(raw pre mean), with HC3 SE. This separates what the ANCOVA does from what the model does.
- **S3 Other all-feature baseline:** whichever of GBM\* or Ridge\* was not chosen as primary, with the primary estimand.
- **S4 Pre-game-only baseline (R6):** primary estimand. It checks the in-game-state mediation caveat.
- **S5 Expanded frame:** QB-games with a first violent dropback and ≥ 3 post-hit dropbacks, with no pre-hit requirement (7,078 QB-games). Primary estimand and primary model.
- **S6 Season-centred residuals:** subtract from every r the mean out-of-fold residual of the eligible dropbacks in the same season. Primary estimand.
- **S7 No model (raw post-only):** DIAG − STAY of the raw post-window mean. This is a reference that shows what the model adjustment itself changes.

**Also reported for P:**
- DIAG − LOWER (Welch), for each set.
- The era split, 2009–12 and 2013–23, for DIAG − STAY and DIAG − LOWER.
- Leave-one-DIAG-game-out (min, max, largest p, and which game), for P, S1 and S2.
- P with and without 2023_13_DET_NO and 2012_12_PIT_CLE, in each set that contains them.

## 5. Inference

- **Primary inference:** the Welch z, as in the existing S3.
- **Pre-specified checks, for P and for the change score under every set:**
  - **I1 Studentised permutation p.** Shuffle DIAG labels among DIAG ∪ STAY games, holding the group sizes fixed, and use the Welch t statistic. 20,000 permutations, seed 20261117. p = (1 + #{|t\*| ≥ |t|}) / (1 + 20,000).
  - **I2 QB-cluster bootstrap.** Resample passer gsis ids with replacement among DIAG ∪ STAY games, taking all of a QB's games in both groups. 5,000 replicates, seed 20261117. Report the percentile 95% CI and the bootstrap SE.
  - **I3 QB-clustered SE.** OLS of the game outcome on a DIAG indicator, CR1 clustered by passer, with a normal p.
- **Why these checks.** QBs recur across games, and some recur within DIAG. Post-window lengths differ (3 to 40+ dropbacks). Per-play qb_epa is heavy-tailed. The Welch SE assumes independent games. The studentised permutation is robust to the tails, and the cluster methods allow within-QB dependence.
- **Reading rule.** A result is described as "p < 0.05" only if the Welch, permutation and QB-cluster p are all below 0.05. Otherwise the largest of the three is quoted alongside the Welch p.

## 6. Validity checks and pass/fail thresholds

| # | Check | Pass / fail |
|---|---|---|
| V1 | Reproduction: frame 5,720; (b+fixes) −0.257, n 43 vs 5,553; R0, era, DIAG − LOWER and leave-one-out equal to `r2_s3_robustness.csv` | Asserted to 1e-9. **Already PASSED** (`out/01_reproduce.log`). |
| V2 | Leakage and symmetry | Hard asserts. (i) Every frame has seasons in [2009, 2023]. (ii) No training row is from an excluded game_id or from the held-out season. (iii) Every dropback has exactly one prediction, from the model of its own season fold. (iv) FORM features are constant within a QB-game, and a QB's first game has zero prior dropbacks. Any failure stops the run. |
| V3 | The model has predictive value | PASS if the selected model's pooled out-of-fold R² on eligible dropbacks is > 0 and above R0 (constant). FAIL means the "expectation" is no better than a constant, and P is then effectively S7. |
| V4 | Calibration | Slope of qb_epa on ŷ (OLS, eligible dropbacks, out of fold). PASS if in [0.8, 1.2]. On eligible STAY frame-game post-window dropbacks the slope is reported with a looser band, [0.6, 1.4]. |
| V5 | Season offsets | Mean out-of-fold residual by season on eligible dropbacks. FLAG if any season has \|mean\| > 0.05. If flagged, S6 is given equal weight to P in the write-up. |
| V6 | **Pre-hit placebo** | Same contrast as P on pre_res: DIAG − STAY under (b+fixes), Welch. **FAIL if p < 0.05. CAUTION if \|placebo\| ≥ 0.5 × \|P\|**, whatever the p. Also reported for the other three sets, and with the minimum detectable difference (2.8 × the placebo SE). **Consequence:** on FAIL or CAUTION, P is not read as a concussion effect, because it may include a pre-existing difference that the change score removes. Interpretation then rests on S1 and S2, which adjust for the pre-window. |
| V7 | Precision | SE ratio SE(P) / SE(change score) on the same games, per set. "Tighter" means a ratio < 1. Reported, with no threshold. |
| V8 | Single-game dependence | Under (b+fixes) and (m), compare P with the change score on two counts: (1) the largest absolute shift from dropping one DIAG game; (2) the shift from dropping 2023_13_DET_NO (in m) and 2012_12_PIT_CLE. "Less dependent" means smaller on both. Note from §1 that this is largely foreseeable. |

**Overall reading, fixed now.** The model-based baseline "helps" only if all three hold:
1. V7 shows a ratio < 1 under (b+fixes);
2. V6 shows neither FAIL nor CAUTION;
3. V3 and V4 pass.

If precision improves but V6 fails or cautions, the narrower interval belongs to a design that does not remove a pre-existing difference, and it does not show that later-diagnosed QBs did worse because of the hit.

## 7. Scripts and outputs

- `01_reproduce.py`: rebuilds the frame and asserts V1. Writes `out/dropbacks.parquet`, `out/frame.parquet`, `out/sets.json` and `out/01_changescore.csv`. Already run.
- `02_features.py`: builds `out/features.parquet`. Already run.
- `03_models.py`: leave-one-season-out fits, references and selection, plus the V2 asserts and V3–V5. Writes `out/03_models.log`, `out/03_model_fit.csv` and `out/preds.parquet`. It computes no group contrast.
- `04_estimates.py`: P, V6–V8, S1–S7, I1–I3, DIAG − LOWER, eras and leave-one-out. Writes `out/04_estimates.log` and CSVs.
- `RESULTS.md`: plain-language write-up.

**Deviations.** After this file is complete, the primary specification will not change. Any deviation will be stated in RESULTS.md with its reason, and the pre-specified version will still be reported.
