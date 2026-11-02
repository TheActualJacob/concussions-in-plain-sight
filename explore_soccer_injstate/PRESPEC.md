# Exploratory pre-specification: in soccer, does removal after an injury depend on the score, and did that change once concussion substitutes were allowed?

**Written 2026-11-02, before any statistic in this folder was computed.** Author: Robert Jacob Ryan.

**Status: EXPLORATORY.** This covers all injuries, not head injuries; the head-injury plan is `soccer_extension/PRESPEC_DRAFT.md` (not run, too few labels). The NFL pre-registration and its sealed run are unchanged. This file fixes the units, outcome, bands, statistics, inference, holdout and the meaning of each outcome before any of them is computed.

**What had been seen before writing this.** The table schemas, and the descriptive counts that `soccer_extension/DATASET_V1.md` reports: matches, substitutions, injury-coded substitutions and Injury Stoppages by era, and the game state of the 28 timed head-injury labels. No removal rate after an Injury Stoppage, by any game state, has been computed.

## 0. Hard boundaries

- **Inputs, read-only:**
  - `soccer_extension/tables/match_state.parquet`
  - `events_subs.parquet`
  - `appearances.parquet`
  - `matches.parquet`
  - `rules.csv`
- **Nothing in `soccer_extension/` is modified or rebuilt.** No network access, no downloads, no LLM or API calls.
- **NFL and CFB files** (`prepare.py`, `prereg/`, `experiments/`, `tables/`, `cfb_extension/`, `audit/`, `explore_*`) are not read or touched.
- **Location.** Code is `explore_soccer_injstate/s*.py`; outputs go to `explore_soccer_injstate/out/`.
- **Python.** Run with `python3 -I`.
- **Player names.** Names of injured players are health data about identifiable people. Outputs are aggregate only, with no player names in `RESULTS.md` or `out/` except a pipeline-check CSV that is git-ignored.

## 1. Holdout (sealed split)

- **Which matches are sealed.** A match is SEALED if `int(sha256(match_id.encode()).hexdigest(), 16) % 10 < 3`, which is about 30% of matches. Every other match is DEV.
- **What is computed on the split.** The split is computed once and written to `out/split.csv`, holding `match_id` and `split`. This file is committed.
- **What runs on DEV.** Every statistic, sensitivity, descriptive and figure in this folder uses DEV matches only.
  - Each script asserts this at load: it drops SEALED rows and asserts that none remain.
  - The only things computed on SEALED matches are counts of matches and stoppages, used to state the size of the holdout.
- **Later use of the holdout.** SEALED is kept for a later one-shot confirmatory run under a frozen copy of this plan. That run is not part of this task.

## 2. Units

- **Source.** StatsBomb matches only (`source == "statsbomb"`, regulation periods 1–2). Wyscout has no Injury Stoppage events and is not used.
- **Injured unit (treated).** The **first** StatsBomb `Injury Stoppage` in a match that names a given player.
  - Kept only if:
    - the player is an outfield player, determined from the lineup position if available; otherwise players who started as goalkeeper are excluded;
    - the player is on the pitch at the stoppage;
    - the stoppage is in regulation, at `t_min` ≤ 80, so the 10-minute window fits in regulation;
    - the player's team has at least 1 substitution remaining under `sub_limit` (not counting any concussion substitute).
  - **Timing variable.** `t_min` is the time of the stoppage.
- **Teammate controls.** For each injured unit, every other outfield player of the same team on the pitch at that same `t_min` who has no Injury Stoppage naming them in the prior 10 minutes.
  - Controls share the team, match, clock time, score and substitutions remaining. The contrast therefore removes the team's general tendency to substitute in that game state.
- **Who is on the pitch.** This is rebuilt from `appearances` (`started`, `on_from`, `off_to`) and `events_subs` (substitutions, permanent Player Off, red cards).
  - **Check:** at kickoff every team has 11 players on the pitch, and the count matches 11 − reds − permanent offs without a substitute in at least 99% of team-minutes. Report the rate.

## 3. Outcome

**Removed** means the player leaves the pitch for good within **10 minutes** after the stoppage, `t_min` < t ≤ `t_min` + 10, either by a substitution (any reason) or by a permanent Player Off.

- A temporary Player Off (the player returns) is not a removal.
- A red card is not a removal; it censors the unit.
- Units censored by a red card to that player within the window are dropped. The count is reported.

The same definition applies to injured players and to controls.

## 4. Game-state bands

All bands are measured strictly before the stoppage, from the injured player's team's perspective.

- **Primary (score):**
  - **CLOSE** = |`goal_diff`| ≤ 1
  - **DECIDED** = |`goal_diff`| ≥ 2
- **Sensitivity T (score and time):**
  - **CLOSE** = |gd| ≤ 1 with ≥ 15 regulation minutes remaining
  - **DECIDED** = |gd| ≥ 2 with ≤ 30 remaining
  - Everything else is dropped.
- **Sensitivity EP (leverage):** these cut-offs come from the head-injury draft and are fixed here without looking at their distribution.
  - **CLOSE** = `ep_swing_one_goal` ≥ 1.0
  - **DECIDED** = `ep_swing_one_goal` < 0.35
  - MID is dropped.
