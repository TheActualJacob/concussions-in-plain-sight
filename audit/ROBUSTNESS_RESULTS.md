# Robustness and label-audit results

*Audit run 2026-11-01. All computed checks use the development window 2009–2023 only. The one sealed-window step was a news hand-check of the labels on the 10 sealed 2024–25 games, which the user approved in chat. No statistic was computed on 2024–25 data (program.md §5.4). The pre-registered numbers in `prereg/OUTPUT_sealed_run.txt` stand as reported. Everything below compares the dev value of each statistic with audited or alternative versions of it.*

## Bottom line

The performance finding (S3) is the strongest result and survives every check. With scrambles added, a bye-week fix, and different attribution windows, diagnosed QBs still decline by about 0.31–0.33 EPA per dropback after their first violent hit, with p ≤ 0.002 each time.

The two descriptive counts get smaller but keep their direction.
- **S1:** two dev "finished" games were mislabeled because the backup only handed off. Fixed, the finished share is about **1 in 5 (21%)**, not "nearly 1 in 4." The user-approved news check of the 10 sealed games found one more mislabel of the same kind (Carr 2024). With hand-corrected labels the pooled count is **18 of 90 (20%)**.
- **S2:** searching every play in the game, not just the QB's own dropbacks, finds more injury notes. **55%** of dev diagnosed games have no note naming the QB (the original search gave 74%). The sharpest version of the claim does survive: none of the 17 QBs who actually finished their game has an injury note. A news check of all 80 games confirms every corrected label, and it shows none of those 17 concussions was recognized until after the game.

The removal-vs-scoreboard finding (S4) is the weak spot.
- Clustering by game or QB does **not** hurt it (p ≈ 0.04).
- A permutation test that keeps each game's time structure gives **p = 0.10**.
- Across 24 reasonable definitions, the pre-registered one gives the **largest** estimate. 23 of 24 are positive (median +7 pp), but only the pre-registered definition is significant.
- A smaller version of the same pattern shows up after lower-body injuries, so the audit can't show that it is specific to concussion.
- The result rests on a handful of games. Dropping any one of the most influential games pushes the dev p to about 0.11.

S4 should be presented as **suggestive**, not established. The "head-specific" wording should also be softened.

## Flags (read these first)

1. **S4 permutation p = 0.10 (> 0.10 by a hair).** `a2_inference_s4_dev.txt`. Under the null, swapping each diagnosed game's win-probability path for another diagnosed game's (aligned by game clock) gives a DiD averaging +7.1 pp. About half of the +15.5 pp can come from *when* hits and lopsided scores happen (both late in games), not from the actual score.
2. **S4 pre-registered spec is the most favorable of 24.** `spec_curve_s4.png`. Only it (and its identical "rest of game" twin) reaches p < 0.05. With `vegas_wp` in place of `wp`, the same bands give +5.2 pp, p = 0.33. Quarters 1–3: 0 of 24 specs reach p < 0.10.
3. **S4 isn't concussion-specific in this data.** In lower-body-injury games the same DiD is +5.6 pp (p = 0.10). The direct concussion-minus-lower-body difference is +9.9 pp, p = 0.22.
4. **The "head-specific" control was computed under a different attribution than S3.** The README's "−0.03, p = 0.47" used the old week-W-or-W−1 attribution. Under the strict W−1 attribution that S3 uses, lower-body games decline −0.07 (p = 0.28). That's still not significant, and still much smaller than −0.43 for diagnosed QBs. The direct diagnosed-minus-lower-body difference is −0.27 (p = 0.03).
5. **S4 rests on a handful of games.** The violent-hit, decided-game cell has 31 plays and 7 removals. Dropping any one influential game moves dev p from 0.054 to about 0.11, and dropping three cuts the estimate to +6.5 pp (`a10_jackknife_dev.txt`).
6. **LinkedIn claims:**
   - *"about 16 percentage points … p = 0.04"* is the correct pre-registered pooled number, but the audit shows it is fragile (flags 1–3). Add a caveat or a follow-up.
   - *"measurably worse (p < 0.001)"* holds.
   - *"nearly 1 in 4 finished"*: the corrected count is 18/90 (20.0%) with the 3 mislabels fixed. Say "1 in 5."

