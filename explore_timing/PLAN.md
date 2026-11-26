# Timing check for A5 / A6b — PLAN (written before any computation)

Written: 2026-11-02T17:43:50Z (19:43:50 local). EXPLORATORY: all of 2016–2023 has already been analysed (official v2 run,
commit aff4b0d). Nothing here changes any confirmatory result. Seasons 2016–2023 only; no network; everything outside
`explore_timing/` is read-only; no commit.

## Question

The official v2 POOLED (DEV + SEALED) run found two per-play effects (`allpos_extension/sealed_v2/OUTPUT_v2_run.txt`):

- **A5**: (DECIDED − CLOSE) × (concussed − uninjured), regular starters, removal rate (`miss`) per play: +0.0105,
  game-clustered p = 0.0038 (Q1–3: +0.0127, p = 0.0014).
- **A6b**: (DECIDED − CLOSE) × (concussed − other-injury [ALL-NON-HEAD, anyfield]) per play: +0.0082, p = 0.0267
  (Q1–3: +0.0107, p = 0.0081).

Objection: DECIDED states occur late; a concussed player's removal hazard may rise over the game more than the
comparison group's. Test whether A5 and A6b survive when the comparison is made at the same game clock.

## Data

- Read (never write) the official POOLED v2 analysis cache `allpos_extension/sealed_v2/cache/analysis_POOLED_V2/`:
  `pg_dev.parquet` (player-games, v2 label rule already applied through `dq`), `frame_{2016..2023}.parquet`
  (player-play rows with `miss`, `bcode`, `q13`, `game_seconds_remaining`), `paths_{y}.parquet` (team-side band paths).
  These are the frames the official POOLED statistics were computed from (DEV + SEALED, minority-team duplicate fix
  applied in the split builds).
- Samples exactly as v1 `a4_stats.py::samples()` (default arguments): eligible = `in_part` & part_side ∈ {O, D} &
  ~`dq` & grp ∈ {SKILL, OL, FRONT, DB}; regular = `part_started` & `prev4_n` ≥ 2 & `share4` ≥ 0.80.
  - group 1 (both statistics) = regular & `conc`.
  - A5 group 0 = regular & `uninj`. A6b group 0 = regular & `nonhead_any`. Position groups: all four (POOLED+OL).
- Rows: `miss` ≥ 0 and band ∈ {CLOSE (bcode 0), DECIDED (bcode 1)} (MID dropped), as `rowsel()`.
- Clock: `game_seconds_remaining` (gsr) from the frame. Quarter: `qtr` from `allpos_extension/tables/team_plays.parquet`
  (seasons 2016–2023, de-duplicated on (game_id, play_id)), because in overtime gsr counts down within OT
  (checked: qtr 5 gsr ∈ [2, 900]), so OT must be identified by `qtr == 5`. Rows with missing gsr or qtr are dropped
  from the clock analyses and counted.
- Code: `cr1_cells`, `cluster_ols`, `did_cells`, `pval` copied verbatim from `allpos_extension/analysis/acommon.py`
  into `explore_timing/tcommon.py` (no import of the pipeline modules, so nothing is written outside this folder).

## Step 0 — reproduction check (must pass before any new analysis)

Recompute the POOLED primary A5 (POOLED+OL) and A6b (POOLED+OL), all quarters and Q1–3, from the cache with the v1
cell DiD and CR1 (game and player clusters). Compare to `analysis_POOLED_V2/out/a4_stats.csv`:
estimate and clustered p (game, player) must agree to 1e-10. Expected: A5 +0.0105 (p 0.0038), A6b +0.0082 (p 0.0267).
If it fails, stop and diagnose (rebuild into `explore_timing/` with the same code if the cache is unusable).

## Analyses (A5 and A6b each; all quarters, plus Q1–3)

### 1. Primary: clock-stratified DiD

- Bins: 5-minute bins of regulation elapsed time, bin = min(floor((3600 − gsr)/300), 11) for qtr 1–4 (12 bins), plus
  one overtime bin (qtr 5).
- Within each bin: cell DiD = (r[DEC, g1] − r[DEC, g0]) − (r[CLOSE, g1] − r[CLOSE, g0]).
- Combined estimate: weighted average of bin DiDs, weight_b = n(g1 rows, CLOSE, b) + n(g1 rows, DEC, b).
  Bins with any of the four cells empty are dropped and listed.
