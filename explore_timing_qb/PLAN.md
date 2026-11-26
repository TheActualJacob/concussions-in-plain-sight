# Game-clock timing check of the QB removal results: PLAN (written before any computation)

Written: 2026-11-02T17:59:29Z (19:59:29 local). EXPLORATORY. Nothing here changes the pre-registration or its
official sealed output. **Seasons 2009–2023 only** (DEV window): every load filters `season <= 2023` (pyarrow read
filter, plus `season >= 2009`) and asserts it; no statistic is ever computed on 2024/2025 rows. Everything outside
`explore_timing_qb/` is read-only. No network, no API calls, `/opt/homebrew/bin/python3 -I`, no commit, no player names.
`video_coding/KEY_DO_NOT_OPEN.csv` is not opened.

## Question

`explore_timing/RESULTS.md` showed the non-QB per-play score effects (A5/A6b) vanish once DECIDED and CLOSE plays are
compared at the same game clock, because concussed players' removal hazard rises through the game and DECIDED states
come late. Does the same happen for the QB statistics?

## Data and definitions (frozen, frame (a))

- `tables/qb_dropbacks.parquet` and `tables/qb_games.parquet`, read with `season` filter 2009–2023, asserted.
- Removal rows: `explore_otherinj/ycommon.py::removal_rows()` (same construction as the frozen `e2b`: QB absent from
  the team's next 2 dropbacks; CLOSE |wp−0.5| ≤ 0.20, DECIDED > 0.35, MID dropped from the DiDs).
- QB-game labels: primary specification of `explore_otherinj` (`ycommon.label_sets("primary", ...)`, strict W−1,
  precedence HEAD > HEAD-OTHER > body). HEAD = the frozen diagnosed set. UNINJ = QB-games with no new episode of any
  category. ALL-NON-HEAD (ANH) = LOWER ∪ UPPER ∪ TORSO ∪ RESIDUAL.
- Code reuse: `ycommon` (verbatim frozen `e2b`, checked by `verify_frozen_copies()`, plus `cluster_ols`,
  `label_sets`, `removal_rows`) and `explore_otherinj/y2_stats.py` helpers (`gameflag`, `with_flag`) are imported
  read-only with `sys.dont_write_bytecode = True` (nothing written there). `prereg/final_run.py` is NOT imported (it
  would execute the sealed run); the verbatim copy is used. `cr1_cells`, `cr1_cells_V`, `pval` are copied from
  `explore_timing/tcommon.py`.
- Clock: `game_seconds_remaining` (gsr) and `qtr` are columns of `qb_dropbacks` (no join needed). Elapsed time
  t = 3600 − gsr in qtr 1–4; in OT (qtr 5, where gsr counts down within OT) t = 3600 + (L − gsr), L = 600 if the
  game's max OT gsr in raw pbp (`data_raw/nflverse/pbp_{2009..2023}.parquet`, read-only, columns game_id, play_id,
  season, qtr, game_seconds_remaining) is ≤ 600, else 900. Rows with missing gsr/qtr are dropped from clock analyses
  and counted.

## Statistics (DEV 2009–2023, frame (a), primary spec)

| id | rows | X (treated = 1) | estimand |
|---|---|---|---|
| S4 (= statistic 1 HEAD) | non-MID rows of HEAD QB-games | violent dropback | (DEC − CLOSE) × (violent − quiet) |
| 1-ANH | non-MID rows of ANH QB-games | violent | same |
| 2-HEAD | HEAD ∪ UNINJ QB-games | HEAD game | (DEC − CLOSE) × (HEAD − UNINJ) |
| 3b | HEAD ∪ ANH QB-games | HEAD game | (DEC − CLOSE) × (HEAD − ANH) |
| 3a | HEAD ∪ ANH QB-games | violent, h = HEAD game | (DEC − CLOSE) × (violent − quiet) × (HEAD − ANH) |

## Step 0: reproduction (must pass before anything else)

Recompute each statistic with the frozen `e2b` and `cluster_ols` exactly as `explore_otherinj/y2_stats.py` does, all
quarters and Q1–3, and compare estimate, independent p, game-clustered p, QB-clustered p to
`explore_otherinj/out/y2_stats.csv` (frame a, primary) within 1e-9. Also S4 against `audit/out/a2_inference_s4_dev.txt`
(+0.1548, indep p 0.0544, game p 0.0373, QB p 0.0358, to the printed precision). Expected: S4 +0.155 (0.054 / 0.037),
2-HEAD +0.020 (game p 0.045), 1-ANH +0.037 (0.059), 3a +0.118 (0.122), 3b +0.013 (0.218). If anything fails: stop and
report.

## Clock adjustment

### (a) Clock-stratified DiD
- Bins: 5-minute regulation bins, bin = min(floor((3600 − gsr)/300), 11) for qtr 1–4, plus one OT bin (qtr 5).
- Within each bin, the cell DiD (S4, 1-ANH, 2-HEAD, 3b: 4 cells) or the cell DDD (3a: 8 cells,
  DiD_HEAD,bin − DiD_ANH,bin). Bins with any empty cell are dropped and listed; the unadjusted estimate on the retained
  rows is reported alongside.
