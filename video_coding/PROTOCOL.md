# Blinded video coding of visible concussion signs: protocol (small version)

*Written 2026-11-02, before any video was watched or coded. Repo HEAD when the kit was built: `b7735d4` (branch `cfb-extension`). NFL 2009–2023 only; no 2024–25 game is in the kit or may be added. This protocol, the blank `coding_sheet.csv`, and the SHA-256 of the answer key are committed together before coding begins. Everything in §8 (analysis) is fixed now and may not be changed after the key is opened, except as a logged deviation.*

## 1. Purpose

The paper shows that concussed NFL quarterbacks play worse after a violent hit, and that about 1 in 5 finish the game in which they were concussed without being recognized. Two questions are open because nobody knows *when* most of these injuries happened:

1. **Where is the injury moment?** For 8 of the 17 development-window QBs who finished their concussion game, public reporting gives only a quarter, two candidate hits, or nothing at all (`explore_injuryplay/RESULTS.md`, tiers B and C). Visible signs on the broadcast might locate the moment.
2. **Were signs visible when no one acted?** If a QB showed consensus video signs of concussion on a play and stayed in, that is direct evidence on the spotter system, not just on the box score.

The long-run goal (§10) is to test the removal-vs-scoreboard question (S4) on real, visibly identified injury moments instead of the first sack or roughing foul. This small version is the pilot: it checks that the coding works and gives a first answer to questions 1 and 2.

To keep the coding honest, every game is coded the same way whether or not the QB was later diagnosed, and diagnosed games are mixed with matched undiagnosed games.

## 2. What is in the kit

