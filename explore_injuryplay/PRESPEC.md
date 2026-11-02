# Injury-play case studies for QBs who finished the game: pre-specification

*Written 2026-11-02, before any performance number was computed for this folder. EXPLORATORY. Nothing here changes the pre-registered results. NFL 2009–2023 only; the 2024–25 seasons and their cases are not read, computed on, or researched.*

## 0. Question

For each NFL quarterback who was later diagnosed with a concussion but **finished** the game in which it happened, does public reporting identify the play on which he was hurt? If so, how did he play before versus after that play? The earlier exploratory injury-play anchoring (`explore_allplays/`, Part B) could only match exits. This folder targets the finishers by hand, using news sources only for the timing of the injury.

## 1. Population (fixed)

The 17 development-window "true finishers": diagnosed QB-games (strict W−1 attribution) with `news_finished == "Y"` in `audit/out/manual_audit_dev.csv`. Darnold 2021 W8 and Taylor 2022 W4 are excluded because the hand audit reclassified them as exits.

| # | Season | Wk | game_id | QB |
|---|---|---|---|---|
| 1 | 2010 | 5 | 2010_05_GB_WAS | A.Rodgers |
| 2 | 2010 | 10 | 2010_10_CAR_TB | J.Clausen |
| 3 | 2011 | 2 | 2011_02_DAL_SF | A.Smith |
| 4 | 2012 | 16 | 2012_16_SD_NYJ | G.McElroy |
| 5 | 2013 | 7 | 2013_07_MIN_NYG | J.Freeman |
| 6 | 2013 | 13 | 2013_13_JAX_CLE | B.Weeden |
| 7 | 2014 | 16 | 2014_16_DET_CHI | J.Clausen |
| 8 | 2015 | 11 | 2015_11_STL_BAL | C.Keenum |
| 9 | 2015 | 16 | 2015_16_CLE_KC | J.Manziel |
| 10 | 2016 | 11 | 2016_11_TEN_IND | A.Luck |
| 11 | 2017 | 10 | 2017_10_LAC_JAX | P.Rivers |
| 12 | 2021 | 13 | 2021_13_NYG_MIA | M.Glennon |
| 13 | 2022 | 9 | 2022_09_LA_TB | M.Stafford |
| 14 | 2022 | 16 | 2022_16_GB_MIA | T.Tagovailoa |
| 15 | 2023 | 3 | 2023_03_PIT_LV | J.Garoppolo |
| 16 | 2023 | 7 | 2023_07_SF_MIN | B.Purdy |
| 17 | 2023 | 15 | 2023_15_BAL_JAX | T.Lawrence |

## 2. Evidence rules and tiers

**Admissible sources.** Public pages opened and read in full by the researcher: news reports, team sites, ESPN, NFL.com, Pro Football Talk, local beat coverage, press-conference transcripts, NFL–NFLPA protocol reviews, and YouTube video titles/descriptions. No logins, paywall bypasses, or LLM extraction. A search-engine snippet alone is not a source; the page must be opened. Every source is cited by URL. Quotes are under 25 words.

**What counts as evidence.** Only a description of the **hit or play** (who hit him, what happened, when). Statements about performance ("he struggled after halftime") are never evidence of the injury moment. The play-by-play EPA is never looked at during research or matching.

**Tiers.**
- **A**: a source attributes the concussion (firmly or as the team's/reporter's best belief) to one specific described hit or play, and the matching rule (§3) maps that description to exactly one play.
- **B**: a source names the quarter, the type of hit, or two or more candidate hits, but the specific play is ambiguous among 2+ pbp plays. Also B: a play described precisely enough for tier A that the matching rule maps to 2+ plays.
- **C**: no admissible source identifies the hit, quarter, or type of hit.

**Certainty flag** (recorded for every A/B game, not a tier): `firm` when the source states the hit caused it; `suspected` when the source hedges ("believed to be", "likely", "possibly", "not 100% sure"). Tier A results are reported for all tier A and for `firm`-only as a sensitivity if any `suspected` games exist.

**Conflicts.** When admissible sources point to different hits, every pointed-to play is a candidate and the game is tier B unless one source is a later, more authoritative account (team physician, head coach naming the play after film review, or league/NFLPA review) that explicitly supersedes the other; any such override is stated in the evidence table.

**Recorded per game.** season, week, game_id, QB, tier, certainty, quote(s), URL(s), quarter, approximate clock, play type, defender (if named), conflicting sources.

## 3. Matching rule

Data: raw nflverse play-by-play, `data_raw/nflverse/pbp_{2009..2023}.parquet`, the single game in question.

