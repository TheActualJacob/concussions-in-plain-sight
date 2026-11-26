# Pre-game stakes and concussed players' removal — PLAN (written before any outcome is computed)

Written: 2026-11-02T18:07:03Z (20:07:03 local). EXPLORATORY. 2016–2023 (non-QB) and 2009–2023 (QB) have already been
analysed, so nothing here is confirmatory. Seasons ≤ 2023 only (asserted at every load); no network, no downloads;
everything outside `explore_stakes/` is read-only; no commit; no player names in any output.

What had been looked at before this plan was written (no outcome, no stakes label): `explore_timing/RESULTS.md`, the
column schemas of `pbp_*.parquet`, `qb_games.parquet`, the POOLED v2 `pg_dev.parquet`, the header of
`audit/out/a4_exit_allsnaps_dev.csv`, and the build documentation (`allpos_extension/DATA.md`, `DESIGN_NOTES.md`,
`prepare.py`) for how a game is labelled "diagnosed".

## Question

Are concussed players more likely to stay in (finish the game, or leave later) when the game matters more, with
"matters more" measured only from information available before kickoff? Pre-game stakes cannot be contaminated by
in-game timing, which explained the in-game score-state result (`explore_timing/`).

## A structural constraint fixed in advance: season-final games

A player-game in week G is "diagnosed" only if a concussion episode starts on the injury report of week G+1
(non-QB: strict W−1 attribution; QB: episode starting in week G or G+1). A team that plays no further game that
season files no further report, so a concussion in a team's season-final game (the last regular-season game of a
non-playoff team; the last playoff game of every playoff team) cannot be diagnosed, and such a player is counted as
uninjured. Rule: **every sample excludes player-games (and QB-games) played in their team's season-final game**
(the team's last game of that season in pbp, REG or POST), for all groups alike. The number of diagnosed player-games
that would have fallen in those games is reported as a check (expected ≈ 0). Consequences, stated now:
- Postseason games kept are only those the team won and that were not the Super Bowl.
- Measure 4 can only compare playoff-bound teams (clinched vs not yet clinched), because eliminated teams' final games
  are all season-final. "Eliminated" teams contribute nothing to measure 4.

## Data

- Games: `data_raw/nflverse/pbp_{2009..2023}.parquet`, columns game_id, season, week, season_type, home_team,
  away_team, home_score, away_score, spread_line. One row per game (assert the columns are constant within a game).
  Assert season ≤ 2023. Team abbreviations are the standardized nflverse ones (32 teams, LA/LAC/LV used throughout).
- Conference and division: hard-coded table (no franchise changed conference or division 2009–2023).
- Non-QB player-games: the official POOLED v2 cache `allpos_extension/sealed_v2/cache/analysis_POOLED_V2/pg_dev.parquet`
  (v2 label rule applied through `dq`) and `frame_{2016..2023}.parquet`; quarter from
  `allpos_extension/tables/team_plays.parquet` (seasons 2016–2023), as in `explore_timing`.
- QB: `tables/qb_games.parquet` filtered to season ≤ 2023 at load (asserted); audited exit labels
  `audit/out/a4_exit_allsnaps_dev.csv` (80 diagnosed QB-games, `exited_v2`, `qb_last_snap`). Names in these files are
  never written out.

## Stakes measures (pre-game only; the stakes of the player's own team)

Records: for every team-season, regular-season results from final scores; record before a game = W, L, T over the
team's REG games in earlier weeks. Win pct = (W + T/2)/GP. Games behind (GB) of team a relative to team b =
((W_b − W_a) + (L_a − L_b))/2, ties counted as half a win and half a loss. Playoff spots per conference k = 6
(2009–2019) or 7 (2020–2023): 4 division winners + (k − 4) wild cards. Regular-season games per team N = the team's
actual number of REG games in pbp (16, or 17 from 2021; 2022 BUF and CIN have one fewer because of the cancelled
game). Games left before a game = N − GP (the current game included).

1. **Playoff contention (primary).** REG weeks ≥ 10. Before the game, in the team's conference:
   - a division leader is any team with the best win pct in its division (co-leaders all count);
   - wild-card line = the (k − 4)-th best win pct among non-leaders;
   - GB to a spot = 0 if the team is a division leader or in the top (k − 4) non-leaders; otherwise
     min(GB to its division leader, GB to the wild-card line team).
   - **Contending (high stakes):** GB ≤ 1. **Out of contention (low stakes):** GB ≥ 3 and games left ≤ 5.
     Everything else (GB 1.5–2.5, or GB ≥ 3 with > 5 left) is excluded from this contrast.
   - This is an approximation: no tiebreakers, no strength of schedule, co-leaders treated as leaders.
   - **Credibility test (decides primary vs fall-back):** measure 1 is credible if (i) < 5% of "out" team-games belong to
     team-seasons that reached the postseason, and (ii) ≥ 50% of "contending" team-games belong to playoff
     team-seasons. If either fails, the primary becomes measure 3 and measure 1 is reported as secondary.
2. **Postseason vs regular season.** High = POST game (kept POST games: won, non-final; see above). Low = REG game,
   all weeks. Sensitivity: low = REG weeks ≥ 10.
3. **Expected closeness (secondary).** |spread_line| ≤ 3 (high) vs ≥ 10 (low). All kept games, REG and POST.
   A pre-game prediction of a competitive game, not stakes per se.
4. **Final regular-season week, status settled (low-stakes contrast).** The team's last REG week (17 for 2009–2020,
   18 for 2021–2023). With g games left (g = 1 here), a team's best case is W + g wins, worst case W wins (more losses).
   Approximate, conservative flags (no tiebreaks; ties in final standings treated as not settled; outcomes of
   remaining games treated as independent, which only makes the flags harder to earn):
   - *Clinched:* (a) worst case strictly beats every division rival's best case, or (b) the number of other
     conference teams whose best-case pct ≥ the team's worst-case pct is ≤ k − 4.
   - *Eliminated:* best case strictly below some division rival's worst case, and N_above − D_above ≥ k − 4, where
     N_above = conference teams whose worst-case pct strictly exceeds the team's best case and D_above = number of
     distinct divisions among them.
   - Settled = clinched or eliminated. Low stakes = own team settled; high = own team unsettled. Because of the
     season-final rule, this effectively compares clinched with not-yet-clinched playoff-bound teams. Sensitivity:
     game-level "both teams settled" vs "neither settled".
   - **Validation:** the same flags are computed for every REG week (g = games left) and checked against actual
     postseason participation: zero "clinched" team-seasons that missed the postseason and zero "eliminated"
     team-seasons that reached it are expected; any violation is reported and, if > 0, the flag is treated as not
     credible. Also reported: the share of final-week team-games flagged clinched / eliminated / unsettled, and the
     flagged teams of the 2023 final week listed (team abbreviations only) for a sanity read against memory.

