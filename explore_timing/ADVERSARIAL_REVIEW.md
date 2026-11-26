# Adversarial review: is "explained by timing" justified? (A5 / A6b)

Reviewer pass, 2026-11-02. Read: `PLAN.md`, `RESULTS.md`, `t1_timing.py`, `tcommon.py`, both PRESPECs, the v2 output,
`audit/a2_inference_s4_dev.py`. Small checks run read-only on the POOLED v2 cache (2016–2023); scripts and outputs are in
`explore_timing/review_scratch/` (`r1_sim.py` planted-effect simulation, `r2_boot.py` bootstrap and late-bin estimates).

## Verdict: (b) directionally right, but overstated

Half of the claim holds up: the *unadjusted* A5/A6b result is not evidence of score dependence. The other half,
"there is no score effect", does not. The same-clock design is valid as a test, but it has low power against
the effects that matter. Its information also comes mostly from the wrong part of the game.

**Recommended wording.**
> The unadjusted A5/A6b associations are fully accounted for by game timing. Concussed regulars' exit hazard rises
> steeply over the game, and decided states occur late. Comparing DECIDED with CLOSE plays at the same game clock shows
> no score dependence (A5 regression −0.27 pp, 95% CI −1.19 to +0.66). That rules out an effect as large as the
> unadjusted +1.05 pp. It does not rule out moderate effects, such as a doubling of the post-injury removal hazard in
> decided games. Most of the information comes from second- and third-quarter two-score leads, not fourth-quarter
> blowouts.

## What survives the attack

- **Clock is a legitimate confounder, not a mediator.**
  - The band at a play is a function of clock and margin, and clock is not caused by the band.
  - Holding clock fixed leaves "margin at fixed time remaining". That is the natural estimand for a *score* effect.
- **Timing alone reproduces the original result.**
  - A no-score-effect model on the real band paths of the 326 concussed player-games has: injury at a uniformly
    random play for 80% of player-games; a constant post-injury removal hazard; and the uninjured rates otherwise
    (`r1_sim.py`).
  - That model gives an unadjusted DiD of **+0.87 pp (SD 0.33)**, against the observed +1.05. The clock-adjusted estimate
    under the same model is about 0.
  - So the original p = 0.004 is what timing alone produces. This is independent of the permutation and is the strongest
    support for the conclusion.
- **The clock-adjusted test has correct size under that null.**
  - Regression estimator mean ≈ 0; nominal rejection rate ≤ 5%.
  - If injury time is independent of band given clock, adjusting for clock removes the mechanical bias. It does not
    manufacture a null.
  - The plausible violation runs the other way: a concussed key player makes his team fall behind and the game becomes
    DECIDED. That would bias the estimate *upward*.
- **There is overlap where the hypothesis applies.**
  - Bins 4–11 hold 2,372 CLOSE and 2,385 DECIDED concussed rows, with 75 and 79 exits.
  - Early bins have almost no DECIDED rows (bins 0–1: 31 rows, 0 exits), so they carry no information. They do no harm
    to the regression either, which gives them 2% of its weight.

## Objections, strongest first

**1. Power: the CI does not exclude effects of interest.**
- The regression SE is 0.47 pp (a concussed-player-game bootstrap gives 0.48), so the 80%-power MDE is about 1.3 pp.
  That is larger than the unadjusted effect the analysis set out to explain.
- Planted-effect simulation on the real paths (300 replicates each; post-injury removal hazard raised in DECIDED only):

  | planted effect | expected clock-adjusted (reg) | power |
  |---|---|---|
  | ×1.5 (hazard 0.15 → 0.225) | +0.43 pp | 12% |
  | ×2 (0.15 → 0.30 / 0.30 → 0.60) | +0.58 / +0.35 pp | 21% / 9% |
  | ×3 (0.10 → 0.30) | +1.1 pp | 65% |
  | CLOSE "plays through" (0.05 vs 0.30) | +2.1 pp | 100% |

- What the data do rule out: very large effects, roughly ×3 or more.
- What they do not rule out: a halving of time-to-removal in decided games. That is a substantively important score
  effect.
- The "Explained" rule fires on a *point estimate* (≤ 0.25 × unadjusted, i.e. ≤ 0.26 pp) or on the permutation null
  mean. Neither asks whether the CI excludes meaningful values. The rule is asymmetric in favour of "Explained".

