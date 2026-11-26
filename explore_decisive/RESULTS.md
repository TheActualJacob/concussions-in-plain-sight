# Decisive-moment event study: RESULTS (EXPLORATORY)

Run 2026-11-02, after `PLAN.md` was written (18:07:48Z). Code: `d1_events.py` (game-level events, no outcomes),
`d2_stats.py` (estimates, CR1, permutations), `d3_checks.py` (independent recomputation), `d4_figure.py` (figure), and
`dcommon.py` (verbatim copy of `explore_timing/tcommon.py`). Logs and tables are in `out/` (`d2_results_all.csv`,
`d2_log_all.txt`, `d3_checks.txt`, `null_*.npy`, `fig_event_study.png`). Data: v2 POOLED frames (2016–2023,
read-only), the game play sequence from `allpos_extension/tables/team_plays.parquet`, and pbp score/turnover flags
(2009–2023). QB data: `tables/qb_dropbacks` and `qb_games`, filtered to season ≤ 2023 at load and asserted. No 2024+
file was opened.

## Bottom line

There is no sign that concussed players' removal jumps at the moment a game becomes decided. In the primary design
(the first score or turnover that pushes the game past |wp − 0.5| > 0.35, ±5 game-minutes), the concussed − uninjured
change in removal rate is **−0.36 pp** (95% CI −2.56 to +1.84; clustered p 0.75; permutation p 0.75). The same holds
against other-injury players (−0.20 pp) and in every window and crossing sensitivity (all |DiD| ≤ 1.8 pp, all
p ≥ 0.27). The only positive estimate with p < 0.10 is the clock-bin control in the horizon-clean variant, which rests
on 22 concussed player-games (+4.2 pp, p 0.07); the RD-slope control in that same variant points the other way
(−7.0 pp, p 0.09). However, only **54 concussed player-games** are on the field just before such a moment. That is
below the pre-stated threshold of about 60, so by the plan's own rule **the primary design is uninformative**. The
all-crossings version has 208 concussed player-games and is also flat (+0.28 pp, CI −1.00 to +1.55; trend-corrected
+0.03 pp, permutation p 0.97). It rules out a jump of more than about 1.5 pp, which would roughly double the concussed
pre-event rate of about 2% per play. It cannot rule out a jump the size of the original unadjusted A5 (+1.05 pp). The QB
version is uninformative: only 14 diagnosed QB-games are at risk.

## Counts and power (reported before the results, as planned)

| | non-QB (2016–2023) | QB starters (2009–2023) |
|---|---|---|
| games with a primary (score/turnover) decisive event | 635 of 2,191 | 1,282 of 4,060 |
| concussed / diagnosed player-games in such a game | 90 | 22 |
| **…on field in the 5-min pre-window (at risk)** | **54** (threshold ~60 → **uninformative**) | **14** (→ **uninformative**) |
| …of those with ≥ 1 post-window row | 41 | 9 |
| comparison player-games at risk | uninjured 10,391; other-injury 996 | undiagnosed 2,182 |
| at-risk concussed, all-crossings design (W = 5) | 208 | 68 |

Forward-crossing causes, 2016–2023: 403 scoring plays, 210 turnovers, 22 within a scoring sequence (try or kickoff right
after a score). The other 1,516 crossings had another cause, mostly ordinary run or pass plays that drift wp past
0.85, and 40 games never became DECIDED. Primary events fall in Q1 52, Q2 238, Q3 172, Q4 172, OT 1. For at-risk
players the primary event comes at a median of 28.1 elapsed minutes for concussed players (IQR 19–35) and 31.9 for
uninjured players (IQR 23–46).

## Main table

DiD = (post − pre) × (group 1 − group 0), in miss rate per play.
- The 95% CI and p are CR1, clustered by game.
- The permutation randomly permutes event times across the design's games and uses each game's nearest play: 2,000
  draws, seed 20261102.
