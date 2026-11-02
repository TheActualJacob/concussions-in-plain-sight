# Exploratory pre-specification: is removal score-dependent after other injuries, and is concussion different?

**Written 2026-11-02, before any statistic in this folder was computed.** Author: Robert Jacob Ryan.

**Status: EXPLORATORY.** The pre-registration (`prereg/PREREGISTRATION.md`) and its official sealed-run output stand unchanged. Nothing here is confirmatory, whatever it shows. This file fixes the injury categories, attribution, frames, statistics, inference, and the meaning of each outcome before any of them is computed.

Before writing this file I inspected only data structure: the injury-report column names, the value lists of `report_primary_injury`, `report_secondary_injury`, and `practice_primary_injury` for QBs, the share of rows with a missing game-status field, and the column lists of the existing frames. I did not count injured QB-games per category or compute any removal rate.

## 0. Hard boundaries

- **NFL seasons 2009–2023 only.** Every script filters to `season ∈ [2009, 2023]` at load and asserts it. `tables/` holds 2024–25 rows from the sealed run; they are dropped at read time. No 2024/2025 file is read or fetched.
- Untouched (read-only): `prepare.py`, `prereg/`, `experiments/`, `tables/`, `audit/`, `explore_allplays/`, `cfb_extension/`, `soccer_extension/`. `prepare.py` is not rerun. Raw injury files come from `data_raw/nflverse/injuries_{2009..2023}.parquet` (fetched earlier by `audit/a1_fetch_raw_dev.py`).
- No LLM or API calls.
- Code in `explore_otherinj/y*.py`, outputs in `explore_otherinj/out/`.
- **Statistical code.** `e2b()` is copied **verbatim** from `prereg/final_run.py`, and `e2b_ddd()` verbatim from `explore_allplays/xcommon.py` (itself verbatim from the CFB frozen runner). A run-time check compares the function source text with the originals. Only inputs change: the `diag` column of the QB-game table and, for statistic 2, the `violent` column of the play frame (§3).

## 1. Injury categories (QBs, weekly injury reports)

### 1.1 Which field
- **Primary specification: `report_primary_injury` only**, for every non-head category. This matches how the existing lower-body control was built (`experiments/e3_power.py`, `audit/a7`).
- **HEAD is the frozen concussion definition**, unchanged: a row is a concussion row if `report_primary_injury`, `report_secondary_injury`, or `practice_primary_injury` contains `"oncussion"` (`prepare.py`). Episodes come from `tables/conc_episodes.parquet` (2009–2023 rows, `position=="QB"`).
- Rows with a missing `report_primary_injury` (about 940 QB rows, almost all 2016+, practice-only listings with no game status) carry no category in the primary specification.
- **Sensitivity ANYFIELD** (§5): a row belongs to a category if any of the three fields `prepare.py` uses (`report_primary_injury`, `report_secondary_injury`, `practice_primary_injury`) matches it. Each field is classified separately, so a row can feed more than one category. This makes non-head categories symmetric with HEAD, and it also catches a lingering injury that appeared only on a practice listing the week before.

### 1.2 Categories and regexes
Applied to each field string. Order of application: EXCLUDED first, then the body categories.

| Category | Rule |
|---|---|
| **EXCLUDED** (not an injury; no category) | case-insensitive `illness\|not injury\|personal\|\brest\|coach\|\bflu\b\|non-football`, or empty/missing |
| **HEAD** | frozen concussion flag (`oncussion`, three fields), frozen episodes |
| **HEAD-OTHER** | not concussion and case-insensitive `\bhead\b\|\bneck\b\|\bjaw\b\|\bnose\b\|\bear\b\|\bface\b\|\bfacial\b\|\beye\b\|\bthroat\b` |
| **LOWER** | the frozen `LOW` regex from `experiments/e3_power.py`, case-sensitive, verbatim: `nkle\|nee\|amstring\|roin\|alf\|uadric\|oot \|oot$\|oe`, and not concussion |
| **UPPER** | case-insensitive `shoulder\|\barm\b\|forearm\|upper arm\|elbow\|hand\|wrist\|finger\|thumb\|collarbone\|clavicle\|bicep\|tricep` |
| **TORSO** | case-insensitive `\bribs?\b\|rib cage\|chest\|\bback\b\|abdom\|oblique\|\bcore\b\|\bhips?\b\|pectoral\|glute\|spleen\|kidney\|sternum\|lumbar\|pelvi`, **only if the string does not match LOWER** |
| **RESIDUAL** | non-missing, not EXCLUDED, not concussion, and matches none of HEAD-OTHER / LOWER / UPPER / TORSO (expected: thigh, fibula, achilles, feet) |
| **ALL-NON-HEAD** | LOWER ∪ UPPER ∪ TORSO ∪ RESIDUAL (body injuries; HEAD-OTHER is **not** included, because a "Head" listing may be an unlabelled concussion) |

