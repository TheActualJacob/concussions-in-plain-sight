# All QB plays and injury-play anchoring: exploratory results

*Run 2026-11-02 against the pre-specification committed first (`PRESPEC.md`, commit `c442a9c`). Everything here is **exploratory**: none of it replaces the pre-registered NFL or CFB numbers. NFL statistics use 2009–2023 only; no 2024–25 NFL data was read. CFB uses 2014–2025. All four hash-frozen CFB inputs were verified unchanged at the end (see "Integrity").*

## 1. Bottom line (plain language)

**The idea we tested.** The original design looks only at pass plays. It measures performance on dropbacks and starts the clock at the first sack or roughing-type foul. Many QB head injuries happen on runs and scrambles instead. Maybe that blind spot is why the college replication failed. We tried two fixes:
- **(A)** count every QB play (passes, sacks, scrambles, designed runs), and count flagged hits on runs as violent;
- **(B)** use an AI model to read the game recaps, find the play on which the QB was actually hurt, and start the clock there.

**The diagnosis was right; the fixes did not change the conclusions.**

- **The blind spot is real.** When a recap describes the injury play, about half the time it was a run or scramble (NFL 13 of 27, CFB 26 of 50). The original design's starting play (the first sack or roughing foul) was the actual injury play in only **3 of 23** NFL and **4 of 26** CFB games where we could pin down the injury play. About a third of those injury plays had no qualifying sack or foul at all.
- **College performance (the failed replication): no change.** Counting all QB plays moves the college estimate from +0.08 to **+0.04 EPA per play (p = 0.68)**. That is still no decline, and both broader definitions of a violent run give the same answer. Run-blindness in the outcome is not why CFB failed to replicate.
- **Anchoring on the actual injury play: could not be estimated.** The approach works mechanically. On the NFL check, the play the AI pinned down was the same play the NFL's own play-by-play injury note names in **12 of 13** games. But recaps describe the injury moment almost only when the QB leaves the game. Every matched NFL case (23/23) and 25 of 26 CFB cases were exits. In 19 of each, the injury play was the QB's **last** play, so there is nothing "after" to measure. With 3 or more plays required on each side, only 2 NFL and 5 CFB games qualify. The QBs who played on through a concussion are the ones the performance finding is about, and recaps don't say when they got hurt.
- **NFL performance: robust.** Counting all QB plays leaves the decline essentially unchanged: **−0.33 EPA per play, p = 0.0005** (was −0.33, p = 0.002). The lower-body comparison is also unchanged: diagnosed QBs decline more than lower-body-injured QBs, −0.26, p = 0.02.
- **Removal versus scoreboard: weaker in the NFL, mixed in CFB, never significant.**
  - NFL: the pre-registered +15.5 points (p = 0.054 on the dev window) becomes **+13.1 points (p = 0.10)** when every QB snap counts. This adds to the audit's evidence that this finding is fragile.
  - CFB: the broad-label version rises from +4.9 to **+8.7 points (p = 0.08)**, but the strict-label version falls from +10.1 to +7.3 points (p = 0.12). The version that nets out ordinary garbage-time benching is +7.8 points (p = 0.11).
  - College football also still shows a small league-wide garbage-time removal pattern (+0.5 points, p = 0.04). The NFL shows none.

**For the paper:** the NFL performance result survives a stricter play universe. The college null is not an artifact of ignoring runs. The removal finding should stay labeled suggestive. "Injury-play anchoring" is not feasible from recap text, because recaps date injuries only for QBs who leave right away.

## 2. Results table

EPA statistics are DIAG−STAY differences in the post-minus-pre change in EPA per QB play, using the frozen `e1`. Removal statistics are DiD differences in removal probability (DECIDED−CLOSE, violent minus quiet snaps), using the frozen `e2b`. "All plays" uses the primary run-violence definition P. "Injury-anchored" is shown at ≥3 / ≥1 QB plays on each side. n is the number of diagnosed QB-games in the comparison (for removal, violent snaps in CLOSE / DECIDED).

