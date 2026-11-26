# Scoreboard result (S4): independent methods audit

*Audit run 2026-11-04 by an independent subagent (xhigh effort); saved here by the main session because the subagent could not write files. Development seasons 2009–2023 only. Every load reads `data_raw/nflverse/{pbp,injuries,participation}_{2009..2023}` and asserts `season <= 2023`. Nothing read `tables/`, prereg data files or any 2024–25 file. `prepare.py` and `prereg/final_run.py` were read but not run. All code here was written from scratch, not copied from the project's scripts. Files use gsis_id and game_id only, no player names.*

## Bottom line

**What checks out.**
- S4 was rebuilt from raw data with independent code, and every development number reproduces exactly:
  - cells 916/21, 81/5, 311/10, 31/7;
  - DiD +0.154849;
  - p = 0.0544 (plays independent), 0.0373 (clustered by game, G = 78), 0.0358 (clustered by QB, G = 63).
- The frozen run used the same rows: pooled cells minus sealed cells in `prereg/OUTPUT_sealed_run.txt` equal the development cells.
- The permutation test and the same-clock check both reproduce.
- The frozen script and the reproduction scripts use the same definitions.
- No number in Sections 3.1 or 4, Table B1 or Table B2 is wrong. There is no Critical finding.

**What does not hold up as well as the paper suggests.**
- **Labels.** In 2009–2012 the injury report often listed concussions as "Head". QB rows show 27 "Head" against 33 "Concussion" listings, and "Head" all but disappears from 2013.
  - The frozen "oncussion" text rule misses 15 development QB-games.
  - Counting them gives **+9.5 (p 0.18)**. Adding the evaluation-only and bye-week fixes gives **+6.1 (p 0.35)**.
  - 2013–2023 alone gives +17.9 to +19.4 (p ≈ 0.05–0.07).
- **Confirmation.** "Pre-registered p = 0.036" rests mostly on the 80 development games that shaped the specification.

**Everything else is sound or immaterial:** week mapping, removal validity (checked against participation data), win-probability semantics, truncation, play order, nullified plays, scrambles and duplicates.

**Verdict:** the work is mechanically correct and the paper reports its numbers faithfully. The result is more dependent on labels than the paper says. "Suggestive" is the right word, but the sensitivities below should be disclosed.

## Findings by severity

Each figure is a development-window recomputation: DiD, then p (independent / clustered by game), then cells as dropbacks/removals in the order DECIDED-violent, DECIDED-quiet, CLOSE-violent, CLOSE-quiet. The baseline is **+15.5; 0.054 / 0.037; 31/7, 311/10, 81/5, 916/21**.

### Critical

None.

### Major

**M1. Labels omit pre-2013 "Head" listings** (`c2_labels.py`, `c6_combined.py`, `c7_era.py`).

Listing rows by era (any of the four injury fields):

| Seasons | "Concussion", all positions | "Head", all positions | "Concussion", QBs | "Head", QBs |
|---|---|---|---|---|
| 2009–2012 | 559 | 331 | 33 | 27 |
| 2013–2023 | 2,880 | 31 | 124 | 2 |

The 15 QB-games a "Head" listing adds:
- 2009_06_BUF_NYJ, 2009_11_ARI_STL, 2009_11_PIT_KC
- 2010_04_CHI_NYG, 2010_07_ARI_SEA, 2010_08_SEA_OAK, 2010_13_STL_ARI
- 2011_03_PIT_IND, 2011_14_CLE_PIT, 2011_14_PHI_MIA, 2011_14_SF_ARI
- 2012_05_ATL_WAS, 2012_08_OAK_KC, 2012_12_PIT_CLE
- 2016_08_KC_IND

13 of the 15 first listings are Out, Doubtful or Questionable, and several are widely reported concussions. The project's own exploratory run classed these games as non-concussion head injuries and found −0.022 there.

