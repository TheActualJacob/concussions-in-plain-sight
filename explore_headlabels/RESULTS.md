# "Head" listings: news check of 15 QB-games and the recomputed findings

*Run 2026-11-05, development seasons 2009–2023 only.*

**Data and hygiene**
- Every load reads `data_raw/nflverse/*_{2009..2023}` and asserts season ≤ 2023.
- Nothing read `tables/` or any 2024–25 file.
- No file outside `explore_headlabels/` was changed.

**Order of work**
1. The 15 games were news-checked first (`news/news_head15.csv`; not for commit; it contains names).
2. The inclusion rule was then fixed in `RULE.md`.
3. Only after that was anything computed about these games' outcomes.

**Scripts:** `h1`–`h5`, with `hcommon.py`. Outputs are in `out/`.

**Reproduction checks**
- Each script reproduces the existing numbers before reporting new ones:
  - S4 +15.5 / 0.037;
  - all-"Head" +9.5 / 0.176 and +6.1 / 0.348;
  - S3 −0.334, p 0.0016, n 35;
  - finishing 17/80.
- The ported last-snap rule matches `audit/out/a4` on all 80 games.

## 1. News check: 14 of 15 were concussions from that game

All 15 are first listings of the QB's team. The two-team game_ids resolve to the team shown.

| game_id | team | gsis_id | label_class | evidence (one line) |
|---|---|---|---|---|
| 2009_06_BUF_NYJ | BUF | 00-0025479 | CONCUSSION_THIS_GAME | Q2 sack; did not return; coach confirmed a concussion postgame |
| 2009_11_ARI_STL | ARI | 00-0017200 | CONCUSSION_THIS_GAME | Q2 blitz hit drove his head into the turf; held out of the 2nd half with concussion symptoms; NFL.com: concussion "at St. Louis" |
| 2009_11_PIT_KC | PIT | 00-0022924 | CONCUSSION_THIS_GAME | Knee to the helmet on an overtime sack; left the game; coach confirmed the concussion that week |
| 2010_04_CHI_NYG | CHI | 00-0024226 | CONCUSSION_THIS_GAME | Sacked 9 times in the first half; diagnosed at halftime; did not return |
| 2010_07_ARI_SEA | ARI | 00-0027347 | CONCUSSION_THIS_GAME | Q3 blindside sack; team said "blow to the head"; reported as his first concussion that week |
| 2010_08_SEA_OAK | SEA | 00-0007091 | CONCUSSION_THIS_GAME | 8 sacks; team said "dinged"; backup took the final series; coach confirmed a concussion next day |
| 2010_13_STL_ARI | ARI | 00-0023645 | CONCUSSION_THIS_GAME | Benched in Q3 ("didn't seem right" after first-half hits); NFL.com: concussion "suffered in" that game |
| 2011_03_PIT_IND | IND | 00-0003292 | CONCUSSION_THIS_GAME | Team doctors removed him in Q4 after a concussion evaluation; listed "Head", then "Concussion"; later on IR |
| 2011_14_CLE_PIT | CLE | 00-0027688 | CONCUSSION_THIS_GAME | Q4 flagged helmet-to-helmet hit; missed 2 plays and returned untested; diagnosed after the game |
| 2011_14_PHI_MIA | MIA | 00-0025708 | CONCUSSION_THIS_GAME | Late-Q3 hit; concussion symptoms on the sideline; did not return; coach called it a "mild" concussion |
| 2011_14_SF_ARI | ARI | 00-0025423 | CONCUSSION_THIS_GAME | Hit on the first series; showed concussion symptoms in the locker room; missed the rest of the season |
| 2012_05_ATL_WAS | WAS | 00-0029665 | CONCUSSION_THIS_GAME | Q3 hit on a scramble; did not know the score; coach called it a "mild concussion" postgame |
| 2012_08_OAK_KC | KC | 00-0025409 | CONCUSSION_THIS_GAME | Knee to the helmet in Q1; pulled after an interception; said he had played through a concussion |
| 2012_12_PIT_CLE | CLE | 00-0029677 | CONCUSSION_THIS_GAME | Head struck a teammate's leg with about 5 minutes left; taken to the locker room; coach: "treated for a concussion" |
| 2016_08_KC_IND | KC | 00-0023436 | **UNCLEAR** | Ruled out in Q3 and announced as a concussion. Next day the trainer and an independent neurologist said there was no concussion. He was still held out of the next game |

No game was NOT_CONCUSSION and none was CONCUSSION_OTHER_TIMING.

The two games added by the bye-week fix were also news-checked, for the finishing count only (`news/news_bye2.csv`). Both were concussions in that game:
- 2017_10_PIT_IND: finished.
- 2023_10_NO_MIN: left the game.

## 2. Recomputed findings

The label sets are fixed in `RULE.md`:
- **(a)** the paper's labels;
- **(b)** + the 14 confirmed games (primary);
- **(c)** + the UNCLEAR game as well;
- **(b+fixes)** = (b), dropping 2023_08_ATL_TEN, with the bye-week W−2 attribution.

### S4 scoreboard difference-in-differences

p is shown as plays-independent / clustered by game. Cells are dropbacks/removals in the order DECIDED-violent, DECIDED-quiet, CLOSE-violent, CLOSE-quiet.

