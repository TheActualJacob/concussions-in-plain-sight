# Star-player subgroup analysis of score-dependent removal: PLAN

Written: 2026-11-02T18:26Z (20:26 local), before the contract file was downloaded and before any outcome (`miss`) was
computed for this analysis. Any later change is logged under "Deviations" in `RESULTS.md`. A pre-outcome addendum
(star counts and power) is appended at the end of this file, timestamped, before any outcome is computed.

## Status of this analysis (read first)

**This is a post-hoc subgroup analysis run after null results.** The non-QB per-play score effect (A5/A6b) was
explained by game timing (`explore_timing/RESULTS.md`), and the only score result that survives a same-clock comparison
is the QB S4 contrast (`explore_timing_qb/RESULTS.md`). The star hypothesis was proposed after seeing those results.
Splitting a null sample into subgroups multiplies the chances of a false positive. **Any positive finding here is
hypothesis-generating only.** It would have to be pre-registered and confirmed on future data (2024+ seasons, which
are never opened here) before it could be claimed.

## Hypothesis (the author's)

Teams have the most incentive to keep a concussed player on the field in a close game when he is a star. Score-dependent
removal should therefore be concentrated among high-value players and diluted in the full sample of regular starters.

## Hard rules

- Seasons: non-QB 2016–2023 only; QB 2009–2023 only. No 2024+ data file is opened. The contract file may hold later
  rows: they are filtered out at load (contracts with `year_signed` > 2023 are dropped and never analysed; asserted).
- Network: exactly one download, nflverse release tag `contracts`, `historical_contracts.parquet` (or `.csv`), into
  `explore_stars/data_raw/`. The draft measure uses `allpos_extension/data_raw/players.parquet` (already on disk; it has
  `draft_round`), so the optional `draft_picks` download is not needed. No API calls.
- Read-only outside `explore_stars/` (including all caches). `run_v2.py --execute-sealed-once` is never run.
  `video_coding/KEY_DO_NOT_OPEN.csv` is never opened. No commit.
- No player names in committable outputs. Any name-bearing check goes to `explore_stars/out/private/` (git-ignored).
- Python `/opt/homebrew/bin/python3 -I`, hand-rolled statistics (CR1 helpers copied verbatim from
  `explore_timing/tcommon.py`).

## Data (read-only)

- Frames: official v2 POOLED cache `allpos_extension/sealed_v2/cache/analysis_POOLED_V2/` (`pg_dev.parquet`,
  `frame_{2016..2023}.parquet`). Samples exactly as `explore_timing/t1_timing.py`:
  eligible = `in_part` & `part_side` ∈ {O, D} & ~`dq` & `grp` ∈ {SKILL, OL, FRONT, DB};
  regular = `part_started` & `prev4_n` ≥ 2 & `share4` ≥ 0.80.
  Concussed = regular & `conc` (326 player-games); uninjured = regular & `uninj`.
- Quarter and the game play sequence with `wp`, `team_score_diff`: `allpos_extension/tables/team_plays.parquet`
  (filtered 2016–2023 at load, asserted). Clock: elapsed t = 3600 − gsr (qtr 1–4); OT as `t1_timing.py`.
- Players: `allpos_extension/data_raw/players.parquet` (gsis_id, otc_id, pfr_id, position, draft_round).
- Snap counts: `allpos_extension/data_raw/snap_counts_{2015..2022}.parquet` (prior seasons only).
- Contracts: `explore_stars/data_raw/historical_contracts.parquet` (downloaded once).

## Star definitions (fixed now, measured before the game, independent of the outcome)