- "Trend-corr." is the observed DiD minus the permutation null mean.
- "Clock bins" adds 5-minute elapsed-time bin × group and bin × period controls. "RD slope" adds a group-specific linear
  trend in relative minutes.

### Non-QB, concussed − uninjured

| design | at-risk conc / uninj | DiD [95% CI] | p | perm null mean | trend-corr. | perm p | clock bins (p) | RD slope (p) |
|---|---|---|---|---|---|---|---|---|
| **primary: score/TO, ±5 min** | 54 / 10,391 | **−0.0036** [−0.0256, +0.0184] | 0.75 | +0.0007 | −0.0043 | 0.75 | +0.0021 (0.88) | −0.0424 (0.12) |
| ±3 min | 48 / 8,723 | −0.0178 [−0.0524, +0.0168] | 0.31 | +0.0013 | −0.0192 | 0.31 | −0.0096 (0.67) | −0.0456 (0.23) |
| ±8 min | 59 / 11,484 | +0.0076 [−0.0115, +0.0266] | 0.44 | +0.0024 | +0.0052 | 0.62 | +0.0087 (0.43) | −0.0223 (0.28) |
| ±6 side plays | 60 / 11,591 | −0.0129 [−0.0361, +0.0102] | 0.27 | −0.0029 | −0.0100 | 0.43 | −0.0125 (0.32) | −0.0048 (0.83) |
| all crossings, ±5 min | 208 / 36,838 | +0.0028 [−0.0100, +0.0155] | 0.67 | +0.0025 | +0.0003 | 0.97 | +0.0013 (0.85) | −0.0194 (0.15) |
| horizon-clean pre, ±8 min | 22 / 4,022 | −0.0009 [−0.0442, +0.0424] | 0.97 | +0.0018 | −0.0027 | 0.90 | +0.0420 (0.07) | −0.0697 (0.09) |

### Non-QB, concussed − other-injury

| design | at-risk conc / other | DiD [95% CI] | p | trend-corr. | perm p |
|---|---|---|---|---|---|
| **primary ±5 min** | 54 / 996 | **−0.0020** [−0.0244, +0.0204] | 0.86 | −0.0024 | 0.85 |
| ±3 min | 48 / 834 | −0.0178 [−0.0531, +0.0175] | 0.32 | −0.0188 | 0.32 |
| ±8 min | 59 / 1,122 | +0.0079 [−0.0113, +0.0271] | 0.42 | +0.0059 | 0.58 |
| ±6 side plays | 60 / 1,121 | −0.0121 [−0.0357, +0.0115] | 0.32 | −0.0099 | 0.45 |
| all crossings | 208 / 3,357 | +0.0048 [−0.0082, +0.0177] | 0.47 | +0.0024 | 0.73 |
| horizon-clean ±8 | 22 / 427 | −0.0025 [−0.0459, +0.0409] | 0.91 | −0.0065 | 0.77 |

### Each group's own post − pre (miss rate per play; CR1 p)

| design | concussed pre → post (Δ, p) | uninjured pre → post (Δ, p) | other-injury pre → post (Δ, p) |
|---|---|---|---|
| primary ±5 | 0.0220 → 0.0171 (−0.0049, 0.66) | 0.0040 → 0.0027 (−0.0013, 0.0006) | 0.0098 → 0.0069 (−0.0030, 0.10) |
| ±3 | 0.0366 → 0.0171 (−0.0196, 0.27) | 0.0045 → 0.0028 (−0.0017, 0.003) | 0.0093 → 0.0076 (−0.0018, 0.50) |
| ±8 | 0.0186 → 0.0257 (+0.0072, 0.47) | 0.0034 → 0.0030 (−0.0004, 0.17) | 0.0085 → 0.0077 (−0.0008, 0.57) |
| ±6 plays | 0.0303 → 0.0152 (−0.0152, 0.20) | 0.0048 → 0.0026 (−0.0022, < 0.001) | 0.0108 → 0.0077 (−0.0031, 0.07) |
| all crossings | 0.0195 → 0.0221 (+0.0026, 0.69) | 0.0031 → 0.0030 (−0.0001, 0.51) | 0.0096 → 0.0075 (−0.0021, 0.03) |

