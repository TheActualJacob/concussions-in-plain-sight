# Exploratory pre-specification: all QB plays and injury-play anchoring

**Written 2026-11-02, before any statistic in this folder was computed.** Author: Robert Jacob Ryan.

**Status: EXPLORATORY.** The NFL pre-registration (`prereg/PREREGISTRATION.md`) and the CFB pre-registration (`cfb_extension/prereg_cfb/PREREGISTRATION_CFB.md`) and their official outputs stand unchanged. The CFB pre-registration forbids presenting relabeling or specification changes as confirmatory. Nothing here is confirmatory, whatever it shows. This file fixes the definitions, the list of statistics, and what each outcome would mean before any of them is computed, so that the exploratory results cannot be chosen after the fact.

Before writing this file I inspected only data structure: column names, play-type and penalty label values, flag coverage, recap lengths, and a handful of label evidence quotes. That was needed to write usable definitions. No event-study, DiD, match-rate, or extraction result has been computed.

## 0. Hard boundaries

- **NFL: seasons 2009–2023 only.** Every script filters to `season ∈ [2009, 2023]` at load and asserts it. `tables/` contains 2024–25 rows from the sealed run. They are dropped at read time and never used. No 2024/2025 NFL raw data is read or fetched.
- **CFB: seasons 2014–2025** (the pre-registered replication window).
- Untouched: `prepare.py`, `prereg/`, `experiments/`, `tables/`, existing `audit/` files, `cfb_extension/prereg_cfb/`, the four hash-frozen CFB inputs, and `cfb_extension/cache/review_cfb_sample.md`. Their SHA-256 hashes are checked at the end.
- Statistical code: `e1()` and `e2b()` are copied **verbatim** from `cfb_extension/prereg_cfb/stats_frozen.py`. `e1_season_fe()` and `e2b_ddd()` are copied verbatim from `final_run_cfb.py`. Only their inputs change. The one exception is that the task requires minimum-side values of 1 and 2 for the injury-anchored event study. For those, `e1_minside()` is the verbatim `e1()` with the literal `3` replaced by a parameter, and the code asserts that `e1_minside(..., 3)` equals `e1()` on the same inputs.
- Pipeline check first: the rebuilt pass-only inputs must reproduce the frozen dev values (NFL S3 −0.3325, n=35; S4 +0.1548; null +0.0001) and the official CFB values (C3 +0.0833, n=61; C4 +0.0490; C4-NULL +0.0068) before any new statistic is read.

## 1. Definitions

### 1.1 QB identification
- **QB-season.** Player *p* for team *t* in season *s* is a QB-season if either:
  - D/(D+R+T) ≥ 0.25, or
  - D/D_team ≥ 0.05.

  Here D = *p*'s dropbacks for *t* in *s* (NFL: pass attempts + sacks + scrambles; CFB: pass attempts + sacks), R = his non-kneel rushes excluding NFL scrambles, T = his targets as a receiver, and D_team = *t*'s dropbacks in *s*. The rule keeps option and service-academy QBs (high share of team dropbacks) and drops running backs or receivers who throw a trick pass.
- **Team-game QB.** A QB-season player with ≥1 dropback for that team in that game (NFL dropback includes scrambles).
- **CFB team assignment.** A QB's team in a game is his majority team among his dropbacks, as in `cfb_prepare.py`. Rushes credited to another team are dropped, mirroring the frozen fix for dropbacks.

### 1.2 QB play universe (performance)
- **Dropbacks: the frozen definition, unchanged**, regardless of QB-season.
  - NFL: `qb_dropback==1`, `play_type=='pass'`, passer id present. This is exactly `tables/qb_dropbacks`, rebuilt from raw 2009–2023.
  - CFB: the exact `cfb_prepare.py` logic. The rebuilt table must equal `cfb_dropbacks.parquet` row for row.
- **Scrambles (NFL).** `qb_scramble==1`, `play_type=='run'`, QB = `rusher_player_id`, as in `audit/common.py`.
- **Designed QB runs.**
  - NFL: `play_type=='run'`, `qb_scramble==0`, `qb_kneel==0`, rusher is a team-game QB.
  - CFB: `rush==True` (any play type text, including rushing TDs and fumbles), `kneel_down!=True`, rusher is a team-game QB. Same FBS filter as the frozen rule (team in ≥8 games that season) and the same requirement of non-missing EPA and win probability.
  - CFB cannot separate scrambles from designed runs, so both are "QB rush".