Decisions documented:
- LOWER keeps the frozen regex exactly, so the existing placebo (`audit/a7`: +0.0555 on the dropback frame) can be reproduced. Lower-limb strings it misses (thigh, fibula, achilles, "Feet") fall in RESIDUAL and so count in ALL-NON-HEAD but not in LOWER.
- Hip, glute, and pectoral go to TORSO. Groin and quadriceps are already LOWER. Collarbone and biceps go to UPPER.
- "Neck" goes to HEAD-OTHER, not TORSO.
- HEAD-OTHER is reported (descriptives and single-category statistics) but is **not** part of any triple difference.

### 1.3 Episodes (new listings only)
For each category separately, the frozen collapse is applied to the rows of that category, exactly as in `e3_power.py`: sort by (`gsis_id`, `season`, `week`); a row starts a new episode when the gap to the player's previous row of that category in the same season is > 2 weeks (or it is his first such row of the season). An episode is a QB episode if its first row has `position=="QB"`.

**Lingering injuries.** A row in week W starts a new episode iff the player has no listing of that category in weeks W−1 or W−2 of the same season (gap > 2 ⇔ previous listing ≤ W−3). So the new-episode rule is exactly "not listed with that category in the prior 2 weeks". A script check confirms this on the data. Two limits, stated now: (i) in the primary specification "listed" means listed in `report_primary_injury`, so an injury carried only on a practice or secondary field the week before looks new (ANYFIELD addresses this); (ii) the rule does not look across seasons, but a week-1 episode attributes to week 0, which has no game, so preseason injuries never enter.

### 1.4 Attribution and precedence
- **Strict W−1 (primary, frozen rule).** A QB-game in week G is attributed to a category if a QB episode of that category starts in week G+1 of the same season, keyed by (`gsis_id`, `season`, `start_week − 1`) = (`passer_player_id`, `season`, `week`).
- **Precedence at the QB-game level:** HEAD > HEAD-OTHER > body categories. A QB-game attributed to HEAD is removed from every other category; a HEAD-OTHER game is removed from all body categories. Among body categories a game may belong to more than one (e.g. new ankle and new shoulder episodes the same week). It then counts in each single-category statistic and once in ALL-NON-HEAD. The overlap is reported.
- **Uninjured** QB-games (reference for statistic 2): QB-games attributed to no new episode of any category (HEAD, HEAD-OTHER, LOWER, UPPER, TORSO, RESIDUAL) under the specification in use. QBs playing through an older, already-listed injury stay in the reference.
- **Sensitivity BYE** (§5): the `audit/a8` extension. If the QB has no game in W−1 and his team had no game in W−1 (bye), the episode attributes to his game in W−2. Applied to every category.

## 2. Removal frames

- **(a) Frozen dropback frame.** `tables/qb_dropbacks.parquet` (2009–2023) and `tables/qb_games.parquet`. `violent` is the frozen definition.
- **(b) All-QB-snaps frame.** `explore_allplays/out/frames/nfl_rem.parquet` and `nfl_g.parquet`, built by `explore_allplays/x1_nfl_frames.py` (pre-spec `c442a9c`): dropbacks + scrambles + designed QB runs + kneels + spikes. `violent := violent_P` (that folder's primary run-violence definition). These files are read, never rewritten. Check: the HEAD diagnosed DiD must reproduce +0.1311.
- **Removal outcome and bands: frozen `e2b`.** The QB is absent from both of the team's next 2 rows of the frame; CLOSE |wp−0.5| ≤ 0.20, DECIDED > 0.35, MID dropped. "Q1–3" = `qtr ≤ 3` (the `q13` switch of `e2b`).

## 3. Statistics

Computed for each of HEAD, LOWER, UPPER, TORSO, ALL-NON-HEAD (and HEAD-OTHER, single-category only), on frames (a) and (b), for all quarters and for Q1–3.

1. **Diagnosed DiD (frozen `e2b`, `diag_only=True`)** with `diag := 1` for that category's QB-games: (DECIDED − CLOSE) × (violent − quiet snaps) in removal rate.
2. **Injured-vs-uninjured DiD (C4-DDD analog):** (DECIDED − CLOSE) × (injured − uninjured QB-games), removal rate per snap, all snaps. Computed with the verbatim `e2b`: the frame's `violent` column is replaced by the injured-game indicator, and `diag := 1` for injured ∪ uninjured QB-games (games injured in another category are dropped). Since `e2b` is a 2×2 cell DiD, this returns exactly statistic 2.
3. **Triple differences (KEY): HEAD minus X**, for X ∈ {LOWER, UPPER, TORSO, ALL-NON-HEAD}:
   - **3a (from statistic 1):** DiD_HEAD − DiD_X, each from the frozen `e2b`.
   - **3b (from statistic 2):** the uninjured reference cancels, so HEAD − X = (DECIDED − CLOSE) × (HEAD games − X games) in removal rate per snap. Computed with the verbatim `e2b` on HEAD ∪ X games with `violent := HEAD indicator`.

**Primary quantity** (still exploratory): 3a, HEAD − ALL-NON-HEAD, frame (a), all quarters. Everything else is secondary.

Pipeline checks before any new number is read: HEAD statistic 1 frame (a) = +0.1548 (indep p 0.054, game-cluster p 0.037, QB-cluster p 0.036); frame (b) = +0.1311; LOWER frame (a) = +0.0555 (Q1–3 +0.0198); HEAD − LOWER game-clustered triple interaction = +0.0993 (p 0.22), all as in `audit/a7`; frozen `e2b_ddd` HEAD = +0.1510.

## 4. Inference (all p-values reported)

- **Independent plays.** The `e2b` z-test. For 3a, SE = √(se_HEAD² + se_X²) (as in `e2b_ddd`). For 2 and 3b, `e2b`'s own SE.
- **Cluster-robust (CR1), by game and by QB.** Saturated linear probability model on the same rows, ported from `audit/common.py::cluster_ols`: statistic 1 `miss ~ violent × decided`; statistic 2 `miss ~ injured × decided`; 3a `miss ~ violent × decided × head` (on HEAD ∪ X rows); 3b `miss ~ head × decided` (HEAD ∪ X rows). The interaction coefficient equals the cell DiD exactly.
- **Permutation, 5,000 draws each, seed 20261102.** Two-sided p = share of draws with |sim| ≥ |obs| (the `audit/a2` convention); null mean also reported.
  - Statistic 1, single category: the **time-aligned band-path permutation of `audit/a2`**. Each injured QB-game's band labels are replaced by those of another randomly permuted QB-game of the same category, matched by `game_seconds_remaining` (nearest play; path source = all of that team's rows in the frame, incl. the backup). Frame (b) takes `game_seconds_remaining` from raw pbp by (game_id, play_id).
  - Statistic 2, single category: injured/uninjured labels shuffled across injured ∪ uninjured QB-games, group size fixed.
  - 3a and 3b: **category labels shuffled across HEAD ∪ X injured QB-games**, group sizes fixed.
  - Draws with an empty cell are dropped and the count of valid draws reported.

