# Return after a visible in-game injury, by game state at the moment of injury: RESULTS (EXPLORATORY)

Run 2026-11-02, after `PLAN.md` was written (18:08:18Z); the outcome code first ran at about 18:12Z.

**Code:** `m1_build.py` (events, groups, gate; no outcome), `m2_outcomes.py` (return, time out), `m3_stats.py`
(descriptives, models) and `common.py` (verbatim `cluster_ols`, checked at run time).

**Logs and tables:** `out/m1_counts.txt`, `out/m2_outcomes.txt`, `out/m3_stats.txt` and `out/m3_*.csv`. Unit-level
files are in `out/work/` and name-bearing checks in `out/private/`; both are git-ignored.

**Data:**
- non-QB 2016–2023: the official POOLED v2 player-game cache (v2 label rule applied), `player_plays` and `team_plays`;
- QB 2009–2023: the explore_allplays all-QB-snaps frame and raw pbp.

No 2024+ file was opened. Nothing outside `explore_injmoment/` was written. Not committed. Every season here was
already analysed, so this is exploratory.

## Bottom line

- **Group sizes.** 406 players later diagnosed with a concussion (35 QBs, 371 non-QBs) had a "was injured during
  the play" note in the game and had time left to come back. For comparison, 1,994 noted players had a new non-head
  injury the next week and 4,097 had no new listing.
- **Return rates.** **39 of the 406 concussed players (9.6%) returned to the game after the noted injury**:
  - after a median of 3.2 game minutes (2 side plays) out;
  - 2 of 35 QBs and 37 of 371 non-QBs;
  - 10.5% in 2016–21 and 7.4% in 2022–23;
  - only 1 of 98 whose note said "He is Out".

  For comparison, 47% of other-injury players and 69% of minor knocks returned.
- **The key question has a clear answer in the absolute data: concussed players were not *more* likely than
  other-injured players to return in close games.**
  - Concussed players returned somewhat more often after CLOSE-state notes than after DECIDED-state notes: 11.5%
    vs 5.9%, a clock-adjusted gap of +3.7 pp (p = 0.25).
  - The gap for other injuries was three times larger: 51% vs 38%, +11.4 pp.
  - The pre-specified interaction is therefore **negative**: θ = −7.7 pp, 95% CI [−15.7, +0.3], p = 0.059.
- **The negative interaction is fragile.** It shrinks to about −4 pp (p ≈ 0.35) when notes from the last 5 minutes
  and OT are dropped or when each group gets its own clock profile.
- **Floor effect.** It is also plausibly a floor effect. Concussed return rates are near 10%, so on the ratio scale
  concussed returns are, if anything, the *most* score-sensitive (CLOSE/DECIDED 1.96, against 1.36 for other
  injuries). This is a crude, unadjusted descriptive.
- **Verdict.**
  - The hypothesised excess (θ > 0) is **not detected**, and the primary CI excludes an absolute excess larger than
    0.3 pp.
  - The reverse-direction result is **suggestive** by the plan's p-rule, but it is not robust.

## 1. Counts (before outcomes; `out/m1_counts.txt`)

**Notes found.**
- **Non-QB, 2016–2023:** 6,763 first notes (`inj_mention | inj_mention_jersey`) matched a player-game. 6,383 are
  eligible non-QB player-games. The 380 dropped are QB rows, ST-only players, excluded positions and DQ/evaluation-only
  cases.
- **QB, 2009–2023:** 384 note×QB matches, all by name. 374 passed the current-QB check, giving 366 noted QB-games.
  1 was dropped (deviation 1) and there were 0 DQs.

**Eligibility (k = 1).** The team must have at least 2 side plays after the note. 121 notes failed; 210 fail at
k = 2. wp was never missing.

**Eligible noted player-games (k = 1)**, by group and game state at the note:

