# All-positions extension: design notes for the pre-spec (DRAFT)

**Drafted 2026-11-02, alongside the data layer and before any outcome was computed.** This draft contains no removal, exit, snap-share-change or performance number for injured players, no diagnosed-vs-undiagnosed comparison, and nothing by game state. The only numbers here are episode counts, linkage counts and power arithmetic scaled from the published QB results. Table and column names refer to `allpos_extension/tables/` (see DATA.md).

---

## 0. What carries over from the QB study unchanged

These should be adopted verbatim, so that the QB result is a special case of the extension:
- **Concussion label.** Use the frozen 3-field `oncussion` flag and the gap > 2 episode collapse. In `injury_episodes`, that means `category == "HEAD"` (either spec). The QB subset reproduces `tables/conc_episodes.parquet` exactly: 91/91, and 1,994/1,994 for all positions.
- **Strict W−1 attribution.** A player-game in week G is diagnosed iff an episode starts in G+1 (`player_games.newep_next_head`). Use BYE (a8) as a sensitivity only (`game_id_a8`, `newep_bye_head`, conditioned on appearance).
- **Leverage bands.** CLOSE means |wp − 0.5| ≤ 0.20 and DECIDED means > 0.35, with MID dropped. Use **possession-team `wp`**, exactly as the QB frame did (`poss_wp`). This is symmetric, so `team_wp` gives the same band.
- **Statistics.** The S4 estimator is the 2×2 cell DiD (frozen `e2b` logic): (DECIDED − CLOSE) × (violent − quiet). The C4-DDD contrast subtracts the same DiD in undiagnosed player-games. The triple difference versus other injuries uses the explore_otherinj PRESPEC categories, precedence and HEAD − X logic.
- **Inference.** Report all three: independent z, CR1 clustered (game, and player), and the a2 time-aligned band-path permutation (5,000 draws). Use the same labels: **supported** means p < 0.05 under all three; **suggestive** means p < 0.10 under two, or p < 0.05 under one.
- **Pre-registered directional thresholds from the QB prereg** (for any sealed check):
  - S3-type: consistent if the point estimate is negative, inconsistent if > +0.10.
  - S4-type: consistent if positive, inconsistent if < −0.05.
  - S1-type (finished share): pattern-consistent if ≥ 10%.
  - S2-type (no in-game mention): confirms if ≥ 50%.
  - No p-value threshold on sealed-only estimates; headline inference on the pooled data.
- **Power realism language.** "A null triple difference will usually be uninformative, not evidence of sameness" (PRESPEC §4) applies with more force here, because baseline substitution noise is higher for non-QBs.
- **Everything computed gets reported,** including results that weaken S4.

## 1. Sample and window (forced by the data)

- **Play-level analyses: 2016–2023 only.** Only participation gives per-play presence for every player. 2009–12 has pbp role ids only, which find 74% of concussed players in their W−1 game against 98–99% later; linemen are invisible.
- **Game-level analyses (snap share): 2013–2023.** The 2012 snap file is empty.
- **Diagnosed player-game.** The player is on the field in the W−1 game per participation (`appear_src_w1 == "participation"`), with a HEAD episode starting the next week, not superseded.
- **Proposed exclusions:**
  - ST-only players (`part_side == "ST"`; K/P/LS);
  - QBs, which are analyzed already; they enter only as a reference row that must reproduce the frozen frame's direction.

## 2. Position groups

**Proposal: pooled non-QB primary, plus four groups (secondary).**

| Group | Members (`pos_group`) | On-field W−1 HEAD player-games, 2016–23 |
|---|---|---|
| Skill offense | RB, WR, TE | 79 + 163 + 98 = **340** |
| Offensive line | OL | **159** |
| Front seven | DL, LB | 75 + 116 = **191** |
| Defensive backs | DB | **311** |
| *Pooled non-QB* | *all above* | ***1,001*** (plus 8 ST-only, excluded) |
| QB (reference) | QB | 48 (80 in the frozen 2009–23 frame) |

- **Which position field.** Classify by `injury_episodes.position`, the listing at the episode's first row. That is fixed before the game outcome and is what the injury report says. Do not use the per-game roster position, which can change after injury.
- **Hybrids.** The pre-spec should state how hybrids are handled, e.g. DE listed but playing OLB. Proposal: use the listing, and as a sensitivity use the `part_side` majority (an offense/defense flip is impossible to misclassify).
- **Why not nine groups:** DL (75), RB (79) and TE (98) are each about the size of the QB sample, which already produced only "suggestive" S4 evidence. Per-group tests at that n are uninformative (§7).

