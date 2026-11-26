# Game-clock timing check of the QB removal results: RESULTS (EXPLORATORY)

Run: 2026-11-02, after `PLAN.md` was written (17:59:29Z). DEV seasons 2009–2023 only. Every table was read with a
`season ∈ [2009, 2023]` filter, and asserts checked it; no 2024/2025 row was loaded into any computation.

Code:
- `explore_timing_qb/q1_timing_qb.py` is the planned analysis. It imports the verbatim frozen `e2b`, `cluster_ols`,
  `label_sets` and `removal_rows` from `explore_otherinj/ycommon.py`, read-only, with bytecode writing off.
  `qcommon.py` holds verbatim copies of `pval`, `cr1_cells` and `cr1_cells_V`.
- `q2_addendum.py` is a post-hoc addendum; see Deviations.

Outputs are in `explore_timing_qb/out/` (`q1_log.txt` and `q2_log.txt` are the full logs).

## Bottom line

The QB results split in two:
- **Group comparisons: explained by timing.** These compare diagnosed QB-games with other QB-games (statistic 2 HEAD
  vs uninjured, and 3b HEAD vs other-injury). They fail the same way the non-QB A5/A6b did. Diagnosed QBs' removal
  rate per dropback climbs about 9× faster over the game than undiagnosed starters' (+0.9 pp vs +0.1 pp per 10 game
  minutes). At the same game clock, statistic 2 drops from +2.0 pp to +0.2 pp (stratified) or +0.5 pp (regression).
  A time-aligned permutation expects +1.9 pp from timing alone, against +2.0 pp observed.
- **S4 (violent vs quiet dropbacks within the same diagnosed QB-games): does not shrink at the same clock.**
  Clock-adjusted estimates are +0.17 to +0.22 against the unadjusted +0.155. Violent and quiet dropbacks occur at
  almost the same game times (mean minute 26.0 vs 24.4). The S4 gap is present in both halves.
- **S4's formal verdict is still "partly timing".** The adjusted estimates are only borderline significant
  (game-clustered p 0.04–0.07). The adjustment rests on very few plays: 31 violent DECIDED dropbacks, 1–5 per clock
  bin. The time-aligned band-path permutation puts the null mean at +0.074, about half of S4, with a centred
  p of 0.21.
- **Why the methods disagree on S4.** The disagreement is real, but the permutation null partly absorbs a genuine
  late-game effect (see "Why the S4 methods disagree").

In short, the per-snap "diagnosed QBs are removed more in blowouts than uninjured QBs" contrast is a timing artefact.
The within-game violent-vs-quiet S4 contrast survives the clock adjustment in size, but remains underpowered and
borderline significant, as it was before.

## Reproduction check: PASS

Every unadjusted DEV number was reproduced from the frozen `e2b` (verbatim, source-checked) and `cluster_ols`. The
comparison was against `explore_otherinj/out/y2_stats.csv` (frame a, primary) and, for S4, against
`audit/out/a2_inference_s4_dev.txt`. Estimate, independent p, game- and QB-clustered SE/p, and G all agree within
1e-9, for all quarters and Q1–3 (`out/q0_reproduction.csv`).

| stat | est | p indep | p game (G) | p QB (G) |
|---|---|---|---|---|
| S4 | +0.154849 | 0.0544 | 0.0373 (78) | 0.0358 (63) |
| 2-HEAD | +0.020068 | 0.1168 | 0.0446 (4,056) | 0.0362 (472) |
| 1-ANH | +0.036625 | 0.0510 | 0.0591 (435) | 0.0275 (131) |
| 3a HEAD − ANH | +0.118224 | 0.1526 | 0.1217 (509) | 0.1212 (142) |
| 3b HEAD − ANH | +0.012746 | 0.3296 | 0.2184 (509) | 0.1991 (142) |

## Main table: unadjusted vs clock-adjusted (5-minute bins + OT bin, all quarters)

How to read the table:
- **Strat** is the within-bin DiD (DDD for 3a), averaged with weights equal to treated-group plays per bin.
  Treated plays are violent dropbacks for S4 and 1-ANH, HEAD-game dropbacks for 2-HEAD and 3b, and violent dropbacks
  in HEAD games for 3a.
- **Reg** is the X×decided coefficient from `miss ~ X*d + C(bin)*X + C(bin)*d`. For 3a the model is the same with
  everything interacted with h.