## Robustness table (dev 2009–2023)

| Check | Original dev value | Audited / alternative value | p | Direction consistent? |
|---|---|---|---|---|
| **S1** finished share, exit from all QB snaps + "at QB" notes (a4) | 19/80 (23.8%) | 17/80 (21.2%) | — | Y |
| S1, 2016–23 subset vs on-field participation data (a4) | v1 agrees 45/47 | v2 agrees 47/47; participation: 8/47 finished | — | Y |
| S1, bye-week attribution (a8) | 19/80 | 20/82 (24.4%) | — | Y |
| **S2** no in-game note, every play in game (a3) | 59/80 (73.8%) | 44/80 (55.0%) | — | Y (still a majority) |
| S2, also counting "X at QB" substitution notes (a3) | 59/80 | 37/80 (46.2%) | — | Partly (no longer a majority) |
| S2, finished games with no note (a3 + a4) | 19/19 | 17/17 (both mentioned games were actually exits) | — | Y |
| **S3** DIAG−STAY, scrambles in EPA (a5, U1) | −0.334 (p = 0.0016) | −0.323 | 0.0014 | Y |
| S3, + flagged scramble hits count as violent (a5, U2) | −0.334 | −0.308 | 0.0021 | Y |
| S3, bye-week attribution (a8) | −0.333 | −0.325 | 0.0015 | Y |
| S3 lower-body control, matched strict attribution (a5) | −0.034 (p = 0.47, old attribution) | LOWER−STAY −0.066 (U0) / −0.085 (U2) | 0.28 / 0.14 | Y (n.s., but larger) |
| S3 DIAG − LOWER, direct (a5) | not previously reported | −0.27 (U0) / −0.22 (U2) | 0.028 / 0.052 | Y |
| **S4** independent-plays SE (a2, reproduces dev) | +0.155 | +0.155 | 0.054 | — |
| S4 clustered by game (a2) | +0.155 | +0.155, G = 78 | 0.037 | Y |
| S4 clustered by QB (a2) | +0.155 | +0.155, G = 63 | 0.036 | Y |
| S4 wild cluster bootstrap-t, game (a2) | +0.155 | — | 0.049 | Y |
| S4 pairs cluster bootstrap 95% CI (a2) | — | [+0.006, +0.312] | — | Y |
| **S4 time-aligned band-path permutation (a2)** | +0.155 | null mean +0.071 | **0.101** | Y (p > 0.10) |
| S4 diagnosed, Q1–3 (quarter-matched; a2) | +0.155 | +0.184 | 0.10 indep / 0.12 clustered / 0.038 permutation | Y |
| S4 `vegas_wp` in place of `wp` (a6) | +0.155 | +0.052 | 0.33 | Y (n.s.) |
| S4 bands .15/.40 (a6) | +0.155 | +0.121 | 0.12 | Y |
| S4 bands .25/.30 (a6) | +0.155 | +0.071 | 0.23 | Y |
| S4 continuous \|wp − .5\| (scaled to CLOSE→DECIDED gap; a6) | +0.155 | +0.106 | 0.077 | Y |
| S4 removal = misses next 3 dropbacks (a6) | +0.155 | +0.110 | 0.15 | Y |
| S4 removal = rest of game (a6) | +0.155 | +0.155 (identical: no diagnosed QB returned after a 2-dropback absence) | 0.037 | Y |
| S4 spec curve, all quarters, 24 specs (a6) | — | 23/24 positive; median +0.071; 2/24 p < .05 | — | Y (fragile) |
| S4 spec curve, Q1–3, 24 specs (a6) | — | 21/24 positive; median +0.068; 0/24 p < .10 | — | Y (fragile) |
| S4 with scrambles (a5b, U1 / U2) | +0.155 | +0.153 / +0.180 | 0.040 / 0.018 (clustered) | Y |
| S4 bye-week attribution (a8) | +0.155 | +0.140 | 0.067 indep / 0.049 clustered | Y |
| **S4 lower-body placebo** (a7) | — | +0.056 (all quarters), +0.020 (Q1–3) | 0.10 / 0.62 | N for concussion-specificity |
| S4 concussion − lower-body DDD (a7) | — | +0.099 (all), +0.164 (Q1–3) | 0.22 / 0.19 | Y direction, n.s. |
| **S4-null** all games Q1–3 (a2) | +0.0001 (p = 0.96) | same, clustered | 0.96 | Y |
| S4-null quarter-matched: all games, all quarters (a2) | — | +0.0045 | 0.049 indep / 0.052 clustered | Note: tiny but not null with Q4 included |
| S3 leave-one-game-out (a10) | −0.333 | range [−0.364, −0.290] | max 0.004 | Y |
| **S4 leave-one-game-out (a10)** | +0.155 (p = 0.054) | range [+0.127, +0.180]; dropping the 2 / 3 most influential games: +0.097 / +0.065 | max 0.109; 0.21 / 0.38 | Y (rests on a few games) |
| S4 dropping Ridder, possible false-positive label (a10) | +0.155 | +0.127 | 0.108 | Y |
| Exit labels vs news, 80 games (a9) | v1 agrees 78/80 | v2 agrees 80/80 | — | Y |
| Raw-data drift vs frozen tables (a1b) | — | 1 extra play, 3 EPA revisions out of 299,606 | — | Y |

