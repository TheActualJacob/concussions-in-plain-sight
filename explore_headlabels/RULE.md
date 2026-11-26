# Inclusion rule for the 15 "Head"-listed QB-games

Written 2026-11-05, after all 15 games were news-checked and classified (`news/news_head15.csv`) and before anything
was computed about these games' win-probability band, violent hits, removals, EPA or last-snap finishing. Up to this
point the only data read for these games were identity fields (gsis_id, team, week, game_id, passer name) and their
injury-report listing rows (`out/h1_identify.txt`).

## Rule

Each of the 15 QB-games (strict W−1 attribution of a new "Head"/"Headache" injury-report listing) has one
`label_class`:

| label_class | Primary (b) | Sensitivity (c) |
|---|---|---|
| CONCUSSION_THIS_GAME | diagnosed (added) | diagnosed (added) |
| UNCLEAR | not added | diagnosed (added) |
| CONCUSSION_OTHER_TIMING | not added | not added |
| NOT_CONCUSSION | not added | not added |

- **(a) Current paper labels.** The frozen "oncussion" rule, giving 80 development QB-games.
- **(b) Primary.** (a) plus the CONCUSSION_THIS_GAME games.
- **(c) Sensitivity.** (b) plus the UNCLEAR games.
- **(b+fixes).** (b) plus two further changes:
  - drop the evaluation-only listing 2023_08_ATL_TEN;
  - apply the bye-week fix: when the team had no W−1 game, attribute the listing to the QB's W−2 game (`audit/a8_bye_attribution_dev.py`, REPORT m3).

Implementation details:

- A game that is not added stays in the undiagnosed pool, as it is under (a).
- An added game leaves the undiagnosed comparison group wherever one is used (S3).
- The "Head" episodes are built as in `audit/scoreboard_audit/c6_combined.py`:
  - pattern `oncussion|^Head$|^Headaches?$` in all four listing fields;
  - 2-week gap rule;
  - first-row position = QB;
  - only the confirmed keys are taken from the extra keys this adds.
- The classification is fixed as recorded in the news file and will not be revised after outcomes are seen.

## Classification at the time of writing (fixed)

- CONCUSSION_THIS_GAME (14):
  - 2009_06_BUF_NYJ, 2009_11_ARI_STL, 2009_11_PIT_KC;
  - 2010_04_CHI_NYG, 2010_07_ARI_SEA, 2010_08_SEA_OAK, 2010_13_STL_ARI;
  - 2011_03_PIT_IND, 2011_14_CLE_PIT, 2011_14_PHI_MIA, 2011_14_SF_ARI;
  - 2012_05_ATL_WAS, 2012_08_OAK_KC, 2012_12_PIT_CLE.
- UNCLEAR (1): 2016_08_KC_IND.
  - The team announced a concussion in-game and retracted it the next day. Team physicians and an independent neurologist said it was not a concussion.
  - He was still held out of the next game in the return-to-participation protocol.
- CONCUSSION_OTHER_TIMING (0).
- NOT_CONCUSSION (0).
