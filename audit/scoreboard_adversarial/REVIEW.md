# Referee report: "Concussions in Plain Sight", the scoreboard (S4) result

*Adversarial review, 2026-11-04. Scope: the claim that, among later-diagnosed NFL quarterbacks, a violent hit was more likely to be followed by removal when the game was decided than when it was close (S4). Every new number below was computed on NFL 2009–2023 only (`season.max() <= 2023` asserted on every load). The one statement about the sealed seasons is reconstructed from the committed output `prereg/OUTPUT_sealed_run.txt`, which the pre-registration permits; no 2024–25 data were opened. Code correctness and number tracing are left to the separate methods audit. The paper was being edited while I reviewed it, so I cite sections and quote text rather than line numbers.*

## Recommendation: major revision

**Summary.** The finishing/unrecognized finding and the impaired-play finding are well audited and worth presenting at SSAC. The scoreboard result is not ready to lead the abstract. Its raw contrast is real (7 of 31 violent decided-state dropbacks were followed by removal, against 5 of 81 in close states; Fisher p = 0.019), but its significance appears under only one construction. Defining "hit" as any recorded hit gives +5.8 points, defining removal at the drive level gives +5.7 to +11.2, and counting every QB snap gives +13.1; none of these is significant. The pre-registered pooled p-value is development-dominated, the sealed check could not have discriminated, and the protocol interpretation goes beyond what a difference-in-differences of this kind can show. Report S4 as a secondary, exploratory observation with its full multiverse and its case series, and the paper becomes publishable. In its current framing it would draw a reject.

No objection is fatal to the paper. Taken together, the Serious objections are fatal to S4 *as a headline finding*.

---

## Objections

### SERIOUS 1. The abstract's "pre-registered, p = 0.036" is not a confirmatory test, and the sealed check could not have failed in any informative way

**Objection.** The abstract and Section 3.1 open with "+15.6 points … (pre-registered, p = 0.036)". A reader will take that as a confirmatory test. It is not one.
- The specification was chosen on 2009–2023, which supplies 80 of the 90 games and 31 of the 36 violent decided-state snaps in the pooled estimate.
- Both the S4 construct and its attribution rule were selected on those data on the same day the pre-registration was written:
  - `results.tsv` and `NOTES.md` show that the raw contrast (E2, +11.3) was replaced by the DiD (E2b), which gave +10.8 under week-W/W−1 attribution (leg 1).
  - Three attribution rules were then compared (E7), and the strict W−1 rule moved E2b to +15.5. The pre-registration (`10e6d66`) was committed the same day.
- The choice of strict attribution is defensible on report mechanics. But it was made after seeing that it helped, and `NOTES.md` says "Log this reasoning in the paper". It is not logged: Section 2 presents W−1 as an assumption, and the specification curve never varies attribution.

**Evidence: the sealed check is close to uninformative** (`out/sa3_sealed_check_power.txt`).
- The committed sealed output (DiD +0.1771, z 0.95, cells 101/7/19/5) is reproduced by exactly one set of counts: **1 removal among the 5 violent decided snaps**, 0 of 7 violent close, 1 of 19 quiet decided and 3 of 101 quiet close.
- I simulated the pre-registered sealed criterion at those cell sizes:
  - With no score effect (rates calibrated to the development window), P(sealed DiD > 0) = **0.50**, and P(not "inconsistent") = 0.67.
  - If the development estimate were true, P(DiD > 0) = 0.77.
  - The likelihood ratio for "passed" is therefore **1.5**.
- That one sealed removal is also what moves the pooled p from 0.054 (development, plays independent) to 0.036.

**Does the paper answer it?** Partly. Section 2 says the sealed run "can only check direction" and that headline numbers are pooled, and Section 4 says 5 snaps are "far too few". It never says that the pooled p mostly re-uses the data that chose the specification. It never discloses the attribution search for S4. It never says the directional check had a coin-flip chance of passing under the null.

**Required change.**
- Drop "pre-registered" as a modifier of the p-value in the abstract.
- Report three things separately:
  1. the development estimate (+15.5; exploratory, specification chosen on these data);
  2. the sealed result (1 removal in 5 snaps; probability of passing under the null about 0.5);
  3. the pooled estimate, labeled as development-dominated.