Removal does not rise after the decisive moment in any group. Uninjured and other-injury players' rates fall slightly.
`miss` looks forward, so pre-window plays near the event are partly scored by absence after it. The horizon-clean
version removes that overlap, but it leaves only 22 concussed player-games.

### QB: diagnosed − undiagnosed (starters primary; all QB-games in brackets)

| design | at-risk diag / undiag | DiD [95% CI] | p | trend-corr. | perm p | diagnosed pre → post |
|---|---|---|---|---|---|---|
| **primary ±5 min** | 14 / 2,182 | **−0.0936** [−0.1739, −0.0133] | 0.022 | −0.0936 | 0.014 | 0.093 → 0.000 (4 of 43 → 0 of 33 dropbacks) |
| ±3 min | 10 / 1,784 | −0.0701 [−0.1549, +0.0148] | 0.11 | −0.0741 | 0.14 | 0.069 → 0.000 |
| ±8 min | 17 / 2,452 | −0.0539 [−0.1149, +0.0071] | 0.08 | −0.0582 | 0.045 | 0.069 → 0.015 |
| ±6 team dropbacks | 18 / 2,505 | −0.0645 [−0.1127, −0.0162] | 0.009 | −0.0643 | 0.013 | 0.065 → 0.000 |
| all crossings ±5 | 68 / 6,947 | −0.0034 [−0.0361, +0.0294] | 0.84 | −0.0044 | 0.78 | 0.028 → 0.025 |
| all QB-games, primary | [14 / 2,259] | [−0.0906, p 0.027] | | [−0.0915] | [0.015] | |

The QB primary is significantly **negative**, which is the opposite of the score hypothesis. It rests on 4 removals in
14 QB-games, all before the event. With the < 60 rule that design is uninformative. The one adequately sized QB
variant (all crossings, 68 diagnosed QB-games) is flat: −0.34 pp, CI −3.6 to +2.9.

## Placebos (±5 min; concussed − uninjured; QB diagnosed − undiagnosed starters)

| placebo | sample | at-risk g1 / g0 | DiD [95% CI] | p | trend-corr. | perm p |
|---|---|---|---|---|---|---|
| close-keeping score (last TD/FG/safety before DECIDED that leaves the game CLOSE) | non-QB | 182 / 28,392 | +0.0092 [−0.0029, +0.0212] | 0.14 | +0.0071 | 0.26 |
| reverse crossing, all causes (DECIDED → not-decided) | non-QB | 157 / 27,885 | −0.0090 [−0.0239, +0.0058] | 0.23 | −0.0111 | 0.16 |
| reverse crossing, score/turnover | non-QB | 19 / 4,162 | −0.0237 [−0.0517, +0.0044] | 0.10 | −0.0229 | 0.28 |
| close-keeping score | QB | 52 / 5,301 | −0.0017 [−0.0291, +0.0257] | 0.90 | −0.0035 | 0.81 |
| reverse crossing, all causes | QB | 57 / 5,272 | +0.0156 [−0.0212, +0.0524] | 0.41 | +0.0152 | 0.38 |
| reverse crossing, score/turnover | QB | 5 / 871 | not estimable: no removals in diagnosed cells | | | |

Neither placebo shows a jump that would need explaining. The "comparable jump" criterion does not apply, because the
primary is not positive. For the record, the close-keeping-score placebo (+0.92 pp, n.s.) is numerically larger than
the primary (−0.36 pp). That is the noise level of this design at these sample sizes.

## Figure

![event study](out/fig_event_study.png)

`out/fig_event_study.png` shows the miss rate per play in 2-minute bins of game time relative to the primary event,
for the 54 at-risk concussed and 10,391 at-risk uninjured player-games, with game-clustered 95% CIs.
- Concussed rates are noisy: 81–134 plays per bin. They peak in the bin just before the event (6 removals in 124
  plays) and again 4–8 minutes after it. There is no step at 0.