**Expected power (stated now).** HEAD's statistic-1 SE is about 0.08, so any HEAD − X SE is at least 0.08 and the minimum detectable triple difference at 80% power is roughly 0.22. A null triple difference will usually be uninformative, not evidence of sameness.

## 5. Pre-specified sensitivities (reported in full; independent and clustered p only, no permutation)
- **ANYFIELD** categories (§1.1), statistics 1, 2, 3a, 3b, both frames, both quarter sets.
- **BYE** attribution (§1.4), same list.
- **Starter reference** for statistic 2 and 3b: injured and uninjured QB-games restricted to games in which the QB took his team's first row of the frame. This addresses composition: uninjured games include backups who enter only in blowouts.

## 6. Descriptives (per category, frame (b))
- Number of injured QB-games; overlap across body categories.
- **Left the game:** exited if the team has ≥ 2 rows of frame (b) after the QB's last row (all-snaps exit, the CFB rule of `explore_allplays` §1.3). For HEAD this is compared with `audit/out/a4_exit_allsnaps_dev.csv` (`exited_v2`, 63/80 exits).
- **By game state at the QB's last snap:** band (CLOSE / MID / DECIDED, from that row's `wp`) and quarter (Q1–3 / Q4+) of the last snap; the share who left within each band; the band distribution among those who left.
- Same descriptives for uninjured QB-games and uninjured starters as a baseline.

## 7. What each outcome would mean

Labels used below. **Supported:** p < 0.05 under independent, game-clustered, and permutation inference. **Suggestive:** p < 0.10 under at least two of the three, or p < 0.05 under one. **Not detected:** otherwise. A triple difference is **uninformative** if its 95% CI (game-clustered) contains both 0 and HEAD's own statistic.

- **Other injuries, statistic 1 or 2 positive and supported/suggestive:** removal after ordinary injuries also follows the scoreboard. That is plausibly legitimate (resting a sprained ankle in a blowout, playing through it in a close game) and is the benchmark.
- **Other injuries, ≈ 0 and not detected:** no sign that removal after other injuries tracks the score.
- **3a/3b ≈ 0 (concussion looks like other injuries):** in this data, removal after concussions is no less score-dependent than removal after other injuries. Pattern statement only: no evidence the protocol makes removal independent of the score *relative to ordinary injuries*. Not evidence of intent.
- **3a/3b negative and supported/suggestive:** concussion removal is *less* score-dependent than other-injury removal, consistent with the protocol doing what it is meant to do (even if the headline S4 pattern exists).
- **3a/3b positive and supported/suggestive:** concussion removal is *more* score-dependent than other injuries. Notable, given the protocol is meant to remove the score from the decision.
- **3a/3b uninformative** (expected given power): the data cannot tell whether concussion differs from other injuries. The paper should say so; S4 stays "suggestive," and its concussion specificity stays unestablished.
- **Statistic 1 vs 2 disagree for a category:** statistic 1 assumes the injury coincides with a violent snap, which fits many non-head injuries poorly (non-contact sprains). For non-head categories, statistic 2 is the better-fitting measure; for HEAD, statistic 1 is the frozen one. Disagreement is reported, not resolved by choosing.
- **Frames (a) vs (b) disagree:** reported side by side; (a) is frozen, (b) is the more complete snap record.

Every number computed is reported in `RESULTS.md` and logged in `results.tsv` (verdict EXPLORATORY), including the ones that weaken the S4 finding.