"Direction consistent" means the alternative has the same sign as the pre-registered estimate.

## Manual audit summary

`manual_audit_dev.csv` covers all 80 dev diagnosed QB-games. Each game was checked against public game recaps, injury news, and team statements, and the source URLs are in `audit/news/*.csv`. Every game has at least one opened source. Where a detail came only from a search snippet, the notes column says so.

- **Manual audit reclassified 2 of 80 exit labels.** Darnold (2021 W8) and Taylor (2022 W4) were labeled "finished," but both left for a concussion evaluation. In Taylor's game the Giants ran Wildcat and Jones handed off, so no pass play showed the change. The audited `exited_v2` label agrees with the news on **80/80** games; the pre-registered label agrees on 78/80.
- **17 QBs finished per the news.** For **all 17**, the concussion was **not** identified during the game: 11 postgame, 2 next day, 4 later in the week. None has a play-by-play injury note. Several are well known: Keenum 2015 (the trainer came onto the field, but no evaluation), Tagovailoa 2022 W16, Purdy 2023, Lawrence 2023, and Garoppolo 2023.
- **63 exited per the news.** 61 were known to be injured during the game, yet 27 of the 63 have no play-by-play note naming the QB. For exits, then, "no annotation" means the record is incomplete, not that the injury went unseen. The S2 claim should rest on the 17 finishers.
- **Possible false-positive concussion label: Ridder (2023 W8).** He left at halftime and was cleared during the game but held out. His next-week listing was the league's game-day concussion-evaluation designation, and the team said he was not in the protocol. Dropping him leaves S3 unchanged; S4 falls to +0.127, p = 0.11.
- **Messy exits** (labels correct): Bradford 2015 left partly for a separated shoulder. D. Anderson 2018 left with about 1 minute remaining in a 25–6 loss, and his concussion was announced the next day. Savage 2017, Pickett 2022 W14, Kolb 2010, and Pryor 2013 were each sent back in after a hit before being ruled out.

### Sealed 2024–25 label hand-check (user-approved)

The user approved this step in chat on 2026-11-01. `a11_sealed_label_list.py` only lists the labels the official sealed run already produced, using the same lookup as `prereg/final_run.py`. It computes no statistic. The news rows are in `audit/news_sealed/news_sealed10.csv`, merged in `audit/out/manual_audit_sealed.csv`.

- **Hand-check reclassified 1 of 10.** **Carr (2024 W14, NO at NYG)** was labeled finished. He left with about 4:00 left in Q4 with a broken left hand, and Haener finished without throwing a pass, which is the same blind spot as Taylor and Darnold. The concussion was confirmed the next day.
- **McCarthy (2025 W12)** is confirmed finished. He wasn't evaluated during the game, and his symptoms started on the flight home.
- The other 8 exits are confirmed, and all 8 concussions were identified during the game.
- **Pooled with hand-corrected labels: 18/90 finished (20.0%)**, versus the pre-registered 21/90 (23.3%). All 18 true finishers (17 dev + McCarthy) went unrecognized during the game per contemporaneous reporting. The pre-registered number stays the official statistic; this is a label correction reported alongside it.