| File | Who sees it | What |
|---|---|---|
| `PROTOCOL.md` | coder | this document |
| `coding_sheet.csv` | coder | one `GAME` row per game, then one `PLAY` row per play to code, sorted by game code and game time; blank coding columns |
| `coding_sheet.xlsx` | coder | same content as the CSV, with dropdowns (Y / N / Can't see; 1–3) and colour-coded rows |
| `KEY_DO_NOT_OPEN.csv` | **nobody until §7** | which game codes are diagnosed (and of which type), the matched sets, and the reported candidate plays for tier-B games. Git-ignored until unblinding. |
| `build_kit.py` | **nobody until §7** | the deterministic build script (git-ignored; it re-creates the key) |
| `make_xlsx.py` | anyone | converts the CSV to the XLSX; reads only the CSV |

**Hashes recorded before coding (SHA-256):**

| File | SHA-256 |
|---|---|
| `KEY_DO_NOT_OPEN.csv` | `e2a5f95ee382725a3fd5ed1f34e396f29fec27c6923ab2d587c6ce239c741fc3` |
| `build_kit.py` | `e5b6535e5d18cf1a8955ee12cc1bddaff54f79ef4b4701c3dc81694534a52df6` |
| `coding_sheet.csv` (blank) | `bb06cccac156a371f2e322a2d10dfa27b05b87e533ebac15d7f91723000487ff` |

Verify with `shasum -a 256 video_coding/KEY_DO_NOT_OPEN.csv`. If the key's hash does not match at unblinding, the result is reported as compromised.

**Size:** 36 games (12 diagnosed, 24 undiagnosed controls), 377 plays, seasons 2010–2023. Games are in 4 blocks of 9 (V01–V09, V10–V18, V19–V27, V28–V36). Every block holds the same mix: 2 primary targets, 1 calibration game, and 6 controls. Any whole number of finished blocks is therefore a balanced subset if time runs out.

## 3. How the games were chosen

All selection is deterministic (`build_kit.py`, seed `20261102`, NumPy `default_rng`). No outcome (EPA, score, removal) was used.

**Diagnosed games (12).** Diagnosed = the pre-registered strict label (QB on a concussion report starting the following week; `tables/conc_episodes.parquet`), dev window only.
- **8 primary targets:** the 8 tier-B/C finished-game concussions in `explore_injuryplay/out/evidence.csv`, where reporting gives a quarter or two candidate hits (B) or no timing (C). All 8 are audited "finished" (`audit/out/manual_audit_dev.csv`, `exited_v2 = 0`).
- **4 positive-control (calibration) games:** diagnosed QBs who **left** the game, where the injury moment is roughly the exit. Eligible: `exited_v2 = 1`, injury reported in-game, injury play described in the audit, at least 3 contact plays before the exit. Excluded: the audit's messy/partial exits (sent back in after a hit, or left partly for another injury), the possible false-positive label (Ridder 2023), and the one game with two diagnosed QBs. One game was drawn at random from each era stratum: 2009–12, 2013–16, 2017–20, 2021–23.
- **Tier-A cases were not included.** These are the 9 finishers whose injury play is already named in reporting, most of them famous. They add little to localization and would weaken blinding.

**Controls (24; 2 per diagnosed game).** Undiagnosed QB-games where the QB **started and finished**. Finished means fewer than 2 QB-identified team snaps by another QB after his last snap, plus on-field participation data for 2016+. Further rules:
- Regular season only.
- Not in any game that holds a diagnosed QB-game.
- The QB has no concussion or head listing on the injury report, and no concussion episode, within ±3 weeks.
- At least 10 dropbacks.
- Matching: season within ±2 years of the diagnosed game, same starter status (all 12 diagnosed QBs started), and similar exposure, meaning the number of contact plays as defined in §4 (counted up to the exit for calibration games). The tolerance is |difference| ≤ max(2, 20%); it was widened in steps (×1.5, ×2, ×3) only if fewer than 2 candidates remained. It was widened for 6 of the 24 controls.
- Two controls were drawn at random from the eligible pool, without replacement. No control QB appears twice, and no game appears twice.

**Order.** Each block holds 3 matched sets (one diagnosed game plus its 2 controls), and games are shuffled within the block. Game codes `V01`–`V36` follow the shuffled order.

## 4. Which plays are listed

Every play in the game on which the named QB was (or plausibly was) contacted, taken from the raw nflverse play-by-play (`data_raw/nflverse/pbp_YYYY.parquet`). No-play penalty rows are included, because two of the reported injury plays (Keenum 2015 and Garoppolo 2023) were sacks wiped out by a penalty. A play is listed if any of these hold for the named QB:

- a sack, including a sack nullified by a penalty (`sacked` in the text);
- a QB hit on a pass (`qb_hit`, or a bracketed `[defender]` on his pass, including no-play rows);
- a scramble;
- a designed QB run, labelled "QB sneak" when it goes up the middle with 2 or fewer yards to go;
- a defensive Roughing the Passer, Unnecessary Roughness, Personal Foul, Lowering the Head, Face Mask, Horse Collar, or Unsportsmanlike Conduct foul on his play;
- a fumble by the QB (strip, aborted snap);
- an interception or lost fumble on which he is listed as a tackler on the return;
- **plus his final non-kneel snap of the game**, even with no contact listed (labelled "final QB snap (no contact listed)"). This catches unflagged hits on a last play (Rodgers 2010), and for calibration games it is the exit play.

Kneels and spikes are never listed. Check: the rule lists all 9 tier-A reported injury plays (9/9), and every tier-B candidate play falls inside the kit's lists. The rule is deliberately broad, so expect many plays with no sign at all.

**Play text.** `description` is the nflverse text, verbatim, with one edit: sentences of the form "X was injured during the play." are deleted, for any player. They flag a play to the coder and are not needed to find it. `play_category` gives the reasons the play was listed.

## 5. Blinding: what it does and does not do

**Game-level blinding is partial, and for this coder it is weak.** The sheet must show the date, teams, and QB so the game can be found. The 8 primary targets are exactly the tier-B/C games listed in `explore_injuryplay/RESULTS.md`, and every diagnosed game is listed in `audit/out/manual_audit_dev.csv`. The author has seen both files, so he may recognize a target game. Calibration games also reveal themselves: the QB leaves, and the play list ends mid-game.

**What blinding remains, and why the coding is still useful:**
1. **Play level (the main protection).** For tier-B/C games no source pins the injury to one play. The coder does not know which play, if any, was the injury, and every contact play is coded with the same checklist. Localization (question 1) depends only on this.
2. **Mixing in controls.** Two thirds of the games are undiagnosed QBs with similar hit exposure. The coder codes them identically and cannot treat "diagnosed" games as special without coding everything carefully.
3. **Pre-registration.** Definitions, decision rules, and analysis are fixed here, and the key's hash is committed, before any coding.

**Rules for the coder:**
- Do not open `KEY_DO_NOT_OPEN.csv`, `build_kit.py`, `explore_injuryplay/`, `audit/out/manual_audit_dev.csv`, or `audit/news/` until coding is finished.
- Do not look up news about a game before or while coding it.
- Code games in V-order and finish a game before starting the next.
- Do not go back and change a finished game's codes. If you must, add a dated note in `note` / `g_note` and keep the original value in the note.
- If you recognize a game, write "recognized" in `g_note` before coding its plays. The analysis reports recognized games separately (§8).

**Optional second coder (recommended).** A second person codes **block 2 (V10–V18; 9 games, 77 plays, about 4 hours)** independently, without this repo, the news, or the first coder's sheet. Ideally this is someone who does not follow the NFL closely. The second coder gives (a) inter-rater reliability and (b) a check that is blind at the game level. If a naive second coder can do all 36 games, their coding becomes the primary data for the target-vs-control comparison (§8 B) and the author's coding the secondary data.

## 6. Coding instructions

### 6.1 Finding a play

1. Open the game (e.g. NFL+ Premium full-game replay; the condensed replay works for most plays but cuts the aftermath). Pre-2012 archive coverage varies, so check that each game is available before starting a block.
2. Go to the quarter in `quarter` (OT = overtime) and scrub to the scorebug clock in `game_clock`. This is the clock at the snap, so the play starts at that time on the scorebug. Use `down`/`ydstogo`/`yardline` and the `description` (passer, defenders) to confirm. No-play rows show the clock of the down that was replayed.
3. Watch the play at normal speed, then every replay the broadcast shows, then the aftermath until the next snap, or at least 20 seconds after the whistle if the broadcast stays on the QB. You may rewind up to 3 times per play, and use slow motion if the player allows it.
4. Code only the **named QB** (`qb_name`, jersey `qb_jersey`, team `qb_team`).
5. If the play is not in the footage, set `visible_on_broadcast_angle = N`, every sign and mechanism to `Can't see`, and write `not in footage` in `note`.

### 6.2 Per-play checklist

Code each item **Y / N / Can't see**. **Y** = clearly seen. **N** = the QB was in view at the relevant moment and the sign was absent. **Can't see** = the QB was not in view (camera on the receiver, replay cut away, crowd shot) or the view was blocked.

Signs follow the international consensus definitions of video signs of concussion in professional sports (Davis GA, Makdissi M, Bloomfield P, et al., *Br J Sports Med* 2019;53:1264–1267; definitions paraphrased from memory, **verify wording against the paper before submission**), plus two signs used by the NFL's booth spotters.

| Column | Sign | Definition (Y if…) |
|---|---|---|
| `sign_lying_motionless` | Lying motionless | QB lies on the field **without purposeful movement for more than 2 seconds** after contact (no attempt to get up, roll, or move his limbs). Not Y if he stays down while clearly moving or reacting, e.g. holding a limb. *(Davis consensus sign.)* |
| `sign_motor_incoordination` | Motor incoordination / ataxia | Unsteady on his feet after contact: stumbles, staggers, loses balance, falls back down, needs help to stay up, wobbly or laboured attempt to stand, or uncoordinated arm/hand movements. *(Davis consensus sign; "ataxia" is an NFL no-go sign from 2022.)* |
| `sign_slow_to_get_up` | Slow to get up | Clearly slower to rise than normal for that play (more than about 5 seconds, or stays kneeling or sitting), **without** the incoordination above. *(Used in NFL spotter checklists; not one of the core Davis signs as I recall, **uncertain**. Treated as secondary, see §8.)* |
| `sign_clutching_head` | Clutching head / helmet | Puts one or both hands to his head or helmet (holding, pressing, shaking it) after contact, not just adjusting the chinstrap or facemask. *(Spotter-list sign; whether Davis lists it as a core sign is **uncertain**.)* |
| `sign_blank_vacant_look` | Blank / vacant look | Expressionless, glassy or staring look, unresponsive to people around him, for more than a moment. Can only be Y on a clear face view (close-up or visor-clear shot); otherwise usually Can't see. *(Davis consensus sign.)* |
| `sign_seizure_or_tonic_posture` | Impact seizure / tonic posturing | **Tonic:** stiff, involuntary extension or flexion of one or more limbs right after impact, held against gravity (e.g. the "fencing response", arm raised and rigid). **Seizure:** involuntary rhythmic jerking of limbs or body shortly after impact. *(Davis consensus signs, combined into one column.)* |
| `sign_no_protective_action` | No protective action | Falls to the ground with no attempt to break the fall (arms limp or rigid, no bracing), after contact that appears to stun him. *(Davis consensus sign; added to the requested list because it is one of the core consensus signs.)* |
| `mech_head_to_ground` | Head-to-ground contact | His head or helmet visibly strikes the turf (including whiplash of the back of the helmet into the ground). *Mechanism, not a sign.* |
| `mech_helmet_to_helmet` | Helmet-to-helmet contact | A defender's helmet visibly contacts his helmet or facemask. *Mechanism, not a sign.* |
| `visible_on_broadcast_angle` | Y / N | Y if the QB's contact and the following 5+ seconds are visible in at least one broadcast angle (live or replay). |
| `confidence_1to3` | 1 / 2 / 3 | Your confidence in the **Y** codes on this play: 1 = unsure / brief / poor angle; 2 = probable; 3 = clear. If every sign is N or Can't see, give your confidence in that. |
| `video_timestamp` | text | Position in your video file where the play starts (e.g. `1:23:45`), so it can be found again. |
| `note` | text | Anything relevant: what you saw, trainers coming out, the QB checked by teammates or officials, the QB going to the sideline right after, footage problems. |

### 6.3 Per-game checklist (the blue `GAME` row)

Fill this in **after** coding that game's plays, from everything you saw while seeking through the game.

| Column | Values | Meaning |
|---|---|---|
| `g_footage_source` | Full broadcast / Condensed game / Coaches film (All-22) / Highlights only / Not found | What you watched. |
| `g_trainers_attend_qb_on_field` | Y / N / Can't see | Medical staff come onto the field to the QB at any point. |
| `g_sideline_eval_or_tent` | Y / N / Can't see | The QB is shown being evaluated on the sideline, entering the blue medical tent (used on NFL sidelines since about 2017; **verify the year**), or being taken to the locker room for evaluation. Use **Can't see** unless you watched the full broadcast; an N from a condensed replay means little. |
| `g_eval_when` | text | Quarter and clock (and video time) of any evaluation, e.g. `Q3 4:12 (1:51:20)`. |
| `g_qb_leaves_field_to_locker_room` | Y / N / Can't see | The QB walks or is helped to the locker room during the game. |
| `g_note` | text | "recognized" if you recognized the game (§5); signs seen on plays *not* on the list, with quarter and clock; anything else, including your total time for the game. |

### 6.4 General rules

- Code what is visible, not what you infer. A crushing hit with no visible sign is all N.
- Code each sign on its own. Don't fill in signs you didn't see because of others you did.
- Signs must follow the listed play (before the next snap). Signs seen at other times go in `g_note` (off-list observations).
- Pace: take a break at least every block. Coding quality drops after about 2 hours.

## 7. After coding: unblinding

1. Finish all 36 games, or stop at a block boundary and record which blocks were done. Save the coded sheet as `video_coding/coding_sheet_coded.csv` (export from the XLSX if you used it).
2. **Commit the coded sheet** with message "Coded video sheet (before unblinding)". If there is a second coder, commit their sheet too.
3. Write the analysis script (`video_coding/analyze.py`) and run it once on a **dummy key** (shuffled labels) to check the plumbing. Commit it.
4. Verify the key: `shasum -a 256 video_coding/KEY_DO_NOT_OPEN.csv` must equal `e2a5f95e…41fc3` (§2).
5. Remove `KEY_DO_NOT_OPEN.csv` and `build_kit.py` from `video_coding/.gitignore`, commit both ("Unblind: video-coding key"), then run `analyze.py` once on the real key and commit its output verbatim.
6. Any later change to coding or analysis is a logged deviation with a reason.

## 8. Analysis plan (fixed now)

**Definitions.**
- **Sign-positive play (SP):** a listed play with at least one *core sign* coded Y and `confidence_1to3 ≥ 2`. Core signs: lying motionless, motor incoordination, clutching head, blank/vacant look, seizure/tonic posture, no protective action.
- **Strict SP:** the same, but counting only lying motionless, motor incoordination, seizure/tonic posture, or no protective action (the signs closest to the NFL's "no-go" list).
- "Slow to get up" alone never makes a play SP. It is reported as a secondary sign.
- `Can't see` counts as not-Y. The share of Can't-see is reported for each group.

**A. Calibration (the 4 exited games).** Is there an SP among the last 2 listed plays before the exit? Report k/4.
- If k ≤ 1, broadcast video, this coder, or both are insensitive. Read B–D as weak evidence: a negative finding then means little.

**B. Targets vs controls (the main comparison; descriptive, n is tiny).** For the 8 targets vs their 16 matched controls:
- share of games with ≥ 1 SP (x/8 vs y/16);
- SP per contact play (game-clustered).

Test statistic: the mean over the 8 matched sets of (target's ≥1-SP indicator − mean of its 2 controls' indicators). Two-sided p-value from the exact within-set permutation (3^8 = 6,561 relabelings, each set's diagnosed label reassigned among its 3 members). Report the same for strict SP. Also report B excluding games the coder marked "recognized", and B on the second coder's data if available. **No claim of significance will be made from 8 sets.** The pre-stated reading: B is evidence about whether visible signs are present at all in unrecognized concussions, not an estimate of spotter error rates.

**C. Localization.** For each target, the first SP play is the *video-located injury moment*. Report:
- its quarter and clock, and whether it is the frozen anchor (first sack or roughing foul), later, or earlier;
- for the 4 tier-B targets, whether it matches one of the reported candidate plays (k/4; the key holds the candidate play codes);
- targets with no SP: "not locatable from video".

**D. Signs without action.** Among targets with ≥ 1 SP, the count where no evaluation was seen (`g_trainers_attend_qb_on_field` and `g_sideline_eval_or_tent` both not Y) in the game. Do the same for controls with ≥ 1 SP (a base rate for signs that do not lead to a diagnosis). Wording: "visible sign, no visible evaluation". Coverage limits apply, since condensed replays don't show sidelines.

**E. Mechanisms.** Rate of head-to-ground and helmet-to-helmet contact per listed play, targets vs controls vs calibration. Descriptive.

**F. Exploratory performance re-anchoring (not a test).** For targets with a video-located moment and at least 3 QB plays on each side, compute EPA per play before vs after it, on the all-QB-plays frame. Use the same method and comparators as `explore_injuryplay/ip2_beforeafter.py` (time-matched undiagnosed split). Labelled exploratory; it cannot replace S3.

**G. Reliability (if a second coder does block 2).** Per sign and for SP: percent agreement, Cohen's κ, and Gwet's AC1 (AC1 because signs are rare and κ is unstable at low prevalence). Also agreement on which play in a game is the first SP.

**How the results will be read (written in advance):**

| Pattern | Reading |
|---|---|
| Calibration ≥ 3/4, targets clearly above controls on SP | Visible signs were often present in concussions nobody caught. Supports the spotter-miss story. Localization from C is usable. |
| Calibration ≥ 3/4, targets ≈ controls | Signs are visible when QBs leave, but unrecognized concussions mostly showed none, or the same "signs" are common after ordinary hits. The finishers' injuries were not visibly obvious, which weakens a blame-the-spotters reading. |
| Calibration ≤ 1/4 | The method is not sensitive enough on this footage. No conclusion about targets; drop or redesign before the big version. |
| Controls often SP (e.g. ≥ 1 SP in > 1/3 of control games) | Signs as coded are not specific. Use strict SP and report this as a limit of video-sign screening. |

## 9. Time estimate (small version)

- 377 plays at about 2 minutes each (seek, watch with replays and aftermath, code) ≈ **12.5 hours**.
- 36 games at about 12 minutes of overhead each (finding the replay, scanning for sideline shots, the GAME row) ≈ **7 hours**.
- **Total ≈ 20 hours** (likely range 15–27), or about 5 hours per block.
- Optional second coder for block 2: about 4 hours.
- With the paper due 2026-12-01, the small version fits in the remaining four weeks at about 5 hours a week. If time runs short, stop at a block boundary (§2).

## 10. The big version (plan only; not before the SSAC deadline)

**Scope.** All 80 development-window diagnosed QB-games (17 finished, including the 9 tier-A cases, and 63 exited) plus 2 matched controls each = **240 games**. Controls follow the same rules. For exited targets, each control is coded only up to the same game time as the target's exit, so exposure windows match.

**Size and time.**
- About 7.6 listed plays per diagnosed game (11.9 for finishers, 6.5 up to the exit for exited games) and similar for controls: roughly **1,250–1,400 plays**.
- At 2 minutes per play plus 12 minutes per game: **about 90 hours for one coder** (range 70–110).
- A second coder on a random 20% of games: about 18 more hours.
- Tier-A cases are famous. They should go to a coder who does not follow the NFL, or be reported separately.

**What it enables (the removal analysis).**
1. **Removal after the first visible sign.** For each diagnosed QB, find the first SP play and ask whether he was removed within the next 2 team dropbacks (the S4 "miss" definition) or later in the game. Report the distribution of "time from first visible sign to removal" (plays and game minutes), and the share of diagnosed QBs who stayed in after a visible sign.
2. **Removal vs scoreboard on real injury moments.** Re-run the S4 design with the anchor set to SP plays instead of first violent hits. Compare removal probability after an SP play in DECIDED vs CLOSE games (|wp − 0.5| > 0.35 vs ≤ 0.20, the pre-registered bands), as a DiD against non-SP contact plays. Do this within diagnosed games, and in the pooled sample with undiagnosed games as a base rate. This tests whether, *given a visible sign*, staff were more willing to remove a QB when the game was decided, which is the cleanest version of the S4 claim. Expect small DECIDED cells (the dev S4 cell had 31 violent plays). It will need a new pre-registration with a power check before running, and game-clustered or permutation inference as in the audit.
3. **Spotter era comparison.** SP-without-evaluation rates before and after the main spotter and protocol changes (booth athletic-trainer spotters from about 2012, independent neurological consultants from about 2013, the 2022 ataxia rule; **verify dates**). Descriptive.
4. **Performance from the visible moment.** S3-style post-minus-pre EPA anchored at the first SP play, diagnosed vs controls anchored at their own first SP (or at a time-matched contact play if they have none).

**Order of work.** Finish the small version and its calibration check first. Go ahead with the big version only if calibration is ≥ 3/4 and the control SP rate is not so high that signs are uninformative (§8 table).
