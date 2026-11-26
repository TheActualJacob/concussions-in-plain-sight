# Return after a visible in-game injury, by game state at the moment of injury: PLAN

Written: **2026-11-02T18:08:18Z**, before any return, absence or minutes-out value was computed. EXPLORATORY: every
season used here has already been analysed, so nothing in this folder is confirmatory. Seasons: non-QB 2016–2023,
QB 2009–2023. No 2024+ file is opened. No network or API calls. Everything outside `explore_injmoment/` is read-only.
No commit. No player names in committable outputs (name-bearing checks go to the git-ignored `out/private/`).

**Seen before writing this plan (structure only, no outcome):**
- The phrasing of injury notes in raw pbp `desc` 2009–2023: counts and random samples by phrase. "TEAM-##-F.Last was
  injured during the play" occurs on 11,464 rows (about 600–990 a season). "Injury update" occurs on 374 rows,
  "concussion" on 91, "evaluat" on 46, and "head injury" on 12.
- The schemas of `allpos_extension/tables/*`, the official POOLED v2 player-game cache
  (`allpos_extension/sealed_v2/cache/analysis_POOLED_V2/pg_dev.parquet`), and the explore_allplays QB frames.
- No return, presence-after-note, or game-state-by-group count was computed.

## 1. Question

Take players with an in-game injury note. Is a concussed player more likely to **return** when the game is CLOSE at
the moment of injury than when it is DECIDED, beyond the same CLOSE-vs-DECIDED gap for players with other
injuries? A concussed player returning after a visible, noted injury is close to a direct protocol failure.

## 2. The injury note (event)

**Primary note.** The structured pbp note "`TEAM-##-Name was injured`". Earlier work showed this form attaches to the
injury play itself (`allpos_extension/exposure_v2/PROPOSAL.md`, `out/e0_textscan.txt`).
- **Non-QB (2016–2023).** A player has a note on a play when `allpos_extension/tables/player_plays.parquet` flags
  `inj_mention | inj_mention_jersey` on his row. These flags come from the build's existing name matching:
  - `inj_mention`: the frozen prereg regex
    `([A-Z]{2,3})-(\d+)-([A-Z]\.[A-Za-z'\-\. ]+?) was injured`, with the captured name equal to his pbp-style name;
  - `inj_mention_jersey`: the loose companion
    `([A-Z]{2,3})-(\d+)-([A-Za-z][^\s(]*?(?: [A-Z][A-Za-z'\-\.]*)?) was injured`, matched on team code and jersey number.

  Because flags exist only on rows where the player is on the field, the player is on the field for the note play by
  construction.
- **QB (2009–2023).** The same two regexes are run on raw pbp `desc` (2009–2023 files only). A match names the QB
  when either:
  - the captured name equals his pbp `passer_player_name` (case-insensitive) and the team code is his team's; or
  - the team code and jersey match his team and his modal `passer_jersey_number` in that game.

  He must also be his team's current QB at the note play: the team's last row of the all-QB-snaps frame
  (`explore_allplays/out/frames/nfl_rem.parquet`) with `play_id ≤` the note play must be his.
- **Unit.** The player-game, at the **first** note in the game. Later notes in the same game are counted but not
  used as events.
- **Not used as events:**
  - "Injury update …" lines, free-text "injured" lines, and "Timeout … injury" lines. These are later status updates
    or timeouts, not reliably the injury play, and they name players in free text.
  - Notes on rows absent from participation (non-QB), for example timeout rows. These are counted and logged.

## 3. Groups (labels from the next week's injury report)

Non-QB groups come from the official POOLED v2 player-game cache (`pg_dev.parquet`, 2016–2023, all games). That cache
already applies the v2 label rule: `dq` = own DQ/ejection **or** an evaluation-only HEAD designation (PRESPEC_v2 §1),
and such player-games are removed from every group.
- **Eligible non-QB player-game:** `in_part`, `part_side ∈ {O, D}`, not `dq`, and `grp ∈ {SKILL, OL, FRONT, DB}`.
  Duplicate (game_id, gsis_id) rows (the two-team participation duplicate) are resolved by keeping the row whose
  `team` equals the team on his note row.
- **CONCUSSED:** `conc` (new HEAD episode starting the next week; strict W−1; frozen 3-field flag and episode rule).
- **OTHER-INJURY:** `nonhead_any` (no concussion; no new HEAD-OTHER; a new LOWER/UPPER/TORSO/RESIDUAL episode next
  week, anyfield spec).
- **MINOR KNOCK (noted, no new episode):** `uninj` (no new episode of any category next week, anyfield spec).
- **HEAD-OTHER** (new head/neck listing, no concussion): reported descriptively only. It is outside every model,
  because it may hide unlabelled concussions.

