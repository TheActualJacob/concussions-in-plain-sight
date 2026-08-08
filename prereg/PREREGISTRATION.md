# Pre-registration: sealed-window confirmation run (2024–2025)

**Committed BEFORE unsealing. Date: 2026-08-07.**
Project: "Concussions in Plain Sight" (SSAC 2027). Development window: 2009–2023.
Sealed window: 2024–2025 NFL seasons — never used in any analysis before this run.

## Frozen specifications (from NOTES.md leg 2; no deviations permitted)
- Dropback universe: `qb_dropback==1` with identified passer; qb_epa outcome.
- Violent event: sack OR qb_hit with defensive Roughing-the-Passer / Unnecessary-Roughness / Lowering-the-Head penalty.
- Event anchor: FIRST violent event of the QB-game; windows require ≥3 dropbacks each side; event play excluded.
- Diagnosed attribution: STRICT — QB-game in week W is diagnosed iff a new concussion episode (consecutive weekly listings collapsed, gap>2 starts new) begins in week W+1 of the same season.
- Exit: QB's last dropback ≥2 team dropbacks before the team's final dropback.
- Injury mention: regex `TEAM-##-F.Last was injured` matching the QB's name in that QB's dropback descriptions.
- Leverage bands: CLOSE |wp−0.5|≤0.20; DECIDED |wp−0.5|>0.35; MID dropped.
- Removal outcome: QB absent from both of the team's next 2 dropbacks (≥2 subsequent team dropbacks required).

## Pre-registered statistics (computed on sealed seasons only, then pooled 2009–2025)
- **S1** Diagnosed QB-games: count; finished-game share.
- **S2** Share of diagnosed QB-games with no in-game injury mention.
- **S3** E1: DIAG−STAY difference in post-event EPA/dropback delta.
- **S4** E2b: diagnosed-game DiD (excess removal after violent vs quiet snaps, DECIDED−CLOSE); plus the all-games Q1–3 DiD (expected null).

## Power realism and interpretation map (stated in advance)
Two sealed seasons ≈ 10–12 diagnosed QB-games expected (dev rate 80/15 seasons), so S3/S4 sealed-only estimates will have very wide intervals. Accordingly:
- **S1/S2 (adequate n): primary confirmations.** S1 confirms if any diagnosed QBs finished (dev: 24%); pattern-consistent if share ≥10%. S2 confirms if ≥50% of sealed diagnosed games lack an in-game mention (dev: 74%).
- **S3/S4 (low n): directional consistency checks.** S3 consistent if the sealed point estimate is negative; inconsistent if > +0.10. S4 consistent if positive; inconsistent if < −0.05. No p-value threshold is imposed on sealed-only estimates; the paper's headline inferential estimates are the POOLED 2009–2025 numbers computed with these frozen specs.
- **Interpretation of every outcome:** all four consistent → report pooled estimates as confirmed. S1/S2 confirm but S3 or S4 directionally inconsistent → report the inconsistency verbatim, headline shifts to the descriptive + surveillance-gap findings, and the inconsistent estimate is reported with its dev-window value side by side. S1/S2 fail (no finished games AND <50% invisible) → the era-change finding becomes the paper (post-2022 protocol reforms changed behavior) — reported as such, not spun.
- Era caveat (stated now): 2024–25 includes in-game Guardian Cap use, the dynamic kickoff, and post-Tua protocol amendments; differences from dev-window rates may reflect genuine era change. This affects interpretation, not the commitment to report verbatim.

## Commitments
1. One run. The runner (`prereg/final_run.py`) executes once after `prepare.py` unseal; output committed verbatim (`prereg/OUTPUT_sealed_run.txt`).
2. Everything reported: all four statistics, whatever they show.
3. **No new experiment ever touches 2024–2025 after this run.** Post-hoc analysis of the run's saved outputs is permitted; computing anything new from sealed raw data is not.
4. A plumbing check of the runner on dev seasons (2022–2023 treated as pseudo-sealed) is permitted before unsealing and does not count as a sealed run.