| Statistic | Original (pass-only) | All plays (P) | Injury-anchored (≥3 / ≥1) | n: orig / all / inj | p: orig / all / inj ≥3 |
|---|---|---|---|---|---|
| **NFL S3** performance DIAG−STAY | −0.332 | **−0.331** | +0.736 / −0.061 | 35 / 36 / 2, 4 | 0.002 / **0.0005** / 0.03 (n=2) |
| NFL lower-body LOWER−STAY | −0.066 | −0.072 | — | 124 / 126 | 0.28 / 0.22 |
| NFL DIAG−LOWER | −0.268 | −0.260 | — | 35 / 36 | 0.027 / 0.019 |
| **NFL S4** removal DiD, diagnosed | +0.155 | **+0.131** | — | 81, 31 / 82, 32 | 0.054 / **0.098** |
| NFL S4-null, all games Q1–3 | +0.0001 | +0.0008 | — | 6,804, 3,100 / 6,907, 3,146 | 0.96 / 0.77 |
| NFL DDD (diagnosed − undiagnosed DiD) | +0.151 | +0.127 | — | — | 0.061 / 0.11 |
| **CFB C3** performance, broad (primary) | +0.083 | **+0.043** | +0.276 / −0.620 | 61 / 62 / 5, 7 | 0.50 / **0.68** / 0.56 |
| CFB C3, strict labels | +0.043 | +0.022 | n/a (n=1) / −1.685 | 28 / 29 / 1, 3 | 0.81 / 0.89 / — |
| CFB C3-FE (season fixed effects), broad | +0.079 | +0.039 | — | 61 / 62 | 0.52 / 0.71 |
| CFB C3-NEG lower-body LOWER−STAY | −0.103 | −0.065 | — | 148 / 155 | 0.10 / 0.24 |
| **CFB C4** removal DiD, broad | +0.049 | **+0.087** | — | 64, 86 / 64, 89 | 0.34 / **0.079** |
| CFB C4, strict labels | +0.101 | +0.073 | — | 21, 42 / 21, 42 | 0.050 / 0.12 |
| CFB C4-DDD, broad | +0.038 | +0.078 | — | — | 0.45 / 0.11 |
| CFB C4-NULL, all games Q1–3 | +0.0068 | +0.0053 | — | 7,848, 13,835 / 7,893, 13,961 | 0.008 / 0.037 |

The "original" column was recomputed by this folder's pipeline from the frozen inputs. It reproduces the pre-registered dev-window and official CFB values exactly. The NFL lower-body original is the strict-attribution version from the audit, not the README's −0.03 (p = 0.47), which used the older W/W−1 attribution.

**Injury-anchored cells with n ≤ 7 are uninformative.** Per the pre-specification, a result with n < 15 says nothing about whether there is an effect. The "significant" NFL value (+0.74, p = 0.03) rests on **2** games, so its variance estimate has one degree of freedom. It is an artifact, not a finding.

### All pre-specified variants (nothing omitted)

