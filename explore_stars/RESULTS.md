# Star-player subgroup analysis of score-dependent removal: RESULTS (EXPLORATORY, POST-HOC)

Run: 2026-11-02, after `PLAN.md` (written 18:26Z) and its pre-outcome addendum (counts and power, written before any
outcome was computed). Code: `s1_counts.py` (star construction, counts, power; no outcomes), `s2_stats.py` (designs
1–3, planned), `s4_posthoc.py` (post-hoc checks, see Deviations); helpers `scommon.py`, `stcommon_cr1.py` (verbatim
copy of `explore_timing/tcommon.py`). Logs and tables: `out/`. Data: the official v2 POOLED cache (2016–2023),
read-only.

**This is a post-hoc subgroup analysis run after null results.** Any positive finding below is hypothesis-generating
only. It would need to be pre-registered and confirmed on future data (2024+ seasons, never opened here).

## Bottom line

By the pre-specified rule the verdict is **Suggestive**, but the two designs disagree.
- **Same-clock design (primary): nothing.** The star × score triple difference is −0.24 pp per play (95% CI −2.37 to
  +1.88, p = 0.82). Among stars alone, concussed vs uninjured at the same game clock is −0.45 pp (CI −2.28 to +1.39).
  The point estimates run the wrong way.
- **Event study at the moment the game becomes decided: positive.** The star triple difference is +3.46 pp per play
  (CI +0.58 to +6.34, p = 0.019). That rests on 11 vs 4 star exits after vs before the crossing. It is not robust:
  it fades with an 8-minute window (p 0.21), it does not appear for first-round picks or prior-season workhorses, and
  half of it comes from a *drop* among non-stars.
- **Read together,** this is weak and internally inconsistent evidence. At most it is one hypothesis worth
  pre-registering for 2024+ data, and it is not a finding.
- **What the same-clock CI rules out:** a star-specific score effect larger than about +1.9 pp per play, which is about
  1.8 times the original (timing-confounded) A5 effect. It cannot rule out the moderate effects that matter.

## Star construction and match rate

**Primary star definition: contract value.**
- OverTheCap historical contracts (nflverse release `contracts`, `historical_contracts.parquet`, downloaded once to the
  git-ignored `data_raw/`).
- The file has 53,581 rows. Rows with `year_signed` = 0 (unknown) or > 2023 were dropped at load (asserted), leaving
  38,938. The columns that run past 2023 (`is_active`, `season_history`, `contract_history`) were never loaded.
- **Contract in force:** the file has signing years but no reliable signing dates. The rule is the most recent
  contract with `year_signed` ≤ season, and the largest APY if several share that year. Sensitivity:
  `year_signed` ≤ season − 1.
- **Value measure:** APY ÷ the salary cap of the signing year. The implied caps match the public ones, for example
  155.4 for 2016 and 225.0 for 2023 ($M). This is the file's `apy_cap_pct` at full precision; the stored column is
  rounded to 0.1%, which causes ties.
- **Ranking:** within position group (WR, TE, RB, OL, DL, LB, CB, S) × season. The pool is all players with at least
  one eligible regular player-game in that group and season (64 group-seasons, median pool 79 players).
  **Star = top 20%** (at or above the 80th percentile). Unmatched players count as non-stars.

**Match rate.**
- 98.9% of ranking-pool player-seasons have a contract in force (4,891 / 4,945). By season the rate runs from 97.4%
  (2016) to 100% (2023); by position group, OL is lowest at 97.5%.
- 323 / 326 concussed player-games are matched (99.1%).
- Links: 35,954 contract rows via `gsis_id` and 16 via `otc_id` → `players.parquet`.

A private name check (`out/private/`, git-ignored) shows the expected top earners per group-season.

**Secondary star definitions.**
- **(A) First-round pick:** `players.parquet` `draft_round`, with the contract file as fallback. No `draft_picks`
  download was needed.
- **(B) Prior-season workhorse:** in the prior regular season, 12 or more games at ≥ 50% side snap share, and a mean
  share of at least 0.90 (snap counts 2015–2022, linked by pfr_id).