| Group | CLOSE | MID | DECIDED | Total | QB | non-QB |
|---|---|---|---|---|---|---|
| Concussed (next-week concussion) | 165 | 105 | 136 | **406** | 35 | 371 |
| Other injury (new non-head episode) | 848 | 505 | 641 | 1,994 | 129 | 1,865 |
| Minor knock (no new episode) | 1,550 | 1,032 | 1,515 | 4,097 | 166 | 3,931 |
| Head-other (head/neck listing, no conc.; descriptive only) | 50 | 38 | 42 | 130 | 17 | 113 |

**By era:**
- Concussed: 4 (2009–10), 4 (2011–12), 5 (2013–15), 285 (2016–21), 108 (2022–23). QB notes before 2016 are rare.
- Concussed by position group: DB 146, SKILL 129, FRONT 56, OL 40, QB 35.

**Power gate (PLAN §6: smaller concussed cell ≥ 40).**

| Sample | Result |
|---|---|
| POOLED | 165 / 136 → **PASS** |
| NON-QB | 154 / 124 → PASS |
| QB only | 11 / 12 → fail (descriptive only) |
| S1 (k = 2) | PASS |
| S2 (no Q4 < 5:00 / OT) | PASS |
| S3 (head wording) | 9 / 3 → **fail** |

Head/concussion wording was found for only 19 of 406 concussed notes, 6 of 1,994 other-injury notes and 25 of 4,097
minor-knock notes.

## 2. Return rates (k = 1)

| Group | Returned | CLOSE | MID | DECIDED | k = 2 | Minutes out, returners: median [IQR] | Side plays out, median |
|---|---|---|---|---|---|---|---|
| **Concussed** | **39/406 (9.6%)** | 19/165 (11.5%) | 12/105 (11.4%) | 8/136 (5.9%) | 39/399 (9.8%) | 3.2 [1.5–5.4] | 2 |
| Other injury | 939/1,994 (47.1%) | 436/848 (51.4%) | 260/505 (51.5%) | 243/641 (37.9%) | 47.0% | 4.0 [1.7–7.2] | 3 |
| Minor knock | 2,838/4,097 (69.3%) | 1,076/1,550 (69.4%) | 782/1,032 (75.8%) | 980/1,515 (64.7%) | 69.5% | 2.8 [1.3–5.7] | 2 |
| Head-other | 57/130 (43.8%) | 22/50 (44.0%) | 20/38 (52.6%) | 15/42 (35.7%) | 46.0% | 3.3 [2.2–8.7] | 3 |

Non-returners in all groups had a median of 21–28 game minutes left at the note, so most had time to return.

### Concussed players who returned after a noted injury

| Subset | Returned |
|---|---|
| All (pooled) | **39/406 (9.6%)** |
| QB | 2/35 (5.7%) |
| Non-QB | 37/371 (10.0%) |
| 2009–10 (QB only) | 0/4 |
| 2011–12 (QB only; ATC spotters) | 0/4 |
| 2013–15 (QB only; UNCs) | 1/5 |
| 2016–21 | 30/285 (10.5%): QB 1/15, non-QB 29/270 |
| 2022–23 (post-Tua amendment) | 8/108 (7.4%): QB 0/7, non-QB 8/101 |
| Note said "He is Out" | 1/98 (1.0%) |
| Note said "return is Questionable" | 7/62 (11.3%) |
| Note had no status text | 29/225 (12.9%) |
| Head/concussion wording anywhere for him in the game | 0/19 |
| Excluding notes in Q4 < 5:00 and OT | 36/369 (9.8%) |
| Non-QB regular starters (prior-4 share ≥ 0.80) | 19/144 (13.2%) |

More about the 39 concussed returners:
- **Position:** DB 20 (of 146 noted), FRONT 9/56, SKILL 7/129, QB 2/35, OL 1/40.
- **Quarter of the note:** 10 Q1, 10 Q2, 11 Q3, 8 Q4.
- **Time out:** median 3.2 game minutes, which is consistent with a sideline check rather than a locker-room evaluation.