| ID | Variant | Estimate | n diag | z | p |
|---|---|---|---|---|---|
| N1 | NFL S3 all plays, violent S1 (+generic personal foul, face mask) | −0.331 | 36 | −3.48 | 0.0005 |
| N1 | NFL S3 all plays, violent S2 (+forced fumble, run for loss) | −0.295 | 38 | −2.87 | 0.004 |
| N1c | NFL pass component, ≥3 / ≥1 | −0.307 / −0.359 | 36 / 48 | −2.90 / −3.06 | 0.004 / 0.002 |
| N1c | NFL run component, ≥3 / ≥1 | n/a / +0.393 | 0 / 16 | — / 0.73 | — / 0.47 |
| N3 | NFL S4 all snaps, S1 / S2 | +0.131 / +0.114 | — | 1.65 / 1.50 | 0.098 / 0.13 |
| N4 | NFL S4-null Q1–3, S1 / S2 | +0.0008 / +0.0023 | — | 0.29 / 0.87 | 0.77 / 0.39 |
| C1 | CFB C3 broad, S1 / S2 | +0.040 / +0.108 | 64 / 71 | 0.40 / 1.00 | 0.69 / 0.32 |
| C1 | CFB C3 strict, S1 / S2 | +0.020 / +0.130 | 29 / 34 | 0.13 / 0.74 | 0.89 / 0.46 |
| C1c | CFB pass component broad, ≥3 / ≥1 | +0.084 / −0.005 | 61 / 74 | 0.68 / −0.04 | 0.50 / 0.97 |
| C1c | CFB run component broad, ≥3 / ≥1 | −0.073 / +0.139 | 11 / 39 | −0.23 / 0.89 | 0.82 / 0.37 |
| C3x | CFB C4 broad, S1 / S2 | +0.069 / +0.059 | — | 1.28 / 1.34 | 0.20 / 0.18 |
| C4x | CFB C4-DDD, S1 / S2 | +0.060 / +0.049 | — | 1.11 / 1.12 | 0.27 / 0.26 |
| C5 | CFB C4-NULL Q1–3, S1 / S2 | +0.0049 / +0.0072 | — | 1.94 / 3.20 | 0.053 / 0.001 |
| NB3 | NFL injury-anchored, ≥2 | +0.370 | 3 | 0.89 | 0.37 |
| NB3 | NFL hybrid (unmatched keep first-hit anchor), ≥3 | −0.293 | 27 | −2.28 | 0.023 |
| NB3 | NFL "B-last" matching, ≥3 | +1.014 | 3 | 2.97 | 0.003 (n=3) |
| NB4 | NFL anchored on the play-by-play injury note, ≥1 / ≥2 / ≥3 | −0.340 / n/a / n/a | 3 / 1 / 1 | −0.45 | 0.65 |
| CB3 | CFB broad injury-anchored, ≥2 | +0.018 | 6 | 0.04 | 0.97 |
| CB3 | CFB broad hybrid, ≥3 / B-last, ≥3 | −0.052 / +0.293 | 58 / 8 | −0.53 / 0.98 | 0.59 / 0.33 |
| CB3 | CFB strict injury-anchored ≥2 / hybrid ≥3 / B-last ≥3 | −0.292 / −0.107 / +0.230 | 2 / 26 / 2 | −0.30 / −0.86 / 0.52 | 0.76 / 0.39 / 0.61 |

The NFL hybrid (−0.29, n = 27) is the all-plays S3 with the matched games re-anchored on their injury play. Most of those then drop out for lack of a post-injury window (n falls from 36 to 27), and the estimate barely moves. The CFB hybrid stays null.

**Multiplicity.** About 45 statistics are listed. The only new results with p < 0.05 that rest on adequate n are:
- the NFL S3 family, which repeats the existing finding;
- NFL DIAG−LOWER;
- the CFB population null, which is not null (a known garbage-time pattern, disclosed in the CFB pre-registration).

## 3. Coverage, matching and API spend

**What adding runs contributes**

| | NFL 2009–2023 | CFB 2014–2025 |
|---|---|---|
| QB plays added | 11,922 scrambles + 9,837 designed QB runs (+7.3% plays; runs are 6.8% of QB plays) | 133,849 QB rushes (+21% plays; 17.5% of QB plays) |
| Violent run events added, P / S1 / S2 | 263 / 301 / 1,465 | **165** / 1,192 / 14,145 |
| Diagnosed games with ≥1 violent event: original → P / S1 / S2 | 58/80 → 60 / 60 / 64 (of 81) | broad 90/119 → 91 / 95 / 106 |
| Diagnosed games whose first P-violent event is a run | 3 of 60 | 1 of 91 (S1: 7 of 95) |
| Finished-game share with an all-snap exit | 17/80 (reused from audit a4) | broad 20/119 → **16/119** (13%); strict 9/50 → 7/50 |

College football codes most fouls on QB runs as a generic "Personal Foul". The conservative primary definition P therefore adds only 165 violent run events in 12 seasons, and CFB "all plays" under P is close to pass-only in which hit starts the clock. S1, which includes the generic fouls, adds 1,192. The CFB result does not change under S1 or S2 either.

**Injury-play extraction (Part B)**

