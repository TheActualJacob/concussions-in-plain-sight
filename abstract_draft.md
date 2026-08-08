# Concussions in Plain Sight: Impaired Play and Scoreboard-Dependent Removal After Head Hits in the NFL

*(SSAC 2027 abstract draft v2 — 2026-08-07. All statistics are pooled 2009–2025 estimates under specifications frozen on the 2009–2023 development window and confirmed by the pre-registered sealed run on 2024–2025 — prereg commit f53db78, output commit fe0b96f.)*

---

**Introduction.** Survey research estimates that 12–78% of sport concussions go unreported, but no method exists to detect them observationally. We ask whether NFL concussions are visible in public play-by-play data before diagnosis: do quarterbacks who remain in games after violent hits show the performance signature of diagnosed cases, and do removal decisions respond to competitive stakes rather than medical need? These questions bear directly on protocol reform, spotter-system effectiveness, and the reliability of the injury data underlying league safety policy.

**Methods.** Public data only: nflverse play-by-play (339,347 QB dropbacks, 2009–2025, including 22,207 violent events — sacks or defensive roughing/unnecessary-roughness/lowering-the-helmet penalty hits), weekly injury reports (2,307 concussion episodes; 90 QB-games followed by a new concussion listing the subsequent week), and OverTheCap contract data. We estimate within-game event studies around each QB's first violent event, comparing post-hit EPA-per-dropback changes in later-diagnosed versus hit-but-undiagnosed QBs, with three falsification tests: lower-body-injury games as a negative control, pre-event trend checks, and placebo events. Removal behavior is estimated by difference-in-differences: excess QB removal after violent versus quiet snaps, across win-probability bands (close versus decided games). All specifications were frozen on the 2009–2023 development window and confirmed in a single pre-registered run on held-out 2024–2025 data: all four pre-registered statistics replicated directionally, with sealed point estimates closely matching development values (−0.29 vs. −0.33; +0.18 vs. +0.15). Code, prereg, and data-build scripts are public.

**Results.** Twenty-one of 90 QBs (23%) finished the game that placed them on the concussion report; 77% of these 90 games — including all 21 finished ones — contain no in-game injury annotation in the official play-by-play record. Later-diagnosed QBs who continued playing declined by 0.33 EPA per dropback relative to hit-but-undiagnosed QBs (z = −3.35, p < 0.001) — approximately the gap between an elite starter and a backup, emerging mid-game. The decline is head-specific: QBs playing through lower-body injuries show no excess decline (−0.03, p = 0.47), and pre-event trends are flat. Removal decisions track stakes precisely where medical need was real: within diagnosed games, removal after a violent hit was 15.6 percentage points more likely when the game was already decided than when close (p = 0.04), while the same comparison across all games in quarters 1–3 is null (p = 0.83).

**Conclusion.** Concussions hide in plain sight in public data: a quarter of concussed QBs finish their games, visibly impaired by performance measures yet invisible to the official in-game record, and removal timing follows the scoreboard, not just symptoms. The findings support performance-anomaly triggers as a sideline screening complement, strengthen the case for removal authority independent of competitive context, and quantify the undercount in the surveillance data leagues cite. The method — detection of unreported injury from performance and participation records — extends to any league with public event data.

---

*Word count (title + body, excluding this note block): ~460.*

**Recommended exhibits (2 allowed):**
1. **Figure 1** — Post-hit EPA trajectories: diagnosed vs. hit-undiagnosed vs. lower-body control, aligned at the violent event (the paper's signature image).
2. **Table 1** — Removal DiD: violent vs. quiet snaps × close vs. decided, all games vs. diagnosed games (shows the falsification null and the diagnosed-game effect side by side).

**Defensive citations for the full paper's first paragraph (per novelty audit):** Reams et al. 2017 (IJSPP); Cisyk & Courty 2024 (Economic Inquiry); Pellman et al. 2005; Elbin et al. 2016; Nowinski et al. 2024 (SHAAKE); Inclan et al. 2023 (OJSM).