QB groups (2009–2023):
- **CONCUSSED** = frozen `diag` in `explore_allplays/out/frames/nfl_g.parquet`. This is the frozen
  `conc_episodes` QB rule, strict W−1.
- The other categories come from `allpos_extension/tables/injury_episodes.parquet` (anyfield spec), keyed on
  (gsis_id, season, attr_week_strict) = (QB, season, game week).
- Precedence is the same: HEAD > HEAD-OTHER > body. OTHER-INJURY and MINOR KNOCK are defined as for non-QBs.
- QB own DQ/ejection in that game (raw pbp `penalty_player_id` with Disqualification|Ejection) → excluded.
- The v2 evaluation-only rule is a non-QB rule. For QBs the frozen label is kept. The number of noted concussed QBs
  2016–2023 whose episode is evaluation-only is reported as a check.

**Position group** (covariate): QB, SKILL, OL, FRONT, DB (`grp` for non-QB).
**Era:** 2009–10, 2011–12 (ATC spotters), 2013–15 (UNCs), 2016–21, 2022–23 (post-Tua amendment).

## 4. Side plays, forced absence, return, minutes out

**Side plays after the note.**
- **Non-QB:** his team's plays in `team_plays.parquet` with `unit == part_side`, not special teams, `has_part`, and
  `team_play_idx` greater than the note play's. Presence = he has a `player_plays` row on that play
  (de-duplicated on game_id, play_id, gsis_id).
- **QB:** his team's rows of the all-QB-snaps frame (`nfl_rem`) with `play_id` greater than the note play. These are
  dropbacks, sacks, scrambles, designed QB runs, kneels and spikes. Presence = he is that row's QB. Handoffs do not
  identify the QB and are not side plays.

**Forced absence (injury-timeout rule):** the first **k = 1** side play after the note play is ignored (sensitivity
k = 2).

**Eligibility (not an outcome):** the team has at least k + 1 side plays after the note play. Ineligible notes are
counted and excluded.

**(a) RETURN = 1** if he is present on at least one side play after the first k.

**(b) Time out**, for returners:
- **Minutes out** = game-clock minutes elapsed from the note play to his first present side play after the first k.
  - Elapsed clock = (qtr − 1)·900 + (900 − quarter seconds remaining), so OT continues the count.
  - Non-QB: computed from `game_seconds_remaining` and `qtr`; in OT, gsr counts down within OT.
  - QB: computed from `qtr` and `time` (mm:ss).
- **Side plays out** = his team's side plays between the note play and that return play.

Non-returners are reported separately, together with the game minutes remaining at the note (censoring).

**QB cross-check (2016–2023).** RETURN is recomputed from participation (`player_plays`, QB rows, his team's
offensive non-ST plays) and the agreement is reported. The frame-based value stays primary.

## 5. Game state and clock at the injury moment

- **Band** from the note play's possession-team `wp`, using the frozen bands: CLOSE |wp − 0.5| ≤ 0.20,
  DECIDED |wp − 0.5| > 0.35, MID otherwise. MID notes are kept in the descriptives and dropped from the models.
  - The band is symmetric in team, so possession on a special-teams play does not matter.
  - If the note play's `wp` is missing, the last non-missing `wp` earlier in the same game is used (count logged).
  - Source: non-QB, `team_plays.wp`; QB, raw pbp `wp`.
- **Clock bin:** 5-minute bins of elapsed regulation time, 0–11 (bin = floor(elapsed / 300), 12 bins), plus one OT
  bin (qtr ≥ 5).

## 6. Power gate (computed and printed BEFORE any outcome)

`m1_build.py` prints the counts of eligible noted player-games by group × band × QB/non-QB × era. It computes no
presence-after-note value.

**Gate:** the interaction is informative only if the smaller of {CONCUSSED-CLOSE, CONCUSSED-DECIDED} has at least
40 eligible noted players.
- The gate applies separately to the pooled sample, the non-QB sample, and each sensitivity sample.
- If a sample fails, its interaction is labelled **uninformative**. Only its descriptives are reported, and no
  estimate or p-value is shown for it.

## 7. Analysis

**Descriptives:**
- noted injuries by group, position group, band and era;
- return rate by group, by group × band, and by group × era;
- minutes out and side plays out (median, IQR, mean) among returners, by group and by group × band;
- the status text in the note ("He is Out" / "His return is Questionable/Doubtful/Probable" / none), by group, and
  the return rate within each status;
- the **raw count and share of CONCUSSED players who returned after a noted injury**, overall and by era, QB and
  non-QB separately and pooled.

**Main estimate.** A linear probability model, fitted by OLS on eligible CLOSE and DECIDED notes from the three
groups (CONCUSSED, OTHER-INJURY, MINOR KNOCK):

