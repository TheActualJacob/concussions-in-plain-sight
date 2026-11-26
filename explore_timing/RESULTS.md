# Timing check for A5 / A6b: RESULTS (EXPLORATORY)

Run: 2026-11-02, after `PLAN.md` was written (17:43:50Z). Code: `explore_timing/t1_timing.py` (+ `tcommon.py`, verbatim
copies of the pipeline's `pval`/`cluster_ols`/`cr1_cells`/`did_cells`). Log and tables: `explore_timing/out/`.
Data: the official v2 POOLED cache (`allpos_extension/sealed_v2/cache/analysis_POOLED_V2`, DEV + SEALED, 2016–2023),
read-only; quarter from `allpos_extension/tables/team_plays.parquet` (2016–2023). Exploratory: 2016–2023 was already
fully analysed, so none of this is confirmatory.

## Bottom line

Neither per-play effect survives a same-clock comparison. Comparing DECIDED with CLOSE plays inside the same 5-minute
window of game time brings A5 from +1.05 pp to −0.05 pp (stratified) or −0.27 pp (regression), and A6b from +0.82 pp
to +0.01 pp or −0.35 pp. The clock-adjusted 95% CIs for A5 exclude the original +1.05 pp. The time-aligned
permutation says the same thing a different way: if concussed players get random band paths lined up on the game
clock, so that score state is unrelated to them except through timing, the DiD we would expect is +1.09 pp for A5 and
+0.85 pp for A6b. Those equal or exceed what was observed. The mechanism is visible in the raw data. Concussed
regulars' removal rate per play climbs steeply over the game (about 0.5% in the first 5 minutes, 4–7% in the fourth
quarter, about +0.8 pp per 10 game-minutes, against +0.2 pp for uninjured regulars). Their DECIDED plays sit about 20
minutes later in the game than their CLOSE plays, so the unadjusted DiD reads this rise as score dependence. The verdict
for both A5 and A6b, all quarters and Q1–3: **explained by timing**.

## Reproduction check: PASS

The official POOLED A5 (POOLED+OL) and A6b (POOLED+OL) were recomputed from the cached frames (v1 cell DiD + CR1).
Estimates, game-clustered SEs, and game- and player-clustered p all match `analysis_POOLED_V2/out/a4_stats.csv`
within 1e-10, as do n player-games (326 / 40,969 and 326 / 4,111) (`out/t0_reproduction.csv`).

| stat | quarters | est | p (game) | p (player) |
|---|---|---|---|---|
| A5 | all | +0.010498 | 0.003847 | 0.002537 |
| A5 | Q1–3 | +0.012727 | 0.001433 | 0.000798 |
| A6b | all | +0.008160 | 0.026672 | 0.021177 |
| A6b | Q1–3 | +0.010704 | 0.008124 | 0.005743 |

## Main table: unadjusted vs clock-adjusted (5-minute bins + OT bin)

Clock-adjusted estimates are shown two ways:
- **Strat** is the within-bin DiD averaged with weights equal to group-1 (concussed) plays per bin. The plan names this the primary.
- **Reg** is the group×decided coefficient from `miss ~ g*d + C(bin)*g + C(bin)*d`.

95% CIs and p are CR1, clustered by game (player-clustered p in brackets).

The permutation uses 2,000 draws with seed 20261102. Its p is two-sided and centred on the null mean. The a4-style |x| ≥ |obs| p is in brackets.

| stat | quarters | unadjusted (official) | clock-adj. strat [95% CI] | p game [player] | clock-adj. reg [95% CI] | p game [player] | perm. null mean | obs − null | perm. p [a4-style] |
|---|---|---|---|---|---|---|---|---|---|
| A5 | all | +0.0105 [+0.0034, +0.0176], p 0.004 | **−0.0005** [−0.0086, +0.0075] | 0.89 [0.90] | **−0.0027** [−0.0119, +0.0066] | 0.57 [0.58] | **+0.0109** | −0.0004 | 0.89 [0.55] |
| A5 | Q1–3 | +0.0127 [+0.0049, +0.0206], p 0.001 | +0.0008 [−0.0077, +0.0093] | 0.85 [0.85] | −0.0006 [−0.0106, +0.0094] | 0.91 [0.91] | +0.0118 | +0.0009 | 0.80 [0.39] |
| A6b | all | +0.0082 [+0.0009, +0.0154], p 0.027 | **+0.0001** [−0.0081, +0.0082] | 0.99 [0.99] | **−0.0035** [−0.0129, +0.0058] | 0.46 [0.46] | **+0.0085** | −0.0003 | 0.92 [0.53] |
| A6b | Q1–3 | +0.0107 [+0.0028, +0.0186], p 0.008 | +0.0018 [−0.0069, +0.0105] | 0.68 [0.69] | −0.0011 [−0.0112, +0.0091] | 0.84 [0.84] | +0.0098 | +0.0009 | 0.80 [0.39] |