| Labels | QB-games | S4 | p (indep / game) | Cells |
|---|---|---|---|---|
| Pre-registered | 80 | +15.5 | 0.054 / 0.037 | 31/7, 311/10, 81/5, 916/21 |
| + "Head" | 95 | **+9.5** | 0.194 / **0.176** | 38/8, 345/12, 108/11, 1101/23 |
| + "Head", status Out/Doubtful/Questionable only | 93 | +7.8 | 0.284 / 0.262 | 36/7, 344/12, 107/11, 1072/23 |
| + "Head", evaluation-only listing dropped | 94 | +7.1 | 0.325 / 0.295 | 37/7, 345/12, 105/11, 1091/23 |
| + "Head", evaluation listing dropped, bye fix | 96 | **+6.1** | 0.376 / **0.348** | 39/7, 357/13, 107/11, 1108/23 |

By era:

| Labels | 2009–2012 | 2013–2023 |
|---|---|---|
| Pre-registered | +7.0 (17 games, p 0.49) | +19.4 (63 games, p 0.049) |
| + "Head" | −2.0 (31 games, p 0.83) | +17.9 (64 games, p 0.074) |
| All three label fixes | −2.0 | +12.0 (p 0.18) |

The sealed 2024–25 seasons are unaffected, since "Head" listings are essentially gone by then. Recommendation: report the "Head"-inclusive and 2013–2023 estimates, and news-check the 15 games as was done for the 80.

**M2. The pooled p is mostly not confirmatory.**
- 80 of 90 games and 1,339 of 1,471 analysed dropbacks are development data.
- `NOTES.md` records that 3 attribution rules were examined. Under week W or W−1 the result was +10.8 (p 0.045; `results.tsv` line 4).
- Recomputed: W−1 only +15.5; W or W−1 +10.6 (clustered p 0.042); W only +4.2 (p 0.39).
- The frozen specification is the largest of the 24. The sealed estimate is +17.7, p 0.34, from 5 violent decided-game snaps.
- Recommendation: show the sealed-only estimate wherever the pooled p appears, and disclose the attribution choice for S4.

**M3. Omitted checks that weaken S4.** None of these is in Table B1, despite the claim in Section 1:

| Check | Estimate | p | Source |
|---|---|---|---|
| All-snaps removal frame | +13.1 | 0.098 | `explore_allplays` N3 |
| Bye-week attribution | +14.0 | 0.067 / 0.049 | `audit/a8` |
| Week-W-or-W−1 attribution | +10.6 | 0.049 / 0.042 | M2 |
| "Head" labels | +9.5 | 0.18 | M1 |
| Multiplicative scale | — | 0.12–0.15 | m9 |

### Minor

- **m1. Scrambles.** Section 2 says scrambles are included, but all 11,922 have no passer id and are dropped. Penalty-nullified snaps are also excluded. With scrambles: +15.3 (0.058 / 0.040).
- **m2. Violent definition.**
  - The code requires `qb_hit == 1` for the foul route.
  - 935 of the 1,566 development roughing-the-passer snaps (60%) are `no_play` and never enter.
  - 1,083 in-universe roughing fouls without `qb_hit` are not counted.
  - Effect: +14.8 to +15.2. The 22,207 count follows the code's definition.
- **m3. Bye weeks.** The text says "most recent game"; the code uses W−1. Two games are lost (2017_10_PIT_IND, 2023_10_NO_MIN). Fixed: +14.0 (0.067 / 0.049).
- **m4. Evaluation-only listing.** The regex also matches "gameday concussion protocol evaluation", which is an evaluation, not a diagnosis. This is the only QB case (2023_08_ATL_TEN). Dropped: +12.7 (0.108 / 0.077).
- **m5. Knife-edge cut-off.**
  - Two of the 7 removals sit at wp 0.1434 and 0.1496.
  - DECIDED at 0.36 instead of 0.35 gives +10.5 (p 0.13).
  - On a 5 × 5 local grid of cut-offs: median +13.2, range +9.6 to +16.6, p < 0.05 in 10 of 25.