- Disclose in Section 4 that three attribution rules were examined on the development seasons and that the chosen one raised S4 from +10.8 to +15.5.

### SERIOUS 2. Significance belongs to one construction of "hit", "removal" and "play universe"; the 24-specification curve does not span the choices that matter

**Objection.** The specification curve (Appendix B) varies bands, a dropback-count window and the win-probability source. The choices it leaves fixed matter at least as much, and each alternative below is at least as defensible as the frozen one.

**Evidence** (`out/sa2_specs.txt`, `out/sa5_violence_definition.txt`; game-clustered p).

| Alternative construction | Estimate | p |
|---|---|---|
| Frozen S4 | +15.5 | 0.037 |
| "Violent" = any recorded hit on the dropback (sack, `qb_hit`, or defensive RTP/UR/LTH foul) | **+5.8** | 0.19 |
| Unflagged hits only vs no-hit dropbacks (removal 5/94 close, 2/41 decided) | −1.5 | 0.73 |
| Removal = QB never drops back on a later drive (per dropback) | **+5.7** | 0.48 |
| Removal at drive level, one row per QB-drive | **+11.2** | 0.26 |
| Same drive-level outcome, all QB-games Q1–3 (null check) | −0.1 | 0.77 |
| Frozen outcome, rows with a later team drive (drops final-drive substitutions) | +11.8 | 0.15 |
| Drop last 5 min of regulation and OT | +13.1 | 0.13 |
| Every QB snap in the universe (`explore_allplays`, already computed) | +13.1 | 0.10 |
| Drop the 2023 Atlanta game (cleared, held out) and the 2018 Buffalo game (reported arm injury, final 2:00) | +10.3 | 0.15 |
| …and also drop final-drive rows | +8.2 | 0.29 |
| Ratio-of-risk-ratios scale (2.61) | — | 0.15 (independent); cluster-bootstrap log-RRR CI [−0.34, +2.67] |
| Market win probability (vegas_wp; already in the paper) | +5.2 | 0.33 |

Three points about these rows:
- **Drive-level removal is the natural unit.** Sideline evaluations happen between series. A drive-level outcome is a more natural reading of "removal after a hit" than "absent from the next two dropbacks", which counts a QB who finishes the series and leaves at the change of possession as *not removed*. The drive-level outcome is null in ordinary games (Q1–3), so it is not a noisy definition.
- **Unflagged hits show nothing.** They are as often followed by removal as sacks in close games (5.3% against 6.2%) but show no decided-state bump. So the pattern lives in sacks and flagged hits, not in hits generally.
- **Two of the seven key removals are final-drive substitutions.** The 2010 CAR game (2:38 left, down 13) and the 2018 BUF game (2:00 left, down 19, reported as an arm injury) are backups finishing a lost game.

**Does the paper answer it?** No. Section 4 calls the specification-curve median (+7.1) "a conservative lower reading of the effect". A median is not a lower bound, and 11 of the 24 specifications are smaller.

**Required change.**
- Add hit definition (sack/flagged vs any recorded hit), removal unit (next-2-dropbacks vs drive-level), play universe (dropbacks vs all QB snaps) and attribution rule to the multiverse, and report the curve over all of them.
- State plainly that significance appears only under the pre-registered construction.
- Delete "conservative lower reading".

### SERIOUS 3. Injury timing: what S4 actually measures, and how little of it is a response to the injury

**Objection.** S4 is a per-violent-snap rate. Most violent snaps in diagnosed games are not the injury play. The share that *are* the injury play differs by game state. So S4 mixes how often a hit is the injury with how teams respond to the injury. The paper analyzes injury timing only for the performance result (Appendix C, Limitations: "it should dilute the performance contrast"). That analysis is irrelevant to S4, because the 17 finishers contribute only zeros to it.

**Evidence** (`out/sa1_removal_anatomy.*`, `out/sa6_*`). I located the injury play for all 43 removals in the four S4 cells, using the play-by-play between the credited dropback and the next team dropback and the news column of `audit/out/manual_audit_dev.csv`.