**2. The per-play exit hazard is nearly blind to delay-type effects.**
- 80% of concussed regulars exit once and do not return. This is single-event survival data.
- If the score changes *when* an injured player is pulled rather than *whether* he is, two things follow:
  - exits per play in each band are governed largely by injury incidence;
  - the at-risk set in CLOSE games just carries a few extra injured players waiting to be pulled.
- The per-play DiD moves little in that case. This is why a doubling of the hazard yields only +0.35–0.58 pp
  (objection 1).
- The same insensitivity applies to the unadjusted statistic. Survivorship (no rows after exit) therefore matters mostly
  as *attenuation under the alternative*, not as bias under the null.

**3. The adjusted estimate is informative mostly about the wrong regime.**
- The regression puts about 70% of its weight on bins 4–8 (late Q2 to early Q4). There, DECIDED means a median
  14–15-point lead, versus a 3-point game.
- True garbage time (bins 9–11) carries about 17% of the weight. Estimated there alone, the DiD is −1.2 pp with 95% CI
  [−4.2, +1.2], which is uninformative.
- Late DECIDED rows are also contaminated with high-stakes finishes. In the last five minutes, 28–34% of DECIDED rows
  are one-score games, because late win probabilities are extreme. That attenuates any garbage-time effect further.
- So "no within-clock effect" mostly means "no Q2–Q3 two-score-lead effect".

**4. The permutation is not independent corroboration.**
- Each concussed player-game keeps its own exit times and receives a donor path at the nearest clock. This keeps the
  clock–band correlation and breaks any within-clock association.
- A genuine *contemporaneous* score effect is therefore not absorbed into the null mean. It shows up as obs − null. So
  the permutation is not biased toward "timing".
- But it rests on exactly the same identifying assumption as the clock-matched regression, with continuous rather than
  binned matching. Agreement between the two is one result, not two.
- It falsely reports "explained" under the same conditions as the regression:
  - the score effect is itself a function of time remaining;
  - the effect acts on delay (objection 2);
  - band varies little within a clock window.
- Note that the official v2 `p_perm ≈ 0` for A5 came from a label shuffle, which was never a timing control. The
  timing problem was always open.

**5. Time-remaining stakes cannot be separated from time-since-injury.**
- WP-based "decidedness" mixes margin and time remaining. If teams were more willing to pull concussed players simply
  because little game remains, the clock adjustment would remove that effect by construction and call it "timing".
- Within this design, that channel is indistinguishable from the mechanical rise after injury.
- Mitigating point: late CLOSE games are the *highest*-stakes states, and concussed hazard there is high (bin 9: 6.9%,
  but only about 10 exits). That argues against a pure stakes-by-clock story, with small-count caveats.

**Minor.**
- The plan's primary "strat" estimator puts 30% of its weight on bins 0–1, which have 31 concussed DECIDED rows and
  0 exits. Its CR1 SE is therefore driven by empty cells, and it is fragile under any data-generating process with early
  exits.
- Report the regression (precision-weighted) estimate as primary. In this data the bootstrap SDs agree (strat 0.45,
  reg 0.48), so the conclusion does not change.
- Per-play versus per-player-game weighting is not decisive: the per-play model is the correct discrete-time hazard.
  The issue is the estimand (objection 2), not the weights.

## Recommendations

1. **Event study at the transition into DECIDED (best of the three designs in progress).**
   - Within player-game, at the same clock, with the at-risk set the same just before and after, so survivorship cancels.
   - It is directly sensitive to delay effects: injured players held out of a close game get pulled at the transition.
   - Feasibility: 167 of 326 concussed player-games have an on-field entry into DECIDED; 36 exit within the next 10 plays.
   - It **must** difference against uninjured regulars, because routine benching also jumps at that point.
   - Pre-specify the window. Report the MDE before looking.
   - It still shares objection 3: transitions are mostly Q3–Q4.
2. **Anchor on an observed injury play (the return-after-visible-injury design).**
   - This replaces the unobserved injury time with an observed one. It is the only design that addresses the core
     mechanical confound (objection 5).
   - Outcome: per player-game, removed within k plays of the injury, by band at the injury play.
   - That outcome is the estimand the protocol question is actually about (objection 2).
   - Expect small n, because many concussions have no pbp mention.
3. **Pre-game stakes.**
   - Free of clock confounding, but it measures a different construct: season stakes, not in-game score. The contrast is
     weak and power is low, and it does not address delay effects.
   - Lowest priority as a test of *this* hypothesis.

Also, at no data cost:
- Restate the timing result as an equivalence statement using the regression CI.
- Add a planted-effect calibration like `review_scratch/r1_sim.py`, so readers can see which hazard ratios are excluded.
