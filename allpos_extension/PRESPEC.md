# Pre-specification: score-dependent removal after concussion, all non-QB positions (NFL 2016–2023)

**Written 2026-11-02, before any outcome in this folder was computed.** Author: Robert Jacob Ryan.

**Status.**
- This is a **pre-specified extension with a sealed holdout**, following the QB study's design.
- The QB pre-registration (`prereg/PREREGISTRATION.md`), its sealed run, and Commitment 3 ("No new experiment ever touches 2024–2025") stand unchanged.
- **This extension uses no 2024 or later data.** Its holdout is a random 30% of 2016–2023 games (§1).

**What had been seen before writing this.**
- The data layer in `allpos_extension/DATA.md` and `DESIGN_NOTES.md`: schemas, linkage rates, episode counts by position, and power arithmetic scaled from the QB study.
- The QB results, and the QB other-injuries results (`explore_otherinj/`).
- **No removal, exit, snap-share or injury-mention outcome for any non-QB player has been computed.**
- Disclosure: during a schema check, the data agent printed all-position concussion-episode totals for 2024 and 2025 from `tables/conc_episodes.parquet`. These were totals only, with no positions and no outcomes. They are not used anywhere.

This plan adopts `DESIGN_NOTES.md` §0–§7 and §9, with the choices fixed below. Where this file and `DESIGN_NOTES.md` differ, this file governs.

## 0. Hard boundaries

- **Seasons:** 2016–2023 for play-level work, and 2013–2023 for the game-level descriptives in §6. Every script filters at load and asserts this. No 2024+ file is downloaded or read.
- **Read-only:** `prepare.py`, `prereg/`, `experiments/`, `tables/`, `audit/`, `explore_*`, `cfb_extension/`, `soccer_extension/`, `video_coding/`, `data_raw/`, `allpos_extension/tables/` and `allpos_extension/build/`.
- **Code and outputs:** code goes in `allpos_extension/analysis/a*.py`, outputs in `allpos_extension/analysis/out/`.
- **No network access and no LLM/API calls.**
- **Player names:** they never appear in committed outputs. Per-player check files are git-ignored.

## 1. Sealed holdout

- **Unit:** the game, so that a game's rows are never split.
  - **SEALED:** `int(sha256(game_id.encode()).hexdigest(), 16) % 10 < 3`
  - **DEV:** everything else.
  - Written to `analysis/out/split.csv` (game_id, split) and committed.
- **What uses DEV:** every statistic, sensitivity, descriptive and figure. Each script asserts this.
- **What is allowed on SEALED:** counts only (games, diagnosed player-games by group).
- **The SEALED run is a separate, later, one-shot step.**
  - It runs only after the DEV results are reviewed and the author explicitly approves it.
  - It uses the DEV code frozen at a commit recorded beforehand.
  - Its checks are directional, with the QB prereg thresholds:
    - **S4-type (A4, A4-DDD, A5):** *consistent* if the estimate is positive; *inconsistent* if it is below −0.05.
    - **Triple differences (A6):** reported, with no threshold.
  - Headline inference is on DEV + SEALED pooled, reported alongside DEV.

## 2. Sample

- **Diagnosed player-game:**
  - a non-QB player on the field (per participation) in game week G of season s;
  - with a HEAD episode starting in week G+1 (strict W−1; frozen 3-field concussion flag and episode rule);
  - not superseded.
- **Excluded:**
  - QBs (already analysed);
  - special-teams-only players (K/P/LS, `part_side == "ST"`);
  - player-games with the player's own Disqualification/Ejection;
  - player-games where the player had a W−1 team game but did not appear in it.
- **Position group** comes from `injury_episodes.position` at the episode's first row. For undiagnosed player-games it comes from the weekly roster position.
  - **SKILL:** RB, WR, TE, FB
  - **OL:** T, G, C, OL
  - **FRONT:** DE, DT, NT, DL, LB, ILB, OLB, MLB
  - **DB:** CB, S, FS, SS, DB