| Stage | NFL (validation) | CFB |
|---|---|---|
| Labeled head-injury QB-games | 78 starters in the cached test set (of 81 diagnosed) | 119 broad (50 strict) |
| With cached recap text | 66 | 119 |
| Recap states when or how the injury happened (quote verified verbatim) | 50 | 92 |
| Exact quarter accepted / half only | 41 / 5 | 74 / 9 |
| Specific clock accepted | 4 | 8 |
| Play type accepted | 27 | 50 |
| **Matched to one play** (Rule A clock / Rule B unique) | **23 (29%)**: 4 / 19 | **26 (22%)**: 4 / 22 |
| Not matched: ambiguous / quarter but no discriminator / clock with no play within 60 s / no candidate | 8 / 14 / 0 / 1 | 22 / 28 / 4 / 3 |
| Described injury play is a run or scramble | 13 of 27 (48%) | 26 of 50 (52%) |
| Matched injury play: kind | 8 pass, 7 sack, 4 scramble, 4 designed run | 14 QB rush, 6 sack, 6 pass |
| Matched injury play counts as violent under the original definition | 8 / 23 | 7 / 26 |
| …is the original anchor (first violent event) | 3 / 23 | 4 / 26 |
| …comes after the original anchor / game has no original violent event | 12 / 8 | 10 / 10 (2 before) |
| Matched games where the QB exited / the injury play was his last QB play | 23 / 19 | 25 / 19 |
| Matched games with ≥3 QB plays after the injury play | 2 | 5 |

**NFL validation against the play-by-play injury note.** The note is the NFL's own "was injured during the play" entry naming the QB. 36 diagnosed games have one, and 32 of those note plays are QB plays.
- Where both exist (13 games), the AI-matched play is the identical play in **12/13** and the same or an adjacent QB play in **13/13**.
- The extracted quarter matches the note's quarter in **24/25**.
- Precision is high. Recall is low: 14 of 35 note games matched.

**API spend:** Opus 5.5 via the Batch API, effort low.
- NFL: 66 requests, **$0.85** (343,760 input / 16,035 output tokens).
- CFB: 119 requests, **$1.35** (546,755 / 26,026).
- **Total $2.20**, against a projected $3.30 and the $30 cap. All 185 requests succeeded and none was refused.

## 4. Limitations

1. **Exploratory and many tests.** About 45 statistics across two leagues and three violence definitions. The definitions were fixed before computing, but none of this is confirmatory.
2. **The run-violence signal is thin.** There is no hit flag on runs. Unflagged hits (slides, sideline hits, hits after the throw on a scramble) are invisible. CFB codes most run fouls generically, so the primary definition captures few. S2's "run for loss" proxy is crude: most runs for a loss involve no injurious contact, and in CFB it adds 14,145 events.
3. **CFB cannot separate scrambles from designed runs.** Unflagged kneels stay in performance. NFL spikes and kneels are identified only by flags.
4. **The removal outcome changes meaning.** "Absent from the next 2 QB-identified snaps" now includes runs, kneels, and spikes. Handoffs to running backs still reveal no QB. Kneels and spikes enter as quiet snaps, because the frozen `e2b` cannot use them only as identifiers.
5. **Part B selection.** Recaps narrate the injury moment mainly when the QB leaves. Matched games are almost all exits, and the injury play is usually his last play. The injury-anchored design therefore cannot see the QBs who played on, which is where the performance signal lives, and it is not estimable (n = 2–7). Match rates are 22–29%.
6. **Part B verification guards against fabrication, not misattribution.** A verbatim phrase check proves the words exist in the recap, not that the model attached them to the right play. NFL precision rests on 13 cross-checked games. NFL Part B covers only the 66 diagnosed starters with a cached recap, since no new recaps were fetched.
7. **Inherited label limits.** CFB labels come from text and miss unreported concussions (bias toward zero). NFL strict W−1 attribution is unchanged. The CFB hand-check (`review_cfb_sample.md`) is still pending and was not touched.
8. **An inherited quirk in the frozen CFB dropback rule.** It needs `penalty_side=='def'`, which is missing on many fouls. So 177 Unnecessary Roughness/Targeting dropbacks are not counted violent, against 114 that are. This was left as is because it is part of the pass-only original, as pre-specified.
9. **Small n anywhere.** Welch z-tests with n ≤ 7 in one group are unreliable. Their p-values should be ignored.