**Era, other groups:**
- Other-injury return: 31% (2009–10, n = 16), 50%, 46%, 47% (2016–21), 49% (2022–23).
- Minor knock: 54–71%.
- The status text in the note is missing more often in later years (none: 33–38% before 2016, 60% in 2016–21, 73% in
  2022–23).

**QB cross-check:** frame-based and participation-based return agreed in **194/194** noted QB-games, 2016–2023.

**Diagnostic:** in 409 of 6,627 eligible notes (6.2%), the player was recorded on the forced-absence play itself.
These plays are ignored by rule.

## 3. Main estimate (PLAN §7)

**Model:** LPM `return ~ CONC + OTHER + DEC + CONC×DEC + OTHER×DEC + 5-min clock-bin FE (+OT) + position-group FE`.
- Sample: CLOSE and DECIDED notes only.
- Standard errors: CR1, clustered by game.
- θ = (CLOSE − DECIDED) × (Concussed − Other injury); θ > 0 is the hypothesised score-dependent return.

| Sample | n (games) | **θ** [95% CI] | p | Concussed gap C−D | Other gap C−D | Minor gap C−D | θ vs minor knock | Raw DiD |
|---|---|---|---|---|---|---|---|---|
| **POOLED (primary)** | 4,855 (1,971) | **−0.077 [−0.157, +0.003]** | **0.059** | +0.037 (p 0.25) | +0.114 (p < 0.001) | +0.031 (p 0.10) | +0.006 (p 0.87) | −0.079 |
| NON-QB | 4,604 (1,845) | −0.083 [−0.168, +0.001] | 0.054 | +0.037 (p 0.28) | +0.121 (p < 0.001) | +0.023 (p 0.23) | +0.015 (p 0.71) | −0.090 |

**Cell rates, POOLED (CLOSE / DECIDED):**
- concussed 11.5% / 5.9%;
- other 51.4% / 37.9%;
- minor 69.4% / 64.7%.

**Timing.** Concussed notes in CLOSE states came at 23.5 game minutes on average, and in DECIDED states at 42.7.
Return falls with game time in every group (`out/m3_desc_clock.csv`), which is why the clock FE matter.

**Added, descriptive only (deviation 3):** the crude CLOSE/DECIDED ratio of return rates.

| Group | Ratio |
|---|---|
| Concussed | 1.96 |
| Other injury | 1.36 |
| Minor knock | 1.07 |

Excluding late and OT notes, the ratios are 2.28, 1.29 and 1.03. On the ratio scale the concussed group looks the
*most* score-sensitive. The absolute-scale interaction is negative because concussed rates are near the floor. With
8 DECIDED and 19 CLOSE concussed returners, neither scale is precise.

**Secondary (minutes out among returners):** not estimated. The gate fails because there are only 8 concussed
returners in DECIDED states. Medians among returners by band are in `out/m3_desc_minout.csv`; for concussed
returners they are CLOSE 3.4 and DECIDED 2.1 minutes, with very small n.

**QB-only (descriptive; gate failed):**
- concussed QBs returned 1/11 (CLOSE), 1/12 (MID), 0/12 (DECIDED);
- other-injury QBs 45% / 46% / 42%;
- minor-knock QBs 74% / 63% / 51%.

## 4. Sensitivities (θ, CR1 by game)

| Spec | POOLED θ [95% CI], p | NON-QB θ [95% CI], p |
|---|---|---|
| Primary (k = 1) | −0.077 [−0.157, +0.003], 0.059 | −0.083 [−0.168, +0.001], 0.054 |
| **S1** forced absence k = 2 | −0.077 [−0.158, +0.003], 0.060 | −0.086 [−0.170, −0.001], 0.048 |
| **S2** excluding Q4 < 5:00 and OT notes | −0.040 [−0.123, +0.044], 0.35 | −0.044 [−0.132, +0.044], 0.33 |
| **S3** concussed with head/concussion wording only | uninformative (gate: 9 CLOSE / 3 DECIDED) | uninformative (8 / 2) |
| S4 (added) group-specific clock-bin FE | −0.043 [−0.136, +0.050], 0.36 | −0.058 [−0.155, +0.039], 0.24 |
| S5 (added) + era FE | −0.075 [−0.155, +0.006], 0.069 | −0.081 [−0.166, +0.004], 0.061 |