- **Excluded from performance:** kneels (NFL `qb_kneel==1`; CFB `kneel_down==True`), spikes (NFL `qb_spike==1`; CFB has no identifiable spikes), and penalty-nullified `no_play` plays (as in the frozen dropback rule).
- **Order.** NFL by `play_id`; CFB by `game_play_number`. `qb_db_idx` is the order within (game, QB) and `team_db_idx` the order within (game, team). For NFL, `passer_player_id` holds the QB id on every row.
- **Outcome.** NFL `qb_epa` (equal to `epa` on runs); CFB `EPA`.
- **Labels for QB-games new to the all-plays universe** follow the same keys. NFL: strict W−1 by (id, season, week). CFB: `cfb_games.parquet` by (game_id, QB id). A CFB game missing from it counts as unlabeled (0).

### 1.3 Removal (exit) frame
Rows are the performance universe plus kneels plus spikes (NFL), or plus kneels (CFB). Kneels and spikes are quiet snaps (violent=0). They are kept because they show who took the snap. Removal outcome (frozen `e2b`): the QB is absent from both of the team's next 2 **QB-identified snaps**. Leverage bands are unchanged: CLOSE |wp−0.5|≤0.20, DECIDED >0.35, using the play's `wp` (CFB `wp_before`). Handoffs to non-QBs reveal no QB and are not rows, as before.

Descriptive exit for the finished share:
- NFL reuses `audit/out/a4_exit_allsnaps_dev.csv` (`exited_v2`; already computed, 17/80 finished).
- CFB: exited if ≥2 team QB-identified snaps (removal frame) by a different QB come after the QB's last QB-identified snap.

### 1.4 Violent event
Dropback rules are frozen in every variant and never change. NFL: sack, OR `qb_hit` with a defensive Roughing the Passer / Unnecessary Roughness / Lowering the Head penalty. CFB: sack, OR Roughing the Passer, OR Unnecessary Roughness / Targeting with `penalty_side=='def'`.

QB runs (scrambles and designed runs) have no `qb_hit` flag. Three nested definitions:
- **P (primary).** A QB run with a defensive penalty in {Unnecessary Roughness, Roughing the Passer, Lowering the Head (NFL; both label variants), Horse Collar (both label variants), Targeting (CFB), Illegal Helmet Contact (CFB)}.
  - Defensive side, NFL: `penalty_team == defteam`.
  - Defensive side, CFB: `penalty_team_id` present and ≠ the QB's team. CFB `penalty_side` is missing on most run penalties, so it can't be used.
- **S1 (secondary, broad penalty).** P plus a QB run with a defensive generic "Personal Foul" or "Face Mask".
- **S2 (secondary, contact).** S1 plus a QB run on which the QB fumbled and the fumble was forced (NFL `fumble_forced==1` & `fumbled_1_player_id`==QB; CFB `forced_fumble==True` & `fumble_player_id`==QB), plus a QB run that lost yards (NFL `yards_gained<0`; CFB `yds_rushed<0`).

P is the only definition used for headline all-plays numbers. S1 and S2 are reported in full as sensitivities.

### 1.5 Event study (E1)
- Frozen `e1`: first violent event of the QB-game, ≥3 QB plays each side, event play excluded, DIAG−STAY difference in mean post-minus-pre EPA, Welch-type z.
- **Pass and run components.** The anchor is the all-plays P anchor. The frozen `e1` is fed (anchor row + pass rows only) or (anchor row + run rows only). It then requires ≥3 plays of that type on each side. The same is repeated with `e1_minside(...,1)` because ≥3 runs on each side is rare. These are descriptive decompositions.

