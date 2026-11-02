# Selection rule for the revised exposure definition (written FIRST)

**Written 2026-11-02 17:32 EET. This is before any validity, coverage or frequency metric was computed for any candidate.**

What had been run before this file was written:
- `e0_textscan.py`, which counts `desc` text patterns on DEV games: no candidate flags, no players, no outcomes;
- a schema look at `player_plays` (column names, position codes, injury-mention counts).

I had also read `analysis/RESULTS_DEV.md`, as the brief instructed. That disclosure is repeated in PROPOSAL.md.

**Nothing in this folder ever uses the removal outcome, a win-probability/score band, or any A4/A5/A6 quantity.**

## 1. Yardsticks (all on DEV games, 2016–2023)

- **Y1, injury-play sensitivity (main).**
  - **Unit:** a player-play where pbp `desc` names the player as injured on that play (`inj_mention` OR `inj_mention_jersey` in `player_plays`; "X was injured during the play" sits in the same play's `desc`, see e0).
  - **Scope:** non-QB, scrimmage play (not special teams), with the player on his group's natural side: SKILL and OL on offense, FRONT and DB on defense. The group comes from the roster position.
  - **Y1** = the share of these plays on which the candidate flags that player. Only the play itself counts.
- **Y2, flagged share (specificity proxy).**
  - **Scope:** all side plays (non-ST, `side == part_side`) of DEV **regular** player-games of the group, of any injury status. Eligibility and regulars follow PRESPEC §2.
  - **Y2** = the share of those plays that are flagged.
- **Y3, concussion-relevant sensitivity.** Y1 restricted to injury plays in diagnosed player-games, i.e. a HEAD episode the next week, strict W−1, eligible per PRESPEC §2, regulars or not.
- **Y4, head-mention sensitivity.** Y1 restricted to injury plays whose `desc` also mentions `concussion|head|neck`. Reported only, since n is expected to be small.
- **Coverage.**
  - **C1:** flagged plays per DEV diagnosed regular player-game, with the projected total for DEV diagnosed regulars and its split by quarter.
  - **C2:** flagged plays per DEV regular player-game (all regulars).
- **Lift** = Y1 / Y2. **Youden J** = Y1 − Y2. Injury plays are rare, so Y2 approximates the false-positive rate.

## 2. Candidate list (fixed now; any candidate added later is marked POST-HOC and cannot be primary)

**Offense ball-handler family (SKILL; offense rows).** The carrier is the rusher, or the receiver on a completed pass.

| Code | Definition |
|---|---|
| O_VP | Old V_P offense rule (PRESPEC §3) |
| O_INVOLVED | Rusher, or targeted receiver (complete or not) |
| O_CARRY_TKL | Carrier and an opponent tackle credited (= V_B) |
| O_CARRY_CONTACT | Carrier and (tackle credited, or `desc` "pushed ob", or forced fumble) |
| O_STUFF | Carrier tackled for ≤ 0 yards |
| O_MULTI | Carrier with ≥ 2 distinct defenders credited (solo, assist or tackle-with-assist ids) |
| O_LONG10 | Carrier tackled after a gain ≥ 10 yards (not TD, not out of bounds) |
| O_LONG20 | The same with ≥ 20 yards |
| O_FF | He fumbled and a defender is credited with a forced fumble |
| O_PD | Targeted, incomplete, and a defender credited with a pass defensed |
| O_OPPPF | Carrier or target, and an opponent personal foul on the play (PF regex of PRESPEC §3) |
| O_HIT | O_CARRY_TKL ∪ O_PD ∪ O_FF ∪ O_OPPPF ("any recorded contact on the ball handler/target") |
| O_HARD | O_MULTI ∪ O_STUFF ∪ O_LONG10 ∪ O_PD ∪ O_FF ∪ O_OPPPF ("high-force subset") |

**Defender family (FRONT, DB; defense rows).**

| Code | Definition |
|---|---|
| D_VP | Old V_P defense rule |
| D_SOLO | Solo tackle |
| D_AST | Assist or tackle-with-assist |
| D_TKL | Any tackle (= V_B) |
| D_SACK | Sack |
| D_QBHIT | QB hit |
| D_TFL | Tackle for loss |
| D_FF | Forced fumble |
| D_OWNPF | His own personal foul |
| D_PD | Pass defensed |
| D_INT | Interception |
| D_TKL_LONG | Tackle after an offensive gain ≥ 10 yards |
| D_TKL_MULTI | Tackle on a play with ≥ 2 credited defenders |
| D_TKL_RUN | Tackle on a run play |
| D_TKL_VP | D_TKL ∪ D_VP |
| D_INVOLVED | D_TKL ∪ D_VP ∪ D_PD ∪ D_INT ("any recorded defensive event") |
| D_OPPPF_FIELD | On the field when the offense commits a personal foul (play-level) |

**Offensive line family (OL; offense rows). All are play-level proxies; none is individual.**

| Code | Definition |
|---|---|
| L_SACKHIT | On the field when his QB was sacked or hit (old proxy) |
| L_STUFF | On the field for a run of ≤ 0 yards |
| L_SACKHIT_STUFF | Union of the two above |
| L_RUN | On the field for any run |
| L_OWNPF | His own personal foul |
| L_OPPPF_FIELD | On the field when the defense commits a personal foul |
| L_INVOLVED | Any own pbp credit: tackle (on turnovers), own PF, fumble recovery, rusher or receiver |

**Special teams.** These are reported separately and do not enter the side-of-ball selection below.

| Code | Definition |
|---|---|
| ST_RET_TKL | Kick or punt returner with a tackle credited |
| ST_COV_TKL | Credited with a solo or assist tackle on an ST play |
| ST_INVOLVED | Returner, tackler, or own PF on an ST play |

**Text family.**

| Code | Definition |
|---|---|
| T_PUSHED_OB | Carrier and "pushed ob" in `desc` |
| T_HEADWORD | `desc` contains `head|helmet|neck|concussion`. CIRCULAR, ineligible |
| T_INJNOTE | Named injured on this play. CIRCULAR by construction (Y1 = 1), ineligible, described not ranked |

## 3. The rule (applied mechanically per group G ∈ {SKILL, FRONT, DB, OL})

**Eligibility** (a candidate must pass all of these):
- **E1, non-circular.** The flag uses no injury word, injury report or injury mention.
- **E2, available identically for 2016–2023** from pbp plus participation (no FTN).
- **E3, specificity.** Y2 ≤ 0.25.
- **E4, earned "violent".** Lift ≥ 2.0, so flagged plays are at least twice as likely as an average side play to be injury plays.
- **E5, adequate yardstick.** At least 50 injury plays for G.

**PRIMARY.** The eligible candidate with the highest Youden J = Y1 − Y2.
- **Ties** (J within 0.010): take the smaller Y2. If still tied, the smaller code in alphabetical order.

**SECONDARY 1 ("narrow").** The eligible candidate, other than the primary, with the highest J among those with Y2 ≤ 0.10.

**SECONDARY 2.** The old V_P (O_VP / D_VP), kept fixed for continuity whatever its rank. For OL, no V_P exists.

**OL.** OL gets a violent/quiet contrast only if some L_* candidate passes E1–E5. Otherwise OL enters A5 (and A6b) only, as now.

**Y3 and Y4** are reported for every candidate but are **not** used for selection, because their n is small. If the primary's Y3 is more than 0.15 below the best eligible Y3 in its group, PROPOSAL.md must say so explicitly. The rule does not change.

**Neither the removal outcome nor bands play any part in this rule.**

---

## Amendment v1.1 (written 2026-11-02 17:39 EET, AFTER the ranking in `out/e2_select.txt` was seen)

**The gap.** Applied as written, the rule picked **L_OWNPF** as the OL primary. L_OWNPF flags 1 of 765 OL injury plays (Y1 = 0.001) and 2 plays across all 80 DEV diagnosed OL regulars. It passed E4 (lift ≥ 2) only because its flagged share is almost zero. E1–E5 contain no floor on sensitivity or coverage, so the rule can return a definition that is "eligible" but useless. The OL clause of §3 ("only if some L_* candidate passes") was meant to screen exactly this out.

**The added criterion:**
- **E6.** Y1 ≥ 0.10, and at least 30 flagged plays in DEV diagnosed regular player-games of the group.

**Effect, checked mechanically by `e2_select.py`, which reports both versions:**
- E6 only removes candidates. It removes none of the SKILL, FRONT or DB primaries or SECONDARY-1 picks, so their selections are unchanged.
- **OL becomes NONE.** OL keeps no violent/quiet contrast and enters A5/A6b only, which is what the PRESPEC already does.

Version 1.1 governs PROPOSAL.md. The as-written result is reported alongside it.
