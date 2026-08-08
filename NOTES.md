# NOTES.md — relay baton

## Leg 2 (2026-08-07, same day) — full experiment slate run

### THE key result (E7): attribution window was diluting everything
Weekly injury reports describe the UPCOMING game, so a concussion suffered in
week W's game appears on the W+1 report. The mechanically correct attribution
is therefore **W−1 only** ("strict"). Under it:
- **E1 performance signature: DIAG−STAY = −0.333 EPA/dropback, z=−3.15, p=0.0016 (n=35)** — abstract-grade.
- E2b diagnosed DiD: +0.155, p=0.054 (violent cells n=81/31).
- The W-only variant is null (+0.065) *and explained*: those are post-clearance
  games (QB already on report, cleared to play) — not injury games. The pooled
  baseline mixed the two, diluting leg 1's estimates.
- Multiple-testing honesty: 3 attributions were examined; W−1 is a-priori
  correct from report mechanics, the null variant has a mechanism, and the
  sealed 2024–25 run will confirm with the spec FROZEN at W−1. Log this
  reasoning in the paper.

### Strict-attribution headline counts (use these, not leg 1's 41/109)
- **80 diagnosed QB-games; 19 (24%) finished the game that put them on the report; 61 exited.**
- **59/80 (74%) have NO in-game injury annotation in the public play-by-play; 0 of the 19 finished-game QBs were annotated.**

### Controls that passed (paper's rigor section)
- Lower-body negative control: LOWER−STAY = −0.034, p=0.47 → decline is head-specific (E3).
- Pre-trends ≈ 0 for DIAG and STAY (E3-D).
- Population-wide leverage DiD null in Q1–3 (leg 1, E2b) → method doesn't manufacture incentive effects.
- Injury-mention plays: 20/22 land on hit/sack plays → event anchoring validated (E4).

### Refuted / do-not-re-run (leg 2 additions)
- Last-violent-event anchor: selection effect (conditioning on post-last-hit plays selects recovered QBs; STAY delta flips positive). FIRST anchor is the spec.
- CPOE as outcome: pure noise at these n (per-play cpoe sd ~30).
- Carrier leverage DiD: null — rotation noise swamps the exit proxy; keep carriers descriptive only (19.5% finished vs 38%/24% QBs; violent-touch→exit +66pp in close diagnosed games, n=11).
- Contract-year: exploratory only. Suggestive asset-protection pattern (CY excess removal HIGHER in decided games +0.97pp p=0.058; CY diagnosed finished-share 44% vs 37%). Not abstract-grade; candidate for full paper as secondary.

### Leg 3 plan (next)
1. Freeze specs: first-anchor, MIN_SIDE=3, strict W−1 attribution, leverage bands as-is → copy to prereg/.
2. Assemble open-data repo (code + download scripts; no raw reposts).
3. Sealed-run prereg doc per program.md §5; unseal week of Sept 21.
4. Full-paper extras: event-study figure, contract-year secondary, carrier descriptives, measurement-error sensitivity (OJSM ~50% undercount).

---

## Leg 1 (2026-08-07) — harness stood up, first numbers on dev window 2009–2023

### Best current findings (dev window only; sealed = 2024–25, untouched)
1. **41 of 109 diagnosed QB-concussion games: the QB finished the game** (no mid-game exit). 68 exited. Clean descriptive headline, no modeling assumptions.
2. **E1 performance signature (marginal, needs power):** post-first-violent-event EPA/dropback delta: DIAG −0.291 (n=55, se 0.107) vs STAY −0.102 (n=5,665) vs PLACEBO −0.150 (n=148). DIAG−STAY = −0.188, t=−1.76, p≈0.079. DIAG split: finished-game −0.257 (n=28), exited −0.326 (n=27).
3. **E2b incentive signature in diagnosed games (stable point estimate):** DiD of excess removal (violent minus quiet snaps, DECIDED minus CLOSE band) = **+10.8pp** (z=2.01, p=0.045); restricted to Q1–3: +11.0pp (z=1.44, p=0.15 — n_violent,decided collapses to 25). When the game is close, concussed-in-progress QBs stay in.

### Refuted / do-not-re-run
- **Population-wide leverage effect on removal**: the raw +0.8pp CLOSE→DECIDED gap (z=3.6) is ENTIRELY Q4 garbage-time benching. Q1–3 DiD = +0.01pp, p=0.96. Do not claim a general incentive effect on removal; the effect is specific to diagnosed games. (This is the honesty control doing its job — keep it in the paper as a falsification test.)
- **Roughing/UR-penalty tail alone (n=382)**: no leverage gap; too small, don't slice on it.
- **PLACEBO group as constructed** (no-hit games, n=148): heavily selected (pre-event EPA 0.357 vs 0.134 for STAY — no-hit games are good-QB-day games). Mean-reversion benchmark only; don't lean on it.

### Next hypotheses (leg 2, ranked)
1. **Power up E1**: (a) last-violent-event variant (injury more likely at the last hit than the first); (b) play-level regression with QB fixed effects and within-game time trend instead of game-level deltas; (c) CPOE as second outcome (decision quality vs execution).
2. **Attribution sharpening**: use "was injured during the play" desc mentions naming the QB to pin the event play directly in diagnosed games (990 mentions/season league-wide; parse for QB names).
3. **Contract-year arm**: scrape OverTheCap free-agency years; interact with E2b DiD. Prediction: stay-in elasticity larger in contract years.
4. **Non-QB extension** for power: ball-carrier tackle events × WR/TE/RB episodes (335/206/181 dev-window episodes) using receiver/rusher ids in pbp.
5. **Calibration layer**: attach punt-kinematics severity classes (done: data_raw/kaggle/punt-analytics/concussion_event_kinematics.csv) + contact-detection model → event-class head-contact weights for E1 event selection.

### Standing decisions
- MIN_SIDE=3 dropbacks each side in E1; leverage bands |wp−.5|≤.20 / >.35; both frozen unless leg 2 finds a principled reason (log it here if changed).
- Diagnosed attribution = episode start week G or G+1 (documented assumption; sensitivity-check in leg 3).
- All numbers above are DEV. Nothing touches 2024–25 until the pre-registered unseal (program.md §5).