### 1.6 Labels
- NFL: strict W−1 from `tables/conc_episodes` (QB, 2009–2023), giving 80 diagnosed QB-games.
- NFL lower-body control: the strict W−1 lower-body QB episodes (`audit/common.py::lower_body_sets`, strict set). The control compares them with non-diagnosed, non-lower-body games, the same construction as CFB C3-NEG (`e1` on games with `diag==0`, with `diag := lower`). DIAG−LOWER is `e1` run on DIAG ∪ LOWER games with DIAG as group 1.
- CFB: `diag_broad` (primary, 119), `diag_strict` (sensitivity, 50), and `lower_body`, all from the frozen `cfb_games.parquet`.

## 2. Part B: anchoring on the injury play (LLM extraction)

### 2.1 Population and text
- **CFB:** the 119 broad-labeled QB-games (the strict 50 are a subset).
- **NFL validation:** the 78 strict-diagnosed starter QB-games in `cfb_extension/cache/nfl_testset.parquet`, all 2009–2023. The other 2 of the 80 diagnosed games have no cached recap. No new recaps are fetched.
- **Text:** the full cached ESPN/AP recap article (`textutil.recap`) of the target game (Source A) and of the team's next game (Source B). These are the same sources the labels used, untrimmed so that timing sentences cut out of the passages are available.

### 2.2 Extraction
- Model `claude-opus-5-5` via the Message Batches API, `effort: low`, JSON-schema output, one request per QB-game.
- **Circularity guard:** the prompt asks only for the timing and play facts of the injury: quarter, game clock, play type, play yardage, the defender who made the hit, and a verbatim quote. It forbids reporting or using performance descriptions.
- Schema fields:
  - `injury_moment_stated` (bool)
  - `quarter` ∈ {1, 2, 3, 4, OT, first_half, second_half, unknown}, with `quarter_phrase`
  - `game_clock` ("M:SS" or ""), with `clock_phrase`
  - `play_type` ∈ {pass, sack, scramble, designed_run, run_unspecified, other, unknown}, with `play_phrase`
  - `play_yards` (string integer or "")
  - `defender` (last name or "")
  - `quote` (≤60 words)
  - `note`
- The system prompt is in `x5_extract.py` and is fixed before any extraction output is seen.

**Code verification (conservative).** Text is normalized only for whitespace, case, and typographic quote and dash characters.
1. If `injury_moment_stated` is false, every field is null.
2. `quote` must appear verbatim in A+B. Otherwise every field is null.
3. The quarter is accepted only if `quarter_phrase` appears verbatim in the source and contains a timing word (quarter, period, half, halftime, overtime, OT, drive, minute, remaining, left, play, possession, series, kickoff).
4. The clock is accepted only if `game_clock` matches `M:SS`, a quarter (not just a half) was accepted, and `clock_phrase` appears verbatim and contains a digit or a number word.
5. The play type is accepted only if it is not unknown and `play_phrase` appears verbatim.
6. The defender is accepted only if the name appears in the source.
7. The yards are accepted only if they parse as an integer and the absolute number appears in `play_phrase` as digits or a word.

### 2.3 Matching to a play-by-play play
- **Candidates:** the QB's own performance-universe plays (§1.2). This is the "QB involved" requirement.
- **Play-type consistency:**

  | Extracted type | NFL candidates | CFB candidates |
  |---|---|---|
  | pass | pass attempt (non-sack dropback) | pass attempt (non-sack dropback) |
  | sack | sack | sack |
  | scramble | scramble or sack | QB rush or sack |
  | designed_run, run_unspecified | designed run or scramble | QB rush |
  | other, unknown | any QB play | any QB play |