| S4 cell (removals) | Credited play is the injury, violent | Credited play is the injury, coded quiet | Injury on a later run/scramble | Injury earlier, removal delayed | Unknown |
|---|---|---|---|---|---|
| Close, quiet (21) | — | 5 | 7 | 9 (5 of them a violent close sack) | 0 |
| Close, violent (5) | 5 | — | — | — | 0 |
| Decided, quiet (10) | — | 3 | 6 | 1 | 0 |
| Decided, violent (7) | 6 | — | — | — | 1 (2023 ATL) |

**Finding 1: misattribution does not manufacture the gap.** This was the mechanism the brief worried about.
- All 13 injuries on runs or scrambles are credited to quiet dropbacks, never to violent ones: 7 close and 6 decided.
- Quiet denominators are large, so their net effect on the DiD is **−1.2 points**. Removing them raises S4 to +16.7.
- The violent numerators are correctly anchored: in 6 of 7 decided removals and 5 of 5 close removals, the credited violent dropback is the reported injury play or immediately adjacent to it.
- Window geometry does not help the result either. Decided-state violent rows are trailing and pass-heavy: 2.8 team plays and 162 s to the second-next dropback, against 3.9 plays and 275 s in close states, and 0.6 against 1.6 runs. Kneels are about 0. If anything this makes removal *harder* to register in decided states.

**Finding 2: about half of the per-snap gap is a denominator effect.**
- The share of violent snaps that are an identified injury play is **12% in close states (10 of 81) against 19% in decided states (6 of 31; 7 of 31 counting Atlanta)**.
- Even with identical responses to the injury, that alone roughly doubles V_D/V_C.
- Clock adjustment does not remove it, because the excess is within clock bins. That is consistent with harder sacks when trailing, or with QBs who were already impaired, but I cannot tell which.

**Finding 3: the response to the injury play itself rests on 16 plays and on a one-play difference in latency.**
- Removed within the next two dropbacks: close **5 of 10**, decided **6 of 6** (one-sided Fisher p = 0.058).
- Gone by the end of that drive: close **8 of 10**, decided **6 of 6** (p = 0.38).
- In three close games (`2010_14_GB_DET`, `2011_16_MIN_WAS`, `2019_08_WAS_MIN`), the QB played exactly one more down after a concussive sack and left at the change of possession.
- Re-crediting the 5 delayed close-state removals to their violent injury play gives +8.8 (p = 0.27).
- A crude hand tally anchored on injury plays is similar. It uses the state at the injury play, so 3 close-coded run/scramble injuries that actually fell in the MID band are excluded, and it adds the 9 tier-A finisher injury plays (never removed):
  - immediate removal 14 of 23 close (61%) against 15 of 19 decided (79%);
  - gone by drive end 17 of 23 (74%) against 16 of 19 (84%).
  - Ascertainment favours exits, so treat this tally as rough.

**Verdict on the injury-play question.** Mismeasured injury timing does not create or inflate the gap through misattributed removals; that channel biases S4 slightly down. It does threaten the result's meaning. The per-snap estimate partly reflects how often decided-state hits are the injury, and the remaining response-to-injury contrast is 6/6 against 5/10, driven by close-game QBs finishing the series.

**Required change.**
- Add an injury-play section for S4 with the anatomy table and the f × ρ decomposition: f is the share of violent snaps that are the injury play, ρ is the share of injury plays followed by removal.
- Report the drive-level ρ.
- Correct the Limitations sentence so that it does not imply injury-timing error can only dilute.

### SERIOUS 4. The interpretation outruns the design: "decided" means trailing badly, the DiD cannot separate benign caution from under-removal, and several key removals are not protocol events

**Objection.** Section 4 ("Caution or pressure") concludes: "under either reading, whether a concussed quarterback stays in after a hit depends on the score, which the protocol is meant to prevent." The introduction says the protocol "is designed to make removal a medical decision that does not depend on the score." Four problems:

1. **"Decided" is "losing badly".**
   - All 7 violent decided-state removals came with the QB's team trailing (wp < 0.15).
   - Leading-decided states contain 4 violent snaps and 0 removals.
   - CLOSE vs TRAIL alone gives +18.9 (p = 0.022); CLOSE vs LEAD gives −7.5 on 4 snaps.
   - The charitable reading ("teams can afford caution once the game is out of reach") predicts the effect when far ahead too. The data cannot test that.