**Deviations from PRESPEC (all minor, none affects a definition):**
- (a) NFL pass rows were taken directly from the frozen `tables/qb_dropbacks` (2009–2023 rows) rather than re-derived from raw. That guarantees the pass component is exactly the pre-registered universe; re-deriving from raw differs by 1 play and 3 EPA revisions (audit a1b).
- (b) The CFB rebuild check compares values element-wise. `DataFrame.equals` failed only because `qtr` is int64 in the rebuild and float64 in the frozen file; every value is identical.
- (c) CFB kneels in the removal frame get the same non-missing EPA/win-probability filter as every other CFB row. PRESPEC did not specify this for kneels.
- (d) A crash in the NFL validation code (a missing-value guard) was fixed after its first run. It affected only the validation printout, which had not yet printed.
- (e) Under the pre-specified team-game-QB rule, Taysom Hill's 2020 W17 game (1 scramble, 6 designed runs, 0 passes) enters the NFL all-plays universe as an 81st diagnosed QB-game.

## 5. Suggested paragraph for an exploratory section of the paper

> **Exploratory: all QB plays and the injury play.** The pre-registered design measures performance and defines violent events only on dropbacks. We therefore examined, outside the pre-registration, whether that design misses how quarterbacks are hurt. In recaps that describe the injury play, about half were runs or scrambles (NFL 13 of 27; FBS 26 of 50). The first sack or roughing foul, our event anchor, was the actual injury play in only 3 of 23 NFL and 4 of 26 FBS games where an injury play could be identified. Including scrambles and designed runs in the outcome, and counting defensive personal fouls on runs as violent events, left the NFL decline unchanged (−0.33 EPA per play, p < 0.001; development window 2009–2023). It did not produce a decline in college football (+0.04, p = 0.68; two broader violence definitions gave similar results). So the failed FBS replication is not explained by the pass-only outcome. Anchoring the event study on the injury play itself was not feasible. A language model extracted the play's timing from recaps, and on the NFL development window its matches agreed with the league's own play-by-play injury note in 12 of 13 checkable games. But recaps date the injury almost only for quarterbacks who left immediately, so there were no post-injury plays to measure (2 NFL and 5 FBS games had three or more). Counting every QB snap in the removal analysis weakened the NFL stakes-dependence estimate (+13.1 pp, p = 0.10), which we continue to treat as suggestive.

## Integrity

- PRESPEC commit `c442a9c`, made before any result. No other commit was made.
- The frozen statistical code (`e1`, `e2b`, `e1_season_fe`, `e2b_ddd`) is diff-checked against its source at run time (`xcommon.verify_frozen_copies`). `e1_minside(…, 3)` is asserted equal to `e1`.
- SHA-256 of the four frozen CFB inputs, verified after all runs, match `PREREGISTRATION_CFB.md`: `labels_cfb_v2…jsonl` ea77f4c3…, `cfb_labelset` 4fb51561…, `cfb_games` 61b31066…, `cfb_dropbacks` 09333d89…. `review_cfb_sample.md` is unchanged (4911d65d…).
- Untouched: `prepare.py`, `prereg/`, `experiments/`, `tables/`, existing `audit/` files, `cfb_extension/prereg_cfb/`.

## Files

| Script | Does | Output (`out/`) |
|---|---|---|
| `xcommon.py` | verbatim frozen stats code + checks, loaders (NFL ≤2023 guard) | — |
| `x1_nfl_frames.py` | NFL all-QB-play / all-snap frames | `x1_nfl_frames.txt`, `frames/nfl_*.parquet` (git-ignored) |
| `x2_nfl_stats.py` | N0–N6 | `x2_nfl_stats.txt/.csv` |
| `x3_cfb_frames.py` | CFB frames; verifies the rebuild equals frozen `cfb_dropbacks` | `x3_cfb_frames.txt`, `frames/cfb_*.parquet` |
| `x4_cfb_stats.py` | C0–C6 | `x4_cfb_stats.txt/.csv` |
| `x5_extract.py` | Part B request build, cost estimate, batch submit/collect | `x5_*.txt`, `x5_requests.parquet`, `x5_extract_{nfl,cfb}.jsonl`, `x5_state.json` |
| `x6_match.py` | verification, matching, NFL validation, injury-anchored E1 | `x6_match_both.txt`, `x6_matches_{nfl,cfb}.csv`, `x6_eventstudy_both.csv`, `x6_coverage_both.csv` |
| `x7_summary.py` | Part B descriptives, combined table | `x7_summary.txt`, `x7_table.md` |

Reproduce with `/usr/local/bin/python3 -W ignore` (pandas 2.3, anthropic 0.84): x1 → x2, x3 → x4, `x5 build/estimate/submit/collect`, x6 `both`, x7.