- **Regulars (primary sample for A4, A4-DDD, A5, A6):** `part_started == True`, `prev4_n ≥ 2`, and prior-4 snap share on his side ≥ 0.80. This applies to diagnosed and undiagnosed player-games alike.
- **Undiagnosed reference:** regular player-games of the same groups with no new episode of any category (HEAD, HEAD-OTHER, LOWER, UPPER, TORSO, RESIDUAL; `anyfield` spec) starting the next week.
- **Postseason:** included. A sensitivity drops it.

## 3. Definitions

### Play sequence and bands

- **Play sequence:** the player's side-of-ball plays (`team_plays`: same team, `unit == part_side`, not special teams, `has_part == True`), ordered by `side_idx`.
- **Band:** taken from that play's possession-team `wp`, as in the frozen e2b.
  - CLOSE: |wp − 0.5| ≤ 0.20
  - DECIDED: |wp − 0.5| > 0.35
  - MID: dropped
  - "Q1–3" = `qtr ≤ 3`

### Removal outcome (`miss`)

- **Primary.** For each play the player is on the field for, `miss = 1` if he is absent from:
  - every remaining play of the current drive on his side, and
  - every play of his team's next drive on his side.
- A play with no next drive on his side in regulation or overtime is dropped (censored).
- **Sensitivities:**
  - absent from the next k side plays, k ∈ {2, 5, 10};
  - the regulars cut-off at 0.65 and at 0.90;
  - all players, not only regulars.

### Violent play (`V_P`)

Personal-foul (PF) regex, case-insensitive, matched against `penalty_type`:

`roughing the passer|roughing the kicker|unnecessary roughness|lowering the head|face ?mask|horse collar|crackback|blindside`

Only accepted penalties count (as recorded in pbp).

- **SKILL (offense), on a play where:**
  - (a) he is the rusher, or the receiver on a completed pass, **and**
    - there is an opponent PF on the play, or
    - he fumbled with an opponent forced fumble, or
    - (rusher only) he was tackled for loss;
  - or (b) he is the targeted receiver (complete or not) **and** there is an opponent PF on the play.
- **FRONT and DB (defense), on a play where he is:**
  - the sack player, or
  - the QB-hit player, or
  - the forced-fumble player, or
  - the TFL player, or
  - the penalized player on his own PF.
- **OL:** no individual violent signal exists, so OL has no `V_P`. OL enters only A5 and A6b.
  - Sensitivity proxy: on the field when his QB was sacked or hit.
- **Quiet play:** every other side play of the player.
- **Broad exposure `V_B` (sensitivity):**
  - offense: the ball carrier or catch-maker on a play with a tackle;
  - defense: any solo or assist tackle.

## 4. Statistics (DEV)

### Primary

**A4. Score-dependent removal after violent plays.** The frozen e2b 2×2 cell DiD on regular diagnosed player-games, pooled over SKILL, FRONT and DB:

> (DECIDED − CLOSE) × (violent − quiet) in `miss` rate per play

**A4-DDD (co-primary).** A4 minus the same DiD on regular undiagnosed player-games of the same groups. This removes routine benching of starters in decided games.

### Secondary

**A5. Injured vs uninjured.** (DECIDED − CLOSE) × (diagnosed − undiagnosed player-games) in `miss` rate per play, all side plays, regulars.
- Pooled including OL.
- Also pooled excluding OL.

**A6. Concussion vs other injuries.** HEAD − ALL-NON-HEAD.
- Non-head categories use the `anyfield` spec as primary and `primary` as a sensitivity.
- Precedence: HEAD > HEAD-OTHER > body.
- **A6a:** A4-type DiD for HEAD minus the A4-type DiD for ALL-NON-HEAD (no OL).
- **A6b:** (DECIDED − CLOSE) × (HEAD − ALL-NON-HEAD player-games), all side plays (with OL).

**A1 (S1 analog, descriptive).** Share of diagnosed player-games in which the player did not return: ≥ 4 team side plays after his last on-field play.
- Reported by group, with the same share for undiagnosed regulars.

**A2 (S2 analog, descriptive).** Share of diagnosed player-games with no injury mention for the player anywhere in that game's pbp `desc` (frozen regex, name match; full game, all plays).
- Reported by group.