## Counts and power (fixed before any outcome; `out/s1_counts.csv`, `out/s1_power.csv`)

Concussed regular starters by star status (primary): **85 stars, 241 non-stars**. That is 26% stars, against 20.7% in
the ranking pool. Uninjured player-games: 10,794 stars and 30,177 non-stars.

Concussed stars by position: OL 31, CB 23, LB 12, S 8, TE 6, WR 5.

The secondary definitions give these star / non-star splits:

| definition | stars | non-stars |
|---|---|---|
| first-round pick | 93 | 233 |
| prior-season workhorse | 130 | 196 |
| contract, lag 1 | 76 | 250 |

| design (primary stars) | star concussed pg | smaller star cell | informative (≥ 40)? | projected SE triple | MDE triple (80%) |
|---|---|---|---|---|---|
| D1 same-clock | 84 | 44 | yes, barely | 1.08 pp | 3.0 pp |
| D2 event study | 55 at risk | 48 | yes | 2.2 pp | 6.1 pp |
| D2 placebo | 52 at risk | 43 | yes | 2.4 pp | 6.6 pp |

How the counts and power compare with the results:
- **D1:** the realised SE was 1.08 pp, exactly as projected.
- **D2:** the realised SE was 1.47 pp. The binomial projection was conservative.
- **Lag-1 sensitivity:** D1 has 38 in the smaller star cell, so it was labelled uninformative in advance.

## Main table (primary star definition; pp per play; CR1 clustered by game; `out/s2_design1.csv`, `out/s2_design2.csv`)

| design | stars: concussed − uninjured | non-stars | **triple (star − non-star)** | p (game) [player] |
|---|---|---|---|---|
| **D1 same-clock, regression** (primary) | −0.45 [−2.28, +1.39], p 0.64 | −0.20 [−1.27, +0.87] | **−0.24 [−2.37, +1.88]** | 0.82 [0.83] |
| D1 same-clock, stratified | −0.76 [−2.04, +0.53], p 0.25 | −0.00 [−0.91, +0.91] | −0.76 [−2.33, +0.82] | 0.35 |
| **D2 event study** (forward crossing, ±5 min) | +2.68 [+0.20, +5.17], p 0.035 | −0.78 [−2.22, +0.67] | **+3.46 [+0.58, +6.34]** | 0.019 [0.017] |
| D2 placebo (score change, no crossing) | +1.12 [−1.46, +3.71], p 0.39 | +0.44 [−0.99, +1.88] | +0.68 [−2.28, +3.63] | 0.65 |
| *Unadjusted D1 (confounded by timing)* | +0.77 [−0.57, +2.11], p 0.26 | +1.15 [+0.31, +1.99], p 0.008 | −0.38 [−1.97, +1.21] | 0.64 |

Notes:
- **What each design estimates.** D1 = (DECIDED − CLOSE) × (concussed − uninjured), within 5-minute game-clock bins.
  The star stratum keeps 11 bins and drops bin 0 and OT, which have an empty cell. D2 = (post − pre) × (concussed −
  uninjured) in miss rate, within ±5 game minutes of the first forward crossing of |wp − 0.5| > 0.35.
- **Minimum detectable effect (80% power):** 3.0 pp for the D1 triple and 2.6 pp for the D1 star-only DiD; 4.1 pp
  for the D2 triple, using the realised SE.
- **Reproduction:** the unsplit D1 reproduces `explore_timing` A5. Regression −0.0027, stratified −0.0005, unadjusted
  +0.010498, all matching.
- **Timing confound in the unadjusted row:** even here, stars do not show a larger score gap than non-stars.

**Secondary star definitions** (do not feed the verdict):