- **Periods:** quarter 1–4 maps to that period; OT to period ≥5; first_half to {1,2}; second_half to {3,4}.
- **Rule A (clock; tolerance pre-specified at ±60 s).** Requires an accepted quarter and clock. Keep type-consistent candidates in that period whose play clock (NFL `time`; CFB `clock.displayValue`) is within 60 s of the stated clock. If any remain:
  - apply the defender filter (plays whose text contains the defender's last name) if it leaves ≥1;
  - then apply the yards filter (±1 yard) if it leaves ≥1;
  - then take the closest clock (ties go to the earlier play).

  If none remain within 60 s, there is **no match**, with no fallback to Rule B.
- **Rule B (no clock).** Requires an accepted quarter or half, plus at least one accepted discriminator (play type not other/unknown, defender, or yards). Filter candidates by all accepted facts, using the same "if it leaves ≥1" rule for defender and yards. Exactly 1 candidate is a match; more than 1 is ambiguous (no match).
- No accepted period means no match.
- **Sensitivity rule "B-last" (not primary).** When Rule B is ambiguous, take the last remaining candidate in game order.
- **NFL validation reference:** the first play-by-play "was injured" note naming the QB (`audit/out/a3_mention_matches_dev.csv`, strict P1+P2 matches). Agreement is reported as:
  - identical play;
  - same or adjacent QB play;
  - same quarter;
  - coverage.

### 2.4 Injury-anchored event study
- Universe: all-plays (§1.2).
- DIAG games with a primary match are anchored on the matched play: `violent` is set to 1 on that row only, so the frozen `e1` picks it.
- DIAG games without a match are excluded in the primary version; they are not imputed.
- STAY games keep the first violent event under P.
- Run with minimum side 3 (frozen) and also 1 and 2.
- Sensitivities, at minimum side 3 only:
  - "hybrid": unmatched DIAG games keep the first-violent P anchor;
  - "B-last" matching.
- NFL only: the **note-anchored** event study, which uses the play-by-play injury-note play as the anchor when that play is in the QB-play frame, at minimum side 1, 2, and 3. It needs no LLM and checks the LLM-derived anchor.

### 2.5 Budget
- Cost is estimated with the free `count_tokens` endpoint, using Opus 5.5 prices and the 50% batch discount, before anything is submitted.
- **Hard cap $30.** If the estimate exceeds $30, nothing is submitted and the run stops.
- NFL is submitted and validated first. CFB follows with the identical prompt.
- If NFL validation reveals a code bug in matching, the fix is documented in RESULTS.md and applied to both leagues. A prompt change after seeing outputs would be a documented deviation, with both leagues re-extracted.
- Actual spend is recorded from the returned token usage.

## 3. Statistics (complete list; every one is reported)

**NFL 2009–2023 (strict W−1 labels)**

| ID | Statistic | Universe / violent def |
|---|---|---|
| N0 | Pipeline check: S3, S4 diag, S4-null on rebuilt pass-only inputs | frozen |
| N1 | S3 E1 DIAG−STAY | all-plays P (headline); S1; S2 |
| N1c | S3 pass component / run component (min side 3 and 1) | all-plays P anchor |
| N2 | Lower-body control LOWER−STAY; DIAG−LOWER | all-plays P |
| N3 | S4 diagnosed removal DiD | all-snaps P; S1; S2 |
| N4 | S4-null all-games Q1–3 DiD | all-snaps P; S1; S2 |
| N5 | DDD: diagnosed minus undiagnosed DiD (CFB C4-DDD code, for symmetry) | all-snaps P |
| N6 | Descriptive: diagnosed games with ≥1 violent event (frozen/P/S1/S2); E1-eligible n; finished share (a4 reuse) | — |
| NB1 | Extraction coverage (text, timing stated, quarter/clock/type accepted), match rate by rule | Part B |
| NB2 | Agreement of LLM-matched play with play-by-play injury note | Part B |
| NB3 | Injury-anchored E1, min side 1/2/3; hybrid (3); B-last (3) | all-plays P for STAY |
| NB4 | Note-anchored E1, min side 1/2/3 | all-plays P for STAY |
| NB5 | Descriptive: injury play type mix; share of matched injury plays that are violent (frozen / P); share equal to the first violent event | — |

**CFB 2014–2025 (broad primary; strict sensitivity)**

| ID | Statistic | Universe / violent def |
|---|---|---|
| C0 | Pipeline check: C3, C4, C4-NULL on rebuilt pass-only inputs | frozen |
| C1 | C3 E1 DIAG−STAY broad (headline), strict; C3-FE broad | all-plays P; S1 and S2 for broad and strict |
| C1c | C3 pass / run components (min side 3 and 1), broad | all-plays P anchor |
| C2 | C3-NEG LOWER−STAY | all-plays P |
| C3x | C4 diagnosed DiD broad, strict | all-snaps P; S1; S2 (broad) |
| C4x | C4-DDD broad | all-snaps P; S1; S2 |
| C5 | C4-NULL all-games Q1–3 | all-snaps P; S1; S2 |
| C6 | Descriptive: labeled games with ≥1 violent event (frozen/P/S1/S2); E1-eligible n; finished share with all-snap exit | — |
| CB1 | Extraction coverage and match rates | Part B |
| CB3 | Injury-anchored E1 broad and strict, min side 1/2/3; hybrid (3); B-last (3) | all-plays P for STAY |
| CB5 | Descriptive: injury play type mix, share run, share violent, share equal to the first violent event | — |

Each check gets one row in `results.tsv`, marked EXPLORATORY. Outputs go to `explore_allplays/out/`.

## 4. Interpretation map (stated now)

Thresholds mirror the pre-registrations. All are exploratory: a "recovers" outcome is a hypothesis for future confirmation, not a replication.

- **CFB performance, all plays (C1 broad, P).**
  - DIAG−STAY < 0 with p < 0.05: including QB runs **recovers** a CFB performance signal. That would support the hypothesis that the pass-only design was blind to it (exploratory only).
  - < 0 with p ≥ 0.05: directionally consistent, not significant.
  - ≥ 0: including runs **does not rescue** the CFB replication, and run-blindness is not the explanation for its failure.
- **CFB performance, injury-anchored (CB3 broad, min side 3; 1 and 2 shown).** Same three-way reading. Small n is expected because injured QBs often leave soon after the injury play. A null with n < 15 is uninformative, not evidence of no effect.
- **NFL performance (N1, NB3).**
  - All-plays estimate negative, p < 0.05, and within ±0.10 of −0.333: the NFL finding is **robust** to the play universe.
  - Negative but attenuated or not significant: the NFL finding **partly depends** on the pass-only universe. This would be reported as a weakening.
  - ≥ 0: a serious problem for S3, reported as such.
  - Injury-anchored larger in magnitude than first-violent-anchored: consistent with the first-violent anchor diluting the signal. Smaller: the first-violent anchor was not the bottleneck.
- **Lower-body controls (N2, C2).** LOWER−STAY < 0 with p < 0.05 means head-specificity is not supported in that universe.
- **Removal (N3, C3x, C4x).**
  - Positive with p < 0.05 under all-snaps P: the removal-vs-stakes pattern is robust to the snap universe.
  - Otherwise this adds to the existing evidence that S4 is fragile.
  - C4-DDD not > 0 with p < 0.05 means the CFB pattern is not distinguishable from population garbage-time removal.
  - The nulls (N4, C5) should stay near 0. A non-null means the all-snaps frame itself creates a stakes pattern.
- **Coverage.** If fewer than half of the labeled games yield a matched injury play, the injury-anchored results describe a selected subset (games whose recaps narrate the injury moment) and are reported with that caveat.
- **Multiplicity.** About 40 tests are listed. At α = 0.05, about 2 "significant" results are expected by chance alone. No single exploratory p-value is treated as a finding.

## 5. Conservative choices for ambiguities (decided now)

1. Generic "Personal Foul" and "Face Mask" are **not** in the primary run definition, because the frozen dropback definitions never used them. They are in S1.
2. The CFB defensive side on runs comes from `penalty_team_id`. The frozen dropback rule (which needs `penalty_side=='def'` and so misses UR/Targeting fouls with a missing side) is **not** fixed, because it is part of the pass-only original. The number of such dropback fouls is reported as a limitation.
3. A designed QB run counts only for a team-game QB (QB-season rule plus ≥1 dropback in that game). QB cameo games with runs only are excluded.
4. Kneels are identified by flags only. Unflagged CFB kneels stay in performance (limitation).
5. Kneels and spikes are rows in the removal frame (quiet snaps), not just snap identifiers. That is the only way to use them with the unmodified `e2b`.
6. Part B: unmatched diagnosed games are excluded, not imputed. A stated clock with no candidate within ±60 s gives no match. Any failed verification nulls the field.
7. Part B uses only cached recaps. NFL games without a cached recap are counted as no text.
8. Injury-anchored STAY games keep the first violent event under P. No injury play is known for them.