2. **The DiD cannot separate over-removal in blowouts from under-removal in close games.** The protocol sets a floor: remove when signs are present. It does not forbid extra caution. Extra caution in a lost game is not something "the protocol is meant to prevent". Only under-removal in close games is a protocol concern. The case evidence for that exists, but it is a case series:
   - 4 close-game QBs stayed in or were returned after an identified injury: `2015_10_HOU_CIN` (a further series after a sack), `2022_14_BAL_PIT` (returned for a series after a sack), `2017_14_SF_HOU` (tent-cleared, returned; the league later said he should not have) and `2010_01_GB_PHI` (sideline check, returned).
   - Against these, 1 decided-game QB was sent back in after a hit (`2013_03_OAK_DEN`).
3. **"Removal" is any absence, not a protocol removal.** Of the 7 decided removals:
   - 1 was a player cleared in-game and then held out (2023 ATL);
   - 1 was reported in-game as an arm injury (2018 BUF);
   - 2 were backups taking the final drive of a blowout (2010 CAR, 2018 BUF).

   The paper keeps the Buffalo case because S4 "measures removal of concussed quarterbacks, whatever reason the team gave". That is fine for S4, but then the protocol sentence does not follow.
4. **The game state may not be exogenous.** The paper's own impaired-play result says injured QBs play worse, which pushes games toward trailing. Diagnosed QBs' trailing violent snaps come from games that were close at the QB's first violent hit 75–86% of the time, against 44% for undiagnosed QBs' trailing snaps (`out/sa4_endogenous_state.txt`). Adjusting for prior in-game EPA leaves S4 at +15.1, so I could not show a bias. The causal reading of "decided" still needs a caveat.

**Does the paper answer it?** Partly. It disclaims intent and offers the caution reading. It still concludes that score dependence violates the protocol's purpose, and the Introduction and the heading of Section 3.1 ("Removal after a hit followed the scoreboard") state the finding as established.

**Required change.**
- Say "trailing badly", not "decided".
- Replace the "protocol is meant to prevent" sentence with an explicit statement: the design cannot tell whether close-game removal is too slow or blowout removal is extra cautious.
- Present the case table: close-game stays and returns versus the one decided-game return.
- Retitle Section 3.1 (e.g., "Signs that removal after a hit tracked the scoreboard").

### SERIOUS 5. Selective reporting against an explicit completeness claim

**Objection.** The Introduction says "We also report every check that weakens our findings", and Appendix B says it "reports every check we ran on the scoreboard result". Several less favorable checks that exist in the repository are missing:
- S4 with every QB snap: +13.1, p = 0.10 (`explore_allplays/RESULTS.md`). Appendix C reports the same variation for the performance result, where it is favorable.
- The quarter-matched pair that `audit/ROBUSTNESS_RESULTS.md` told the authors to report together:
  - diagnosed Q1–3: +18.4, p = 0.12 clustered;
  - all QB-games all quarters: +0.45, p = 0.05.

  The paper reports only the Q1–3 all-games null and then says in the abstract that "no such pattern appears in ordinary games". In all quarters there is a small, significant pattern in ordinary games, and it is entirely in trailing states: +0.9 points, p = 0.001 (`sa2` A3).
- Dropping both the Atlanta and Buffalo games: +10.3, p = 0.19 (`audit/out/a12…`). The paper reports only Atlanta alone.
- The same-clock estimate's like-for-like comparison (see Moderate 1).

**Required change.**
- Add these rows to Table B1.
- Qualify "no such pattern appears in ordinary games" with "in quarters 1–3".
- Either soften the completeness claims or make them true.

---

### MODERATE 1. The timing conflict is disclosed, but the same-clock evidence is presented more favorably than it supports, and the permutation is used inconsistently

