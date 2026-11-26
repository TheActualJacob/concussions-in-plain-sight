# Decisive-moment event study — PLAN (written before any outcome was computed)

Written: 2026-11-02T18:07:48Z (20:07:48 local). EXPLORATORY. 2016–2023 (non-QB) and 2009–2023 (QB) have already been
analysed in full, so nothing here is confirmatory. Before writing this plan I looked only at file schemas and at the
code that builds the frames (`a2_frames.py`, `02_team_plays.py`, `prepare.py`, `e2b_did.py`, `explore_timing/*`). No
outcome (`miss`) has been tabulated for this design. Any later change is logged under "Deviations" in `RESULTS.md`.

Hard rules: seasons ≤ 2023 only (asserted at every load; no 2024+ file opened); no network; everything outside
`explore_decisive/` is read-only; `run_v2.py --execute-sealed-once` is never run; `video_coding/KEY_DO_NOT_OPEN.csv` is
never opened; no commit; no player names in any output. Python: `/opt/homebrew/bin/python3 -I` (analysis, hand-rolled
inference), `/usr/local/bin/python3 -I` (one matplotlib figure).

## Question

Does the removal hazard of concussed players jump at the moment a game becomes decided, relative to uninjured (and
other-injury) players at the same moment? The windows on either side of the moment are minutes apart, so game-clock
timing (the confounder found in `explore_timing/RESULTS.md`) is nearly identical before and after.

## Data (all read-only)

- Non-QB frames: official v2 POOLED cache `allpos_extension/sealed_v2/cache/analysis_POOLED_V2/` — `pg_dev.parquet`,
  `frame_{2016..2023}.parquet` (`pgid, game_id, play_id, game_seconds_remaining, miss`). Samples as v1
  `a4_stats.py::samples()` / `explore_timing/t1_timing.py`: eligible = `in_part` & `part_side` ∈ {O, D} & ~`dq` &
  `grp` ∈ {SKILL, OL, FRONT, DB}; regular = `part_started` & `prev4_n` ≥ 2 & `share4` ≥ 0.80.
  Groups: concussed = regular & `conc`; uninjured = regular & `uninj`; other-injury = regular & `nonhead_any`
  (the A6b comparator).
- Game play sequence and wp: `allpos_extension/tables/team_plays.parquet` (seasons filtered 2009–2023 at load, asserted),
  one row per pbp play (`is_home` rows), ordered by `play_id`; `wp` = possession-team wp (the same field the frozen
  `bcode` band is built from); `qtr`, `game_seconds_remaining`, `play_type`.
- Event type flags: `data_raw/nflverse/pbp_{2009..2023}.parquet` (read-only, columns `touchdown, safety,
  field_goal_result, extra_point_result, two_point_conv_result, defensive_two_point_conv, interception, fumble_lost`),
  merged on (game_id, play_id).
- QB: `tables/qb_dropbacks.parquet` + `tables/qb_games.parquet`, filtered to season ≤ 2023 at load and asserted.
  Outcome = frozen e2b `miss_next`: the QB is the passer on neither of the next 2 team dropbacks (rows with < 2
  subsequent team dropbacks are censored and dropped).
- Inference helpers: `cr1_cells`, `cluster_ols`, `pval` copied from `explore_timing/tcommon.py` (itself a verbatim copy of
  `acommon.py`) into `explore_decisive/dcommon.py`.

## Definitions

**Clock.** Elapsed time t (seconds) = 3600 − gsr in quarters 1–4; in OT t = 3600 + (L − gsr), L = 600 if the game's
max OT gsr ≤ 600 else 900 (as `t1_timing.py`). Relative time r = (t − t_e)/60 minutes.

**Game sequence and band state.** All team_plays rows of the game (one per pbp play with a play_type), ordered by
play_id. State of play i: lev_i = |wp_i − 0.5| (wp is pre-snap). DECIDED if lev > 0.35; not-decided otherwise; NaN wp
is "not DECIDED" (as the frozen band, where NaN → MID) and is skipped when looking for the first DECIDED play.

**Decisive event (forward crossing).** j = the first play in the game with finite wp and lev > 0.35, provided j is not
the game's first play. Event play e = the play immediately before j in the game sequence (the play "after which" the
game is decided; all plays before j are not-decided by construction). Only the first crossing is used.
- *Primary: score-or-turnover crossings.* e is a scoring play (touchdown, safety, made FG, good PAT, successful 2-pt
  conversion, defensive 2-pt) or a turnover (interception, fumble lost); OR e is an extra-point / 2-pt attempt / kickoff
  and one of the 2 preceding sequence plays was a scoring play (same scoring sequence).
- *Sensitivity: all crossings* (any cause, incl. turnover on downs, long gains, clock).

