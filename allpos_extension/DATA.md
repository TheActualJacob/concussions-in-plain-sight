# All-positions extension: data layer

**Built 2026-11-02, before any pre-specification for this extension.** This folder holds data gathering and table building only. **No outcome statistic was computed.** That means no removal or exit rate, no snap-share change, no performance measure for injured players, no comparison of diagnosed with undiagnosed players, and nothing broken down by game state, score, win probability or hit exposure. Every number below is a coverage or linkage count.

**Seasons are 2009–2023 only.** Every loader in `build/apcommon.py` builds its file list from `range(2009, 2024)` and never globs. It filters `season` at read time and asserts the result. No 2024, 2025 or 2026 file of any dataset was downloaded, read or opened. The frozen `tables/conc_episodes.parquet` holds sealed-run rows; `load_frozen_conc_episodes()` drops them at read time. (One disclosure: during an early schema check, before that filter was written, I printed `conc_episodes.parquet`'s season value counts, which include all-position episode counts for 2024 and 2025. No breakdown by position, no outcome, and nothing else from those rows was seen. Those counts are not used anywhere here, including the holdout-volume projection in DESIGN_NOTES.md.)

## 1. Sources

| Source | Years | Location | Size | Origin / licence |
|---|---|---|---|---|
| Injury reports (all positions) | 2009–2023 | `../data_raw/nflverse/injuries_{y}.parquet` (existing, read-only) | 1.7 MB total | nflverse `injuries` release |
| Play-by-play | 2009–2023 | `../data_raw/nflverse/pbp_{y}.parquet` (existing) | 292 MB total | nflverse `pbp` release (nflfastR) |
| Participation | 2016–2023 | `../data_raw/nflverse/participation_{y}.parquet` (existing) | 25 MB total | nflverse participation (NGS-derived, per-play gsis ids) |
| Snap counts | 2012–2023 | `data_raw/snap_counts_{y}.parquet` | 2.44 MB (12 files) | nflverse `snap_counts` release. Snap counts come from Pro-Football-Reference. **The 2012 file has 0 rows**, so snap data cover 2013–2023 only. |
| Weekly rosters | 2009–2023 | `data_raw/roster_weekly_{y}.parquet` | 9.43 MB (15 files) | nflverse `weekly_rosters` ("Week-level rosters via NFL Shield v2 API") |
| Players / ID crosswalk | n/a | `data_raw/players.parquet` | 3.40 MB | nflverse `players` ("go-to for position and ID mappings") |
| FTN charting (optional) | 2022, 2023 | `data_raw/ftn_charting_{y}.parquet` | 1.07 MB | nflverse `ftn_charting` ("Charting data provided by FTNFantasy.com/data") |

- **Downloads.** 30 files, 16.3 MB in total, all with status `ok`. Each one is logged in `logs/fetch_log.csv` with UTC timestamp, URL, bytes and status. Script: `build/00_fetch.py`. The year list is hard-coded and asserted to lie in 2009–2023.
- **Licences.** The licence GitHub reports for `nflverse/nflverse-data` is **CC-BY-4.0**. The release notes give the provenance quoted above and state no other licence. Upstream terms may also apply: Pro-Football-Reference / Sports-Reference for snap counts, the NFL for rosters, participation and pbp, and FTN for charting. nflreadr's documentation describes FTN charting as CC-BY-SA 4.0 with attribution to FTN. I could not re-check that here, because web access was limited to the release assets and their metadata. Treat it as a reminder to attribute, not as verified.
- **No other web access** was used: no scraping, logins, API or LLM calls. Two read-only `gh` metadata calls were made to the same releases: asset listings, filtered so that no 2024+ name was shown, and release descriptions and repo licence.

## 2. Build

Run in order with `/opt/homebrew/bin/python3 -I build/NN_*.py`. Logs go to `out/NN_*.txt` and diagnostics CSVs to `out/`.

| Script | Writes |
|---|---|
| `00_fetch.py` | `data_raw/*`, `logs/fetch_log.csv` |
| `01_injury_episodes.py` | `tables/injury_episodes.parquet` (and the QB reproduction check) |
| `02_team_plays.py` | `tables/team_plays.parquet`, `out/_part_long.parquet` (exploded participation, intermediate) |
| `03_player_plays.py` | `tables/player_plays.parquet` |
| `04_player_games.py` | `tables/player_games.parquet` |
| `05_linkage.py` | adds appearance columns to `tables/injury_episodes.parquet`; linkage diagnostics |

Full rebuild time is about 2 minutes. `apcommon.verify_frozen()` checks at run time that the copied definitions match their sources exactly (see §4).

## 3. Tables

### 3.1 `injury_episodes.parquet`: 64,751 rows, 1.2 MB
Contains every injury episode for every position, 2009–2023, for each category and two field specs (`spec`).

- **`spec`.** Under `primary`, non-HEAD categories come from `report_primary_injury` only. Under `anyfield`, they come from any of the three `prepare.py` fields, each classified separately. HEAD is the frozen three-field flag in both specs, so HEAD rows appear twice, once per spec, with identical content. **Filter `spec` before counting.**
- **Size.** The primary spec has 27,033 episodes and anyfield has 37,718.

Columns:
- **Category and identity:** `category` (HEAD, HEAD-OTHER, LOWER, UPPER, TORSO, RESIDUAL, EXCLUDED), `gsis_id`, `name`, `position` (from the episode's first listing), `pos_group`, `team` (first listing, standardized code).
- **Episode span:** `season`, `start_week`, `end_week`, `n_weeks`.
- **First-row strings:** `first_report_status`, `first_practice_status`, `first_report_primary_injury`, `first_report_secondary_injury`, `first_practice_primary_injury`.
- **Strict W−1 attribution:** `attr_week_strict` (= start_week − 1). `team_w1` is the player's weekly-roster team in W−1, falling back to the listing team; `team_w1_from_roster` flags which was used. **`game_id`** is that team's game in W−1, or null when there was none: week 1, a bye, or a wild-card bye.
- **BYE attribution (audit/a8):** `bye_applied` is true when `game_id` is null, the team had no game in W−1 and the team had a game in W−2. `team_w2`, `attr_week_bye` and `game_id_bye` (= `game_id`, or the W−2 game when `bye_applied`) go with it. `game_id_a8` is the faithful a8 rule: the W−2 game only if the player also *appeared* in it, which matches a8's `k2 in games`.
- **Precedence:** `superseded_strict` and `superseded_bye` record HEAD > HEAD-OTHER > body (LOWER/UPPER/TORSO/RESIDUAL). They are evaluated on the attributed key (gsis_id, season, attributed week) within each spec. EXCLUDED sits outside the hierarchy.
- **Linkage (added by 05):** `appeared_w1`, `appear_src_w1` (`participation` 2016+ / `snap_counts` 2013+ / `pbp_role` / null), `appeared_bye`, `full_roster_source_w1` (season ≥ 2013 and a W−1 game), `part_data_w1` (season ≥ 2016 and a W−1 game). These record yes/no appearance only.

Missingness: `game_id` is null for 13.2% of all rows (mostly week-1 starts and byes), `game_id_bye` 8.1%, and `first_report_primary_injury` 16.5% (practice-only listings).

### 3.2 `player_plays.parquet`: 7,888,742 rows, 26.5 MB
One row per player per play on the field, 2016–2023: participation `offense_players`/`defense_players` exploded and joined to pbp on (game_id, play_id). The file is one parquet file with one row group per season, using categoricals, int32/int16/int8 and float32. Rows per season run from 964,650 (2018) to 1,019,091 (2021).

Columns:
- **Keys and player:** `game_id`, `play_id`, `season`, `week`, `team` (the player's team), `side` (O if team == pbp posteam, else D), `is_st`, `st_role` (kick/return), `gsis_id`, `position` and `pos_group` (weekly roster that week, then season mode, then players.parquet; 0% missing), `team_src` (roster 99.98% / unit majority).
- **Play context:** `play_type`, `qtr`, `game_seconds_remaining`, `down`, `ydstogo`, `posteam`.
- **Play outcome context:** `fixed_drive`, `complete_pass`, `touchdown`, `out_of_bounds`, `fumble`, `yards_gained`, `tackle_on_play` (any solo or assist tackle id on the play), `penalty_type` (play level), `penalty_by` (own/opp, relative to the player's team).
- **Win probability and score:** `poss_wp` and `poss_vegas_wp` are from the possession team's perspective (pbp `wp`, `vegas_wp`). `team_wp`, `team_vegas_wp` and `team_score_diff` are from the player's team's perspective.
- **Play-level flags:** `sack`, `qb_hit`.
- **Role flags for this player** (bool, from the pbp `*_player_id` columns):
  - ball handling: `is_passer`, `is_rusher`, `is_receiver` (targeted), `is_lateral_carrier`, `fumbled`;
  - tackling: `solo_tackle`, `assist_tackle` (assist 1–4 plus tackle-with-assist 1–2), `tfl`;
  - pass rush: `sack_player` (incl. half sacks), `qb_hit_player`;
  - takeaways and coverage: `forced_fumble`, `interception`, `pass_defense`;
  - penalties: `penalty_player`, `penalty_type_own` (the play's penalty type when he is the penalized player), `penalty_on_team`;
  - returns: `kick_returner`, `punt_returner`;
  - QB-specific: `sacked_qb` (passer and sack), `passer_hit` (passer and qb_hit).
- **Injury mention:**
  - `inj_mention` uses the frozen prereg regex `TEAM-##-F.Last was injured` on this play's `desc`. The captured name must equal, lower-cased, the player's pbp-style name. That name is the most frequent `*_player_name` paired with his gsis id in 2016–23 pbp (4,665 players). For players never named in pbp, such as most linemen (3,371 players), it falls back to the roster first initial + "." + last name.
  - `inj_mention_jersey` uses a looser regex (it also catches names like "Jos.Allen") and matches on team + weekly-roster jersey number.

### 3.3 `player_games.parquet`: 271,533 rows, 9 MB
One row per player-game. The nominal range is 2012–2023, but rows exist for 2013–2023 because the 2012 snap file is empty. The rows are the union of PFR snap-count rows and participation player-games (2016+). Of these, 199,625 rows appear in both, 71,759 only in snap counts (almost all 2013–15) and 149 only in participation.

Columns:
- **Identity and linkage:** `game_id`, `season`, `week`, `season_type`, `team`, `opponent`, `gsis_id`, `pfr_player_id`, `player`, `link_method` (players_pfr / roster_pfr / name_team_season / unlinked).
- **Position:** `pos_snap` (PFR), `pos_roster` (nflverse weekly roster; coarse OL/DL/DB from 2016), `pos_depth_chart` (roster depth-chart position, 26% missing), `position` (roster, then PFR, then players.parquet), `pos_group`.
- **Sources:** `in_snaps`, `in_part`.
- **Snap counts:** `offense_snaps`, `offense_pct`, `defense_snaps`, `defense_pct`, `st_snaps`, `st_pct`.
- **Team totals:** `team_offense_snaps`, `team_defense_snaps`, `team_st_snaps`. Each is the mode of round(snaps / pct) over that team-game's rows with pct ≥ 0.2.
- **Rotation baseline:** `*_pct_prev4` is the mean share over his previous 4 snap-count games (`shift(1).rolling(4, min_periods=1)` across seasons; no current or future game). `prev4_n` is the number of games in that window (0–4). `*_pct_prev4_ss` and `prev4_ss_n` are the same within the season.
- **Participation, 2016+:**
  - play counts: `part_n_off`, `part_n_def`, `part_n_st`;
  - `part_side` is O or D, whichever has more scrimmage plays, or ST if he played only special teams;
  - `part_started` means he was on the field for his team's first play on that side that has participation data;
  - first and last plays on his side: `part_first_play_id`, `part_last_play_id`, `part_first_gsr`, `part_last_gsr`;
  - first and last plays of any kind: `part_first_play_any`, `part_last_play_any`;
  - team context: `team_side_plays_all` / `_part` count the team's plays on his side, and `team_side_plays_after_last_all` / `_part` count those after his last play. `_part` counts only plays with participation ids.
- **Injury report:** `inj_listed_w`, `inj_game_status_w`, `inj_practice_status_w`, `inj_primary_w` describe the listing for the game week. The `*_next` versions describe week G+1.
- **Next-week episode flags:**
  - `newep_next_{head, headother, lower, upper, torso, residual, excluded}` mark a new episode of that category (primary spec) starting in week G+1, i.e. the strict W−1 key (gsis_id, season, start_week − 1), the frozen rule;
  - `newep_bye_{cat}` marks a BYE-extended attribution to this game (key on `attr_week_bye`, `bye_applied` only), not conditioned on appearance;
  - `newep_next_{cat}_any` is the same as `newep_next_{cat}` under the anyfield spec;
  - `attr_top_strict` applies HEAD > HEAD-OTHER > BODY > EXCLUDED > NONE.

Missingness: participation columns 26.4% (2013–15 rows), `*_prev4` 2.4% (first career game in window), `*_prev4_ss` 8.4%, snap columns 0.1% (participation-only rows), `inj_game_status_w` 93.4% (most players are not listed).

**These are building blocks for the outcome. Nothing has been summarized by injury status or game state.**

### 3.4 `team_plays.parquet`: 1,394,788 rows, 31 MB
Two rows per pbp play with a non-null `play_type` (one per team), 2009–2023, 4,060 games.

Columns:
- **Keys and team:** `game_id`, `play_id`, `season`, `week`, `season_type`, `team`, `opp`, `is_home`, `posteam`.
- **Unit:** `unit` is O if team == posteam, else D (null on the 4.2% of rows with no posteam). `is_st` covers kickoff/punt/FG/XP and `special_teams_play == 1`. `st_role` is kick or return; on kickoffs the kicking team is pbp `defteam`, because pbp `posteam` is the receiving team.
- **Play context:** `play_type`, `qtr`, `fixed_drive`, `game_seconds_remaining`, `down`, `ydstogo`.
- **Win probability and score:** `wp`, `vegas_wp` (posteam perspective), `team_wp`, `team_vegas_wp`, `team_score_diff`.
- **Sequence indices:** `team_play_idx` covers all of the team's rows. `side_idx` orders the team's non-ST plays on that unit and is contiguous by construction (checked). `st_idx` orders ST plays.
- **Participation:** `part_row` (a participation row exists), `has_part` (≥ 1 gsis id for this team on this play), `n_part`.

For "absent from his team's next k plays on his side", use rows with `unit == side` and `~is_st`, ordered by `side_idx`. Probably restrict to `has_part` (see §6).

## 4. Frozen definitions reused (copied and source-checked at run time)

| Definition | Source | How reused |
|---|---|---|
| Concussion row flag: `oncussion` in `report_primary_injury`, `report_secondary_injury` or `practice_primary_injury` | `prepare.py` | `apcommon.conc_mask`; the lines are asserted present in `prepare.py` |
| Episode collapse: sort (gsis_id, season, week); `gap > 2` within player-season starts an episode; attributes from the first row | `prepare.py` | `apcommon.collapse`, applied to every category |
| Category regexes and `classify()` (EXCLUDED / HEAD-OTHER / LOWER / UPPER / TORSO / RESIDUAL) | `explore_otherinj/ycommon.py` = PRESPEC §1.2 | copied verbatim; AST source compared at run time |
| New-episode rule = "no same-category listing in W−1 or W−2" | PRESPEC §1.3 | asserted on the data for every category and spec (0 violations) |
| Strict W−1 attribution; precedence HEAD > HEAD-OTHER > body | PRESPEC §1.4, prereg | applied at the player level for all positions |
| BYE extension | `audit/a8_bye_attribution_dev.py` | `game_id_bye` / `game_id_a8` |
| Injury-mention regex `PAT` | `prereg/final_run.py` | copied verbatim; source compared |
| Leverage bands (CLOSE ≤ 0.20, DECIDED > 0.35) | prereg | **not applied**: only raw `wp` columns are stored |

Two definitional choices of my own, both documented:
- **EXCLUDED episodes** are built only from strings that match the EXCLUDED regex (illness, rest, personal and so on). Missing or empty strings get no category, as PRESPEC §1.1 does for missing `report_primary_injury`.
- **The attributed game** is the player's *team's* game in W−1. Whether the player took part in it is a separate flag (`appeared_w1`).

**Reproduction check.** The rebuilt HEAD episodes match `tables/conc_episodes.parquet` (2009–2023 rows) exactly on (gsis_id, season, start_week, end_week, n_weeks, position):
- **QB:** 91 rebuilt, 91 frozen, 0 mismatches.
- **All positions:** 1,994 rebuilt, 1,994 frozen, 0 mismatches.

Extra check: all 80 frozen diagnosed QB-games (`tables/qb_games.parquet` under strict W−1, 2009–2023) are among the QB HEAD episodes whose W−1 game the player appeared in. The one additional QB is Taysom Hill, 2020 W17, who appeared without a dropback.

## 5. Coverage and linkage diagnostics (counts only)

### 5.1 Injury episodes (spec = primary)

Episodes by category × season:

| category | 2009 | 2010 | 2011 | 2012 | 2013 | 2014 | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | All |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| HEAD | 59 | 79 | 101 | 106 | 155 | 121 | 192 | 172 | 186 | 119 | 141 | 128 | 129 | 149 | 157 | 1994 |
| HEAD-OTHER | 99 | 112 | 131 | 125 | 76 | 51 | 74 | 32 | 36 | 32 | 40 | 42 | 30 | 39 | 41 | 960 |
| LOWER | 1110 | 1021 | 1148 | 1107 | 1137 | 1114 | 1139 | 805 | 740 | 707 | 721 | 839 | 781 | 806 | 875 | 14050 |
| UPPER | 332 | 262 | 296 | 361 | 340 | 323 | 340 | 217 | 171 | 161 | 166 | 172 | 194 | 159 | 196 | 3690 |
| TORSO | 268 | 243 | 238 | 291 | 265 | 262 | 306 | 169 | 169 | 135 | 133 | 180 | 200 | 208 | 199 | 3266 |
| RESIDUAL | 74 | 86 | 83 | 98 | 96 | 81 | 82 | 57 | 44 | 41 | 21 | 43 | 58 | 33 | 40 | 937 |
| EXCLUDED | 173 | 110 | 127 | 203 | 161 | 240 | 211 | 45 | 72 | 63 | 100 | 141 | 168 | 167 | 155 | 2136 |

The step down in non-HEAD categories in 2016 is a reporting and format change, not an injury trend. From 2016 many listings are practice-only with an empty `report_primary_injury`, so they get no category under `primary`; `anyfield` recovers them. "Head" listings (HEAD-OTHER) fall sharply after 2012, which is consistent with head injuries being labelled "concussion" more consistently. HEAD itself uses all three fields and is unaffected by the 2016 change.

Episodes by category × position group (2009–2023): `out/01_episodes_by_category_posgroup.csv`. The HEAD row is DB 571, WR 281, OL 305, LB 228, TE 187, RB 161, DL 158, QB 91, ST 12.

HEAD episodes by position group × season:

| pos_group | 2009 | 2010 | 2011 | 2012 | 2013 | 2014 | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | All |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| DB | 14 | 17 | 27 | 29 | 42 | 43 | 56 | 57 | 49 | 37 | 30 | 39 | 44 | 49 | 38 | 571 |
| WR | 3 | 13 | 12 | 15 | 24 | 15 | 23 | 20 | 26 | 14 | 28 | 16 | 17 | 25 | 30 | 281 |
| OL | 8 | 8 | 17 | 13 | 21 | 20 | 31 | 29 | 32 | 20 | 27 | 22 | 10 | 23 | 24 | 305 |
| LB | 9 | 13 | 10 | 10 | 15 | 14 | 24 | 19 | 23 | 15 | 17 | 8 | 15 | 13 | 23 | 228 |
| TE | 9 | 6 | 9 | 11 | 17 | 8 | 16 | 14 | 23 | 13 | 18 | 11 | 9 | 12 | 11 | 187 |
| RB | 10 | 6 | 10 | 12 | 16 | 12 | 13 | 13 | 14 | 6 | 8 | 11 | 13 | 5 | 12 | 161 |
| DL | 3 | 9 | 11 | 10 | 14 | 6 | 17 | 11 | 9 | 9 | 10 | 16 | 13 | 11 | 9 | 158 |
| QB | 2 | 7 | 4 | 5 | 6 | 2 | 12 | 8 | 8 | 3 | 3 | 4 | 6 | 11 | 10 | 91 |
| ST | 1 | 0 | 1 | 1 | 0 | 1 | 0 | 1 | 2 | 2 | 0 | 1 | 2 | 0 | 0 | 12 |
| All | 59 | 79 | 101 | 106 | 155 | 121 | 192 | 172 | 186 | 119 | 141 | 128 | 129 | 149 | 157 | 1994 |

By raw listed position the HEAD counts are CB 349, WR 281, LB 228, S 222, TE 187, RB 157, T 135, G 106, DE 100, QB 91, C 64, DT 58, LS 7, FB 4, P 3, K 2.

### 5.2 Linking HEAD episodes to the player's W−1 game

**Did the player appear in the game at all?** This is a yes/no check only.

| Era | Episodes | Team had W−1 game | Player appeared | Share of W−1 games |
|---|---|---|---|---|
| 2009–12 (pbp role ids only; misses linemen) | 345 | 330 | 244 | 0.739 |
| 2013–15 (snap counts) | 468 | 408 | 401 | 0.983 |
| 2016–23 (participation) | 1,181 | 1,076 | 1,061 | 0.986 |

2016–2023 by position group. Every W−1 game in 2016–23 has participation data: pass/run coverage is ≥ 99.99%.

| pos_group | Episodes | W−1 team game | Appeared (any source) | **On the field in W−1 per participation** | Extra via a8 BYE (appeared in W−2) |
|---|---|---|---|---|---|
| DB | 343 | 316 | 311 | **311** | 20 |
| WR | 176 | 166 | 165 | **163** | 6 |
| OL | 187 | 165 | 160 | **159** | 16 |
| LB | 133 | 117 | 117 | **116** | 7 |
| TE | 111 | 99 | 98 | **98** | 6 |
| RB | 82 | 79 | 79 | **79** | 3 |
| DL | 88 | 78 | 75 | **75** | 9 |
| QB | 53 | 48 | 48 | **48** | 3 |
| ST | 8 | 8 | 8 | **8** | 0 |
| **All** | **1,181** | **1,076** | **1,061** | **1,057** | **70** |

- **2013–2023** (snap counts or participation): 1,649 HEAD episodes, 1,484 with a W−1 team game, 1,462 appeared. By group: DB 433, OL 221, WR 218, LB 157, TE 136, RB 116, DL 108, QB 64, ST 9.
- **Per season**, on-field W−1 HEAD episodes ran 154, 165, 104, 121, 113, 120, 136 and 144 for 2016 to 2023.
- **Why episodes have no W−1 team game:** 73 of the 180 HEAD episodes without one start in week 1. Most of the rest fall in weeks 5–15 (byes), plus 8 at week 19 (wild-card byes).

Other categories, 2016–2023: the episodes appeared in a W−1 game and were not superseded by a higher category.

| | DB | DL | LB | OL | QB | RB | ST | TE | WR | All |
|---|---|---|---|---|---|---|---|---|---|---|
| HEAD | 311 | 75 | 117 | 160 | 48 | 79 | 8 | 98 | 165 | 1061 |
| HEAD-OTHER | 63 | 40 | 38 | 44 | 7 | 19 | 0 | 10 | 23 | 244 |
| LOWER | 1197 | 700 | 734 | 810 | 76 | 485 | 62 | 312 | 706 | 5082 |
| UPPER | 264 | 207 | 195 | 209 | 55 | 89 | 6 | 61 | 133 | 1219 |
| TORSO | 237 | 147 | 152 | 214 | 31 | 87 | 25 | 100 | 166 | 1159 |
| RESIDUAL | 77 | 32 | 34 | 24 | 2 | 24 | 2 | 21 | 51 | 267 |
| EXCLUDED | 135 | 112 | 84 | 114 | 15 | 64 | 23 | 37 | 84 | 668 |

### 5.3 ID match rates
- **Snap counts to gsis:** 99.99% overall (players.parquet `pfr_id` 99.95%, name + team + season 0.04%, unlinked 25 rows). By position group and year every cell is ≥ 0.9995, except TE 2023 at 0.9919 (`out/04_snap_link_rate.csv`). There are no duplicate (game, gsis) rows after linkage.
- **Injury-report gsis_id:** 99.99% are found in the same season's weekly roster, and 100% in players.parquet. The lowest group is ST at 0.9991.
- **Participation gsis ids:** 99.98% have a weekly-roster team that week. The rest are assigned by unit majority. Unit purity (roster team equals unit majority) is 1.0000 and no id was assigned to a team outside the game. 99.98% are found in players.parquet, and none is missing a position.
- **pbp role ids:** on participation plays, role ids missing from that play's on-field list number 634 of 103k in 2016 and ≤ 22 per season in 2017–23.
- **Injury-mention text** (all players, not split by injury status):
  - Frozen `PAT` captures 97.6–99.6% name-match a player on the field, depending on season.
  - The loose regex jersey-matches 98.5–100%.
  - Almost all "was injured" plays have participation rows (803/804 in 2016, all in other seasons).
  - Details: `out/03_linkage.csv`.

### 5.4 Participation coverage (share of plays with gsis ids for both teams)

| play_type | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | n 2016–23 |
|---|---|---|---|---|---|---|---|---|---|
| pass | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 161,922 |
| run | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 113,216 |
| kickoff | 0.998 | 0.999 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 22,358 |
| punt | 0.999 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 18,358 |
| field_goal | 0.998 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 8,425 |
| extra_point | 0.994 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 10,201 |
| qb_kneel | 0.997 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 3,398 |
| qb_spike | 0.986 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 579 |
| **no_play** | 0.581 | 0.568 | 0.565 | 0.588 | 0.534 | 0.546 | 0.532 | 0.549 | 36,224 |

- **All play types:** coverage is about 0.956 every season. Pbp rows with no `play_type` (timeouts, quarter ends) never have ids and are excluded from `team_plays`.
- **Where the ~9% gap comes from:** the "about 91% of rows have IDs" figure for 2016–22 is driven by those null-play-type rows and by penalty `no_play` rows. Every scrimmage and kicking play type is essentially complete.
- **Players per team on pass/run plays:** 10.999 on average, and 22.0 starters per team-game.

### 5.5 FTN charting (optional, not merged)
FTN rows join pbp pass/run plays on (`nflverse_game_id`, `nflverse_play_id`) for 99.71% of plays in 2022 and 100% in 2023. The columns cover:
- **pressure and pocket:** `n_pass_rushers`, `n_blitzers`, `is_qb_out_of_pocket`, `is_qb_fault_sack`;
- **pass outcome:** `is_contested_ball`, `is_catchable_ball`, `is_drop`, `is_throw_away`, `is_interception_worthy`;
- **play design:** `is_screen_pass`, `is_play_action`, `is_rpo`, `is_motion`, `is_no_huddle`, `is_trick_play`, `is_qb_sneak`;
- **alignment:** `n_offense_backfield`, `n_defense_box`, `qb_location`.

There is **no hit or contact flag**, so FTN cannot define violent events for non-QBs. It covers only 2 of the 8 participation seasons. Use it for sensitivity analyses only.

## 6. Known gaps

1. **Participation only from 2016.** Play-level removal works for 2016–23 only (1,057 on-field HEAD episodes). Snap-count game-level measures extend to 2013 (1,462). For 2009–12 the only appearance evidence is pbp role ids, which miss linemen (74% appearance versus 98–99% later). Play-level work on non-QBs should not use 2009–12.
2. **`no_play` rows** lack ids about 45% of the time. A "next k plays on his side" sequence should skip plays with `has_part == False` (use `team_side_plays_*_part` or filter `team_plays.has_part`). Otherwise penalty plays read as absences.
3. **Rotating positions.** DL, WR, RB and TE rotate by series and down and distance, and DBs and LBs rotate by personnel package (nickel/dime). "Absent from the next k plays" happens constantly for healthy rotational players. "Left the game" is therefore noisy for these groups, and the baseline differs hugely between starters and rotational players: use `*_pct_prev4` and `part_started`.
4. **Special teams.** ST snaps are separate from the player's side of the ball. A player can leave the defense and keep playing ST, or the reverse. `part_side` and `team_side_*` count scrimmage plays only, and ST is counted separately (`part_n_st`). ST-only players (`part_side == "ST"`) have no meaningful side sequence.
5. **Position listed vs played.** Weekly-roster `position` is coarse from 2016 (OL/DL/DB). PFR's `pos_snap` is finer but season-level. `pos_depth_chart` is 26% missing. Hybrids (DE/OLB, S/LB, slot CB) are common. Episode `position` is the injury report's listing at the episode's first row. Only 2023 participation carries per-play positions (`offense_positions`), and they are not used here.
6. **The victim of a hit is not recorded.** pbp names the *penalized* player (`penalty_player_id`), not the player who was hit. The only hit flag is `qb_hit`, for QBs on pass plays. For ball carriers and receivers, exposure must be inferred from role plus an opponent penalty on the play, or from being tackled.
7. **Kickoff team semantics differ between sources.** pbp `posteam` on kickoffs is the receiving team. Participation `possession_team` is the kicking team in 2016–22 but the receiving team in 2023 (different feed). Player teams therefore come from weekly rosters, not from `possession_team` (99.98% coverage).
8. **More than 11 ids on some plays.** 2,159 offense-unit rows in 2018 and 863 in 2019 list more than 11 ids, all from the same team. Presence on those plays may be overstated slightly.
9. **Snap counts list only players who played.** Inactive or DNP players have no snap row, so a player listed "Out" has no player-game. The 2012 snap file is empty. PFR snap counts do not include a "started" flag; `part_started` (2016+) is the only starter indicator.
10. **Injury-report changes.** Practice-only listings with an empty `report_primary_injury` are common from 2016, so `primary` non-HEAD episode counts drop. Wild-card weeks are numbered 18 (≤ 2020) or 19 (2021+). Week-1 episodes have no W−1 game, and preseason concussions never enter.
11. **The injury-mention name match** inherits the prereg regex's limits: no 3-letter first-name prefixes ("Jos.Allen") and no team check. `inj_mention_jersey` is the broader companion.
12. **Teams.** Historical codes (OAK, SD, STL, and GSIS codes ARZ/BLT/CLV/HST/SL) are mapped to pbp codes (LV, LAC, LA, ARI, BAL, CLE, HOU).

## 7. Kaggle folders (inspected; not merged)

- **`../data_raw/kaggle/impact-detection/`** is empty.
- **`../data_raw/kaggle/punt-analytics/`** holds the NFL Punt Analytics competition data:
  - `game_data` covers 666 games of the 2016–17 seasons, including 130 preseason;
  - `play_information` has 6,681 punt plays with `PlayDescription`;
  - `play_player_role_data` has 146,573 player-role rows (GSISID, punt-team role);
  - NGS-derived coverage-distance and hang-time tables;
  - **`video_review` lists 37 video-reviewed concussion plays** (GameKey, PlayID, GSISID, Role). `annotated_video_review.csv` adds activity, primary impact type, partner GSISID, friendly fire, head position and "Injury_In_Contact" for those 37;
  - `concussion_event_kinematics.csv` (33 rows: impact, min distance, closing speed) is a derived file from earlier project work.
- **What it could validate:** a play-level ground truth for concussion attribution, but only on punts. In principle it can test:
  - whether the strict W−1 rule places those 37 concussions in the right game, and how many of the concussed players have an injury-report episode at all;
  - whether `inj_mention` or `inj_mention_jersey` flags the injury play;
  - whether the concussed player's on-field sequence in participation matches the reviewed play.
- **Linkage, untested:** Kaggle's `GSISID` is a numeric id, not the `00-00xxxxx` gsis id. It appears to correspond to the weekly-roster column `gsis_it_id`. `GameKey` would map to nflverse `game_id` via date and teams, and `PlayID` is likely nflverse `play_id`.
- **Limits:** this was not tested because it would mean merging. The sample is small and punt-only, and some of it is preseason, which has no injury reports. **The competition licence may restrict use to the competition.** Check the rules before any use beyond a private validation note.