- **m6. First half.** The first-half +22 rests on 7 snaps with 2 removals, and those 2 are the near-cutoff ones in m5.
- **m7. "Decided" means trailing.** All 7 removals have wp < 0.15: 27 trailing violent snaps with 7 removals, against 4 leading with 0. Trailing-only: +18.9.
- **m8. Same-clock comparison is not like-for-like.**
  - The 5-minute stratification keeps 735 of 1,339 rows.
  - Unadjusted on those rows is +19.8, so the stratified +17.3 is a 13% shrink.
  - The all-rows linear-clock model (+16.9 to +17.0, p 0.058–0.060) is the right support for "did not shrink".
- **m9. Scale.** Ratio of odds ratios 3.13 (p 0.12); ratio of risk ratios 2.61 (p 0.15).
- **m10. Specification curve.** The 24 specifications contain only 16 distinct all-quarters estimates, and "2 with p < 0.05" is one estimate counted twice. The median is not "a conservative lower reading".
- **m11. Wording.** One of the "late fourth-quarter" removals (2015_14_NE_HOU) came with 9:24 left.
- **m12. Untraceable counts.** 339,347, 22,207 and 2,307 are in no output file. The development parts are 299,607 dropbacks, 19,461 violent events and 1,994 episodes, which are consistent.
- **m13. Sealed-data hygiene.** `audit/common.load_tables()` and `ycommon.head_episodes()` load all of `tables/`, including 2024–25 rows, before filtering.
- **m14. Removal attaches to the last dropback.**
  - In 2016–23, 13 of 28 removals had the QB on the field for a later scramble, run or kneel before he left.
  - Adding scrambles to the universe gives +15.3, so the effect is immaterial.

### Checked OK

1. **Reproduction.** Exact for S4 and the all-QB quarters 1–3 check (+0.01, p 0.96). Pooled minus sealed cells equal the development cells.
2. **Frozen files.** Unchanged since commit `10e6d66` (20:40:55), which precedes `de3fbe2` (20:44:31).
3. **Text and fields.** No case variants. Adding `practice_secondary_injury` or using the position from any listing row changes 0 games. Non-QB passers are correctly excluded.
4. **Week mapping.**
   - pbp and injury-report weeks align in both eras (18–21 through 2020, 19–22 from 2021).
   - Episodes never cross seasons.
   - No player is listed for two teams in one week, and the key is team-free, so trades are handled.
   - The 2013 and 2023 postseason report gaps are structural, not bias.
5. **Gap rule.** Alternatives give +11.0 to +15.5. The 2 games that depend on it are genuine second concussions in a month.
6. **Dropback universe.**
   - No no_play rows, spikes or kneels.
   - Two-point tries don't matter.
   - No duplicate rows; no name-variant QB-game is diagnosed.
   - 2022_14_BAL_PIT has two diagnosed QBs; game clustering handles it.
   - The roughing foul is tied to the defence.
7. **Removal.**
   - Re-sorting by `order_sequence` gives an identical result.
   - Truncation is benign: keeping rows with 1 later dropback gives +15.0.
   - No QB passed again after a removal, and trick plays create no removals.
   - In 0 of 28 participation-checked removals was the QB on the field for the next two dropbacks.
8. **Win probability.** `wp` is the possession team's pre-snap value (it equals `home_wp` or `away_wp` exactly). NaN and overtime cases are negligible.
9. **Inference code.**
   - Clustered SEs recomputed by a different formula agree.
   - The `a2` permutation has no errors. This version gives null mean +7.2, p 0.108 one-sided and 0.206 centred.
   - The same-clock +17.3 and +21.7 reproduce.
10. **Consistency.** `final_run`, `audit/common`, `a12`, `make_fig2` and `ycommon` use identical definitions.

### Paper ↔ output trace

All S4 numbers in Sections 3.1 and 4 and Tables B1 and B2 trace to these files:
- `prereg/OUTPUT_sealed_run.txt`
- `audit/out/a2`, `a6`, `a7`, `a10`, `a12`
- `audit/out/manual_audit_dev.csv`
- `explore_timing_qb`

The exceptions are the untraceable counts in m12, plus the wording issues in m1, m2, m10 and m11.

Scripts: `sb_common.py`, `c1_reproduce.py` … `c7_era.py`, `run_all.sh`; outputs in `out/`.