- **95% CI and p** are CR1, clustered by game. The QB-clustered p is in brackets.
- **Permutation** uses 2,000 draws with seed 20261102. For S4 and 1-ANH it is the `audit/a2` method; for 2-HEAD, 3a
  and 3b it is the `explore_timing` adaptation. The perm p is two-sided and centred on the null mean; the
  a2-convention p, |x| ≥ |obs|, is in brackets.

| stat | unadjusted [95% CI], p game | clock-adj. strat [95% CI] | p game [QB] | clock-adj. reg [95% CI] | p game [QB] | perm. null mean | obs − null | perm. p [a2-style] |
|---|---|---|---|---|---|---|---|---|
| **S4** | +0.155 [+0.009, +0.301], 0.037 | **+0.173** [−0.006, +0.353] | 0.058 [0.060] | **+0.217** [+0.010, +0.423] | 0.040 [0.041] | +0.074 | +0.081 | 0.21 [0.11] |
| **2-HEAD** | +0.020 [+0.000, +0.040], 0.045 | **+0.002** [−0.020, +0.024] | 0.84 [0.83] | **+0.005** [−0.022, +0.032] | 0.69 [0.68] | **+0.019** | +0.001 | 0.89 [0.43] |
| 1-ANH | +0.037 [−0.001, +0.075], 0.059 | +0.027 [−0.007, +0.062] | 0.12 [0.12] | +0.039 [−0.001, +0.078] | 0.053 [0.055] | +0.005 | +0.032 | 0.025 [0.012] |
| 3a HEAD − ANH | +0.118 [−0.031, +0.268], 0.122 | +0.140 [−0.044, +0.324] | 0.14 [0.14] | +0.191 [−0.018, +0.399] | 0.073 [0.076] | +0.026 | +0.093 | 0.098 [0.048] |
| 3b HEAD − ANH | +0.013 [−0.008, +0.033], 0.218 | −0.007 [−0.031, +0.017] | 0.59 [0.55] | −0.002 [−0.030, +0.026] | 0.91 [0.90] | +0.012 | +0.001 | 0.92 [0.45] |

Q1–3:

| stat | unadjusted, p game | strat (p game) | reg (p game) | perm null mean | perm p [a2-style] |
|---|---|---|---|---|---|
| S4 | +0.184, 0.123 | +0.166 (0.101) | +0.212 (0.068) | +0.034 | 0.060 [0.037] |
| 2-HEAD | +0.017, 0.279 | −0.000 (0.995) | +0.005 (0.75) | +0.019 | 0.89 [0.54] |
| 1-ANH | +0.024, 0.336 | +0.011 (0.60) | +0.023 (0.35) | +0.007 | 0.39 [0.25] |
| 3a | +0.160, 0.186 | +0.132 (0.20) | +0.185 (0.11) | +0.012 | 0.026 [0.018] |
| 3b | +0.011, 0.489 | −0.009 (0.56) | −0.001 (0.97) | +0.013 | 0.88 [0.56] |

### Dropped bins

A bin is dropped when any of its cells is empty. This matters a lot for the violent-play statistics.

**S4, 5-minute bins:**
- Bins 0–2 (the first 15 minutes) have 0 violent DECIDED dropbacks.
- Bins 9 and 11 have 0 violent CLOSE dropbacks. The OT bin has 0 violent DECIDED dropbacks.
- Only 7 bins and 735 of 1,339 rows remain. The unadjusted S4 on those rows is +0.198.

The retained bin DiDs, each resting on 1–5 violent DECIDED plays:

| bin | 3 | 4 | 5 | 6 | 7 | 8 | 10 |
|---|---|---|---|---|---|---|---|
| DiD | −0.09 | −0.18 | +0.42 | +0.06 | +0.25 | +0.28 | +0.29 |

The 10-minute bins keep 1,015 rows and give strat +0.157 (p 0.057) and reg +0.171 (p 0.083).

**Other statistics:**
- **2-HEAD and 3b:** bins 0–1 and OT are dropped because HEAD QB-games have no DECIDED dropbacks in the first 10
  minutes. That removes 320 HEAD rows. The unadjusted 2-HEAD on the retained rows is +0.012.
- **3a:** bins 0, 1, 2, 9, 11 and OT are dropped.

### Permutation details

- **S4 (a2 method):** pool of 80 diagnosed QB-games. This includes one QB-game with only MID rows, exactly as in
  a2's own frame. The null mean +0.074 matches a2's +0.071 (5,000 draws, seed 20261101), and the a2-style p of
  0.107 matches a2's 0.101.