**Windows.** For a player-game in the event's game: pre = his on-field side rows with play_id < pid_e and t ≥ t_e − W;
post = his rows with play_id > pid_e and t ≤ t_e + W. The event play's own row is excluded. W ∈ {5 (primary), 3, 8}
minutes. Play-count alternative: pre = his rows on the 6 team side-of-ball plays (his side's sequence, `paths` pos)
immediately before the event, post = his rows on the 6 team side plays immediately after.

**At risk.** A player-game enters a design only if he has ≥ 1 on-field row (any `miss`, incl. censored) in that design's
pre-window. Outcome rows: `miss` ≥ 0 (frozen censoring). No requirement on post rows (a player removed in the pre-window
legitimately has none).

**Outcome.** Frozen v2 per-play `miss` (absent for the rest of the drive and all of the team's next drive on his side).

## Estimands and inference

Per-play cell rates, rows pooled within group × period (the v1 cell-DiD convention):
- **Primary:** DiD = (post − pre) × (concussed − uninjured).
- Also: (post − pre) × (concussed − other-injury); each group's own post − pre.
- **CR1 clustered by game** (hand-rolled `cr1_cells` with the 2×2 saturated design; for the own post − pre, the 2-cell
  design). Two-sided normal p.
- **Permutation (shuffle the event time):** within each design, the vector of event times {t_e} is randomly permuted
  across the design's games; each game's placebo event is its sequence play nearest the assigned time (tie → later
  play). This keeps the game-clock distribution of event times exactly and breaks the link to the score. At-risk sets
  and windows are rebuilt each draw; statistic = the same raw DiD. 2,000 draws, `np.random.default_rng(20261102)`,
  fresh generator per design; concussed − uninjured and concussed − other-injury from the same draws. Reported: null
  mean (= the DiD expected from within-window clock trends alone), obs − null mean ("trend-corrected"), null 95%
  range, and two-sided p centred on the null mean: p = (1 + #{|null − m| ≥ |obs − m|}) / (B + 1).
- **Robustness (clustered by game):**
  (a) game-clock bin controls — LPM `miss ~ g*post + C(bin)*g + C(bin)*post`, bin = 5-minute elapsed bins of regulation
  + one OT bin (bins with an empty cell dropped), coefficient on g×post;
  (b) RD-style trend control — `miss ~ g + post + g×post + r + g×r` (group-specific linear slope in relative minutes),
  coefficient on g×post.
- **Horizon-clean sensitivity** (because `miss` is forward-looking, a pre-window row near the event can be scored by
  absence after the event): W = 8, keeping only pre rows whose miss horizon (end of the team's next drive on his side,
  reconstructed from team_plays exactly as `a2_frames.py` and checked against `paths`) ends before the event play.
  At-risk = on field in the W = 8 pre-window.

## Placebos (same estimands and inference, primary W = 5)

1. **Close-keeping scores.** Per game, the last scoring play (TD, FG, safety) that occurs before the game's first
   DECIDED play (or anywhere in the game if it never becomes DECIDED), such that every sequence play up to and
   including the first non-ST play after the score is not DECIDED, and that first non-ST play after the score is CLOSE
   (lev ≤ 0.20). One per game.
2. **Reverse crossings.** The first DECIDED → not-decided crossing after the first forward crossing: j' = first play
   after j with finite wp and lev ≤ 0.35 whose preceding finite-wp play had lev > 0.35; event = the play before j'.
   All causes (used for the verdict); score-or-turnover subset reported as secondary. Removal of concussed players is
   expected NOT to jump here.

A placebo "shows a comparable jump" if its trend-corrected concussed − uninjured estimate (obs − perm null mean) is ≥ 50%
of the primary's trend-corrected estimate AND its permutation p or clustered p < 0.10. (Only meaningful if the primary
is positive.)

## QB version

Rows: QB dropbacks 2009–2023 (season ≤ 2023 asserted at load; nothing computed on 2024–25). QB-games restricted to
starters (`first_db` == 0, the QB took his team's first dropback) — primary; all QB-games — sensitivity. Groups:
diagnosed vs undiagnosed QB-games (`qb_games.diagnosed`). Events from the same game-sequence / pbp construction
(2009–2023). Windows on the QB's own dropbacks; at-risk = ≥ 1 own dropback in the pre-window; outcome `miss_next` ≥ 0
rows. Same estimands (diagnosed − undiagnosed only), CR1 by game, permutation (2,000 draws, seed 20261102), W ∈ {5, 3, 8},
all-crossings sensitivity, k = 6 team-dropback windows. Placebos as above.

## Power check (reported before results)

Count of concussed player-games (non-QB) and diagnosed QB-games that are at risk in the primary design (score-or-turnover
event, W = 5, on field in the pre-window). **Stated in advance: with fewer than about 60 such player-games the design is
uninformative**, and its result is reported only as such (the CI is still reported).

## Figure

One event-study figure (`/usr/local/bin/python3 -I`): miss rate per play by 2-minute bin of relative time, −10 to +10
minutes, concussed vs uninjured, primary events, player-games = the primary W = 5 at-risk set (bins beyond ±5 min are
shown for context only). Rows on either side assigned by play order relative to the event play. 95% CIs from game-clustered SEs of each bin's mean. Unicode minus
signs, no overlapping labels; inspected before finishing.

## Interpretation rule (fixed now)

Applied to the primary (non-QB, score-or-turnover, W = 5, concussed − uninjured):
- **Score effect supported:** DiD > 0 with clustered p < 0.05 AND permutation p < 0.05 AND neither placebo shows a
  comparable jump.
- **Suggestive:** DiD > 0 with p < 0.10 on at least one of the two tests (and not "supported").
- **Not detected:** otherwise. The clustered 95% CI and the trend-corrected estimate are reported, so a non-detection
  can be read as ruling out (or not) effects of a given size (e.g. the +1.05 pp unadjusted A5, or a jump of the size of
  the concussed late-game hazard).
- If the power check gives < 60 at-risk concussed player-games: **uninformative**, whatever the p-values.
The same rule is applied separately to the QB version (diagnosed − undiagnosed), with the same < 60 caveat.