1. Candidate pool: every play in that game on which the QB's team had possession, **including** no-plays and penalty plays (the injury can occur on a play wiped out by a flag), excluding kickoffs, punts, field goals and extra points unless the source says otherwise.
2. Apply each constraint the source states, in this order, keeping only plays that satisfy all of them:
   - **quarter** (or half; "end of the game" = the final possession);
   - **clock**: if a clock is stated, plays whose game clock is within ±60 s of it; if an approximate clock is stated ("about 5 minutes left", "~2 minutes before the half"), ±90 s;
   - **play type**: sack / pass / scramble / designed run / QB sneak / interception / fumble, read from `play_type`, `sack`, `qb_scramble`, `desc`;
   - **defender**: the named defender appears in `desc` (tackler, sacker, or penalized player), or in the `qb_hit_*`, `sack_player_*`, tackle-name columns;
   - **sequence clues** stated in the source (e.g., "final offensive play", "two snaps before the touchdown", "on the play after X").
3. Exactly one play remaining → matched (tier A if the source attribution is to a single hit). Two or more → tier B, all listed as candidates. Zero → relax the clock window once to ±120 s and the defender constraint to "defender named in any play within one play of the candidate"; if still zero, record "described but unmatched" (treated as B with no candidates, excluded from before/after).
4. For tier B defined only by quarter and/or hit type, candidates = the QB's plays in that window of the stated type; if no type is stated, the QB's plays in that window that are sacks, have `qb_hit == 1`, are QB runs/scrambles, or carry a defensive personal-foul flag.
5. Record `play_id`, `qtr`, `time`, and `desc` of each match/candidate. Candidates are never ranked using EPA or any outcome.

## 4. Before/after metric (computed only after this file is committed)

**Frame:** the all-QB-plays frame from `explore_allplays` (`explore_allplays/out/frames/nfl_perf.parquet`; frozen dropbacks incl. sacks + scrambles + designed QB runs, 2009–2023; read-only), restricted to the QB-game.

**Split:** pre = the QB's frame plays with `play_id` < injury play's `play_id`; post = `play_id` > injury play's `play_id`. The injury play itself is excluded from both (as in the frozen `e1`). This works whether or not the injury play is in the frame (e.g., a no-play).

**Primary metric:** Δ = mean `qb_epa` post − mean `qb_epa` pre, per QB play.

**Secondary metrics (descriptive):** completion % (completions / pass attempts; from raw pbp `complete_pass` and `pass_attempt` on frame rows of kind "pass", sacks excluded); sack rate (sacks / dropbacks, dropbacks = frame rows of kind pass, sack, or scramble); number of QB plays each side.

**Minimum plays per side:** ≥ 3 QB plays pre and ≥ 3 post for a game to enter the case-study average (same as frozen `e1`). Games with fewer are shown in the table with counts and flagged "insufficient"; their Δ is shown only if each side has ≥ 1 play and is never averaged.

**Analyses.**
1. **Tier A:** per-game table plus the simple (unweighted) mean Δ across eligible tier-A games, with n.
2. **Tier A+B sensitivity:** tier A games plus tier B games anchored at the **earliest** candidate play.
3. **Comparator (a), same QB-game at the frozen anchor:** Δ for the same QB-game split at its first frozen-violent event (`violent_frozen == 1`: first sack or defensive roughing-the-passer / unnecessary-roughness / lowering-the-head foul on a dropback), same ≥3/≥3 rule.
4. **Comparator (b), STAY context:** mean (and median) Δ across all undiagnosed QB-games (`diag == 0` in `nfl_g.parquet`) split at their first frozen-violent event, ≥3/≥3, on the same all-plays frame.
5. **Comparator (c), game-time-matched STAY context** (added because injury plays may sit late in games, where game state alone moves EPA): for each eligible matched game, the mean Δ over undiagnosed QB-games split at the same `game_seconds_remaining` as the injury play (pre = plays with more seconds remaining, post = fewer), ≥3/≥3; then averaged across the matched games.
6. **Descriptives:** how often the identified injury play was the frozen anchor play; how often it was a run/scramble/sneak; how often it carried no frozen-violent flag (not a sack and no qualifying defensive foul); position of the injury play relative to the anchor (before / same / after / no anchor).
7. **Sign count:** only if ≥ 8 eligible tier-A games: the number whose Δ < 0, described as descriptive.

## 5. How results will be described

Case studies, not a test. No p-values, confidence intervals, or significance language for the injury-anchored Δs. The mean is reported with n and an explicit note that a handful of games cannot establish or rule out an effect. Results are reported in full for every eligible game whatever their direction. Comparators (b) and (c) are context only. Results go in `explore_injuryplay/RESULTS.md` and `explore_injuryplay/out/`; one or more rows appended to `results.tsv` with verdict EXPLORATORY.

## 6. Guards

- Code reads only 2009–2023 files and asserts `season <= 2023`.
- No modification of `prepare.py`, `prereg/`, `experiments/`, `tables/`, `audit/`, `explore_allplays/`, `explore_otherinj/`, `cfb_extension/`, `soccer_extension/`.
- Any deviation from this file will be listed in RESULTS.md.