- **Self-alignment check:** each statistic, recomputed using every QB-game's own path, reproduces the observed value.
- **Alignment on OT-corrected elapsed time** instead of raw `game_seconds_remaining` gives the same results:
  - S4: null mean +0.073, p 0.196 [0.099].
  - 1-ANH: null mean +0.005, p 0.023 [0.012].
- **Group permutations:** pool sizes are 8,930 QB-games (2-HEAD) and 533 (3a, 3b), each with 79 HEAD QB-games.

## Sensitivities (`out/q1_clock_adjusted.csv`; game-clustered p)

| stat | binning | quarters | strat est (p) | reg est (p) | bins kept / rows in dropped bins |
|---|---|---|---|---|---|
| S4 | 2-min + OT | all | +0.181 (0.059) | +0.176 (0.107) | 12 / 794 |
| S4 | 2-min | Q1–3 | +0.202 (0.047) | +0.200 (0.087) | 11 / 622 |
| S4 | 10-min + OT | all | +0.157 (0.057) | +0.171 (0.083) | 5 / 324 |
| S4 | 10-min | Q1–3 | +0.162 (0.122) | +0.201 (0.098) | 4 / 320 |
| 2-HEAD | 2-min + OT | all | +0.006 (0.63) | +0.007 (0.63) | 24 / 41,583 |
| 2-HEAD | 2-min | Q1–3 | +0.005 (0.78) | +0.006 (0.71) | 17 / 40,632 |
| 2-HEAD | 10-min + OT | all | +0.002 (0.89) | +0.007 (0.60) | 5 / 36,026 |
| 2-HEAD | 10-min | Q1–3 | −0.001 (0.93) | +0.005 (0.76) | 4 / 35,075 |
| 1-ANH | 2-min + OT | all | +0.033 (0.075) | +0.041 (0.043) | 26 / 1,570 |
| 1-ANH | 2-min | Q1–3 | +0.017 (0.46) | +0.024 (0.34) | 19 / 1,526 |
| 1-ANH | 10-min + OT | all | +0.026 (0.24) | +0.036 (0.081) | 6 / 44 |
| 1-ANH | 10-min | Q1–3 | +0.012 (0.67) | +0.019 (0.46) | 5 / 0 |
| 3a | 2-min + OT | all | +0.167 (0.081) | +0.159 (0.146) | 12 / 6,620 |
| 3a | 2-min | Q1–3 | +0.177 (0.082) | +0.178 (0.126) | 11 / 4,524 |
| 3a | 10-min + OT | all | +0.125 (0.142) | +0.134 (0.178) | 5 / 2,257 |
| 3a | 10-min | Q1–3 | +0.137 (0.203) | +0.181 (0.142) | 4 / 2,209 |
| 3b | 2-min + OT | all | −0.001 (0.96) | +0.002 (0.89) | 24 / 2,643 |
| 3b | 2-min | Q1–3 | −0.002 (0.90) | +0.002 (0.92) | 17 / 2,595 |
| 3b | 10-min + OT | all | −0.007 (0.53) | −0.001 (0.97) | 5 / 2,257 |
| 3b | 10-min | Q1–3 | −0.010 (0.50) | −0.001 (0.96) | 4 / 2,209 |

**Post-hoc: linear and quadratic clock adjustment keeping every row** (`out/q6_linear_clock.csv`). The model is
`miss ~ X*d + X*t + d*t`, plus `X*t² + d*t²` for the quadratic version. For 3a, everything is interacted with h.

| stat | linear, all quarters (p game) | quadratic, all quarters (p game) | linear Q1–3 (p) |
|---|---|---|---|
| S4 | +0.170 [−0.006, +0.346] (0.058) | +0.168 (0.072) | +0.190 (0.114) |
| 2-HEAD | +0.003 (0.79) | +0.007 (0.61) | +0.005 (0.78) |
| 1-ANH | +0.039 (0.050) | +0.040 (0.047) | +0.023 (0.38) |
| 3a | +0.130 (0.153) | +0.128 (0.177) | +0.168 (0.170) |
| 3b | −0.004 (0.75) | −0.001 (0.96) | −0.001 (0.94) |

Every clock adjustment, whatever its form, leaves S4, 1-ANH and 3a at about their unadjusted size. Every one brings
2-HEAD and 3b to about 0.

## Descriptives

**Removal rate per dropback by 5-minute bin**, CLOSE + DECIDED rows (`out/q4_rate_by_bin.csv`; all-rows version
there too):