| Labels | QB-games | DiD | p | Cells |
|---|---|---|---|---|
| (a) paper | 80 | +15.5 pp | 0.054 / 0.037 | 31/7, 311/10, 81/5, 916/21 |
| **(b) primary** | 94 | **+10.4 pp** | 0.154 / **0.136** | 38/8, 345/12, 107/10, 1083/23 |
| (c) + UNCLEAR | 95 | +9.5 pp | 0.194 / 0.176 | 38/8, 345/12, 108/11, 1101/23 |
| **(b+fixes)** | 95 | **+7.0 pp** | 0.308 / **0.279** | 39/7, 357/13, 106/10, 1090/23 |
| (c+fixes) | 96 | +6.1 pp | 0.376 / 0.348 | 39/7, 357/13, 107/11, 1108/23 |

Era split (DiD, game-clustered p, QB-games):

| Labels | 2009–2012 | 2013–2023 |
|---|---|---|
| (a) | +7.0 (p 0.49, 17) | +19.4 (p 0.049, 63) |
| (b) | **−2.0 (p 0.83, 31)** | +19.4 (p 0.049, 63) |
| (c) | −2.0 (p 0.83, 31) | +17.9 (p 0.074, 64) |
| (b+fixes) | −2.0 (p 0.83, 31) | +13.5 (p 0.13, 64) |

The 14 confirmed games add:
- 7 decided-game violent snaps with only 1 removal;
- 26 close-game violent snaps with 5 removals.

### S3 performance

This is the extra change in EPA per dropback after the first violent hit, for diagnosed QB-games against hit-but-undiagnosed ones. Lower-body games are excluded from the comparison group, as in `make_fig1.py`. Confirmed games move out of that comparison group.

| Labels | Estimate | p | Diagnosed games | Diagnosed − lower-body control |
|---|---|---|---|---|
| (a) paper | −0.334 | 0.0016 | 35 | −0.27 (p 0.028) |
| **(b) primary** | **−0.260** | **0.027** | 41 | −0.19 (p 0.14) |
| (c) | −0.259 | 0.024 | 42 | −0.19 (p 0.14) |
| **(b+fixes)** | **−0.257** | **0.024** | 43 | −0.19 (p 0.14) |

By era under (b):
- 2009–2012: −0.04 (p 0.89, 11 games).
- 2013–2023: −0.34 (p 0.004, 30 games).

Only 6 of the 14 confirmed games are eligible. Most of the shrinkage comes from one of them, 2012_12_PIT_CLE:
- Its injury came about 5 minutes from the end, long after the first violent hit, so that hit is not the injury hit.
- Its pre-hit window is only 3 dropbacks, averaging −2.5 EPA. That makes its change +2.4.
- Without it, (b) gives −0.33 (p 0.001).
- Dropping any other added game gives −0.24 to −0.28 (p 0.02–0.04).

### Finishing rate

The rebuilt last-snap rule disagrees with the news in 2 games.

| Labels | Finished (news) | Rebuilt last-snap rule |
|---|---|---|
| (a) paper | 17 / 80 (21.2%) | 17 |
| **(b) primary** | **18 / 94 (19.1%)** | 20 |
| (c) | 18 / 95 (18.9%) | 20 |
| **(b+fixes)** | **19 / 95 (20.0%)** | 21 |

**Where the rule and the news disagree.** In 2010_08_SEA_OAK and 2012_12_PIT_CLE the backup took the final series. The backup only handed off or ran out the clock, so no snap was attributable to him and the rule marks the starter as finished. The news says neither starter finished. I used the news.

**New finishers.**
- (b) adds one: 2011_14_CLE_PIT.
- (b+fixes) adds a second: 2017_10_PIT_IND. 2023_08_ATL_TEN, a non-finisher, is dropped.
- **Neither was recognised in-game.** Both took a visible head hit, were briefly off the field or evaluated, and returned. They were diagnosed after the game.
- This matches the paper's 17, where 0 of 17 finishers were recognised in-game.

## Surprises

- **The "Head" listings were concussions.** All 14 non-ambiguous "Head" listings were reported concussions from that same game, and most were obvious in-game removals. The earlier exploratory treatment of these games as "non-concussion head injuries" was wrong.
- **Both effects are absent in 2009–2012** once those labels are complete:
  - S4 is −2.0 and S3 is −0.04.
  - Both effects come entirely from 2013–2023, where S4 is +19.4 and S3 is −0.34.
- **The UNCLEAR 2016 game is a deliberate relabel.** The team announced a concussion and then retracted it, and the injury report says "Head" and "Ear". It is the only post-2012 "Head" QB case.
- **The last-snap rule has a blind spot.** It misses exits where the backup only hands off to kill the clock.

## Bottom line

**Recommendation.** The paper's main estimates should use the corrected labels: the 14 news-confirmed "Head" games added, plus the two other news-verified fixes (b+fixes). The frozen "oncussion" rule should be reported alongside as the pre-registered specification.
- Each change is now backed by the same news evidence standard used for the 80 games.
- The frozen rule's misses are not random: they cluster in 2009–2012 because of how the injury report was worded then.

**How each headline moves, from (a) to (b+fixes), with (b) alone in brackets:**
- **S3 (performance)**:
  - −0.33 (p 0.002, 35 games) becomes −0.26 (p 0.024, 43 games) [−0.26, p 0.027, 41].
  - It survives, but the diagnosed-minus-lower-body control weakens from −0.27 (p 0.03) to −0.19 (p 0.14).
- **S4 (scoreboard)**:
  - +15.5 (p 0.037) becomes +7.0 (p 0.28) [+10.4, p 0.14].
  - It is no longer distinguishable from zero. 2013–2023 alone gives +13.5 (p 0.13) [+19.4, p 0.049].
- **Finishing**:
  - 17/80 (21%) becomes 19/95 (20%) [18/94, 19%].
  - This is essentially unchanged, and still no finisher was recognised in-game.