## Suggested wording changes

**S1 (abstract, README, paper):**
- *Current:* "Twenty-one of 90 QBs (23%) finished the game…"; "a quarter of concussed QBs finish their games."
- *Suggested:* "Twenty-one of 90 QBs (23%) finished the game by the pre-registered definition. A label audit (every QB snap, on-field participation data, and news reports) found 3 of those 21 had actually left the game while their backup only handed off. The corrected count is **18 of 90 (20%), one in five**." In the conclusion, change "a quarter of concussed QBs" to "**about one in five** concussed QBs." In public posts, use "1 in 5," not "nearly 1 in 4."

**S2:**
- *Current:* "77% of these 90 games, including all 21 finished ones, contain no in-game injury annotation."
- *Suggested:* "None of the 18 QBs who truly finished the game that put them on the concussion report was recognized as injured during it, according to contemporaneous reporting, and none of the 17 in the development window has a play-by-play injury note. The pre-registered search of each QB's own dropbacks finds no injury note in 77% of games. That search misses notes on runs and scrambles, so the figure is an upper bound. Searching every play, **55%** of development-window diagnosed games contain no note naming the QB, and **none of the 17 QBs who finished their game was annotated**." The last clause is now the strongest form of the claim.

**"Head-specific":**
- *Current:* "The decline is head-specific: QBs playing through lower-body injuries show no excess decline (−0.03, p = 0.47)."
- *Suggested:* "The decline is **concentrated in head injuries**. Under the same attribution, QBs playing through lower-body injuries show a smaller, non-significant decline (−0.07, p = 0.28), and the diagnosed decline is significantly larger than the lower-body one (−0.27, p = 0.03)."

**S4:**
- *Current:* "Removal decisions track stakes precisely where medical need was real … 15.6 percentage points … (p = 0.04)."
- *Suggested:* "Within diagnosed games, removal after a violent hit was 15.6 pp more likely when the game was decided than when it was close (pre-registered, p = 0.04; game-clustered p = 0.04 on the development window). We treat this as **suggestive**. It is the largest of 24 reasonable specifications (median +7 pp, 23 of 24 positive). A permutation test that preserves each game's time structure gives p = 0.10. A smaller version of the pattern also appears after lower-body injuries (+5.6 pp, p = 0.10)."
- Conclusion: change "removal timing follows the scoreboard, not just symptoms" to "removal timing **may** follow the scoreboard." The title could become "…Impaired Play and Signs of Scoreboard-Dependent Removal…"
- Report the quarter-matched pair together. Diagnosed Q1–3: +18.4 pp, p = 0.12 clustered. All games, all quarters: +0.45 pp, p = 0.05. The population "null" holds in quarters 1–3; it does not hold once Q4 garbage time is included, though that effect is tiny.

## Draft section for the full paper: "Label audit and robustness" (~300 words)