- Inference for the weighted estimate (implementation detail added here): fully saturated cell-means model
  (bin × group × band cells) with CR1 covariance from `cr1_cells` (design = identity on cells); the weighted estimate
  is a fixed linear contrast c'μ of the cell means (weights treated as fixed), SE = sqrt(c'Vc). Game clusters
  (primary), player clusters (sensitivity).
- Regression: linear probability model miss ~ group + decided + group×decided + C(bin) + C(bin)×group + C(bin)×decided
  on the same rows (bins with an empty cell dropped). Fit by `cr1_cells` with the cell-level design (identical to
  row-level OLS; checked against `cluster_ols` on a row-level subsample). Report the group×decided coefficient with CR1
  SE clustered by game (primary) and by player (sensitivity).
- The two will differ: the regression weights bins by the conditional variance of the group×decided interaction
  (roughly the harmonic-type precision of the four cell counts, dominated by the small group-1 cells and by bins with a
  balanced CLOSE/DEC split), the stratified estimate by group-1 play counts. Any gap is explained by tabulating the
  per-bin DiDs and both weight sets.

### 2. Time-aligned permutation (audit/a2 idea, adapted)

- Pool of donors: all player-games in group 1 ∪ group 0 (all four position groups), each carrying the band path of its
  own (game_id, team, part_side) from `paths_{y}.parquet`.
- Time axis for alignment: elapsed time t = 3600 − gsr in qtr 1–4; in OT t = 3600 + (L − gsr), L = 600 if the game's
  maximum OT gsr ≤ 600 else 900.
- Group-1 rows used: all its rows with `miss` ≥ 0 and finite t, including MID rows (band is reassigned).
- Each draw: every group-1 player-game gets a donor drawn uniformly from the pool (without replacement within a draw);
  each of its rows receives the donor path's band at the nearest-t play (ties → the later-index play, as a2); rows
  whose new band is MID are dropped. Group-0 rows keep their real bands. Statistic = the unadjusted DiD
  (DECIDED − CLOSE) × (g1 − g0), all quarters and Q1–3 (by the row's own quarter), from the same draws.
- 2,000 draws, `np.random.default_rng(20261102)`, a fresh generator for each of A5 and A6b.
- Report: observed (real bands; must equal the unadjusted DiD up to rows with missing clock), null mean,
  observed − null mean ("timing-corrected" excess), null SD, two-sided p. Primary two-sided p is centred on the null:
  mean(|x − null mean| ≥ |obs − null mean|). Also reported: the a4 convention mean(|x| ≥ |obs|) and the one-sided
  mean(x ≥ obs).

### 3. Sensitivities (weighted-stratified estimate and regression, game- and player-clustered)

- 2-minute bins: min(floor((3600 − gsr)/120), 29) + OT bin.
- 10-minute bins: min(floor((3600 − gsr)/600), 5) + OT bin.
- Quarter fixed effects: bins = qtr (1–5).
- Q1–3 only (rows with q13 == 1) for every binning above (the Q1–3 version of the primary is reported alongside it).

### 4. Descriptive timing balance

- Group-1 vs group-0 rows by 5-minute bin × band (counts, shares of the group's rows, DEC share within bin), and the
  mean elapsed time of DEC and CLOSE rows by group.
- Removal rate by bin × group (pooled over bands) to show whether group 1's hazard rises over the game more steeply.
- Per-bin DiDs with both weight sets.

## Interpretation (fixed in advance)

Applied to the all-quarters primary (and separately reported for Q1–3), for each of A5 and A6b:

- **Survives timing**: clock-adjusted estimate ≥ 0.5 × unadjusted, with game-clustered p < 0.05, AND time-aligned
  permutation p (primary, centred) < 0.05.
- **Explained by timing**: clock-adjusted estimate ≈ 0 — operationalised as ≤ 0.25 × unadjusted (including negative) —
  OR the permutation null mean ≥ the observed value.
- **Partly timing**: anything else (positive but shrinks by more than half, or p ≥ 0.05).
- Precedence: "Explained" is checked first, then "Survives", else "Partly".
- "Clock-adjusted estimate" is evaluated twice: (a) weighted-stratified estimate with its own game-clustered p,
  (b) regression coefficient with its game-clustered p. The reported verdict is the less favourable of (a) and (b)
  (order Explained < Partly < Survives); both are shown.

## Outputs

`explore_timing/t1_timing.py` (single script), `explore_timing/out/*.csv|txt`, `explore_timing/RESULTS.md`
(bottom line, main table, sensitivities, timing balance, verdicts, deviations). No player names anywhere.