```
return ~ 1 + CONC + OTHER + DEC + CONC×DEC + OTHER×DEC + clock-bin FE (13 bins) + position-group FE
```

- MINOR KNOCK is the reference group, CLOSE the reference band, and the first observed bin and QB (or SKILL in the
  non-QB model) the reference levels.
- **Estimand:** θ = (CLOSE − DECIDED) × (CONCUSSED − OTHER-INJURY) = β(OTHER×DEC) − β(CONC×DEC). It is reported
  with CR1 standard errors clustered by game, using the `cluster_ols` function copied verbatim from
  `allpos_extension/analysis/acommon.py` (hand-rolled numpy). The SE of the contrast is √(c′Vc).
  - p is two-sided normal; 95% CI = θ ± 1.96·SE.
  - Bins or levels with no observations are dropped from the design. A column that is all zero is dropped and logged.
- **Also reported from the same fit:**
  - the CONCUSSED CLOSE − DECIDED gap, −β(CONC×DEC) − β(DEC);
  - the OTHER-INJURY gap, −β(OTHER×DEC) − β(DEC);
  - the MINOR KNOCK gap, −β(DEC);
  - θ′ = (CLOSE − DECIDED) × (CONCUSSED − MINOR KNOCK) = −β(CONC×DEC), as secondary.
- **Versions:**
  - **POOLED** (QB 2009–2023 + non-QB 2016–2023) is primary.
  - **NON-QB only** (2016–2023) is co-reported.
  - QB-only is a descriptive table only (expected far below the gate).
- **Secondary outcome:** the same model with minutes out as the outcome, among returners only. It is conditional on
  return, so it is a selected sample and described as such.

**Sensitivities** (each with its own gate):
- **S1:** forced absence k = 2 (eligibility then needs ≥ 3 side plays after the note).
- **S2:** exclude notes in the last 5 minutes of regulation (qtr 4 and < 5:00 left) and in OT. OT is added because
  there is likewise little or no time to return.
- **S3:** CONCUSSED restricted to notes with head/concussion wording; the other groups are unchanged. Head wording
  means `concuss|\bhead\b|blow to the head|helmet` (case-insensitive) in either of:
  - the note row's text after the "was injured" match; or
  - any other row of the same game whose desc matches that regex within 80 characters of the player's last name
    (pbp-style name after the first ".") or of "#<jersey>". A conflicting first initial ("X.Last" with
    X ≠ his initial) rejects the match.

  The number of head-worded notes is also reported for every group.
- **Added (not requested; declared here):**
  - **S4:** clock-bin FE interacted with group (group-specific clock profiles).
  - **S5:** era fixed effects added.

## 8. Interpretation rule (fixed now)

Applied to θ, POOLED primary:
- **Supported:** p < 0.05.
- **Suggestive:** p < 0.10.
- **Not detected:** otherwise, reported with the 95% CI.
- If the gate fails: **uninformative**, descriptives only.
- The non-QB version and the sensitivities are read as consistency checks, not separate verdicts.
- θ > 0 means concussed players return relatively more often in close games than in decided ones, compared with the
  same gap after other injuries. That is the score-dependence the protocol should rule out. θ < 0 is the reverse.

**Caveats stated in advance:**
1. Noted injuries are visible ones, so this is a selected subset of injuries and of concussions. Concussions with no
   note (most of them) are outside this design.
2. Some returns after a note may be appropriate. The player may have been evaluated and cleared, with the concussion
   emerging or being diagnosed later. A return is close to, but not proof of, a protocol failure.
3. The next-week diagnosis may follow a later hit in the same game, not the noted one. The note then times a
   different injury.
4. **Attribution limits.**
   - A W−1 bye pushes a concussion listing to W+2. Strict attribution then puts that player in MINOR KNOCK.
   - Non-head listings are noisier than concussion listings.
5. **Return is measured from participation (non-QB) or identifiable QB snaps (QB).**
   - A QB who returns only for handoffs and is then pulled is missed.
   - A play with participation errors can flip a single-play return.
6. "Game state at injury" is the score state at that instant. A game can move between bands while the player is out.
7. The clock FE control timing, but CLOSE notes are earlier and leave more time to return. Residual within-bin timing
   differences are possible, and S2 and S4 address them.

## 9. Files

- `common.py`: loaders, regexes, verbatim `cluster_ols`, model helpers.
- `m1_build.py`: notes, groups, band, clock and eligibility → `out/work/notes.parquet` (git-ignored: player ids),
  plus gate counts → `out/m1_counts.txt`.
- `m2_outcomes.py`: return and time out.
- `m3_stats.py`: models and sensitivities.
- `m4_report.py`: tables.
- `RESULTS.md`: results, with deviations from this plan logged there.
