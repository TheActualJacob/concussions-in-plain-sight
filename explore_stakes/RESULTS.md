# Pre-game stakes and concussed players' removal: RESULTS (EXPLORATORY)

Run 2026-11-02, after `PLAN.md` was written (18:07:03Z).
- **Code:** `explore_stakes/s1_stakes.py` builds the stakes labels and validation; `s2_analysis.py` runs the `counts`
  stage first, then `all`.
- **Logs and tables** are in `explore_stakes/out/`: `s1_validation.txt`, `s2_counts.txt`, `s2_counts.csv`,
  `s2_all.txt`, `s2_models.csv`, `s2_qb.csv` and `team_games.parquet`.
- **Data:**
  - Non-QB: the official POOLED v2 cache (2016–2023), read-only.
  - QB: `tables/qb_games.parquet` and `conc_episodes.parquet`, filtered to season ≤ 2023 and asserted.
  - Stakes: final scores and `spread_line` from pbp 2009–2023.
- **Constraints kept:** no downloads, no network, nothing written outside `explore_stakes/`, no commit, no player names
  in outputs.

## Bottom line

None of the four pre-game stakes measures can answer the question with these data. Every one fails the planned power
gate (at least 40 concussed regular player-games in the smaller cell).

- **Primary measure (playoff contention, weeks 10+).** There are 89 concussed regulars on contending teams but only 23 on
  out-of-contention teams. The point estimate leans toward the hypothesis: concussed players finished 16.9% of
  contending-team games against 13.0% for out-of-contention teams, while uninjured regulars went the other way (88.5%
  vs 92.3%). That gives DiD **+7.6 pp, 95% CI −7.7 to +22.9, p = 0.33** (game-clustered). The CI is very wide; the
  minimum detectable effect at 80% power is about 22 pp.
- **Other measures.** Expected closeness (+7.4 pp, p = 0.18) and the other-injury comparisons point the same way and are
  equally imprecise. Postseason and the settled final week have only 5 and 1–2 concussed player-games.
- **Why the late-season cells are thin.** A concussion is only "diagnosed" if a next-week injury report exists. So
  season-final games, which are exactly the low-stakes games of eliminated teams, can never contain a diagnosed
  concussion.
- **Verdict:** uninformative for every measure. There is no evidence that pre-game stakes change whether concussed
  players stay in, and none against it either.

## How stakes were built and validated

All measures use only the player's own team's information from before kickoff.
- **Records.** Win–loss–tie before the game is built from REG final scores, with ties counted as half a win.
- **Conference and division** come from a hard-coded table.
- **Playoff spots:** 6 per conference in 2009–2019 and 7 in 2020–2023 (4 division leaders plus wild cards).
- **Games per team:** the actual REG count (16; 17 from 2021). 2022 BUF and CIN played one fewer because of the
  cancelled game.

**Measure 1, playoff contention (weeks ≥ 10).** "Games behind" (GB) a spot is 0 for a division leader (co-leaders
included) or a team in the top (k − 4) non-leaders. Otherwise it is min(GB to its division leader, GB to the last
wild-card team).
- **Contending:** GB ≤ 1.
- **Out of contention:** GB ≥ 3 with ≤ 5 games left.
- **Not modelled:** tiebreakers and schedules.

Validation (2009–2023 team-games):

| m1 cell | team-games | share in team-seasons that reached the postseason |
|---|---|---|
| contending | 2,352 | 61.7% |
| out of contention | 623 | **0.0%** (0 of 623) |
| middle (excluded) | 809 | 3.6% |

Both planned credibility criteria pass: out-of-contention teams in the postseason < 5%, and contending teams ≥ 50%.
Measure 1 therefore stayed primary and the fall-back to measure 3 was not triggered.

**Measure 4, settled status.** Conservative clinch and elimination flags (no tiebreaks; remaining games treated as
independent) were computed for every REG week and checked against actual postseason participation.
- **Clinched:** 156 team-games flagged; none belonged to a team that missed the postseason.
- **Eliminated:** 523 team-games flagged; none belonged to a team that reached it.
- **Zero violations either way.**