> **Label audit and robustness.** We audited every label and inference choice on the 2009–2023 development window. No new analysis touched the sealed 2024–25 seasons. *Exit labels.* The pre-registered exit rule uses dropbacks only, so it misses a backup who only hands off. Rebuilding each QB's last snap from every identifiable snap (scrambles, designed runs, kneels, spikes, and play-by-play "at QB" substitution notes) reclassifies 2 of 19 development-window "finished" games as exits. The rebuilt labels match NFL on-field participation records in all 47 games from 2016–2023 (the dropback rule matches 45). The corrected finished share is 21% (17/80). A user-approved news check of the 10 held-out 2024–25 games found one more such case, for 18 of 90 (20%) across 2009–2025. *Annotation.* The pre-registered mention search covers only the QB's own dropbacks. Searching every play finds an injury note naming the QB in 45% of diagnosed games, mostly on QB runs and scrambles. The 74% "no annotation" figure is therefore an upper bound, and the full-search figure is 55%. None of the 17 QBs who finished their game was annotated. A news audit of all 80 games confirmed the rebuilt exit labels in every case. For all 17 finishers, contemporaneous reporting shows the concussion was identified only after the game. *Performance.* Including scrambles in EPA and counting flagged hits on scrambles as violent leaves the diagnosed-versus-undiagnosed decline essentially unchanged (−0.31 to −0.33 EPA/dropback, p ≤ 0.002). So does extending attribution across bye weeks. QBs playing through lower-body injuries show a smaller, non-significant decline (−0.07), and the diagnosed decline is significantly larger (p = 0.03). *Removal.* Clustering standard errors by game or by QB, or using a wild cluster bootstrap, leaves the diagnosed-game DiD significant (p = 0.04–0.05). Three results argue for caution, though. A permutation test that preserves game-time structure gives p = 0.10. Across 24 alternative band, window, and win-probability definitions, the estimate stays positive in 23 but is significant only in the pre-registered form (median +7 pp). A smaller version of the pattern appears after lower-body injuries (+5.6 pp; difference from concussion p = 0.22). We therefore interpret scoreboard-dependent removal as suggestive. The performance and invisibility findings are robust.

## Scripts and outputs

| Script | Task | Output (`audit/out/`) |
|---|---|---|
| `a0_label_audit_dev.py` | first pass (prior session) | `a0_label_audit_dev.txt`, `finished_games_dev.csv` |
| `a1_fetch_raw_dev.py` | 1a: fetch 2009–23 pbp, injuries, and 2016–23 participation (~320 MB) | `a1_fetch.log` |
| `a1b_drift_check_dev.py` | raw vs frozen tables | `a1b_drift_check_dev.txt` |
| `a2_inference_s4_dev.py` | 1c + 7 | `a2_inference_s4_dev.txt/.csv` |
| `a3_mentions_fullpbp_dev.py` | 1b | `a3_mentions_fullpbp_dev.txt`, `a3_mentions_by_game_dev.csv`, `a3_mention_matches_dev.csv` |
| `a4_exit_allsnaps_dev.py` | 1d | `a4_exit_allsnaps_dev.txt/.csv` |
| `a5_scrambles_s3_dev.py`, `a5b_scrambles_s4_dev.py` | 3 | `a5_*.txt/.csv`, `a5b_*.txt/.csv` |
| `a6_spec_curve_s4_dev.py` | 4 | `a6_spec_curve_s4_dev.txt/.csv`, `spec_curve_s4.png` |
| `a7_lowerbody_removal_dev.py` | 5 | `a7_lowerbody_removal_dev.txt/.csv` |
| `a8_bye_attribution_dev.py` | 6 | `a8_bye_attribution_dev.txt/.csv` |
| `a10_jackknife_dev.py` | extra: leave-one-game-out | `a10_jackknife_dev.txt/.csv` |
| `a9_manual_audit_dev.py` | 2 | `manual_audit_dev.csv`, `a9_manual_audit_dev.txt` |
| `news/*.csv` | 2: news-check rows with source URLs | — |
| `a11_sealed_label_list.py` + `news_sealed/news_sealed10.csv` | 2 (sealed exception, user-approved): lists existing labels only | `sealed_labels_for_handcheck.csv`, `manual_audit_sealed.csv` |

Reproduce: `python3 audit/a1_fetch_raw_dev.py`, then run each `a*_dev.py` with `python3 -I`. `a6` needs `matplotlib` for the figure; nothing else beyond pandas, numpy, and pyarrow. Every script filters to `season ∈ 2009–2023` at load (`audit/common.py`).

## Not done / needs your decision

- ~~Sealed-window label hand-check~~: done with the user's approval (see above).
- **Pooled statistics can't be re-audited.** S1 pooled is corrected only through the hand-checked labels. S2 full-play search, the S4 clustered SEs, and the spec curve are dev-only, because computing them on 2024–25 would be a new sealed-window analysis.
- **Sliding-QB hits** stay unidentifiable: a slide with no flag looks like any scramble.