- Weighted average with weight_b = treated-group rows in bin b (CLOSE + DECIDED): violent dropbacks for S4 and 1-ANH;
  HEAD-game rows for 2-HEAD and 3b; violent dropbacks in HEAD games for 3a.
- Inference: the weighted estimate is a fixed linear contrast of saturated cell means; CR1 covariance of the cell
  means from `cr1_cells_V` (identity design); SE = sqrt(c'Vc). Game clusters primary, QB clusters (passer id)
  sensitivity. 95% CI = est ± 1.96 SE.
- Regression (saturated LPM, fitted on cell sums with `cr1_cells`, identical to row OLS):
  - S4, 1-ANH, 2-HEAD, 3b: `miss ~ X*decided + C(bin)*X + C(bin)*decided`; report the X:decided coefficient.
  - 3a: `miss ~ (violent*decided + C(bin)*violent + C(bin)*decided) * h`; report violent:decided:h (equals the
    difference of the two groups' clock-adjusted statistic-1 regressions on the retained bins).
  - CR1 by game (primary) and by QB.

### (b) Time-aligned band-path permutation (2,000 draws, `np.random.default_rng(20261102)`, fresh RNG per statistic)
- **S4 and 1-ANH: the `audit/a2` method** as coded there: the category's QB-games are permuted among themselves
  (without replacement); each target QB-game's rows (all removal rows incl. MID) take the band of the donor game's team
  path (all of the donor team's dropbacks in that game, sorted by gsr) at the nearest gsr (a2 tie rule); MID dropped;
  statistic = the unadjusted DiD. All-quarters and Q1–3 statistics come from the same draws (Q1–3 by the row's own
  qtr). Sensitivity: the same with alignment on OT-corrected elapsed t instead of raw gsr.
- **2-HEAD, 3b, 3a: the `explore_timing` adaptation**: donor pool = group-1 ∪ group-0 QB-games with ≥1 analysed row;
  in each draw every HEAD QB-game gets a donor drawn uniformly without replacement; its rows (incl. MID) take the
  donor team path's band at the nearest elapsed t (ties → later index, as a2); group-0 rows keep their real bands.
  Statistic = the unadjusted DiD (2-HEAD, 3b) or DDD (3a). Path = all of the donor team's dropbacks in that game.
- Report: observed, null mean, null SD, observed − null mean, two-sided p centred on the null mean
  (mean(|x − μ| ≥ |obs − μ|), primary, as `explore_timing`), and the a4/a2 convention mean(|x| ≥ |obs|).
- Self-alignment check: own path reproduces the observed statistic (up to clock ties).

## Sensitivities
- 2-minute bins (30 + OT) and 10-minute bins (6 + OT), stratified and regression, game and QB clusters.
- Q1–3 only (qtr ≤ 3) for 5-, 2- and 10-minute bins; Q1–3 permutation from the same draws.

## Descriptives
- Removal rate per dropback (CLOSE + DECIDED rows, and all rows incl. MID) by 5-minute bin for: diagnosed (HEAD)
  QB-games; undiagnosed starters (QB-game not HEAD, and the QB took his team's first dropback of the game, the
  PRESPEC §5 starter definition); UNINJ; ANH. Linear slope of removal rate per 10 game-minutes.
- Mean game minute (elapsed t / 60) and Q4/OT share of CLOSE vs DECIDED rows, per group.
- S4 specifically: violent vs quiet dropbacks in HEAD games: mean game minute overall and by band, Q4/OT share,
  DECIDED share; same for ANH games.

## Verdict rule (fixed now; applied to all quarters, Q1–3 reported alongside)
Evaluated separately for (i) the stratified estimate and (ii) the regression coefficient, each with its
game-clustered p, together with the time-aligned permutation (centred p, null mean):
- **Explained by timing** (checked first): clock-adjusted estimate ≈ 0, operationalised as ≤ 0.25 × unadjusted
  (including negative), OR permutation null mean ≥ observed.
- **Survives timing**: clock-adjusted estimate ≥ 0.5 × unadjusted AND game-clustered p < 0.05 AND permutation p < 0.05.
- **Partly timing**: anything else (positive but shrinks by more than half, or p ≥ 0.05).
The reported verdict is the less favourable of (i) and (ii) (Explained < Partly < Survives); both shown.
Note: an unadjusted statistic that was not itself significant (1-ANH, 3a, 3b) cannot "survive" under this rule; the
verdict then says whether the clock adjustment shrinks the point estimate.

## Outputs
`explore_timing_qb/q1_timing_qb.py` (single script, + `qcommon.py`), `explore_timing_qb/out/*`,
`explore_timing_qb/RESULTS.md` (bottom line, main table, sensitivities, descriptives, verdicts, deviations).