| | share |
|---|---|
| final-week team-games (480): clinched | 16.9% |
| final-week team-games (480): eliminated | 44.4% |
| final-week team-games (480): unsettled | 38.8% |
| final-week games (240) with ≥ 1 team settled | 83.3% |
| final-week games (240) with both teams settled | 39.2% |
| non-playoff teams flagged eliminated before their final game | 72.9% |
| playoff teams flagged clinched before their final game | 43.1% |

**Sanity read (team abbreviations; recollection from memory, not checked against a source):**
- **2023 final week.** Clinched: BAL DAL DET KC PHI SF. Eliminated: ARI CAR LAC LV NE NYG NYJ TEN WAS.
- **2022 final week.** Clinched: BUF CIN DAL KC MIN PHI SF. Eliminated: ARI ATL CAR CHI DEN HOU IND LA LV.
- **Agreement with memory.** These match what I recall, including the two 2023 top seeds (BAL, SF), both of which had
  clinched before the final week.
- **Known misses.** The flags miss some real clinches: 2023 CLE and 2022 LAC had clinched berths, as I recall. They err
  toward "unsettled", as designed.
- **Behavioural check (post hoc; a by-product of the planned models).** Uninjured regulars on settled teams finished
  only 66% of final-week games, against 83% on unsettled teams. In games where both teams were settled it was 65%,
  against 91% where neither was. So teams visibly rest starters when the flag says nothing is at stake.

**Measures 2 and 3.**
- **Measure 2 (postseason):** 346 POST team-games, of which 158 are not season-final.
- **Measure 3:** |spread| ≤ 3 in 2,954 team-games and ≥ 10 in 1,080. It overlaps only weakly with measure 1: 35.5% of
  contending vs 26.0% of out-of-contention team-games were expected close.

**The structural constraint, fixed in PLAN.md before any outcome.** A game is "diagnosed" only if an episode starts on
the next week's injury report. No player-game in a team's season-final game is diagnosed:
- 0 of 326 concussed regulars, against 2,684 uninjured regulars (6.6%);
- 0 other-injury player-games;
- 0 of 80 diagnosed QB-games.

All season-final games were therefore excluded from every sample.
- **Postseason games kept** are only won, non-Super-Bowl games.
- **Eliminated teams' last games** cannot enter measure 4 at all. Even playoff teams' final REG games yield only 2
  diagnosed regulars. A plausible but unverified reason is that top seeds have no wild-card-week game, and so may file
  no report the following week.

## Counts (concussed / uninjured / other-injury regular player-games; season-final excluded)

These were computed and logged (`out/s2_counts.txt`) before any outcome.

| measure | high-stakes cell | low-stakes cell | concussed in smaller cell | informative (≥ 40)? |
|---|---|---|---|---|
| **m1 contention, wk ≥ 10 (primary)** | 89 / 12,059 / 1,194 | 23 / 1,907 / 216 | 23 | no |
| m2 postseason vs REG (all weeks) | 5 / 917 / 82 | 321 / 37,370 / 4,030 | 5 | no |
| m2s postseason vs REG wk ≥ 10 | 5 / 917 / 82 | 153 / 17,895 / 1,802 | 5 | no |
| m3 \|spread\| ≤ 3 vs ≥ 10 (secondary) | 136 / 14,401 / 1,605 | 32 / 4,972 / 513 | 32 | no |
| m4 final week: unsettled vs settled | 1 / 526 / 52 | 1 / 432 / 17 | 1 | no |
| m4b final week: neither vs both settled | 1 / 214 / 22 | 1 / 275 / 9 | 1 | no |

The m1 low-stakes concussed cell by position group: DB 9, OL 8, SKILL 4, FRONT 2.

QB diagnosed QB-games (frozen strict-W−1 S1 definition, 80 in all, 0 season-final), high / low:

| measure | high | low |
|---|---|---|
| m1 | 22 | 11 |
| m2 | 1 | 79 |
| m3 | 35 | 15 |
| m4 | 1 | 0 |

## Main table: finished share (on the field for one of the team's last 4 side plays)