- Uninjured rates are flat at 0.25–0.55%.
- Bins before −5 minutes are biased low by construction, because a player who must be on the field in the pre-window
  cannot have been removed much earlier.

## Verdict (rule fixed in PLAN.md)

| sample / comparison | at-risk g1 | primary DiD [95% CI] | clustered p | perm p | placebos | **verdict** |
|---|---|---|---|---|---|---|
| non-QB, concussed − uninjured | 54 (< 60) | −0.0036 [−0.0256, +0.0184] | 0.75 | 0.75 | no jump | **Not detected. Uninformative by the power rule (54 < 60).** |
| non-QB, concussed − other-injury | 54 (< 60) | −0.0020 [−0.0244, +0.0204] | 0.86 | 0.85 | no jump | **Not detected. Uninformative (54 < 60).** |
| QB, diagnosed − undiagnosed | 14 (< 60) | −0.0936 [−0.1739, −0.0133] | 0.022 | 0.014 | no jump | **Uninformative (14 < 60).** The estimate is negative, so it gives no support for a score effect. |

**What the CIs rule out.** In the primary, the upper bound is +1.84 pp. In the adequately powered all-crossings
version (208 concussed), it is +1.55 pp (trend-corrected +0.03 pp). The design therefore excludes a removal jump of
about 1.5–2 pp or more at the decisive moment, which is roughly a doubling of the concussed pre-event rate of about 2%
per play. It does **not** exclude effects of the size of the original unadjusted A5 (+1.05 pp) or anything smaller.
This agrees with `explore_timing/`: there is no positive score dependence, but the data cannot rule out a small one.

## Deviations from PLAN.md

1. **Frame-to-sequence mapping.** For the play-count windows and the horizon reconstruction, frame rows are mapped to
   their side sequence by (game, play, unit = `part_side`), not by `pg.team`. In 30 player-games (1,974 rows), `pg.team`
   differs from the per-play team that `a2_frames.py` used to build `pos`. All rows map, and frame `pos` equals the
   cached `paths` pos for every row. The rebuilt side sequence equals the cached `paths` exactly.
2. **QB-game rows.** `qb_games` has 7 QB-games split across two rows by a name variant. They were merged (`first_db` =
   min, `diagnosed` = max) so the dropback merge is 1:1.
3. **Additions not in the plan (descriptive only, not used for any verdict):**
   - an uninjured − other-injury comparison, in the CSV only;
   - a self-alignment check: the permutation machinery with each game's own event time reproduces the observed DiD to
     within 0.0009, with the small differences coming from tied clock times (tie → the later play);
   - an independent pandas recomputation of the primary non-QB and QB DiDs, which matches to 1e-10 (`out/d3_checks.txt`).
4. **QB score/turnover reverse placebo.** Every diagnosed cell is 0, so the DiD and SE are not meaningful. It is
   reported as not estimable.
5. **Figure.** 2-minute bins, as planned. Their edges do not line up with the ±5-minute window (the bin centred at −5
   covers −6 to −4). The `mid` column in `out/d2_figdata_all.csv` is wrong for pre-event bins. The figure script
   recomputes the bin centres (pre bin b covers [2b, 2b + 2), post bin b covers (2b − 2, 2b]).
6. **At-risk counts.** These count player-games with any on-field pre-window row, including rows whose `miss` is
   censored, as planned. The concussed count (54) is the same whether or not censored-only player-games are counted.
   For uninjured players it is 10,391 against 10,255.

7. **Smoke tests.** While debugging the engine I ran it with 10 permutation draws, which displayed outcomes. Their
   outputs were deleted. The plan was not changed after that, and every reported number comes from the single
   2,000-draw run (`out/d2_log_all.txt`).

Hard rules kept:
- seasons ≤ 2023, asserted at every load;
- no network, no downloads;
- nothing written outside `explore_decisive/`;
- `run_v2.py` not run; the key file not opened;
- no commit; no player names in outputs.