Permutation null 95% range (all quarters): A5 [+0.0052, +0.0170], A6b [+0.0027, +0.0147]. The observed values sit near
the middle. Each statistic used 326 concussed player-games and 13,098 group-1 rows (MID rows included, then
reassigned). The self-alignment check passed: using each player-game's own path reproduces the observed DiD, to within
1e-5 in Q1–3 because of tied clock values.

**Dropped bins (all quarters):** the OT bin, because group 1 has 9 CLOSE and 0 DECIDED OT rows. The unadjusted DiD on
the retained rows is +0.0106 for A5 and +0.0083 for A6b, essentially the official values, so the drop does not drive
the change.

**Why strat and reg differ:** The regression coefficient equals, exactly (asserted to 1e-9), a precision-weighted
average of the bin DiDs, with weights 1/Σ(1/n_cell). Those weights follow the scarce concussed-DECIDED cells.
- **Strat** puts 30% of its weight on the first 10 minutes. There concussed players have only 2 + 29 DECIDED plays, and
  those bin DiDs are slightly negative.
- **Reg** gives those bins about 2% of its weight and concentrates on bins 4–9. There DiDs are mixed, with bins 6, 7
  and 9 negative.

Both weightings land near zero. Per-bin detail is in `out/t1_bin_detail.csv`.

A5 per-bin DiDs (5-minute bins, all quarters):
- **Bins 0–5:** −0.004, −0.012, +0.027, +0.014, +0.005, +0.006.
- **Bins 6–11:** −0.013, −0.020, −0.001, −0.038, +0.010, +0.005.

There is no consistent positive within-window gap.

## Sensitivities (clock-adjusted; game-clustered p)

| stat | binning | quarters | strat est (p) | reg est (p) | bins kept / dropped |
|---|---|---|---|---|---|
| A5 | 2-min + OT | all | −0.0019 (0.64) | −0.0031 (0.52) | 28 / [0, 1, OT] |
| A5 | 2-min | Q1–3 | −0.0002 (0.96) | −0.0010 (0.85) | 21 / [0, 1] |
| A5 | 10-min + OT | all | −0.0012 (0.75) | −0.0024 (0.61) | 6 / [OT] |
| A5 | 10-min | Q1–3 | +0.0001 (0.99) | −0.0002 (0.98) | 5 / none |
| A5 | quarter FE | all | +0.0050 (0.47) | −0.0011 (0.81) | 4 / [OT] |
| A5 | quarter FE | Q1–3 | +0.0073 (0.34) | +0.0014 (0.78) | 3 / none |
| A6b | 2-min + OT | all | −0.0017 (0.68) | −0.0042 (0.39) | 28 / [0, 1, OT] |
| A6b | 2-min | Q1–3 | +0.0003 (0.94) | −0.0017 (0.74) | 21 / [0, 1] |
| A6b | 10-min + OT | all | +0.0003 (0.95) | −0.0033 (0.49) | 6 / [OT] |
| A6b | 10-min | Q1–3 | +0.0020 (0.64) | −0.0007 (0.88) | 5 / none |
| A6b | quarter FE | all | +0.0033 (0.64) | −0.0027 (0.57) | 4 / [OT] |
| A6b | quarter FE | Q1–3 | +0.0057 (0.47) | +0.0001 (0.98) | 3 / none |

Notes on the sensitivities:
- The 2-minute and 10-minute bins agree with the 5-minute result.
- **Quarter fixed effects** are the only setting where the stratified estimate keeps about half of the unadjusted value (A5 +0.0050, A6b +0.0033), and neither is significant. A quarter is too coarse: within Q2 and Q4, DECIDED plays still fall later than CLOSE plays. The quarter-FE regression is ≈ 0.
- **Dropping bins in the 2-minute version:** in the first 4 minutes concussed players have no DECIDED plays. Dropping those bins alone moves the unadjusted DiD to +0.0082 (A5).

## Descriptive timing balance (`out/t4_timing_balance.csv`)

Mean elapsed game time of analysed rows, and the share of those rows in Q4 or OT:

| group | CLOSE: mean elapsed | CLOSE: Q4/OT share | DECIDED: mean elapsed | DECIDED: Q4/OT share |
|---|---|---|---|---|
| concussed regulars (g1) | 16.7 min | 4.2% | 36.7 min | 26.0% |
| uninjured regulars (A5 g0) | 20.9 min | 9.4% | 40.9 min | 41.6% |
| other-injury regulars (A6b g0) | 20.0 min | 8.4% | 40.4 min | 39.5% |

Removal rate per play by 5-minute bin, pooled over CLOSE and DECIDED (bins 0–11 cover regulation):

| bin | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| concussed | .005 | .010 | .012 | .017 | .022 | .029 | .024 | .031 | .046 | .048 | .044 | .035 |
| uninjured | .001 | .002 | .002 | .002 | .003 | .004 | .002 | .003 | .003 | .006 | .011 | .019 |
| other-injury | .004 | .005 | .006 | .005 | .007 | .011 | .006 | .009 | .010 | .011 | .019 | .026 |

Linear slope per 10 game-minutes: concussed +0.0084, uninjured +0.0018, other-injury +0.0025.

DECIDED share within bin (concussed / uninjured):

| bin | 0 | 2 | 4 | 6 | 8 | 10 | 11 |
|---|---|---|---|---|---|---|---|
| concussed | 0.1% | 5.5% | 26% | 57% | 65% | 71% | 74% |
| uninjured | 0.0% | 5.6% | 26% | 51% | 64% | 78% | 70% |

How to read this:
- **Within a bin, DECIDED exposure is well balanced** between the groups.
- **Across bins it is not.** Concussed players' plays are front-loaded: 57% of their CLOSE+DECIDED rows fall in the first 25 minutes, against 42% for uninjured players. Concussed players' DECIDED plays are concentrated in bins 5–10, which is exactly where their removal rate is highest.

## Verdict (rule fixed in PLAN.md)

| stat | quarters | strat rule | reg rule | permutation | **verdict** |
|---|---|---|---|---|---|
| A5 | all | adj −0.0005 ≤ 0.25×0.0105 → Explained | adj −0.0027 → Explained | null mean 0.0109 ≥ obs 0.0105 → Explained | **Explained by timing** |
| A5 | Q1–3 | +0.0008 ≤ 0.0032 → Explained | −0.0006 → Explained | null 0.0118 < obs 0.0127, p 0.80 | **Explained by timing** |
| A6b | all | +0.0001 ≤ 0.0020 → Explained | −0.0035 → Explained | null mean 0.0085 ≥ obs 0.0082 → Explained | **Explained by timing** |
| A6b | Q1–3 | +0.0018 ≤ 0.0027 → Explained | −0.0011 → Explained | null 0.0098 < obs 0.0107, p 0.80 | **Explained by timing** |

### Caveats

- **Same-clock CIs.** A same-clock comparison cannot rule out a small genuine score dependence. The clock-adjusted
  CIs reach about +0.8 pp (strat) for A5 and A6b, all quarters. Even so, the A5 CIs exclude the original +1.05 pp. For
  A6b the strat upper bound (+0.82 pp) only just reaches the original +0.82 pp, and the regression CI (upper +0.58 pp)
  excludes it.
- **Few early DECIDED plays.** Concussed DECIDED plays in the first 20 minutes are rare (186 rows), so the early bins
  add little information.
- **Absolute scale.** The DiD is on the absolute (percentage-point) scale. Any group whose baseline removal rate is
  higher and rises over the game produces a positive absolute DiD whenever DECIDED plays come later. Concussed players
  are exactly such a group: removal is concentrated after the injury event, which happens at some point during the
  game.

## Deviations from PLAN.md

1. **Permutation donor pool.** It was implemented as group-1 ∪ group-0 player-games with at least one analysed row
   (A5: 41,295 = 326 + 40,969; A6b: 4,437 = 326 + 4,111). These are the same player-games that define the official
   n. The plan's wording was "all player-games in group 1 ∪ group 0". Regular player-games with no analysed row were
   not used as donors.
2. **Additions not in the plan (descriptive only):** the per-group linear slope of removal rate on elapsed time, and
   the self-alignment check of the permutation. Neither feeds a verdict.
3. Nothing else deviated. No missing clock or quarter values (0 rows dropped for clock). The `q13 == (qtr ≤ 3)`
   consistency check passed. The row-level `cluster_ols` and cell CR1 for the 5-minute regression agree to 2e-12 on a
   one-sixth game subsample (297,926 rows).

Hard rules kept: 2016–2023 only, no network, nothing written outside `explore_timing/`, no commit, no player names.
