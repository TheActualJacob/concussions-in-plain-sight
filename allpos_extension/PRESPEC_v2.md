# Pre-specification v2: all non-QB positions, revised hit exposure (NFL 2016–2023)

**Written 2026-11-02, AFTER the DEV run of v1 (`analysis/RESULTS_DEV.md`) was seen.** Author: Robert Jacob Ryan.

**Relationship to v1.**
- v1 (`PRESPEC.md`, commit `aaa2329`) and its DEV results stand. They are reported unchanged.
- v2 is identical to v1 **except** for the changes listed below.
- Where this file is silent, v1 governs: removal outcome, bands, regulars, groups, inference, labels, thresholds and interpretation map.

**Why v2 exists.**
- v1's violent-play definition (`V_P`) flagged 41 plays among 159 DEV diagnosed regulars. That left A4 inestimable (5 violent decided-game plays).
- The replacement exposure was selected **outcome-blind** in `exposure_v2/`:
  - the selection rule is in `RULE.md`, written before any metric was computed;
  - the metrics are in `exposure_v2/out/candidates.csv`, based on sensitivity to plays where pbp notes an injury, flagged share and circularity;
  - one disclosed post-ranking amendment removed a degenerate offensive-line pick.
- No removal outcome or game-state band was computed under any candidate.

**Confirmatory status.**
- v2's A4 and A4-DDD are **confirmatory on the SEALED games only**.
- Their DEV values under v2 are computed in the **same single frozen run** as SEALED (one command, code frozen at a recorded commit before execution). No v2 DEV estimate is seen before SEALED is opened.
- The author approved spending the SEALED games on this run in chat on 2026-11-02.

## Changes from v1

### 1. Label rule (§2 of v1)

**Exclusion.** A HEAD episode does not count as a diagnosis, and its player-game is dropped from both the diagnosed and the undiagnosed groups, when both of these hold:
- every concussion-matching injury-report string in the episode also matches `evaluation|protocol` (case-insensitive);
- no field equals "Concussion".

**Counts and sensitivity.**
- DEV: 4 cases, 1 of them a regular. SEALED: 0 non-QB cases.
- Sensitivity: keep these episodes as diagnosed.

### 2. Exposure (replaces v1 §3 "Violent play")

**Hit-exposed play, `V2` (primary).** The rule is chosen by the side the player actually played in that game (`part_side`). His listed group is kept only for the by-group breakdowns. The PF regex is unchanged from v1.

| Who | `V2` = 1 on a side play where he is… |
|---|---|
| **Offense (SKILL)** | the rusher, or the targeted receiver (complete or not) |
| **Defense, FRONT** | credited with a solo tackle, an assist tackle (including tackle-with-assist), a sack (including a half sack), a QB hit, a tackle for loss or a forced fumble, or penalized for his own accepted PF |
| **Defense, DB** (and any defensive player playing off his listed side) | anything in the FRONT rule, or a pass defensed, or an interception |

- **Offensive line:** no credible signal exists, so OL players have no `V2`. They enter A5 and A6b only, as in v1.
- **Special-teams plays:** not used.
- **Quiet play:** every other side play.

**Sensitivity exposures.**
- **`V2N` (narrow):**
  - SKILL: rusher or catch-maker with a defender tackle credited (= v1 `V_B`);
  - FRONT: any tackle (= v1 `V_B`);
  - DB: the FRONT rule.
- **v1 `V_P`:** exactly as in v1, kept for continuity.

**Naming.** In the paper, `V2` is called a **"hit-exposed play"**, not a "violent play". For skill players in particular it marks exposure to contact, not a confirmed hit.

### 3. Statistics (v1 §4)

- A4, A4-DDD, A5 and A6 are as in v1, with "violent" = `V2`.
- **A4 and A4-DDD are co-primary.**
- A5 stays secondary. It is not promoted, because its DEV value has already been seen.

### 4. What is reported, and the sealed checks

**Reported.**
1. **SEALED-only:** each statistic with independent, game-clustered and permutation p-values, and the directional verdict.
2. **POOLED (DEV + SEALED):** the same statistics, with all p-values.
3. **DEV-only under v2:** for completeness.

**Directional verdict (v1 §1 thresholds, unchanged).**
- *Consistent* if the SEALED estimate is above 0.
- *Inconsistent* if it is below −0.05.
- Otherwise *indeterminate*.

The **SEALED clustered p for A4-DDD is the headline confirmatory number.** The pooled estimate is reported for precision.

### 5. Sensitivities (v1 §6, revised list)

- **Added:**
  - `V2N` exposure;
  - v1 `V_P` exposure;
  - evaluation-designation episodes kept.
- **Kept from v1:** all other sensitivities, unchanged.
- **Removed:** `V_B`, which `V2N` now covers.

### 6. Interpretation additions (v1 §8)

- **FRONT caveat (stated in advance).** `V2` flags at most about 28% of front-seven injury plays, so many of FRONT's quiet plays contain unrecorded hits. Its contrast is attenuated toward 0, and a null result for FRONT is weak evidence.
- **SEALED power** is projected from counts with assumed rates (`exposure_v2/PROPOSAL.md` §5). The minimum detectable effect is about 0.17, with a range of 0.10–0.28. A sealed result that misses significance against a QB-sized effect would therefore be neither surprising nor evidence of no effect. The directional verdict is the pre-stated test.