### Not attempted

- **S3 analog (performance drop):** there is no per-player performance measure for non-QBs comparable to EPA per dropback.

### Heterogeneity (all of A4, A4-DDD, A5)

- By group: SKILL, FRONT, DB, plus OL for A5.
- Q1–3 only.

## 5. Inference (all reported)

- **Independent z:** the e2b z-test.
- **CR1 clustered by game (primary)** and **by player (sensitivity)**.
  - Uses a saturated linear probability model with the same rows. The interaction coefficient must equal the cell DiD; this is checked.
  - Triple differences use the full three-way interaction model.
- **Permutation:**
  - A4: the `audit/a2` time-aligned band-path permutation, with path donors drawn from the same position group.
  - A4-DDD, A5 and A6: diagnosed/undiagnosed or category labels shuffled across player-games within position group.
  - 5,000 draws, seed 20261102.
  - If a permutation would take more than 2 hours, use 2,000 draws and say so.
- **Labels (QB-study rules):**
  - **Supported:** p < 0.05 under all three tests.
  - **Suggestive:** p < 0.10 under two, or p < 0.05 under one.
  - **Not detected:** otherwise.
  - **Uninformative:** a triple difference whose 95% CI contains both 0 and HEAD's own estimate.
- **Expected power** (DESIGN_NOTES §7): an MDE of about 0.06 pooled, before the regulars restriction and the 70% DEV share. Realistically about 0.08–0.10. Per-group tests are heterogeneity descriptives, not tests.

## 6. Pre-specified sensitivities

All are reported with independent and clustered p only:
- BYE attribution (`newep_bye_head`);
- `V_B` exposure;
- k ∈ {2, 5, 10};
- regulars cut-off at 0.65 and 0.90;
- all players;
- postseason dropped;
- OL proxy exposure;
- clustering by team-season;
- `primary`-spec controls for A6.

Game-level descriptive (2013–2023, DEV games): diagnosed vs undiagnosed regulars' in-game snap share minus their prior-4 baseline, by group. This is descriptive only, since it cannot be split by band.

## 7. Pipeline checks (before reading any statistic)

1. **QB reference.** The same code, run on QB rows of 2016–2023 DEV games with the frozen dropback definition of `miss` (next 2 team dropbacks) and the frozen `violent`, gives a positive A4 (direction only; the sample differs from the frozen frame).
2. **Interaction equals cell DiD** for every fit.
3. **Counts:** diagnosed regulars by group, DEV and SEALED.
4. **The `miss` sequence logic** is checked by hand on 5 randomly drawn undiagnosed player-games, with output written to a git-ignored file.

## 8. What each outcome would mean

- **A4 and A4-DDD positive, supported or suggestive.** The QB pattern generalises: after violent plays, concussed non-QB starters are more likely to come out when the game is decided than when it is close, beyond routine benching. This is a pattern in public data, not evidence of intent.
- **A4 positive but A4-DDD ≈ 0.** The excess is explained by starters resting in decided games, not by injury-related decisions.
- **A4 ≈ 0, not detected.** No sign that non-QB removal tracks the score. The QB finding may be QB-specific, or noise. Report it plainly.
- **A4 negative.** Concussed non-QBs are pulled more readily in close games. Report it.
- **A6 > 0, supported or suggestive.** Concussion removal is more score-dependent than ordinary injury removal, which is notable because the protocol exists to remove the score from the decision.
- **A6 ≈ 0 with a narrow CI.** Concussions are handled like other injuries with respect to the score. Unlike the QB study, this would be informative if the CI excludes ±0.05.
- **A6 < 0.** Concussion removal is less score-dependent than ordinary injuries, consistent with the protocol working.
- **A1 and A2.** Reported as descriptives by group, with no threshold.
- **The groups disagree.** Report it, and do not pick a group after seeing results.

Every number computed is reported in `analysis/RESULTS_DEV.md` and logged in `results.tsv` (verdict EXPLORATORY-PRESPEC), including those that weaken the QB findings.
