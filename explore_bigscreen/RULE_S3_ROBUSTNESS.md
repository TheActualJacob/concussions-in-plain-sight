# S3 robustness checks and the repeat-concussion split: rule, written before running

Written 2026-11-05, before any script in this file's list was run. Development seasons 2009–2023 only. Every load reads `data_raw/nflverse/*_{2009..2023}` and asserts season ≤ 2023. Nothing reads `tables/` or any 2024–25 file.

## What was known when this was written

- The results in `out/b1_recompute.txt`: S3 is −0.334 under (a), −0.257 under (b+fixes) and −0.162 under (d).
- From the brief: most of the (b+fixes) → (d) move comes from 2023_13_DET_NO. Its 3-dropback pre-hit window averaged −2.9 EPA, so its change is +3.9.
- From the methods audit (`audit/scoreboard_audit/out/c2_labels.txt`): under the frozen text rule, a 1-week gap rule adds exactly one QB-game, 2023_13_DET_NO, and moves S4 under (a) to +14.0.
- No other game's outcome was looked at for this rule.
- So the split rule below was prompted by one influential game whose outcome was known. That is disclosed here and must be disclosed in the paper.

## Identity check of 2023_13_DET_NO (injury rows and dropback counts only)

Read from `injuries_2023.parquet` and `pbp_2023.parquet`, identity and listing fields only. The QB is gsis 00-0031280 (NO).

| Week | Concussion listing | Status | NO game, and did this QB drop back? |
|---|---|---|---|
| 10 | none | — | 2023_10_NO_MIN, yes (the bye fix attributes the week-12 listing here) |
| 11 | — | — | bye |
| 12 | practice field only: "Concussion", full participation | none | 2023_12_NO_ATL, yes |
| 13 | **none** | — | 2023_13_DET_NO, yes |
| 14 | "Concussion" (with right shoulder, rib) in report and practice fields | Questionable | 2023_14_CAR_NO, yes |

The week-14 listing comes after a week in which the QB was off the report and played. The 2-week gap rule (a gap of more than 2 weeks starts a new episode) joins weeks 12 and 14 into one episode, so the week-14 listing is never treated as a new concussion. The news screen classed this game CONCUSSION_THIS_GAME (`news/`). The claim in the brief holds: this is an injury-report concussion that the gap rule merged.

## Decision: the split belongs in the main label set

**Reasons.**
1. The gap rule exists to bridge weeks with no report for the player, mainly byes and missing rows. It was never meant to join two injuries. When a team played, filed a report without the player on it, and the player played, the report itself says he was healthy that week. A later listing is then a new listing in the paper's own sense ("a new concussion listing the next week").
2. The fix uses injury-report fields and dropback presence only. It needs no news, so it stays inside the injury-report definition the author chose for the main set. The broader screen (d) changes the definition to news-based labels; this fix does not.
3. It is the same kind of mechanical correction as the bye-week fix already in (b+fixes).
4. It can only move the main estimates toward or away from zero by the data. For the one game known in advance, it weakens S3. It does not rescue anything.

**Cost.** The rule was prompted by an influential game. The paper must say so and report S3 with and without it. Both are in the output list below.

## Split rule (identity fields only)

Within a QB's concussion episode built by the 2-week gap rule, take each pair of consecutive listing weeks w and w′ with w′ − w = 2. Split the episode at w′, so that w′ starts a new episode attributed to the QB's game in week w′ − 1, if and only if:
1. the QB's team played a game in week w′ − 1; and
2. the QB had at least one dropback in that game (with an identified passer id); and
3. the QB has no concussion listing in week w′ − 1. This holds by construction for a 2-week gap.

Further details:
- The bye-week W−2 fix is not applied to split episodes. Condition 1 already excludes byes.
- Consecutive-week listings (gap of 1) are never split. A player listed in back-to-back weeks may have been hurt again, but the report cannot show it.
- **Patterns.**
  - The split is applied to the frozen "oncussion" pattern in the three pre-registered fields, with the evaluation-only listing removed. That is the base of (b+fixes).
  - It is also applied to the "Head" pattern, `oncussion|^Head$|^Headaches?$`, in all four fields.
  - A split key that arises only from a "Head"/"Headache" row is listed but not added unless it is already news-classified CONCUSSION_THIS_GAME. No new news checks are done here.
- A split key already in a set is not counted twice.
- The first-row-position rule (position = QB) applies to the new episode as to any other.

**Label sets.**
- **(m) main = (b+fixes) + split keys.** This is the proposed main set.
- **(d+split) = (d) + split keys.** If the split adds nothing beyond 2023_13_DET_NO, this equals (d), because (d) already contains that game.
- The split is not applied to (a), which stays frozen, or to (b+fixes), which stays as reported.

**Order of work.**
1. `r1_split_identity.py` enumerates every split across all development QB episodes, using identity fields only.
2. Its list is appended below, under "Enumeration", before any outcome is computed for the added games.

## S3 robustness checks (all four, every label set, every result reported)