**Evidence.**
- The 5-minute stratification keeps 735 of 1,339 rows. On those rows the unadjusted S4 is **+19.8**, so the like-for-like change to +17.3 is a 13% shrinkage. The paper says "The gap did not shrink" by comparing against +15.5 on all rows.
- Stratification cannot evaluate the last 5 minutes, where there is no close violent comparator. That is where 2 of the 7 key removals sit (2010 CAR, 2018 BUF).
- The first-half "+22 points" rests on 2 removals in 7 snaps. Both are the band-edge cases (wp 0.143 and 0.150), and one is the cleared 2023 Atlanta player.
- The paper uses the time-preserving permutation to dismiss the non-QB primary test (Appendix A: "p = 0.38, suggesting timing explains much of this estimate"). For QBs, it argues the same test "absorbs part of a genuine effect".

**Which timing test is more credible?** The same-clock comparison targets the exact confound and is the better point estimate *for the clock*. The permutation is a valid but conservative randomization test. Neither addresses state-specific injury severity or endogeneity (Serious 3 and 4), and neither gives conventional significance (0.058 and 0.20). The abstract's "the gap persisted at the same game clock (+17.3, p = 0.058)" reads as confirmation of what is a non-significant, post hoc, partial-sample estimate.

**Required change.**
- Report the retained-row unadjusted value.
- Give n and the identity of the first-half events.
- Apply one rule about the permutation to both QBs and non-QBs.
- Move the same-clock number out of the abstract, or attach its caveats there.

### MODERATE 2. Specificity is weaker than the framing implies

- Lower-body games show +5.6. The concussion-minus-lower-body difference is +9.9 (p = 0.22), and concussion minus all non-head injuries is +11.8 (p = 0.12).
- Unflagged hits show no pattern at all (−1.5; Serious 2).

Section 4 says this honestly ("we cannot tell"). The Introduction's protocol framing still presumes a concussion-specific failure. **Change:** move the specificity caveat into the Introduction's scoreboard bullet.

### MODERATE 3. The non-QB null and the post hoc QB-specificity story

The extension's designated analog of S4 (test 3) was +5.2 pooled (p = 0.07), with a timing permutation p of 0.38. That is about the size of several QB alternatives above. The "quarterback is more valuable" hypothesis was formed after the non-QB null. Its one direct test (high-value starters) found nothing.

The non-QB result does not refute the QB claim, since the design is underpowered (9–21% power to detect a doubled removal hazard). It does remove external support and makes a QB-only effect a post hoc subgroup. The paper labels the hypothesis as unestablished, which is adequate. **Change:** say explicitly that the QB specificity is a post hoc subgroup explanation.

### MODERATE 4. The policy section is mostly careful; the abstract is not

- Recommendations 1 and 2 are declared independent of S4, and they rest on SCAT6 timing, World Rugby practice and the protocol text. That is fine.
- The abstract says "The results support a fixed 12-minute off-field evaluation for any player flagged". The finishers were never flagged, so a 12-minute rule would not have touched them. The impaired-play result does not bear on flagged players either. The only results about flagged players' handling are S4 (suggestive) and the non-QB 9.6% quick-return figure (exploratory).
- Recommendation 3's "let anyone check removal against the score" leans on S4.
- Recommendation 4 is well supported by the finishing result.

**Change:** in the abstract, attribute recommendations 1–2 to clinical consensus and international practice, with these data motivating rather than supporting them.

### MODERATE 5. Scale dependence and inconsistent use of scales

On the ratio scale the QB interaction is ROR 3.1 (p = 0.12) and RRR 2.6 (p = 0.15). Appendix A dismisses the non-QB result partly on the proportional scale ("concussion is not more score-dependent proportionally"). **Change:** report the QB ratio-scale interaction next to the additive one.

---

### MINOR

1. "Six of the seven were removals for an evaluated head injury" (Section 4) is ambiguous next to the Buffalo arm-injury sentence. Say which six.
2. Section 3.1, half-split: give n (first half: 7 violent decided snaps, 2 removals).
3. Abstract: the p-values mix types (0.036 pooled, plays independent; 0.058 development, game-clustered). Label them.
4. `audit/out/manual_audit_dev.csv`, game `2022_14_BAL_PIT`: the `news_injury_play_described` text (a Q3 QB run) does not match the play-by-play, where the QB left in Q1 after a sack and one more series. The exit label is unaffected, but the note should be corrected. This is for the methods auditor.
5. Appendix C says the performance estimate "barely moves under alternative … attribution rules". The rules examined there are bye-week variants. The leg-1 W/W−1 attribution gave −0.19 (p = 0.08) against −0.33. This is outside S4 scope, but it is the same undisclosed fork as Serious 1.