| bin | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| diagnosed (HEAD) | .006 | .013 | .020 | .022 | .035 | .048 | .037 | .071 | .028 | .058 | .052 | .047 |
| undiagnosed starters | .001 | .002 | .002 | .002 | .002 | .003 | .003 | .004 | .007 | .009 | .009 | .003 |
| uninjured (stat-2 ref.) | .003 | .005 | .005 | .006 | .005 | .006 | .005 | .007 | .010 | .011 | .010 | .003 |
| other-injury (ANH) | .011 | .011 | .008 | .010 | .014 | .013 | .020 | .017 | .015 | .021 | .024 | .012 |

Linear slope per 10 game-minutes:

| group | slope |
|---|---|
| diagnosed | +0.0088 |
| undiagnosed starters | +0.0010 |
| uninjured | +0.0007 |
| other-injury | +0.0018 |

HEAD cells hold 64–186 dropbacks per bin, and the OT bin has only 4.

**Mean game minute of CLOSE vs DECIDED rows** (`out/q4_timing_balance.csv`):

| group | CLOSE: mean minute | CLOSE: Q4/OT share | DECIDED: mean minute | DECIDED: Q4/OT share | DECIDED share |
|---|---|---|---|---|---|
| diagnosed (HEAD) | 19.0 | 4.9% | 40.8 | 47.4% | 25.5% |
| undiagnosed starters | 22.1 | 11.5% | 41.5 | 43.5% | 40.1% |
| uninjured | 22.4 | 11.8% | 41.9 | 45.1% | 41.6% |
| other-injury (ANH) | 21.3 | 10.8% | 42.3 | 47.0% | 37.1% |

Diagnosed QBs' DECIDED dropbacks come about 22 minutes after their CLOSE ones. Their dropbacks are also front-loaded:
they have few late dropbacks, because many are removed. Combined with their steep hazard, this produces the
statistic-2 gap, just as for A5/A6b.

**S4: do violent dropbacks occur later than quiet ones?** Barely.

In HEAD games:

| | mean minute | Q4/OT share | DECIDED share |
|---|---|---|---|
| violent (n = 112) | 26.0 | 15.2% | 27.7% |
| quiet (n = 1,227) | 24.4 | 15.8% | 25.4% |

Within band, violent dropbacks sit about 1–2 minutes later: CLOSE 19.7 vs 18.9, DECIDED 42.3 vs 40.6. The pattern is
similar in other-injury and uninjured games.

What differs is how removal after a violent dropback changes over the game in HEAD games (post-hoc,
`out/q6_violent_slopes.csv`). The slope is +0.027 per 10 min for violent dropbacks against +0.007 for quiet ones.
That slope comes from the DECIDED cells, not from the clock. Within each half, the gap persists:

| HEAD games | removal rate, violent | removal rate, quiet |
|---|---|---|
| 1st half, CLOSE | .066 (n 61) | .019 (n 745) |
| 1st half, DECIDED | .286 (n 7) | .022 (n 90) |
| 2nd half + OT, CLOSE | .050 (n 20) | .041 (n 171) |
| 2nd half + OT, DECIDED | .208 (n 24) | .036 (n 221) |

The within-half DiDs are +0.22 (1st half) and +0.16 (2nd half). Late violent CLOSE dropbacks are *not* removed more
often than early ones (.050 vs .066).

## Why the S4 methods disagree

Both methods target the same question, but each has a weakness:
- **Stratification** compares plays at the same clock. It must drop the bins where violent plays occur in only one
  band, and those bins hold 45% of the rows. The linear-clock model avoids dropping anything and agrees (+0.170).
- **The time-aligned permutation** keeps each diagnosed QB's own removal-over-time profile and only redraws the band
  path. Violent DECIDED dropbacks in diagnosed games are removal-heavy and late, so any genuine score effect raises
  the late-game removal rate after violent plays. Under random band paths, those late plays are DECIDED most of the
  time anyway. The null therefore re-absorbs part of a real effect, and its mean (+0.074) is an upper bound on pure
  timing rather than a clean timing estimate. This is not a problem when the stratified estimate is ≈ 0, as it is
  for 2-HEAD and 3b and was for A5/A6b, because the two methods then agree.
- **Q1–3 S4:** the permutation null mean falls to +0.034 and the excess is +0.150 (a2-style p 0.037, centred 0.060).