These are robustness checks. They are not a new primary specification. The S3 statistic stays as frozen, and the frame is the one in `explore_headlabels/h4_s3.py` and `b1_recompute.py`:
- Dropbacks are rows with qb_dropback = 1 and a passer id.
- Violent = sack, or a QB hit with a defensive roughing-the-passer, unnecessary-roughness or lowering-the-head foul.
- Each (game, QB) is anchored on its first violent dropback, with that dropback excluded.
- Delta = mean qb_epa after the anchor minus mean before.
- Groups: DIAG (key in the label set), LOWER (strict W−1 lower-body listing, `audit/common.lower_body_sets`) and STAY (everything else).
- S3 = mean(DIAG) − mean(STAY), with a Welch z and a two-sided normal p.
- DIAG − LOWER is reported as a secondary column for every check.

**Label sets:** (a), (b+fixes), (m), (d), and (d+split) if it differs from (d).

| Check | Definition | Inference |
|---|---|---|
| R0 Base | As frozen (≥3 dropbacks each side). Reproduces `b1_s3.csv` for (a), (b+fixes) and (d). | Welch z |
| R1 Leave one game out | Drop each DIAG game in turn from the analysis and recompute S3. | Report the minimum and maximum estimate, the largest p, and the game whose removal moves S3 most in each direction. |
| R2 Median | median(DIAG deltas) − median(STAY deltas). | Percentile-bootstrap 95% CI (10,000 resamples, games resampled with replacement within each group, seed 20261105). Two-sided Mann–Whitney rank-sum p, DIAG against STAY. |
| R3 Winsorized | Clip every delta to the 1st and 99th percentiles of all deltas in the frame (DIAG, LOWER and STAY together). The frame does not depend on labels, so the cut-offs are the same for every label set. | Welch z |
| R4 Window ≥5 | Same anchor, the first violent dropback, but require ≥5 dropbacks before and ≥5 after. Games with fewer are dropped, as the frozen rule drops games with fewer than 3. | Welch z |

**Reading the results.** These words apply to (m) and are reported for every set:
- **Holds:** R0 p < 0.05; every check negative with p < 0.05 (for R1, the largest p < 0.05; for R2, the rank-sum p).
- **Suggestive:** R0 and every check negative, but R0 or at least one check has p ≥ 0.05.
- **Not supported:** R0, or any check's point estimate (R1: its maximum), is zero or positive.

## Also computed for (m), so that every finding uses the same labels

These are reported next to (a), (b+fixes) and (d):
- **S4.** Difference-in-differences with a game-clustered p (`sb.did`), for 2009–2023, 2009–2012 and 2013–2023.
- **S3 R0 by era:** 2009–2012 and 2013–2023.
- **Finishing.** Uses the news label: `explore_headlabels/out/h5_exit_labels.csv` for (b+fixes) games, and the screen news for added games.
- **Injury notes.**
  - The pre-registered search is the regex `TEAM-##-F.Last was injured` on the QB's own dropbacks.
  - The every-play search uses the `audit/a3` P1–P4 matches on every play of the game, ported to raw play-by-play because `a3` reads `tables/`.
  - Reported: the share of diagnosed games with no note, and the number of news finishers with any note.

## Enumeration (appended after `r1_split_identity.py`, before any outcome for the added games)

Source: `out/r1_split_identity.txt`. It used identity fields only.

**Two-week gaps.** QB concussion listings in 2009–2023 contain 6 two-week gaps under either pattern.
- 5 bridge a team bye: 2009 BUF, 2012 KC, 2016 CLE, 2018 BUF and 2019 PIT. Bridging byes is what the gap rule is for.
- 1 has the QB playing in the week between: 2023 NO, weeks 12 and 14.

**Split keys.**
- The rule adds exactly one game, **2023_13_DET_NO**.
- No split key arises from a "Head" row alone.

**Label sets.**
- (m) = (b+fixes) + 2023_13_DET_NO, which is 96 QB-games.
- (d+split) = (d), since (d) already contains the game. It is therefore not reported separately.
- (d) − (m) is 6 games: 2009_17_PIT_MIA, 2009_17_SF_STL, 2017_18_BUF_JAX, 2018_17_DET_GB, 2019_18_SEA_PHI and 2020_19_BAL_BUF. All 6 are season-final games, which have no next-week report.

The lists above are fixed. Outcomes are computed next, in `r2_s3_robustness.py` and `r3_main_set.py`.

## Addendum: implementation error in (d), found before computing anything about the affected games

Written 2026-11-05, after `r2` and `r3` were run on (a), (b+fixes), (m) and (d), and before anything was computed for the two games below.

**The error.** `b1_recompute.py` marks an enumerated concussion as "retrospective" when its `how_reported` text matches `retrospect|years later|later said`. `RULE.md` excludes only reports made long after the fact, "such as a player saying years later that he played concussed". The regex also catches two reports that were made at the time:
- **2022_21_SF_PHI** (CONFIRMED). The team ruled the QB out with a concussion during the game, and the player later added details. The rule therefore puts this game in **(d)**. It is a season-final game, the conference championship.
- **2022_11_LA_NO** (PROBABLE). The QB was evaluated for a concussion after a sack and left the game, and the coach later said he was in the protocol but not diagnosed. The rule therefore puts this game in **(e)**.

No other enumerated "new" row matches the regex. The one real retrospective claim (2016) has no game and is unaffected.

**What is reported.**
- **(d-fix)** = (d) + 2022_21_SF_PHI.
- **(e-fix)** = (e) + 2022_11_LA_NO, for completeness.
- Both are put through every check above. The original (d) numbers stay in the output, so the error and its effect can both be seen.
- If the paper discloses the broader screen, it should use (d-fix) and mention the correction.