- **Leading vs trailing (secondary, descriptive):** DECIDED is split into DECIDED-LEAD (gd ≥ 2) and DECIDED-TRAIL (gd ≤ −2).

## 5. Concussion-substitute era

- **Era assignment.** `concussion_rule` from `match_state`, which comes from `rules.csv` by competition and match date.
  - **post** = `"yes"`
  - **pre** = `"no"`
  - **unknown** and **disputed** are excluded from statistic 2 and kept in statistic 1.
- **Known confounding.** Post-era matches are mostly women's matches and 2019+; pre-era matches are mostly men's 2015/16 leagues.
  - Primary statistic 2 uses all post vs pre matches.
  - Pre-specified sensitivities: within women's only; and the same-format pairs Women's World Cup 2019 vs 2023 and World Cup 2018 vs 2022.

## 6. Statistics

**1. Score-dependent removal after injury (primary).** On DEV, injured units plus their teammate controls:

> S1 = [P(removed | injured, DECIDED) − P(removed | control, DECIDED)] − [P(removed | injured, CLOSE) − P(removed | control, CLOSE)]

- A positive value means an injured player is more likely to be removed, over and above their teammates, when the game is decided than when it is close.
- This is the soccer analog of the NFL's (DECIDED − CLOSE) × (injured − uninjured) contrast.
- Also reported: the four cell rates, and the injured-only DECIDED − CLOSE difference.

**2. Did the rule change it? (triple difference).**

> S2 = S1(post) − S1(pre)

- A negative value means removal after injury became less score-dependent once concussion substitutes were allowed.

**3. Secondary outcome: injury-coded removal.** S1 and S2 recomputed with removal = substituted with StatsBomb `sub_reason == "Injury"` within 10 minutes.
- Under this outcome controls are near zero by construction, so the injured-only DECIDED − CLOSE difference is the main number.

**4. Adjusted model (secondary).** A linear probability model for removed on:
- injured × decided;
- fixed effects for 15-minute bin;
- substitutions remaining (1, 2, 3+);
- man advantage (−, 0, +);
- era;
- gender.

The coefficient on injured × decided is reported. The S2 version adds injured × decided × post, with all lower-order terms.

## 7. Inference (all p-values reported)

- **Cluster-robust, CR1, clustered by match.** Use a saturated linear probability model on the unit rows:
  - S1: `removed ~ injured × decided`
  - S2: `removed ~ injured × decided × post`
  - The interaction coefficient equals the cell difference-in-differences, and the script checks this.
- **Permutation test.** 5,000 draws, seed 20261102.
  - Each draw permutes band labels across injured units within strata of (15-minute bin × era). Every unit keeps its own control set, and the controls take the injured unit's permuted band.
  - Two-sided p = the share of draws with |sim| ≥ |obs|. Draws with an empty cell are dropped, and the number of valid draws is reported.
- **Expected power.** This is not computed, and no number is guessed here. The script reports the 95% CI half-width, and §8 uses it to judge whether a null result is informative.

## 8. Sensitivities (cluster-robust p only)

- **Bands:** T and EP (§4).
- **Window:** 5 and 15 minutes.
- **Goalkeepers:** included.
- **Substitutions remaining:** the "≥ 1 sub remaining" filter is dropped.
- **Stoppages:** all stoppages per player-match, not only the first, clustered by match.
- **Era subsets:** the within-women and same-format pairs from §5, for S2.

## 9. Descriptives (DEV)

- Units and controls by band × era × gender.
- Removal rates by |gd| (0, 1, 2, 3+) × 15-minute bin, for injured units and for controls.
- The share of injured units removed with an "Injury" code vs "Tactical" or other.
- A figure, `out/removal_by_state.png`, showing injured and control removal rates by |gd|, with match-clustered 95% CIs.

## 10. What each outcome would mean

**Labels:**
- **Supported:** p < 0.05 under both cluster-robust and permutation inference.
- **Suggestive:** p < 0.10 under both, or p < 0.05 under one.
- **Not detected:** otherwise.
- **Uninformative:** a not-detected estimate whose 95% CI also includes ±0.05.

**What each outcome would mean:**
- **S1 > 0, supported or suggestive.** In soccer, injured players are pulled more readily, relative to teammates, when the result is settled. This plausibly includes legitimate caution, such as resting a knock in a blowout and playing on in a tight game. It is the soccer benchmark for the NFL other-injuries comparison. It says nothing about head injuries specifically.
- **S1 ≈ 0, not detected.** Removal after an injury stoppage does not track the score, beyond what teammates' substitutions already show.
- **S1 < 0.** Injured players are pulled more readily in close games. Report it, and do not explain it away.
- **S2 < 0, supported or suggestive.** Removal became less score-dependent in the concussion-substitute era. This fits, but does not prove, a rule effect. Era is confounded with gender, year and competition, so the §5 subsets carry the weight.
- **S2 ≈ 0 or uninformative.** No detectable change, which is the expected result given that most injuries are not head injuries.
- **S2 > 0.** It became more score-dependent. Report it.
- **Primary and EP or T bands disagree.** Report this side by side and do not pick one.
- **None of these is evidence about intent or about concussion management specifically.**

Every number computed is reported in `RESULTS.md`, including those that cut against the NFL story.