## 3. Exposure: what is a "violent event" for each group

**Forced by the data.** pbp records the *penalized* player (`penalty_player_id`) but **not the victim** of a hit. The only "hit" flag, `qb_hit`, exists for passers on pass plays. FTN charting (2022–23 only) has no contact flags either. Non-QB exposure must therefore be built from roles plus play-level events in `player_plays`.

Proposed primary exposure, **V_P (narrow, high-force), per group:**

| Group | V_P = 1 on a play where... |
|---|---|
| Ball carriers / receivers (RB, WR, TE; also QB runs) | he is `is_rusher`, or `is_receiver` with `complete_pass`, **and** either (a) `penalty_by == "opp"` with a personal-foul type (Unnecessary Roughness, Lowering the Head…, Face Mask, Horse Collar Tackle, Illegal Crackback, Illegal Blindside Block, Roughing the Passer/Kicker), or (b) he `fumbled` with an opponent `forced_fumble`, or (c) he was tackled for loss (`tfl` by an opponent, rusher only) |
| Pass catchers, defenseless receiver | `is_receiver` (targeted, complete or not) and an opponent personal-foul penalty on the play |
| Defenders (DL, LB, DB) | `sack_player`, `qb_hit_player`, `forced_fumble`, `tfl`, or `penalty_player` with a personal-foul `penalty_type_own` (the tackler who lowered the head is also exposed) |
| OL | **No individual contact signal exists.** Proposal: no play-level violent/quiet contrast for OL. OL enters only the injured-vs-uninjured (C4-DDD analog) and game-level analyses. Weak proxy for a sensitivity only: on the field when his QB was sacked (`sack`) or hit (`qb_hit`) |
| Returners | `kick_returner` / `punt_returner` with `tackle_on_play` (not `touchdown`, not `out_of_bounds`). Note: the 2024 dynamic kickoff changes this exposure in any later holdout |

**V_B (broad), secondary:**
- ball carriers and receivers: any `tackle_on_play` while ball carrier or catch-maker;
- defenders: any `solo_tackle` / `assist_tackle`.

V_B is very frequent for DB/LB, so the "quiet" reference shrinks.

**Decisions the pre-spec must fix:**
- **The personal-foul list**, verbatim, from the `penalty_type` values in the table. The frozen QB list was "Roughing the Passer | Unnecessary Roughness | Lowering the Head"; I propose that plus Face Mask, Horse Collar, Illegal Crackback and Illegal Blindside Block.
- **Whether offsetting or declined penalties count.** pbp records accepted penalties primarily.
- **The anchor.** First V_P event per player-game, as in S3 (≥ 3 side plays before and after).

## 4. Removal outcome when players rotate

**The issue.** For QBs, "absent from the team's next 2 dropbacks" is almost never caused by anything but removal. For DL, WR, RB, TE, nickel DBs and sub-package LBs, absence from the next 2 plays is routine rotation. Mass resting of starters in blowouts also raises DECIDED-band absence for every player, injured or not.

Options available in the tables:
1. **Next-k plays on his side** (`team_plays`: same `team`, `unit == part_side`, `~is_st`, `has_part`, ordered by `side_idx`). The player is missing from all k.
2. **Rest of the drive plus the next drive on his side** (`fixed_drive`). Rotation is mostly series-based, so drive-based absence filters routine swaps better than a fixed k.
3. **Did not return** (S1 analog): `team_side_plays_after_last_part ≥ m` after his last on-field play.
4. **Game-level share versus baseline:** `offense_pct` / `defense_pct` against `*_pct_prev4` (2013–23).