In S2 the concussed CLOSE − DECIDED gap rises to +6.4 pp (p 0.06), while the other-injury gap stays near +10 pp.
Every specification has a negative point estimate. None has an upper CI bound above +5 pp.

## 5. Verdict (PLAN §8)

**Primary θ, POOLED: −7.7 pp, p = 0.059.**

- **Rule label: "Suggestive", in the reverse direction (θ < 0).** On the absolute scale, a concussed player's chance of
  returning after a noted injury depended *less* on the score than an other-injured player's.
- **Key question** (are concussed players more likely to return in close vs decided games, beyond other injuries?):
  **Not detected.** The point estimate has the wrong sign in every specification. The primary 95% CI excludes any
  positive excess larger than 0.3 pp. Under S2 or S4 it excludes an excess larger than about 5 pp.
- **Robustness.** The reverse-direction finding does not survive S2 or S4. It is plausibly a floor effect of the
  absolute scale, since the crude ratio scale points the other way. It should not be read as evidence that the
  protocol makes concussion management less score-dependent than ordinary injury management.
- **Most robust facts.**
  - After a visible, noted injury, concussed players almost never come back: 9.6%, against 47% after other injuries.
  - The 39 who did came back fast: median 3 minutes.
  - About as many returned in 2022–23 (7.4%) as in 2016–21 (10.5%).

**Caveats (stated in the plan):**
1. **Selected subset.** Noted injuries are a visible minority of concussions.
2. **Some returns may be appropriate.** A player can be evaluated and cleared, with symptoms emerging later.
3. **Later hits.** The diagnosis may follow a later hit in the same game.

Also:
- Before 2016, only 13 noted concussed QBs exist, so the era comparison is effectively 2016–21 vs 2022–23.
- Return is measured from participation, or from identifiable QB snaps for QBs. One of the 98 "He is Out"
  concussed players appears to return, which bounds the scale of misclassification.

## 6. Deviations from PLAN.md

1. **One QB-game excluded.** It had an `injury_episodes` HEAD key (anyfield) but no frozen QB `diag`, because the
   episode was not listed at QB. Under the plan it would have fallen into OTHER/MINOR, against the HEAD-first
   precedence. It is labelled `HEAD_NOTFROZEN` and dropped from every group (`m1_build.py`).
2. **No `m4_report.py`.** All tables come from `m3_stats.py` (`out/m3_stats.txt`, `out/m3_*.csv`), and this file
   was written from them.
3. **Added descriptives:**
   - the crude CLOSE/DECIDED return-rate ratio by group;
   - concussed return among non-QB regular starters;
   - return by clock bin;
   - mean note clock by group × band.

   None feeds the verdict.
4. **Gate applied to the minutes-out model.** The plan's gate was written for the return interaction. It was also
   applied to the secondary minutes-out model, which failed (8 concussed DECIDED returners) and was not estimated.
5. **Implementation detail (planned behaviour, stated for clarity).** Elapsed time uses quarter seconds remaining,
   so OT is treated as 900 s from its start. This affects at most a few minutes-out values that span Q4 → OT, and it
   does not affect bins.

Nothing else deviated:
- **Labels:** the v2 label rule (5 evaluation-only player-games removed) and the frozen QB labels. 0 of 23 noted
  concussed QBs in 2016–2023 were evaluation-only.
- **Settings:** the regexes, k, bands, bins, model, clustering and gate.
- **Sensitivities:** S1 to S5 as planned.