## Non-QB sample and outcomes (2016–2023)

- As `explore_timing` / v1 `a4_stats.samples()`: eligible = `in_part` & part_side ∈ {O, D} & ~`dq` & grp ∈ {SKILL,
  OL, FRONT, DB}; regular = `part_started` & `prev4_n` ≥ 2 & `share4` ≥ 0.80.
  - Concussed = regular & `conc`.
  - Uninjured = regular & `uninj`.
  - Other-injury = regular & `nonhead_any`.
  - Then the season-final exclusion.
- **(a) Finished** = `team_side_plays_after_last_part` (NA → 0, as a5) ≤ 3, i.e. on the field for one of the team's
  last 4 side (participation) plays. The complement of A1 "did not return".
  - **Reproduction check (before the season-final exclusion):** 1 − finished share for concussed regulars (POOLED-4) and
    for uninjured regulars must equal the POOLED A1 rows in `allpos_extension/sealed_v2/out/v2_A1_A2.csv`.
- **(b) Last-play minute** = elapsed game time (minutes) of the player's last on-field side play in the frame (max
  `pos`). Elapsed = (3600 − gsr)/60 in quarters 1–4; in OT 60 + (L − gsr)/60, L = 600 if the game's max OT gsr ≤ 600
  else 900. Quarter from team_plays. Player-games without a frame row or clock are dropped from (b) and counted.

## Power gate (reported before any outcome)

The count of concussed regular player-games in each stakes cell is printed and saved before any outcome is computed.
If the smaller cell has fewer than about **40** concussed player-games, the result for that measure is labelled
**uninformative** whatever its p-value; the estimate and CI are still reported.

## Statistics

For each measure and each comparison (concussed vs uninjured = primary; concussed vs other-injury), on player-games in
the two cells:

  finished = a + b1·conc + b2·high + b3·conc×high,   b3 = (high − low) × (concussed − comparison) in the finished share

- Linear probability model, OLS, hand-rolled CR1 covariance clustered by game (Stata small-sample factor; the
  `cluster_ols` function copied verbatim from `allpos_extension/analysis/acommon.py`). Normal p, two-sided; 95% CI ±1.96 SE.
  Asserted: b3 equals the raw cell DiD.
- **Sensitivity:**
  - add season FE + position-group FE (main effects);
  - player-clustered SE (primary measure only).
- The same model on outcome (b), minutes.
- Cell shares and counts reported for all four cells.

## Interpretation rule (applied to b3 on outcome (a), concussed vs uninjured, primary measure; the others are read the same way)

- **Power gate first:** fewer than 40 concussed in the smaller cell → uninformative.
- **Stakes effect supported:** b3 > 0 with clustered p < 0.05, and the other-injury comparison's b3 is also > 0.
- **Suggestive:** b3 > 0 with p < 0.10.
- **Not detected:** otherwise (the CI is reported). A b3 < 0 with p < 0.05 is reported as "opposite direction".
- **Caveat stated in advance:** stakes correlate with team quality, roster depth and season timing (and contention
  status with the team's own concussion-management culture). Stakes are not randomly assigned, so even a supported
  result is associational.

## QBs (2009–2023), descriptive only

- qb_games, season ≤ 2023 asserted. Diagnosed QB-games (expected 80); the season-final exclusion applies.
- **Finished:**
  - S1 frozen: `exited == 0`.
  - Audited: `exited_v2 == 0` from `a4_exit_allsnaps_dev.csv`, joined on (game_id, team); assert all diagnosed rows join.
- **Last-snap minute:** from the audited `qb_last_snap` (quarter + clock).
- **Comparison (descriptive):** undiagnosed QB-games in which the QB took the team's first dropback (`first_db` equal to
  the team's minimum `first_db` in that game).
- **Report:** counts and finished shares by stakes cell for measures 1–4. No inference beyond exact counts and a
  Wilson 95% interval per share.

## Outputs

- `explore_stakes/s1_stakes.py` builds the stakes tables and the validation output.
- `s2_analysis.py` produces the counts, power gate, models and QB descriptives.
- Results go to `out/`. `RESULTS.md` holds the write-up and logs any deviation from this plan.