The model is a linear probability model, finished ~ conc + high + conc×high, with CR1 SEs clustered by game.
- The DiD is (high − low) × (concussed − comparison).
- Raw = no fixed effects (b3 asserted equal to the cell DiD). FE = season + position-group fixed effects.

**Reproduction check: PASS.** 1 − finished reproduces the official POOLED A1 "did not return" exactly:
- concussed regulars 264 / 326;
- uninjured regulars 3,881 / 40,971.

| measure | comparison | concussed: high / low | comparison: high / low | DiD raw [95% CI] | p | DiD FE (p) | verdict |
|---|---|---|---|---|---|---|---|
| **m1 (primary)** | **uninjured** | **.169 (89) / .130 (23)** | **.885 / .923** | **+.076 [−.077, +.229]** | **0.33** | +.068 (0.40) | **uninformative** |
| m1 | other-injury | .169 / .130 | .668 / .722 | +.093 [−.070, +.255] | 0.26 | +.097 (0.24) | uninformative |
| m2 | uninjured | .000 (5) / .193 (321) | .896 / .906 | −.183 [−.241, −.125] | <0.001* | −.148 (<0.001*) | uninformative |
| m2 | other-injury | .000 / .193 | .695 / .685 | −.203 [−.308, −.099] | <0.001* | −.169 (0.002*) | uninformative |
| m2s | uninjured | .000 (5) / .176 (153) | .896 / .898 | −.175 [−.246, −.104] | <0.001* | −.136 (<0.001*) | uninformative |
| m3 (secondary) | uninjured | .199 (136) / .062 (32) | .922 / .860 | +.074 [−.034, +.182] | 0.18 | +.063 (0.26) | uninformative |
| m3 | other-injury | .199 / .062 | .711 / .610 | +.035 [−.082, +.153] | 0.56 | +.035 (0.57) | uninformative |
| m4 | uninjured | .000 (1) / .000 (1) | .827 / .664 | −.163 | — | — | uninformative (n = 1 / 1) |

\* **The m2 p-values are not credible.** The concussed postseason cell is 0 of 5, so it has zero within-cell variance
and contributes nothing to the clustered SE. The tiny CI reflects that, not real precision. m4 and m4b DiDs are driven
entirely by the uninjured side, since each concussed cell holds a single player-game. Full rows are in
`out/s2_models.csv`.

**Reading m1.** Half of the +7.6 pp comes from the comparison group. Concussed regulars finish 3.9 pp more often on
contending teams, while uninjured regulars finish 3.8 pp *less* often there. Contending teams are better teams, more
often ahead in blowouts that end with starters on the bench. Pre-game stakes are therefore not free of in-game score
paths for the comparison group. The same holds for m3: uninjured regulars finish 6 pp less often in games expected to
be lopsided.

## Sensitivities

- **Player-clustered SE (m1).** vs uninjured: +.076 [−.084, +.236], p 0.35. vs other-injury: +.093, p 0.29.
- **Season and position-group fixed effects** barely move any estimate (table above).
- **Outcome (b): minute of the last on-field side play.** Concussed regulars on contending teams lasted to minute 36.5 on
  average, against 31.4 on out-of-contention teams. Medians are 34.1 and 28.6. The share whose last play came in the
  first half is 43% vs 57%. Uninjured regulars: 57.7 vs 58.1.

  | measure | comparison | DiD minutes raw [95% CI] | p | DiD FE (p) |
  |---|---|---|---|---|
  | m1 | uninjured | **+5.6 [−1.3, +12.5]** | 0.11 | +5.5 (0.12) |
  | m1 | other-injury | +6.8 [−0.3, +13.9] | 0.06 | +6.8 (0.07) |
  | m2 | uninjured | −7.3 [−21.3, +6.7] | 0.31 | −7.0 (0.33) |
  | m3 | uninjured | +1.1 [−4.4, +6.6] | 0.69 | +1.1 (0.71) |
  | m3 | other-injury | +1.0 [−4.7, +6.7] | 0.74 | +1.2 (0.69) |

  The m4 and m4b "+40 min" DiDs compare one concussed player-game with another and mean nothing.