**Proposal:**
- **Primary play-level outcome.** Option 2 (absent from the remainder of the current drive *and* the team's entire next drive on his side), restricted to **regulars**: `part_started == True` and prior-4 side share `*_pct_prev4 ≥ 0.80` with `prev4_n ≥ 2`. For regulars, routine rotation is rare, so absence reads as removal.
- **Sensitivities:** option 1 with k ∈ {2 (frozen QB), 5, 10}; and all players, with the regulars' baseline cutoff varied over 0.65 and 0.90.
- **Game-level secondary.** "Did not return" (option 3, m = 4). This is the S1 analog and should be stored descriptively per group, as S1 was for QBs.
- **Why not option 4 as primary:** the in-game share mixes exposure timing (an early concussion lowers the share mechanically) with the removal decision, and it cannot be split by band.
- **Must be fixed in advance:**
  - skip plays with `has_part == False` (mostly `no_play`) when walking the sequence;
  - whether ST plays interrupt the sequence (proposal: ignore them);
  - how a player who changes sides is handled (proposal: only the `part_side` unit).
- **Garbage-time confound.** The C4-DDD (diagnosed DiD minus undiagnosed DiD) should be **co-primary** for non-QBs, not secondary. In the QB frame the undiagnosed baseline was near null. For other positions, starters resting in DECIDED games will make the undiagnosed baseline non-zero, and the C4-DDD removes it. Restricting to regulars also helps, since backups enter mostly in blowouts.

## 5. Clustering

- **Primary: CR1 by game.** This is frozen for the QB study, and band labels are shared within a game.
- **Sensitivity: CR1 by player.** Repeat concussions occur within players; the episode table has multiple HEAD episodes per gsis_id across seasons.
- **Pooled across positions:** a game can contain diagnosed players from both teams and several groups. Game clustering covers that. Team-season clustering is a further sensitivity (team medical staff and protocol culture).
- **Permutation: a2 time-aligned band paths.** Swap within position group, so that path sources share substitution patterns. Use 5,000 draws and seed fixed in the pre-spec.

## 6. Other-injury controls (triple difference)

- **Forced choice: field spec.** HEAD uses all three report fields. Body categories under `primary` use only `report_primary_injury`, which is empty for practice-only listings from 2016. As a result, primary-spec body episodes fall by about 30% in 2016+ while HEAD does not (DATA.md §5.1). **Proposal:** for the all-position extension, make `anyfield` the primary spec for non-HEAD categories (symmetric with HEAD), with `primary` as a sensitivity tying back to the QB PRESPEC.
- **Volume.** Volume is ample: about 5,000 on-field LOWER, 1,200 UPPER and 1,150 TORSO player-games in 2016–23 under the primary spec. The triple difference HEAD − ALL-NON-HEAD is therefore limited by HEAD's n, not the control's.
- **Precedence rarely binds.** Only about 0.3% of episodes are superseded. Keep it for consistency.

## 7. Power (episode counts only; heuristic)

- **Anchor:** the QB S4 diagnosed DiD had SE ≈ 0.08 with 80 diagnosed QB-games (PRESPEC §4), giving an MDE of about 2.8 × SE ≈ 0.22 at 80% power.
- **Scaling:** naive scaling by √(80/n) assumes a similar number of rows per player-game and a similar outcome variance.
  - Non-QBs have **more** side plays per game: defenders and OL play about 60–70 snaps, against about 35–40 QB dropbacks.
  - Their **outcome variance near the cut is higher**, because of rotation.
  - Treat these figures as optimistic for all players and roughly right for regulars.

| Sample (2016–23, on-field W−1) | n diagnosed player-games | SE (scaled) | MDE (80%) |
|---|---|---|---|
| Pooled non-QB | 1,001 | ≈ 0.023 | ≈ 0.06 |
| DB | 311 | ≈ 0.041 | ≈ 0.11 |
| Skill offense (RB/WR/TE) | 340 | ≈ 0.039 | ≈ 0.11 |
| Front seven (DL/LB) | 191 | ≈ 0.052 | ≈ 0.15 |
| OL (no violent contrast; DDD only) | 159 | ≈ 0.057 | ≈ 0.16 |
| Single positions DL / RB / TE | 75–98 | ≈ 0.07–0.08 | ≈ 0.20–0.23 (QB-like) |

- **Restricting to regulars** will cut n. The pre-spec should estimate that share from the baseline columns alone, using counts of diagnosed player-games meeting the regular rule, before any outcome is computed.
- **Game-level analyses for 2013–23** have 1,462 appeared HEAD player-games (DB 433, OL 221, WR 218, LB 157, TE 136, RB 116, DL 108, QB 64).
- **Implication:** only the pooled non-QB test (and perhaps DB and skill offense) can detect an effect of the QB S4 size (+0.15). Per-group estimates should be framed as heterogeneity descriptives.

## 8. Sealed holdout: 2024–25 non-QB?

- **Volume supports it.** Projected from the 2016–23 rate, not from any 2024+ data: 1,057 on-field W−1 HEAD player-games over 8 seasons is about 132 a season, or **about 250 non-QB diagnosed player-games in 2024–25**. By group that is roughly DB 78, skill offense 85, front seven 48 and OL 40. That is three times the whole 15-season QB dev sample. The pooled-non-QB directional checks (§0 thresholds) would be well powered, with SE ≈ 0.05.
- **But it conflicts with an existing commitment.** `prereg/PREREGISTRATION.md`, Commitment 3, says: "No new experiment ever touches 2024–2025 after this run." Read literally, any new analysis of 2024–25 is ruled out, including non-QB positions that the sealed run never looked at. The non-QB rows were never analyzed, so they are still statistically fresh, but the written commitment covers the seasons, not the positions.
- **Recommendation: yes,** use 2024–25 non-QB as the sealed holdout, **provided** the pre-spec explicitly amends Commitment 3. The amendment would be dated and committed before any 2024–25 file is fetched. It would state that:
  - (i) the QB rows of 2024–25 stay closed (no new QB statistic, ever);
  - (ii) non-QB 2024–25 rows open once, for a single pre-registered run;
  - (iii) the amendment was made before any 2024–25 non-QB data were downloaded.
- **Alternative if the amendment is unacceptable:** a prospective holdout of the 2026 season (non-QB, about 130 diagnosed player-games). It is complete only after Feb 2027, past the SSAC deadline.
- **Era caveats to state in advance:**
  - Guardian Caps in games and post-2022 protocol amendments, as in the QB prereg;
  - the 2024 dynamic kickoff, which changes returner and coverage exposure, so ST exposures should be excluded from the holdout test;
  - the 2023→2024 participation feed. 2023 already differs (`possession_team` semantics), so roster-based team assignment must be kept.

## 9. Other decisions the pre-spec must settle

1. **Attribution of a game the player did not play in W−1** (team game, but `appeared_w1 == False`). Proposal: excluded from the diagnosed sample, which is what the frozen QB rule does implicitly. It is 15 of 1,076 in 2016–23.
2. **BYE (a8)** as sensitivity only. It adds 70 HEAD player-games in 2016–23, 6.6%.
3. **Injury mention (S2 analog).** Primary is `inj_mention` (frozen regex, name). The broader `inj_mention_jersey` is a sensitivity. The search window should be the full game, all plays (audit a3 showed the dropback-only window undercounts), which needs pbp `desc` beyond the player's own on-field plays. That is not in `player_plays`; read raw pbp at analysis time.
4. **Starter definition.** `part_started` uses the first play with participation on his side. It is undefined for 2013–15 (snap counts have no starter flag).
5. **Within-game position changes and ejections.** Disqualification is a `penalty_type`; drop player-games with an own Disqualification or Ejection before the removal outcome.
6. **Postseason.** It is included in the frozen QB frame. Keep it for consistency, with a sensitivity that drops it, since the injury-report weeks differ.
7. **Multiple diagnosed players per game.** Keep them all; game clustering handles the dependence.
8. **Kaggle punt-analytics** (37 video-reviewed punt concussions, 2016–17). This is a possible small validation of attribution and the mention flag, only if the competition licence allows it. It should be declared as validation, not analysis.

## 10. Where the data work forced a choice (summary)

| Finding | Forced choice |
|---|---|
| Participation exists only from 2016; 2009–12 appearance is 74% (pbp roles) | Play-level window is 2016–23; game-level window is 2013–23 |
| The victim of a hit is never recorded; `qb_hit` is QB-only | Non-QB exposure = role + opponent personal foul / forced fumble / TFL; OL gets no violent/quiet contrast |
| `no_play` rows lack ids about 45% of the time | Removal sequences skip `has_part == False` plays |
| Participation `possession_team` semantics differ in 2023 (kickoffs) | Player team from weekly rosters, not `possession_team` |
| 2016+ practice-only listings with an empty primary field | `anyfield` as primary spec for non-HEAD controls |
| Snap counts have no started flag and 2012 is empty | Starter from participation; snap-share baseline from 2013 |
| Healthy rotational players are routinely absent for stretches of plays (DL, WR, RB, TE, sub-package DB/LB); the snap-count baseline is the only pre-game measure of each player's normal share | Regulars restriction (prior-4 share ≥ 0.80 and started) for the primary removal outcome |
| Commitment 3 of the QB prereg | Holdout needs an explicit amendment, or use 2026 |