| definition | D1 triple (reg) | p | D2 triple | p | D2 placebo triple | p |
|---|---|---|---|---|---|---|
| contract, lag 1 (D1 uninformative) | +0.56 [−1.94, +3.07] | 0.66 | +2.80 [−0.09, +5.70] | 0.058 | −0.31 | 0.82 |
| contract, unmatched dropped | −0.23 [−2.37, +1.91] | 0.83 | +3.48 [+0.57, +6.40] | 0.019 | +0.97 | 0.51 |
| first-round pick | −0.63 [−2.84, +1.57] | 0.58 | +0.95 [−1.60, +3.51] | 0.46 | −0.60 | 0.66 |
| prior-season workhorse | −0.86 [−2.68, +0.95] | 0.35 | −0.52 [−3.07, +2.03] | 0.69 | −0.14 | 0.92 |

The D2 signal is specific to the contract definition. Contract-lag-1 and unmatched-dropped share most of their stars
with the primary.

### Post-hoc checks of the D2 result (`out/s4_log.txt`; not planned, no verdict weight)

**What the D2 result rests on.**
- Star concussed miss rate per play: 1.2% before the crossing (4 exits in 329 plays) and 3.9% after (11 exits in 279
  plays). The 11 post exits come from 11 player-games in 11 games.
- Non-star concussed: 2.3% before (18 exits) and 1.4% after (9 exits).
- Uninjured players are flat, at 0.2–0.3% in both strata.

**Star-label permutation.** Star status was shuffled among the 207 at-risk concussed player-games (5,000 draws). The
triple has p = 0.015, so the CR1 normal approximation is not misleading here.

**Window.**

| window | D2 triple | p | placebo triple |
|---|---|---|---|
| ±3 min | +4.65 pp | 0.012 | −0.45 |
| ±5 min | +3.46 pp | 0.019 | +0.68 |
| ±8 min | +1.52 pp | 0.21 | +0.91 |

The effect is concentrated right at the crossing and dilutes quickly.

**Leave one season out:** the triple stays between +2.8 and +4.1 pp (p 0.013–0.069).

**Relative-time trend control.** With a group-specific linear slope within the window, the triple is +5.37 pp
(CI +0.20 to +10.55, p 0.042). But the star-only DiD falls to +1.71 pp (p 0.40), and the non-star DiD becomes −3.67 pp
(p 0.032). Much of the triple therefore comes from non-stars, not from stars being pulled.

**Unsplit event study** (all concussed vs uninjured): +0.28 pp (CI −1.00 to +1.55), p 0.67.

**Star forward crossing minus star placebo:** +1.56 pp, descriptive.

## QBs, for comparison (quoted from `explore_timing_qb/RESULTS.md`; 2009–2023, asserted there; not recomputed)

No QB data was loaded here.

| QB statistic, same game clock | estimate | 95% CI | p (game) |
|---|---|---|---|
| S4: violent vs quiet dropbacks, diagnosed QB-games, regression | +21.7 pp | +1.0 to +42.3 | 0.040 |
| S4, stratified | +17.3 pp | −0.6 to +35.3 | 0.058 |
| 2-HEAD: diagnosed vs uninjured QB-games (the analogue of the star-only D1), regression | +0.5 pp | −2.2 to +3.2 | 0.69 |

Two points for comparison:
- The QB analogue of the non-QB star-only same-clock DiD (2-HEAD) is null, just as the non-QB star D1 is null
  (−0.45 pp).
- The QB result that survives (S4) is a different contrast: removal right after a violent hit, on a different scale.
  Neither the QB evidence nor the non-QB star evidence shows that high-value concussed players are generally removed
  more in decided games at the same clock.

## Descriptives

**Design 3: time to exit** (`out/s3_time_to_exit.csv`). This covers concussed regulars with ≥ 5 team side plays after
their last on-field play.

| | exited | median exit minute [IQR] | state at exit: CLOSE / MID / DECIDED |
|---|---|---|---|
| stars | 71 of 85 (84%) | 29.8 [23.2–45.3] | 39% / 31% / 30% |
| non-stars | 189 of 241 (78%) | 29.9 [21.5–43.1] | 44% / 24% / 32% |

Median exit minute by state at exit:

| state at exit | stars | non-stars |
|---|---|---|
| CLOSE | 24.9 (n 28) | 29.3 (n 83) |
| DECIDED | 36.2 (n 21) | 41.3 (n 61) |
| MID | 32.9 (n 22) | 26.1 (n 45) |

Stars exit about as often and as early as non-stars. There is no sign that they are kept on longer in close games.

**Design 1 star bins** (`out/s2_d1_bins_star.csv`). In bins 7–9 (late Q3 to mid-Q4), concussed stars' removal rate
per play is *higher* in CLOSE plays (4.6–7.9%, 38–109 plays per cell) than in DECIDED plays (1.2–4.1%). That is the
opposite of the hypothesis, on small cells.

**Events.**

| events | games | median event minute |
|---|---|---|
| forward crossings | 2,151 of 2,191 | 31.0 |
| placebo score changes | 2,087 | 23.2 |

Placebo events come earlier in the game.

## Verdict (rule fixed in PLAN.md, primary star definition)

| criterion | value | met? |
|---|---|---|
| D1 triple > 0 with p < 0.05 | −0.24 pp, p 0.82 | no |
| D2 triple same sign as D1 (both > 0) | D2 +3.46 vs D1 −0.24 | no (signs disagree) |
| Suggestive: positive triple with p < 0.10 in D1 or D2 | D2 +3.46 pp, p 0.019 | yes |
| Informative (≥ 40 in smaller star cell) | D1 44, D2 48 | both, barely |

**Verdict: SUGGESTIVE** under the mechanical rule. The suggestion comes entirely from the event study.

How to read it:
- **The primary same-clock design is a clear null with the wrong sign.** It rules out star × score interactions above
  +1.9 pp per play, and star-only effects above +1.4 pp.
- **The event-study signal is fragile.** It rests on 15 star exits, is sensitive to the window, is absent under the
  two non-contract star definitions, and is half-driven by non-stars.
- **Multiplicity.** It is one of roughly 20 subgroup tests run after a null.
- **Next step.** It does not support claiming that score-dependent removal is concentrated among stars. If pursued,
  pre-register on 2024+ data: contract-top-20% concussed regulars; D2 (post − pre) × (concussed − uninjured) × (star −
  non-star) at the first forward crossing, ±5 min; one-sided α 0.05. Power will need pooling of several seasons; the
  MDE here is about 4 pp.

## Deviations from PLAN.md

1. **No `draft_picks` download.** The first-round flag came from `players.parquet` `draft_round`, already on disk,
   with the contract-file `draft_round` as fallback. Only one file was downloaded (`historical_contracts.parquet`).
2. **Ranking key** = APY ÷ implied signing-year cap, instead of the rounded `apy_cap_pct`. This is the same quantity.
   It was fixed in the pre-outcome addendum, before any outcome.
3. **Post-hoc checks** (`s4_posthoc.py`) were added after seeing the D2 result: exits per player-game, the star-label
   permutation, W = 3/8 windows, leave-one-season-out, the relative-time trend control and the unsplit event study.
   None feeds the verdict.
4. **D1 star-stratum bins:** bin 0 and OT were dropped (empty cells), as the rule allows. The D1 star analysis
   therefore uses 84 of 85 concussed stars.
5. **Cosmetic log fix and re-run.** A log line in `s2_stats.py` (Design 3) wrongly compared frame rows with
   `team_side_plays_part`; it was replaced by a neutral row count and the script was re-run. Every number was
   unchanged.
6. **QB results** were quoted, not recomputed, so no QB file was opened in this folder. The source analysis asserted
   2009–2023.

Hard rules kept:
- Non-QB data 2016–2023 only (asserted).
- Contracts with `year_signed` > 2023 dropped at load (asserted); snap counts 2015–2022 only.
- One download; no API calls.
- Nothing written outside `explore_stars/`.
- `run_v2.py` was not run, and `KEY_DO_NOT_OPEN.csv` was not opened.
- No commit.
- Player names appear only in `out/private/`, which is git-ignored along with `data_raw/`.