- **QBs, 2009–2023, descriptive only** (season-final excluded; Wilson 95% intervals; `out/s2_qb.csv`).

  | measure / cell | diagnosed | finished, S1 frozen | finished, audited | audited share [Wilson] | median last-snap minute | undiagnosed starters, finished |
  |---|---|---|---|---|---|---|
  | m1 contending | 22 | 6 | 6 | .27 [.13, .48] | 39.4 | .886 (n 2,242) |
  | m1 out | 11 | 2 | 2 | .18 [.05, .48] | 47.7 | .891 (n 468) |
  | m2 postseason | 1 | 0 | 0 | 0 [0, .79] | 37.3 | .994 (n 157) |
  | m2 regular season | 79 | 19 | 17 | .22 [.14, .32] | 39.6 | .907 (n 7,405) |
  | m3 \|spread\| ≤ 3 | 35 | 9 | 7 | .20 [.10, .36] | 37.3 | .914 (n 2,775) |
  | m3 \|spread\| ≥ 10 | 15 | 2 | 2 | .13 [.04, .38] | 45.1 | .871 (n 995) |
  | m4 final week | 1 / 0 | 0 | 0 | — | — | — |

  QBs lean the same way as the non-QB point estimates: a higher finished share in contending and expected-close games.
  The intervals overlap almost entirely, though: 6/22 vs 2/11, and 7/35 vs 2/15.

## Verdict (rule fixed in PLAN.md)

| measure | power gate (≥ 40 concussed in smaller cell) | estimate | verdict |
|---|---|---|---|
| **m1 playoff contention (primary)** | **fail (23)** | **+7.6 pp [−7.7, +22.9], p 0.33** | **uninformative** |
| m2 postseason vs REG | fail (5) | −18 pp (p not credible: 0/5 cell) | uninformative |
| m3 expected closeness (secondary) | fail (32) | +7.4 pp [−3.4, +18.2], p 0.18 | uninformative |
| m4 settled final week | fail (1) | — | uninformative |
| QBs | descriptive only | 6/22 vs 2/11 (m1) | no inference |

**What can be said.**
- **No measure supports a stakes effect.** None reaches even "suggestive" on the primary outcome; the closest is the
  secondary minute outcome against other-injury regulars, at p 0.06.
- **The primary point estimate is in the hypothesised direction but tells us little.** The CI runs from −8 to +23 pp, so
  it cannot rule out zero or an effect as large as the whole 13-to-17% finished share.
- **Even a clear result would be only associational.** As stated in advance, stakes go with team quality, roster depth,
  season timing and (we now see) the comparison group's in-game resting patterns.

## Deviations from PLAN.md

1. **QB "diagnosed" definition (implementation error, fixed before any outcome).** The first `counts` run used
   `qb_games.diagnosed`, which counts an episode starting in week G or G+1 and gives 109 games. The plan said "frozen
   S1", and the frozen S1 runner (`prereg/final_run.py`) uses strict W−1 attribution from `conc_episodes`. I switched
   to that, which gives the expected 80. `PLAN.md`'s description of QB diagnosis as "week G or G+1" was therefore
   wrong for S1. Counts were re-run; no outcome had been computed.
2. **QB last-snap minute in OT.** It uses OT length 10 min (REG, season ≥ 2017) or 15 min, taken from the audited snap
   label. The plan's frame-based rule applies to non-QBs only and does not exist for QBs.
3. **Audit-join guard (added).** Audit exit labels were joined on (game_id, team) for diagnosed QB-games only, and it was
   asserted that the audited QB equals the diagnosed passer (80/80).
4. **Additions not in the plan, descriptive only and not part of any verdict:**
   - the 2022 final-week team list, alongside 2023;
   - the minimum-detectable-effect remark;
   - the concussed last-minute medians and first-half shares;
   - the m1 position-group composition;
   - the behavioural reading of uninjured finishing in settled final-week games.
5. **Interpretation notes added after seeing results:**
   - the m2 CR1 p is not credible because the cell is 0/5;
   - the comparison-group decomposition of m1 and m3.
6. **Nothing else deviated.** The power gate was applied as written. No post-hoc relaxation of the stakes cut-offs was
   run to rescue power: such a relaxation would be a forking path and could not overturn "uninformative" honestly.