Honest reading: the timing explanation that killed A5/A6b and statistic 2 does not account for S4. But S4 was
borderline before adjustment, and it is still borderline. The adjusted estimates have p 0.04–0.07, the permutation
p is 0.10–0.21, and it all rests on 31 violent DECIDED plays from 21 games (7 removals).

## Verdicts (rule fixed in PLAN.md; `out/q5_verdicts.csv`)

Rule:
- **Explained:** adjusted ≤ 0.25 × unadjusted, or perm null mean ≥ obs.
- **Survives:** adjusted ≥ 0.5 × unadjusted, with game p < 0.05 and perm (centred) p < 0.05.
- **Partly:** anything else.

The less favourable of the strat and reg verdicts is reported.

| stat | quarters | strat (ratio, p) | reg (ratio, p) | perm (null mean vs obs, p) | **verdict** |
|---|---|---|---|---|---|
| S4 | all | 1.12×, 0.058 | 1.40×, 0.040 | 0.074 < 0.155, 0.21 | **Partly timing**: no shrinkage; fails only on p (strat 0.058, perm 0.21) |
| S4 | Q1–3 | 0.90×, 0.10 | 1.15×, 0.068 | 0.034 < 0.184, 0.060 | **Partly timing**: no shrinkage; p ≥ 0.05 |
| 2-HEAD | all | 0.11×, 0.84 | 0.27×, 0.69 | 0.0187 vs 0.0201, 0.89 | **Explained by timing** |
| 2-HEAD | Q1–3 | −0.00×, 0.995 | 0.32×, 0.75 | 0.0187 ≥ 0.0171 | **Explained by timing** |
| 1-ANH | all | 0.74×, 0.12 | 1.05×, 0.053 | 0.005 < 0.037, 0.025 | **Partly timing**: mostly holds; p ≥ 0.05 |
| 1-ANH | Q1–3 | 0.46×, 0.60 | 0.99×, 0.35 | 0.007 < 0.024, 0.39 | **Partly timing** |
| 3a | all | 1.18×, 0.14 | 1.61×, 0.073 | 0.026 < 0.118, 0.098 | **Partly timing**: no shrinkage; never significant |
| 3a | Q1–3 | 0.82×, 0.20 | 1.15×, 0.11 | 0.012 < 0.160, 0.026 | **Partly timing**: no shrinkage; p ≥ 0.05 |
| 3b | all | −0.52×, 0.59 | −0.13×, 0.91 | 0.0116 vs 0.0127, 0.92 | **Explained by timing** |
| 3b | Q1–3 | −0.78×, 0.56 | −0.06×, 0.97 | 0.0131 ≥ 0.0112 | **Explained by timing** |

As anticipated in the plan:
- **"Partly timing" for S4, 1-ANH and 3a** comes from significance, not shrinkage. Their clock-adjusted point
  estimates are at or above the unadjusted values under every binning and under the linear and quadratic clock
  models. 1-ANH, 3a and 3b were not significant even before adjustment.
- **2-HEAD and 3b** are, like A5/A6b, explained by timing.

## Deviations from PLAN.md

1. **Post-hoc addendum (`q2_addendum.py`, `out/q6_*`)**, written after seeing that S4's 5-minute stratification
   drops 604 of 1,339 rows. It adds:
   - a linear and a quadratic game-clock LPM that keeps every row;
   - violent-vs-quiet removal slopes and half × band removal rates.

   Neither feeds a verdict.
2. **Path sort for the a2 permutation:** a stable sort by `game_seconds_remaining`, where a2 used the pandas default.
   The self-alignment check reproduced the observed S4 exactly, so tie order had no effect.
3. **a2 pool size:** the S4 pool has 80 QB-games against 79 analysed. One diagnosed QB-game has only MID rows; it
   is in a2's own frame too, so it was kept as a donor and target, and contributes no CLOSE/DECIDED rows.
4. **Extra outputs not named in the plan:** the "all rows incl. MID" removal-rate table, the OT-corrected-time a2
   permutation, the a2-style p next to the centred p, and the explanation section for the S4 disagreement. All are
   descriptive.
5. **Nothing else deviated.** No rows lacked a clock value. Only one dropback had a missing `wp`; as in `e2b`, it
   falls in MID. OT appears as qtr 5 only. The reproduction passed before any new number was computed.

Hard rules kept:
- Only 2009–2023 rows were loaded.
- Nothing was written outside `explore_timing_qb/`. `explore_otherinj/__pycache__` timestamps are unchanged.
- No network, no commit, no player names.
- `KEY_DO_NOT_OPEN.csv` was not opened.