**Position group for ranking** (finer than the frame's `grp`, because pay scales differ by position):
WR, TE, RB (incl. FB) from SKILL; OL; DL (FRONT with pos_used DL/DE/DT); LB; CB and S (DB split by
`players.parquet` `position`: CB → CB; S/SS/FS/SAF → S; if `position` is DB or missing, the contract file's position
is used; if still unresolved, the player joins CB). A player-season takes the modal group of his eligible regular
player-games that season.

**Ranking pool**: for each (group, season), the distinct players with ≥ 1 eligible *regular* player-game that season
(concussed, uninjured, other-injury alike; outcome-free).

### Primary: contract value (APY as share of the cap)

- Contract measure: `apy_cap_pct` (APY / salary cap in the signing year) of the **contract in force**.
- Link: contract `gsis_id` where present; otherwise via `otc_id` → `players.parquet` gsis_id. Match rate reported
  (share of ranking-pool player-seasons, and of the 326 concussed player-games, with a contract found).
- The file has a signing *year* but no reliable signing *date*. Rule: **the most recent contract with
  `year_signed` ≤ season** (offseason signings, the large majority, are in force for that season). If several contracts
  share that year, the one with the largest `apy` is used. Sensitivity: `year_signed` ≤ season − 1 (strictly before
  the season, which removes any in-season extension that could post-date the game).
- Star = `apy_cap_pct` ≥ the 80th percentile (linear interpolation) of the group-season ranking pool, i.e. the top 20%.
  Players with no matched contract get `apy_cap_pct` = 0 (non-star) in the primary; a sensitivity drops them.

### Secondary A: first-round draft pick

`players.parquet` `draft_round` == 1 (fallback: contract-file `draft_round`). Time-invariant.

### Secondary B: prior-season workload

From `snap_counts_{season−1}` regular-season games (link `pfr_player_id` → `players.parquet` pfr_id), on the side of the
current game (O → offense_pct, D → defense_pct): star if he played ≥ 12 games with side share ≥ 0.50 ("starter all prior
season" proxy; snap counts have no start flag) AND his mean side share over the games he played is ≥ 0.90. Missing
prior season (rookie, unlinked) = non-star.

## Designs (non-QB regular starters, POOLED 2016–2023; concussed vs uninjured; stars vs non-stars)

### Design 1 (primary): same-clock per-play triple difference

Rows: concussed or uninjured regulars, `miss` ≥ 0, band CLOSE (bcode 0) or DECIDED (bcode 1). Bins: 5-minute elapsed
bins of regulation (12) + one OT bin, as `explore_timing`.

Within each star stratum s ∈ {star, non-star}, the `explore_timing` regression
`miss ~ g*d + C(bin)*g + C(bin)*d` (g = concussed, d = DECIDED), bins with an empty cell dropped *within the stratum*.
The two strata are fitted jointly as one block-diagonal cell-level design (equivalent to interacting every term with
s), so the CR1 covariance (clustered by game) covers both. Reported:
- **Triple difference (primary statistic)**: β_star[g×d] − β_nonstar[g×d], CR1 game-clustered SE, two-sided normal p.
- Star-only same-clock DiD (concussed − uninjured among stars) and the non-star DiD.
- The `explore_timing` stratified estimator (weights = concussed plays per bin) as a secondary estimator.
- Player-clustered p as a sensitivity.

### Design 2: event study at the transition into DECIDED

- Game sequence: `team_plays` rows with `is_home` (one per pbp play), ordered by `play_id`; lev = |wp − 0.5|
  (possession-team pre-snap wp).
- Event: j = the first play with finite wp and lev > 0.35 whose preceding finite-wp play has lev ≤ 0.35 (the game's
  first forward crossing; all causes). Event play e = the play immediately before j (as `explore_decisive/PLAN.md`).
  Centre time t_e.
- Window W = 5 game minutes: pre = the player's frame rows with play_id < pid_e and t ≥ t_e − 300 s; post = rows with
  play_id > pid_e and t ≤ t_e + 300 s. The event play's own row is excluded.
- At risk: ≥ 1 frame row (any `miss`) in the pre-window. Outcome rows: `miss` ≥ 0 (all bands).
- Statistic per stratum: (post − pre) × (concussed − uninjured) cell DiD; **triple** = star − non-star. CR1 clustered by
  game on the saturated 8-cell design (s × g × post); two-sided normal p.
- **Placebo: score changes that do not cross the band.** Per game, candidate events are plays at which `team_score_diff`
  (home rows) differs from the previous play's (a score happened). A candidate qualifies if every finite-wp play with
  t in [t_k − 300, t_k + 300] has lev ≤ 0.35, and the whole window ends before the game's first forward crossing (if
  any). One event per game: the last qualifying candidate. Event play = the play before the first play with the new
  score; windows as above. Same estimands.

### Design 3 (secondary, descriptive): time to exit

Among concussed regulars who exited (≥ 5 team plays on his side after his last on-field play,
`team_side_plays_after_last_part` ≥ 5): game minute of exit (t of his last frame row / 60) by band at exit (CLOSE, MID,
DECIDED, from that row's `bcode`), stars vs non-stars. Medians, IQRs, counts. No inference.

### Unadjusted versions (reference only)

The plain cell DiD (DECIDED − CLOSE) × (concussed − uninjured) per stratum and its triple difference, CR1 by game.
**Labelled as confounded by game timing** (the reason A5 failed).

### Secondary star definitions

Designs 1 and 2 are repeated with Secondary A and B, and with the two primary sensitivities (year_signed ≤ season − 1;
unmatched dropped). These are reported but do not feed the verdict.

## QBs

All QB starters are effectively "stars", so QBs are not re-split and no QB data is loaded or recomputed. The QB
clock-adjusted results are quoted from `explore_timing_qb/RESULTS.md` (2009–2023 only, as asserted there) next to the
non-QB star results: S4 (violent vs quiet dropbacks within diagnosed QB-games) and statistic 2-HEAD (diagnosed vs
uninjured QB-games, the direct analogue of the star-only DiD). Scales differ (S4 is removal after a violent dropback).

## Power (computed before any outcome; numbers appended in the addendum)

- Design 1: projected from the full-sample same-clock regression SE already reported in `explore_timing` (A5 reg
  SE ≈ 0.47 pp with 326 concussed player-games, game clusters), assuming SE ∝ 1/√(concussed player-games):
  SE_s ≈ 0.47 × √(326 / n_s); SE_triple ≈ √(SE_star² + SE_nonstar²). MDE (80% power, two-sided α = 0.05) = 2.80 × SE.
- Design 2: binomial approximation from the at-risk row counts, using an assumed concussed per-play removal rate of
  3.5% (mid-game level, `explore_timing` descriptives) and 0.5% for uninjured, inflated by a design effect of 1.5 for
  clustering: SE ≈ √1.5 × √(Σ_cells p(1−p)/n_cell). MDE = 2.80 × SE.
- **Informativeness rule (fixed now):** a design is labelled **uninformative** for stars if the star stratum has fewer
  than 40 concussed player-games in its smaller cell. Design 1: the smaller of (star concussed player-games with ≥ 1
  CLOSE row in a retained bin) and (with ≥ 1 DECIDED row in a retained bin); bin retention depends only on cell
  counts, not outcomes. Design 2: the smaller of (star concussed player-games at risk with ≥ 1 outcome row pre) and
  (with ≥ 1 outcome row post).

## Verdict rule (fixed now; applied to the primary star definition)

- **Supported:** the Design 1 triple difference (regression estimator) is positive with game-clustered p < 0.05, AND
  the Design 2 triple difference has the same (positive) sign.
- **Suggestive:** not supported, but a positive triple difference with p < 0.10 in Design 1 or Design 2.
- **Not detected:** otherwise. The 95% CIs are reported, and the result is stated as which effect sizes it rules out
  (upper CI bound of the triple difference, in pp per play).
- If a design is uninformative under the rule above, it cannot contribute a p < 0.05 to "Supported"; if both are
  uninformative the verdict is **Uninformative** whatever the p-values.
- Whatever the verdict, it is hypothesis-generating only (see Status).

---

## Pre-outcome addendum (written 2026-11-02T18:29:14Z, after `s1_counts.py`, before any outcome was computed)

`s1_counts.py` built the star flags and counted cells. It used only the censoring flag (`miss` ≥ 0), bands, clock and
event windows; no `miss` value was tabulated. Log: `out/s1_log.txt`; tables `out/s1_counts.csv`, `out/s1_power.csv`.

**Operational details fixed now (not changes of definition):**
- Contract ranking key = `apy` / implied cap of the signing year, where the implied cap is the median of
  `apy / apy_cap_pct` over that year's contracts with `apy_cap_pct` ≥ 3%. Reason: `apy_cap_pct` is rounded to 0.1%
  in the file, which creates many ties at the 80th percentile; the ratio is the same quantity at full precision.
  Implied caps match the public caps (e.g. 2016 155.4, 2019 188.0, 2023 225.0 ). Contracts with `year_signed` = 0
  (unknown, 1,106 rows) are dropped. The file's `is_active`, `season_history` and `contract_history` columns
  (which run past 2023) are never loaded.
- 1,071 DB player-games had an unresolved `players.parquet` position (DB) and were split CB/S by the contract-file
  position, as the plan's fallback says.

**Match rate:** 98.9% of ranking-pool player-seasons (4,891 / 4,945) have a contract in force (lowest 2016: 97.4%;
OL 97.5%); 323 / 326 concussed player-games (99.1%). Links: 35,954 contract rows by gsis_id, 16 via otc_id, 2,968
unlinked.

**Counts of concussed regulars (primary, contract star):** 85 stars, 241 non-stars (26% stars; the pool share is 20.7%).
Uninjured: 10,794 star and 30,177 non-star player-games. Secondary: first-round 93 / 233; prior-season workload
130 / 196; lag-1 contract 76 / 250.

**Power (primary star definition):**

| design | star conc. pg | smaller star cell (pg) | informative (≥ 40)? | SE star-only | MDE star-only | SE triple | MDE triple |
|---|---|---|---|---|---|---|---|
| D1 same-clock | 84 | 44 (DECIDED) | yes, barely | 0.93 pp | 2.6 pp | 1.08 pp | 3.0 pp |
| D2 event study | 55 at risk | 48 (post) | yes | 1.8 pp | 5.1 pp | 2.2 pp | 6.1 pp |
| D2 placebo | 52 at risk | 43 | yes | 2.0 pp | 5.7 pp | 2.4 pp | 6.6 pp |

For scale: the full-sample unadjusted A5 was +1.05 pp, and its same-clock value was about 0. The star designs can only
detect a star × score interaction about three times the size of the original (timing-confounded) A5 effect, or larger.
A null result here is therefore weak evidence against the hypothesis. Under the lag-1 contract sensitivity, D1 has 38
in the smaller star cell and is labelled uninformative in advance.