---

## Attacks that failed (or only partly landed)

- **Removals after run or scramble injuries credited to the preceding dropback inflate S4.** Failed. All 13 land in quiet cells (7 close, 6 decided). The net effect is −1.2 points, and removing them gives +16.7 (p = 0.025).
- **Decided states have more runs and kneels, so the removal window is longer there.** Failed. Decided-state violent rows are trailing and pass-heavy, with shorter windows (2.8 against 3.9 team plays; 162 against 275 s). Kneels are about 0.
- **The violent cells are mis-anchored.** Failed. The credited violent dropback is the reported injury play (or adjacent to it) in 11 of the 12 violent removals; the twelfth is the unidentified 2023 Atlanta case.
- **Cumulative hit exposure explains it.** Failed. Adjusting for prior violent hits gives +15.7 (p = 0.034). Close-state QBs with 2 or more prior violent hits were removed 0 of 15 times; decided-state QBs, 6 of 19.
- **Impaired play caused the deficit (endogenous state).** Not shown. Adjusting for prior in-game EPA leaves +15.1 (p = 0.044). The "close at first hit" asymmetry is suggestive only (Serious 4).
- **The result is a DiD-arithmetic artefact.** Failed. The violent cells alone differ by an exact test (7/31 against 5/81, Fisher p = 0.019), and the game-cluster bootstrap DiD CI excludes zero ([+0.7, +31.4]).
- **Clustering destroys it.** Failed. Game- and QB-clustered p are 0.037 and 0.036, and the wild cluster bootstrap gives 0.049, as the paper says.
- **The win-probability model drives it.** Mostly failed. Raw score-margin bands give +13 to +19, all positive but underpowered. The vegas_wp drop comes mainly from 18 extra early-game violent snaps in heavy-underdog games, so the paper's explanation is reasonable.
- **Selection on diagnosis creates the pattern.** Not shown. Conditioning on diagnosis would bias the estimate only if the chance of later diagnosis differed by state. The only outcome-dependent label found is the 2023 Atlanta evaluation designation: 1 QB, and 6 such rows league-wide in 2009–2023.
- **Population garbage-time benching explains it.** Failed on magnitude. Ordinary trailing games show +0.9 points (last 5 min: 1.0% removal after violent snaps against 0.4% after quiet), far below +15–19. It does exist, and it undercuts the abstract's "no such pattern in ordinary games" (Serious 5).

---

## Scripts and outputs (all in `audit/scoreboard_adversarial/`; DEV 2009–2023 only; no player names written)

| File | What |
|---|---|
| `sa_common.py` | Rebuilds the frozen S4 frame from raw pbp/injuries (reproduces cells 916/81/311/31 and removals 21/5/10/7, clustered p 0.0373) |
| `sa1_removal_anatomy.py` → `out/sa1_removal_anatomy.{txt,csv}` | Injury-play codes for all 43 removals; counterfactual re-crediting |
| `sa2_specs.py` → `out/sa2_specs.{txt,csv}` | Trailing/leading split; window geometry; drive-level outcomes; end-of-game; scale; Fisher; prior hits; non-protocol cases |
| `sa3_sealed_check_power.py` → `out/sa3_sealed_check_power.txt` | Sealed cell counts reconstructed from committed output; pass probability under the null and the alternative |
| `sa4_endogenous_state.py` → `out/sa4_endogenous_state.txt` | State at first hit; prior EPA; adjusted LPM |
| `sa5_violence_definition.py` → `out/sa5_violence_definition.txt` | Any-hit definition; unflagged hits alone |
| `sa6_injury_anchored.py` → `out/sa6_*.{txt,csv}` | f × ρ decomposition at identified injury plays; finisher injury-play states |

Run with `/usr/local/bin/python3 audit/scoreboard_adversarial/<script>.py` from the repository root. `-I` cannot be used because pyarrow lives in user site-packages. Total runtime is under 10 s.
