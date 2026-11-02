# Revised hit-exposure definition for the all-positions extension (outcome-blind proposal)

**Written 2026-11-02.** Author: prepared for Robert Jacob Ryan. Status: **proposal, not adopted, not committed.**

The selection rule (`RULE.md`) was written at 17:32 EET, before any candidate metric was computed. Its one amendment (v1.1, 17:39 EET) came after the ranking was seen. It changes only the offensive line (§3.3), and is reported alongside the as-written result.

**What this step did NOT do**
- No removal outcome was built or read for any candidate definition: no `miss`, did-not-return, next-drive absence, or post-play snap share.
- No win-probability or score band was built, and nothing was split by band or score.
- No A4, A4-DDD, A5 or A6 variant was computed. `analysis/a4_stats.py` was not imported and `analysis/out/a4_stats.csv` was not opened. `analysis/out/cache/` was not opened.
- `ecommon.no_forbidden()` asserts on every load that no outcome or band column is requested.
- **SEALED games:** only counts of players and plays. That means diagnosed regulars by group, their side-play counts, and the DQ penalty lookup needed to apply eligibility to those counts.
- No 2024+ file was opened.

**What had been seen.** As instructed, `analysis/RESULTS_DEV.md` was read before this work. It contains the DEV A4/A4-DDD/A5/A6 estimates, including the BYE sensitivity and A5. Nothing in this proposal uses those estimates or p-values. Two exceptions, each of which is a play count and not a rate:
- **Retention factor.** The published **play counts** of the four pooled A4 cells (3,389 / 21 / 1,243 / 5) are used in §5 to convert "flagged plays" into "flagged plays that survive censoring and the MID-band drop".
- **The 26 violent plays.** The published count is used as a check of that conversion.

Recommendations that touch decisions already exposed to DEV results (BYE, A5 as primary) are flagged as such.

Scripts and outputs:
- `e0_textscan.py`: `desc` text inventory.
- `e1_flags.py`: every candidate flag and the yardstick aggregates.
- `e2_select.py`: the candidates table and the mechanical rule.
- `e3_power.py`: projections, SE and MDE.
- `e4_labels.py`: label-refinement counts.
- `e5_qbref.py`: QB benchmark.
- Output tables:
  - `out/candidates.csv`: every metric for every candidate.
  - `out/selection.csv`, `out/overlap_jaccard.csv`, `out/e3_projection.csv`, `out/e3_power.csv`, `out/e4_*.csv`.
- `out/private/` is git-ignored and holds desc samples and ids.

---

## 1. What the data can support (inventory, step 1)

- **The victim of a hit is never recorded.** pbp names ball carriers, targets, tacklers, pass defenders, sack and QB-hit players, forced-fumble players, and penalized players. It never names who was hit, blocked or fouled.
  - The only text that describes contact is the penalty text: Unnecessary Roughness 1,082 DEV rows, Face Mask 504, Lowering the Head 84, Horse Collar 103, Blindside 89, Crackback 20.
  - Free-text contact words are essentially absent: "hit by" 3 rows, "helmet" 3, "defenseless" 1, "violent" 0, "targeting" 0. "hit" appears 206 times, nearly all of them "Hit Right Upright" (`out/e0_textscan_counts.csv`).
  - Hit candidates must therefore be built from roles and events.
- **How injury notes attach.**
  - "TEAM-##-F.Last was injured during the play" sits in the `desc` of **the play itself**: 4,755 DEV rows, none on null-play-type rows.
  - Evidence: the named non-QB player has a pbp role on that play 39.5% of the time, against 11.3% on his previous on-field play and 9.3% on his next. The baseline for regular side plays is 6.5% (`out/e1_attach_by_season.csv`).
  - So the yardstick uses **the play itself** only. 4.0% of injury-note plays are `no_play` penalty plays, which carry few role ids. That cost is real and is borne by every role-based candidate.
  - Separate "Injury update: … (concussion/neck…)" notes (130 rows) come on **later** plays and name players in free text ("Tyron Smith", "NO G 67"). They cannot be tied reliably to the injury play, so they are not used.
- **Head-mention subset (Y4) is not feasible.** Only **8** non-QB injury-note plays in 8 DEV seasons also mention concussion, head or neck, after stripping "Lowering the Head…" and "Head Linesman". Y4 is reported but carries no weight.
  - The concussion-relevant yardstick is **Y3**: injury-note plays in **diagnosed** player-games. n = 88 SKILL, 34 FRONT, 108 DB, 27 OL.
- **Special teams.**
  - Returners tackled and coverage tacklers are identifiable: ST_INVOLVED has Y1 0.26 at 1.6% of ST plays.
  - Regulars rarely appear in these roles: **12** flagged ST plays across all 239 DEV diagnosed regulars, 0.05 per player-game.
  - **How ST would enter.** ST plays are outside the side-of-ball sequence, so an ST event would have to be carried forward to the player's next side play, which then counts as violent. Because the volume is negligible, the recommendation is to leave ST out of the primary and keep it as a named, unused option.
- **OL.** No individual signal exists, and none of the play-level proxies is credible (§3.3).

## 2. Candidates table (DEV, all metrics)

How to read the table:
- **Y1** is sensitivity on injury-note plays (all players, the play itself).
- **Y2** is the flagged share of all side plays of DEV regulars.
- **lift** = Y1/Y2 and **J** = Y1 − Y2.
- **Y3** is sensitivity on injury-note plays in diagnosed player-games.
- **Y4** is the head-mention subset, n in brackets, not usable.
- **C1** is flagged plays per DEV diagnosed-regular player-game, and **C2** the same per regular player-game.
- **eligible v1.1** means the candidate passes E1–E6 of RULE.md.

Wilson 95% CIs are shown for Y1. Every column, including the quarter shares and the per-criterion flags, is in `out/candidates.csv`.

**SKILL** (injury plays n = 889; diagnosed-game injury plays n = 88; regular side plays = 243,649; DEV diagnosed regulars = 30)

| code | Y1 inj. sens [95% CI] | Y2 flagged share | lift | J | Y3 diag. sens | Y4 head (n) | per diag. reg. pg (C1) | DEV diag-reg flagged | per reg. pg (C2) | eligible v1.1 | selected |
|---|---|---|---|---|---|---|---|---|---|---|---|
| O_INVOLVED | 0.777 [0.749, 0.803] | 0.1421 | 5.5 | 0.635 | 0.82 | 1.00 (3) | 5.53 | 166 | 8.20 | yes | PRIMARY |
| O_HIT | 0.673 [0.641, 0.703] | 0.1057 | 6.4 | 0.567 | 0.77 | 0.67 (3) | 4.00 | 120 | 6.10 | yes |  |
| O_CARRY_TKL | 0.551 [0.518, 0.584] | 0.0886 | 6.2 | 0.463 | 0.51 | 0.33 (3) | 3.23 | 97 | 5.11 | yes | SEC-1 |
| O_CARRY_CONTACT | 0.551 [0.518, 0.584] | 0.0887 | 6.2 | 0.463 | 0.51 | 0.33 (3) | 3.23 | 97 | 5.12 | yes |  |
| O_HARD | 0.489 [0.457, 0.522] | 0.0617 | 7.9 | 0.428 | 0.66 | 0.67 (3) | 2.07 | 62 | 3.56 | yes |  |
| O_LONG10 | 0.213 [0.187, 0.241] | 0.0283 | 7.5 | 0.184 | 0.23 | 0.00 (3) | 1.07 | 32 | 1.63 | yes |  |
| O_MULTI | 0.141 [0.119, 0.165] | 0.0158 | 8.9 | 0.125 | 0.20 | 0.33 (3) | 0.33 | 10 | 0.91 | no |  |
| O_PD | 0.118 [0.099, 0.141] | 0.0170 | 6.9 | 0.101 | 0.24 | 0.33 (3) | 0.77 | 23 | 0.98 | no |  |
| O_LONG20 | 0.074 [0.059, 0.093] | 0.0080 | 9.3 | 0.066 | 0.09 | 0.00 (3) | 0.37 | 11 | 0.46 | no |  |
| O_VP | 0.062 [0.048, 0.080] | 0.0035 | 17.9 | 0.058 | 0.06 | 0.00 (3) | 0.13 | 4 | 0.20 | no | SEC-2 (old) |
| O_STUFF | 0.059 [0.045, 0.076] | 0.0057 | 10.3 | 0.053 | 0.01 | 0.00 (3) | 0.03 | 1 | 0.33 | no |  |
| T_PUSHED_OB | 0.035 [0.025, 0.049] | 0.0136 | 2.6 | 0.021 | 0.02 | 0.00 (3) | 0.60 | 18 | 0.78 | no |  |
| O_FF | 0.021 [0.014, 0.033] | 0.0009 | 24.2 | 0.021 | 0.00 | 0.00 (3) | 0.00 | 0 | 0.05 | no |  |
| O_OPPPF | 0.018 [0.011, 0.029] | 0.0009 | 20.7 | 0.017 | 0.06 | 0.00 (3) | 0.10 | 3 | 0.05 | no |  |
| T_HEADWORD | 0.004 [0.002, 0.011] | 0.0005 | 8.4 | 0.004 | 0.02 | 1.00 (3) | 0.07 | 2 | 0.03 | CIRCULAR |  |

**FRONT** (injury plays n = 1,389; diagnosed-game injury plays n = 34; regular side plays = 335,328; DEV diagnosed regulars = 28)

| code | Y1 inj. sens [95% CI] | Y2 flagged share | lift | J | Y3 diag. sens | Y4 head (n) | per diag. reg. pg (C1) | DEV diag-reg flagged | per reg. pg (C2) | eligible v1.1 | selected |
|---|---|---|---|---|---|---|---|---|---|---|---|
| D_INVOLVED | 0.290 [0.267, 0.315] | 0.1096 | 2.6 | 0.180 | 0.47 | 0.00 (1) | 5.75 | 161 | 6.58 | yes |  |
| D_TKL_VP | 0.282 [0.259, 0.306] | 0.1052 | 2.7 | 0.177 | 0.47 | 0.00 (1) | 5.54 | 155 | 6.32 | yes | PRIMARY |
| D_TKL | 0.263 [0.240, 0.287] | 0.0985 | 2.7 | 0.164 | 0.47 | 0.00 (1) | 5.36 | 150 | 5.92 | yes | SEC-1 |
| D_TKL_RUN | 0.169 [0.150, 0.189] | 0.0607 | 2.8 | 0.108 | 0.29 | 0.00 (1) | 3.21 | 90 | 3.65 | yes |  |
| D_TKL_MULTI | 0.140 [0.123, 0.160] | 0.0435 | 3.2 | 0.097 | 0.26 | 0.00 (1) | 2.61 | 73 | 2.61 | yes |  |
| D_AST | 0.139 [0.122, 0.158] | 0.0432 | 3.2 | 0.096 | 0.26 | 0.00 (1) | 2.61 | 73 | 2.59 | yes |  |
| D_SOLO | 0.124 [0.107, 0.142] | 0.0553 | 2.2 | 0.069 | 0.21 | 0.00 (1) | 2.75 | 77 | 3.32 | yes |  |
| D_TKL_LONG | 0.045 [0.035, 0.057] | 0.0141 | 3.2 | 0.030 | 0.06 | 0.00 (1) | 0.68 | 19 | 0.85 | no |  |
| D_VP | 0.042 [0.032, 0.054] | 0.0184 | 2.3 | 0.023 | 0.09 | 0.00 (1) | 0.79 | 22 | 1.10 | no | SEC-2 (old) |
| D_QBHIT | 0.031 [0.023, 0.041] | 0.0110 | 2.8 | 0.020 | 0.00 | 0.00 (1) | 0.36 | 10 | 0.66 | no |  |
| D_SACK | 0.013 [0.008, 0.020] | 0.0053 | 2.5 | 0.008 | 0.00 | 0.00 (1) | 0.21 | 6 | 0.32 | no |  |
| D_TFL | 0.014 [0.009, 0.021] | 0.0091 | 1.5 | 0.005 | 0.03 | 0.00 (1) | 0.43 | 12 | 0.55 | no |  |
| D_OPPPF_FIELD | 0.006 [0.003, 0.011] | 0.0014 | 4.0 | 0.004 | 0.03 | 0.00 (1) | 0.18 | 5 | 0.09 | no |  |
| D_PD | 0.009 [0.005, 0.015] | 0.0045 | 1.9 | 0.004 | 0.00 | 0.00 (1) | 0.21 | 6 | 0.27 | no |  |
| D_OWNPF | 0.002 [0.001, 0.006] | 0.0010 | 2.3 | 0.001 | 0.03 | 0.00 (1) | 0.04 | 1 | 0.06 | no |  |
| T_HEADWORD | 0.001 [0.000, 0.005] | 0.0005 | 3.0 | 0.001 | 0.03 | 1.00 (1) | 0.04 | 1 | 0.03 | CIRCULAR |  |
| D_FF | 0.001 [0.000, 0.005] | 0.0013 | 1.1 | 0.000 | 0.03 | 0.00 (1) | 0.00 | 0 | 0.08 | no |  |
| D_INT | 0.001 [0.000, 0.004] | 0.0008 | 0.9 | -0.000 | 0.00 | 0.00 (1) | 0.04 | 1 | 0.05 | no |  |

**DB** (injury plays n = 1,304; diagnosed-game injury plays n = 108; regular side plays = 589,643; DEV diagnosed regulars = 101)

| code | Y1 inj. sens [95% CI] | Y2 flagged share | lift | J | Y3 diag. sens | Y4 head (n) | per diag. reg. pg (C1) | DEV diag-reg flagged | per reg. pg (C2) | eligible v1.1 | selected |
|---|---|---|---|---|---|---|---|---|---|---|---|
| D_INVOLVED | 0.462 [0.435, 0.489] | 0.0836 | 5.5 | 0.378 | 0.72 | 0.50 (2) | 4.55 | 460 | 5.29 | yes | PRIMARY |
| D_TKL_VP | 0.413 [0.387, 0.440] | 0.0747 | 5.5 | 0.339 | 0.67 | 0.50 (2) | 4.13 | 417 | 4.72 | yes | SEC-1 |
| D_TKL | 0.408 [0.382, 0.435] | 0.0737 | 5.5 | 0.334 | 0.65 | 0.50 (2) | 4.09 | 413 | 4.66 | yes |  |
| D_SOLO | 0.276 [0.253, 0.301] | 0.0508 | 5.4 | 0.225 | 0.44 | 0.00 (2) | 2.76 | 279 | 3.21 | yes |  |
| D_TKL_LONG | 0.189 [0.169, 0.212] | 0.0297 | 6.4 | 0.160 | 0.36 | 0.50 (2) | 1.90 | 192 | 1.87 | yes |  |
| D_TKL_RUN | 0.142 [0.124, 0.162] | 0.0301 | 4.7 | 0.112 | 0.20 | 0.00 (2) | 1.46 | 147 | 1.90 | yes |  |
| D_AST | 0.132 [0.115, 0.151] | 0.0229 | 5.8 | 0.109 | 0.20 | 0.50 (2) | 1.33 | 134 | 1.45 | yes |  |
| D_TKL_MULTI | 0.132 [0.115, 0.151] | 0.0231 | 5.7 | 0.109 | 0.20 | 0.50 (2) | 1.33 | 134 | 1.46 | yes |  |
| D_PD | 0.049 [0.039, 0.062] | 0.0090 | 5.5 | 0.040 | 0.06 | 0.00 (2) | 0.43 | 43 | 0.57 | no |  |
| D_VP | 0.020 [0.014, 0.029] | 0.0045 | 4.4 | 0.015 | 0.06 | 0.00 (2) | 0.15 | 15 | 0.29 | no | SEC-2 (old) |
| D_TFL | 0.011 [0.006, 0.018] | 0.0024 | 4.4 | 0.008 | 0.03 | 0.00 (2) | 0.08 | 8 | 0.15 | no |  |
| D_INT | 0.010 [0.006, 0.017] | 0.0021 | 4.8 | 0.008 | 0.01 | 0.00 (2) | 0.09 | 9 | 0.13 | no |  |
| D_OWNPF | 0.005 [0.002, 0.010] | 0.0006 | 7.6 | 0.004 | 0.03 | 0.00 (2) | 0.03 | 3 | 0.04 | no |  |
| D_QBHIT | 0.003 [0.001, 0.008] | 0.0012 | 2.5 | 0.002 | 0.00 | 0.00 (2) | 0.03 | 3 | 0.08 | no |  |
| T_HEADWORD | 0.002 [0.001, 0.007] | 0.0005 | 5.0 | 0.002 | 0.01 | 1.00 (2) | 0.00 | 0 | 0.03 | CIRCULAR |  |
| D_FF | 0.002 [0.000, 0.006] | 0.0007 | 2.2 | 0.001 | 0.00 | 0.00 (2) | 0.02 | 2 | 0.04 | no |  |
| D_OPPPF_FIELD | 0.002 [0.000, 0.006] | 0.0014 | 1.1 | 0.000 | 0.01 | 0.00 (2) | 0.09 | 9 | 0.09 | no |  |
| D_SACK | 0.000 [0.000, 0.003] | 0.0006 | 0.0 | -0.001 | 0.00 | 0.00 (2) | 0.01 | 1 | 0.04 | no |  |

**OL** (injury plays n = 765; diagnosed-game injury plays n = 27; regular side plays = 802,611; DEV diagnosed regulars = 80)

| code | Y1 inj. sens [95% CI] | Y2 flagged share | lift | J | Y3 diag. sens | Y4 head (n) | per diag. reg. pg (C1) | DEV diag-reg flagged | per reg. pg (C2) | eligible v1.1 | selected |
|---|---|---|---|---|---|---|---|---|---|---|---|
| L_RUN | 0.523 [0.487, 0.558] | 0.3804 | 1.4 | 0.142 | 0.56 | 0.00 (2) | 17.46 | 1397 | 24.95 | no |  |
| L_SACKHIT_STUFF | 0.229 [0.200, 0.260] | 0.1491 | 1.5 | 0.080 | 0.11 | 0.50 (2) | 6.34 | 507 | 9.78 | no |  |
| L_SACKHIT | 0.135 [0.112, 0.161] | 0.0813 | 1.7 | 0.053 | 0.07 | 0.50 (2) | 3.52 | 282 | 5.33 | no |  |
| L_STUFF | 0.094 [0.075, 0.117] | 0.0677 | 1.4 | 0.026 | 0.04 | 0.00 (2) | 2.81 | 225 | 4.44 | no |  |
| T_HEADWORD | 0.003 [0.001, 0.009] | 0.0005 | 5.1 | 0.002 | 0.00 | 1.00 (2) | 0.01 | 1 | 0.03 | CIRCULAR |  |
| L_INVOLVED | 0.003 [0.001, 0.009] | 0.0012 | 2.3 | 0.002 | 0.04 | 0.00 (2) | 0.12 | 10 | 0.08 | no |  |
| L_OWNPF | 0.001 [0.000, 0.007] | 0.0001 | 9.4 | 0.001 | 0.04 | 0.00 (2) | 0.03 | 2 | 0.01 | no |  |
| L_OPPPF_FIELD | 0.005 [0.002, 0.013] | 0.0086 | 0.6 | -0.003 | 0.00 | 0.00 (2) | 0.36 | 29 | 0.56 | no |  |

**ST** (injury plays n = 335; diagnosed-game injury plays n = 18; regular side plays = 96,893; DEV diagnosed regulars = 239)

| code | Y1 inj. sens [95% CI] | Y2 flagged share | lift | J | Y3 diag. sens | Y4 head (n) | per diag. reg. pg (C1) | DEV diag-reg flagged | per reg. pg (C2) | eligible v1.1 | selected |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ST_INVOLVED | 0.260 [0.216, 0.309] | 0.0162 | 16.0 | 0.243 | 0.39 | – | 0.05 | 12 | 0.05 | no |  |
| ST_RET_TKL | 0.140 [0.107, 0.182] | 0.0061 | 22.8 | 0.134 | 0.17 | – | 0.00 | 0 | 0.02 | no |  |
| ST_COV_TKL | 0.113 [0.084, 0.152] | 0.0059 | 19.3 | 0.108 | 0.22 | – | 0.03 | 8 | 0.02 | no |  |

**Benchmark.** In the QB study, the frozen exposure ("QB sacked or hit as passer"), on the same yardsticks and DEV games, has:
- **Y1 0.518** [0.436, 0.599] on 139 QB injury plays;
- **Y2 0.082**, lift 6.3, J 0.44 (`out/e5_qbref.csv`).

So the QB study's "violent" flag was broad: it marked about 1 in 12 dropbacks and caught half the injury plays. Old V_P flagged 5–25 times fewer plays than that for non-QBs (pooled 0.8% of side plays).

**Overlap** (Jaccard on regulars' side plays; `out/overlap_jaccard.csv`):
- **Old V_P is a strict subset of every recommended primary.**
  - SKILL O_VP ⊂ O_INVOLVED (Jaccard 0.02);
  - FRONT D_VP ⊂ D_TKL_VP (0.17);
  - DB D_VP ⊂ D_INVOLVED (0.05).
- **Primary vs SECONDARY-1:** SKILL O_INVOLVED vs O_CARRY_TKL 0.62; FRONT D_TKL_VP vs D_TKL 0.94; DB D_INVOLVED vs D_TKL_VP 0.89.
- **FRONT's two top candidates are nearly identical:** D_TKL_VP vs D_INVOLVED 0.96.
- **O_HIT,** the runner-up for SKILL, has Jaccard 0.74 with the primary.
- **SECONDARY-1 equals the PRESPEC's V_B** for SKILL (O_CARRY_TKL) and for FRONT (D_TKL, any solo or assist tackle).

## 3. Recommendation

### 3.1 The rule that picked them (from RULE.md, applied by `e2_select.py`)

**Eligibility:**
- **E1:** non-circular.
- **E2:** available identically for 2016–23.
- **E3:** flagged share Y2 ≤ 0.25.
- **E4:** lift ≥ 2.
- **E5:** at least 50 injury plays in the group.
- **E6 (v1.1):** Y1 ≥ 0.10, and at least 30 flagged plays in DEV diagnosed regulars of the group.

**PRIMARY** is the eligible candidate with the highest Youden J = Y1 − Y2. If J is within 0.010, the smaller Y2 wins.

**SECONDARY-1** is the best J among the other eligible candidates with Y2 ≤ 0.10.

**SECONDARY-2** is old V_P, kept fixed.

### 3.2 Recommended definitions

| Group | PRIMARY | Definition | Y1 | Y2 | Y3 (diag.) | SECONDARY-1 | SECONDARY-2 |
|---|---|---|---|---|---|---|---|
| SKILL | **O_INVOLVED** | Rusher, or targeted receiver (complete or not) | 0.777 | 0.142 | 72/88 = 0.82 | O_CARRY_TKL: rusher or catch-maker with a defender tackle credited (= V_B). Y1 0.551, Y2 0.089 | O_VP |
| FRONT | **D_TKL_VP** | Solo or assist tackle, or sack, QB hit, TFL, forced fumble, own PF (= V_B ∪ V_P) | 0.282 | 0.105 | 16/34 = 0.47 | D_TKL: any tackle (= V_B). Y1 0.263, Y2 0.099 | D_VP |
| DB | **D_INVOLVED** | D_TKL_VP, or pass defensed, or interception | 0.462 | 0.084 | 78/108 = 0.72 | D_TKL_VP. Y1 0.413, Y2 0.075 | D_VP |
| OL | **none** | No candidate passes E1–E6. OL stays in A5/A6b only, as now | – | – | – | – | – |

**Pooled over SKILL, FRONT and DB** (weighted by injury plays / side plays):

| | Y1 | Y2 | Y3 |
|---|---|---|---|
| Old V_P | 0.039 | 0.008 | 14/230 = 0.06 |
| Recommended primary | **0.470** | **0.102** | **166/230 = 0.72** |

The new definitions catch about 12× as many injury plays. They flag about 1 side play in 10, like the QB study's own exposure flag.

**Justification:**
- The choice uses only validity (Y1, with Y3 reported), specificity (Y2) and circularity.
- The Y3 check of RULE.md (the primary is not more than 0.15 below the best eligible Y3) is satisfied in every group. In each group the primary also has the highest Y3 among eligible candidates, tied for FRONT.
- **SKILL.**
  - The winner is "involvement" rather than a narrower "contact" flag. 78% of skill-player injury notes fall on plays where he carried or was targeted, and those plays are 14% of his snaps.
  - Narrower variants lose sensitivity faster than they gain specificity:
    - O_HIT (any recorded contact on the ball handler or target): Y1 0.67 at 10.6%;
    - O_CARRY_TKL: 0.55 at 8.9%.
  - The candidate does not certify a hit on every flagged play. An untouched catch-and-step-out is flagged. It is the play class on which nearly all skill-player injuries occur.
  - Calling it "violent" overstates it. Suggested name: **hit-exposed play (V2)**.
- **FRONT.**
  - Validity is weakest here: no eligible candidate catches more than 29% of front-seven injury plays. Most defensive-line injuries happen in line play, which pbp does not record.
  - The quiet plays will therefore contain many unrecorded hits, which attenuates any violent-vs-quiet contrast for FRONT. Say so in the prespec.
  - D_TKL_VP and D_INVOLVED tie on J (0.177 vs 0.180, within 0.010). The rule takes the smaller flagged share. They overlap at Jaccard 0.96, so the choice is immaterial.
- **DB.** Clear winner. 72% of injury notes in diagnosed DB games fall on a recorded tackle, pass defensed, interception or V_P event.
- **OL.** See §3.3.

### 3.3 OL: no credible proxy, and a rule gap

- **The play-level proxies fail E4 (lift < 2):**
  - "on the field when the QB was sacked or hit" (old proxy): lift 1.66;
  - "run for ≤ 0 yards": lift 1.39;
  - "any run": Y1 0.52, but at 38% of plays (lift 1.37);
  - the union of the first two: lift 1.53.
- An offensive lineman's injury is barely more likely on a sack or stuffed run than on any other snap. pbp contains nothing that distinguishes his violent snaps.
- **The rule as written** picked **L_OWNPF** (his own personal foul), because its near-zero flagged share gives a large lift. It catches 1 of 765 OL injury plays and flags 2 plays across 80 DEV diagnosed OL regulars.
- **The amendment.** That is a gap in the rule, not a finding. The v1.1 floor E6 was added after seeing it. E6 removes no SKILL, FRONT or DB selection (verified in `out/selection.csv`, which lists both versions), and returns OL to "none".

### 3.4 Circularity

- **T_INJNOTE** ("named injured on this play") and **T_HEADWORD** (`desc` mentions head, helmet, neck or concussion) are **excluded from primary and secondary**.
  - Their flag is partly defined by the injury note.
  - An injury note is written because the player went down, was attended to, or left. In the pbp, notes usually say "His return is Questionable" or "He is Out".
  - A flag defined by the note therefore loads exits into the "violent" cell almost by construction. A4's violent−quiet contrast would partly measure "the scorer noticed he left".
  - If note-writing varies with game state, for example more attention to injuries in close games, that can manufacture a band × exposure interaction with no change in team decisions.
  - T_HEADWORD's sensitivity is also tiny (≤ 0.005) because head words almost never appear.
- **The recommended definitions use no injury text.** They use only pbp role and event ids, play type, yards and penalty type, all recorded by the official scorer whether or not anyone was hurt.
- **The remaining, intended link.** Selecting by Y1 favours definitions that flag the plays on which players get hurt, and players often leave after those plays. That is the mechanism the test is about, exposure followed by removal, and it holds equally for the QB study's sacked/hit flag (Y1 0.52). It raises removal in the violent cell for diagnosed and undiagnosed players alike, and A4-DDD differences it out. Without a band input it cannot by itself create a DECIDED−CLOSE gradient.
- **One residual pathway.** The *mix* of flagged plays can differ by game state. Trailing teams pass more, so receivers are targeted more and DBs make more pass defenses. This changes cell sizes. It biases the DiD only if the removal propensity after a flagged play differs by play type in a band-dependent way. Flag it as a limitation.

## 4. Coverage under the recommendation (counts, no outcome)

**DEV diagnosed regulars, pooled over SKILL, FRONT and DB (159 player-games, 6,548 side plays).**

| | Old V_P | Recommended primary | SECONDARY-1 |
|---|---|---|---|
| Flagged plays, all side plays | 41 (0.26 per player-game) | **781 (4.9 per player-game)** | 664 (4.2) |
| … by group | SKILL 4, FRONT 22, DB 15 | SKILL 166, FRONT 155, DB 460 | SKILL 97, FRONT 150, DB 417 |
| Projected in A4 cells (× 0.711 retention) | 29 (the actual published figure is 26) | **≈ 556** | ≈ 472 |
| … of which DECIDED (× 0.268) | ≈ 8 (the actual published figure is 5) | **≈ 149** | ≈ 127 |
| Share by quarter: Q1 / Q2 / Q3 / Q4 / OT | 37 / 22 / 15 / 27 / 0 % | **31 / 33 / 22 / 14 / 0.1 %** | 31 / 34 / 22 / 14 / 0.2 % |

**Notes on the projection:**
- **Retention.** 0.711 = 4,658 plays in the published pooled A4 cells ÷ 6,548 side plays. That is the share of a diagnosed regular's side plays that is uncensored and not MID.
- **DECIDED share.** 0.268 is the DECIDED share of those cells. Both are play counts, not rates.
- **Assumption.** Applying them to flagged plays assumes flagged plays are distributed over bands like all plays. That was not checked, because checking it would be an exposure × band × diagnosis computation. The old V_P check (29 projected against 26 actual, 8 against 5 DECIDED) suggests the projection is roughly right, if a little generous.
- **Quarters.** 64% of the new flagged plays fall in Q1–2 and 86% in Q1–3, so the Q1–3 heterogeneity row stays estimable.
- **Diagnosed vs all regulars.** The flagged share among diagnosed regulars' plays (SKILL 0.139, FRONT 0.123, DB 0.112) is similar to that among all regulars for SKILL (0.142) and a little higher for FRONT (0.105) and DB (0.084). Diagnosed defenders were somewhat more involved; this describes exposure only.

## 5. Sealed power (counts and assumed rates only)

**SEALED counts (players and plays only).**
- Diagnosed regulars: SKILL 13, FRONT 9, DB 34, so **56 pooled** (88 with OL). They have **2,143** side plays (3,381 with OL).
- These match RESULTS_DEV §5.

**Projected exposure in SEALED** (DEV per-player-game rate × SEALED counts; no SEALED flag was computed):

| | Flagged | In A4 cells | DECIDED |
|---|---|---|---|
| Recommended primary | ≈ 277 (SKILL 72, FRONT 50, DB 155) | ≈ 197 | ≈ 53 |
| Old V_P | ≈ 14 | ≈ 10 | ≈ 2.6 |

**SE model.**
- Form: the e2b independent variance of the 2×2 DiD, var = Σ p(1−p)/n, with **assumed** removal probabilities.
- Assumed rates:
  - p after a flagged play: 0.05, 0.10, 0.20 or 0.50 (the worst-case variance);
  - p after a quiet play: 0.03;
  - cluster design effect: 1.0 or 1.5.
- No observed miss rate was used. A4-DDD adds negligible variance, because the undiagnosed reference has about 17,000 player-games.

| Definition | Sample | Violent plays in cells (DECIDED) | SE, central (p = 0.10, DEFF 1.5) | SE range | MDE80 central | MDE80 range |
|---|---|---|---|---|---|---|
| Old V_P | SEALED | 10 (2.6) | 0.27 | 0.16–0.44 | 0.74 | 0.44–1.23 |
| Old V_P | DEV + SEALED | 39 (10) | 0.13 | 0.08–0.22 | 0.37 | 0.22–0.62 |
| **Recommended** | **SEALED** | **197 (53)** | **0.060** | **0.037–0.099** | **0.17** | **0.10–0.28** |
| Recommended | DEV | 556 (149) | 0.036 | 0.022–0.059 | 0.10 | 0.06–0.17 |
| Recommended | DEV + SEALED | 752 (202) | 0.031 | 0.019–0.051 | 0.087 | 0.05–0.14 |
| SECONDARY-1 | SEALED | 164 (44) | 0.066 | 0.040–0.109 | 0.19 | 0.11–0.30 |

**Reading it honestly:**
- **Sealed-only check.** The sealed one-shot A4 under the new definition is a usable **directional** check, and no more than that.
  - If the true effect is QB-sized (+0.15), the estimate would be positive ("consistent") with probability ≈ 0.99 at SE 0.060, and ≈ 0.94 at the pessimistic SE 0.099.
  - If the true effect is 0, it would fall below −0.05 ("inconsistent") with probability ≈ 0.21 at SE 0.060, and ≈ 0.31 at SE 0.099.
  - The sealed MDE (≈ 0.17, range 0.10–0.28) is around the QB effect size, so a sealed-only p-value would usually not reach 0.05.
- **Pooled estimate.** The pooled DEV + SEALED estimate (MDE ≈ 0.09) could detect a QB-sized effect. The old V_P could detect only effects above about 0.4–0.7.
- **Dilution.** Broadening the exposure lowers the SE, but it can also shrink the true contrast. If score-dependent decisions follow only the actual concussive hit, which is one play per player-game, then flagging about 5 plays per player-game dilutes the violent-cell difference.
  - The QB study's own flag was equally broad (Y2 0.082 vs 0.10 here). So the QB +0.15 is a like-for-like benchmark for SKILL and DB.
  - FRONT will be more diluted, because only 28% of its injury plays are flagged.
- **Calibration.** These SEs come from a binomial model with assumed rates. They are not calibrated against any outcome. Treat them as order-of-magnitude.

## 6. Label refinements (concussion side; counts only)

1. **Drop game-day "evaluation" designations that are not diagnoses.** Recommended.
   - **The strings.** The frozen 3-field `oncussion` flag also matches the strings "gameday concussion protocol evaluation" (4 rows) and "concussion protocol" / "Concussion Protocol" (2 rows). All six are from 2022–23.
   - **The episodes.** **Five** HEAD episodes rest solely on such a string, with no plain "Concussion" anywhere in the episode (`out/e4_eval_designations.csv`):
     - 4 DEV non-QB diagnosed player-games (SKILL 3, FRONT 1), of which **1 is a regular** (SKILL);
     - 0 SEALED non-QB;
     - 1 SEALED QB: the Ridder 2023 case from the QB audit, outside this extension.
   - **Rule.** A HEAD episode whose every `oncussion`-matching string also matches `evaluation|protocol`, with no field equal to "Concussion", is **not** a diagnosis. Such a player-game goes to neither the diagnosed group nor the undiagnosed reference.
   - **Sensitivity:** keep them.
   - **Basis.** The designation records an evaluation, not an outcome of it; the QB audit's one checked case was cleared. The decision uses the label text only.
2. **BYE attribution.** Keep it as a sensitivity, unchanged.
   - It would add DEV +10 diagnosed regulars over SKILL/FRONT/DB (+17 with OL), and SEALED +2 (+5).
   - **Validity argument for adopting it:** those are probably real concussions in the pre-bye game.
   - **Arguments against:**
     - the window becomes two weeks, so misattribution rises;
     - the QB study, whose result this is meant to generalise, used strict W−1;
     - the gain is about 6% in n.
   - **Disclosure.** The BYE-sensitivity DEV results were visible in RESULTS_DEV. Changing this now would be a change made after seeing results, so the conservative choice is no change.
3. **Listed vs played position.**
   - **Zero** DEV or SEALED diagnosed **regulars** have a listed group whose natural side differs from their participation side. At the group level, zero have a listing that disagrees with their weekly-roster group.
   - Among **all** on-field diagnosed player-games there are 5 DEV and 3 SEALED side mismatches. These matter only for the "all players" sensitivity.
   - **Rule.** Keep the group from the listing, for heterogeneity. But **choose the exposure family by `part_side`**:
     - on offense, the SKILL rule (O_INVOLVED);
     - on defense, the DB rule (D_INVOLVED, which coincides with FRONT's within Jaccard 0.96).
   - The sequence already uses `part_side`. This stops a listed LB playing fullback from being scored by the defender rule on offensive snaps.

## 7. Draft revised test (diff against `allpos_extension/PRESPEC.md`, commit aaa2329)

Only the exposure (§3), one label rule (§2), the sensitivity list (§6), and the status and what-was-seen text change. Everything else stays identical: the removal outcome, bands, regulars, groups, inference, labels, thresholds and interpretation map.

```diff
--- allpos_extension/PRESPEC.md (aaa2329)
+++ allpos_extension/PRESPEC_v2.md (draft)
@@ header @@
-**Written 2026-11-02, before any outcome in this folder was computed.**
+**v2 written <date>, AFTER the DEV run of v1 (analysis/RESULTS_DEV.md) was seen.** v1 stands and is reported
+unchanged. v2 changes only the exposure definition (selected outcome-blind in exposure_v2/, rule in RULE.md,
+metrics in exposure_v2/out/candidates.csv) and one label rule.
+**Confirmatory status:** v2's A4/A4-DDD are confirmatory only on the SEALED games. Their DEV values under v2 are
+computed in the same frozen run as SEALED (one command, code frozen at a recorded commit) so that no v2 DEV
+estimate can influence anything before SEALED is opened.
@@ §2 Sample @@
 - **Diagnosed player-game:**
   ...
   - not superseded.
+  - not resting solely on a game-day evaluation designation: a HEAD episode in which every `oncussion`-matching
+    injury-report string also matches `evaluation|protocol` (case-insensitive) and no field equals "Concussion"
+    is not a diagnosis; such player-games are excluded from both the diagnosed group and the undiagnosed
+    reference (DEV 4, of which 1 regular; SEALED 0 non-QB). Sensitivity: keep them.
@@ §3 Definitions @@
-### Violent play (`V_P`)
-Personal-foul (PF) regex ... [whole V_P block]
-- **OL:** no individual violent signal exists, so OL has no `V_P`. ...
-- **Quiet play:** every other side play of the player.
-- **Broad exposure `V_B` (sensitivity):** ...
+### Hit-exposed play (`V2`, primary exposure)
+The exposure family is chosen by the player-game's `part_side` (offence / defence); the group (listing) is kept
+for heterogeneity. PF regex unchanged from v1.
+- **Offence (SKILL):** he is the rusher (`is_rusher`) or the targeted receiver (`is_receiver`, complete or not).
+- **Defence, FRONT:** solo or assist tackle (incl. tackle-with-assist), or sack (incl. half), QB hit, TFL, forced
+  fumble, or his own accepted PF.
+- **Defence, DB (and any defensive player off his listed side):** the FRONT rule, or pass defensed, or interception.
+- **OL:** no credible signal (no proxy reaches lift 2 on injury plays); OL has no V2 and enters A5 and A6b only.
+- **Special teams:** not used (ST plays are outside the side sequence; 0.05 events per diagnosed regular).
+- **Quiet play:** every other side play of the player.
+- **Narrow exposure `V2N` (sensitivity):** SKILL rusher or catch-maker with a defender tackle credited (= v1 V_B);
+  FRONT any tackle (= v1 V_B); DB the FRONT rule.
+- **v1 `V_P` (sensitivity):** exactly as in v1, for continuity.
@@ §4 Statistics @@
 **A4.** ... (DECIDED − CLOSE) × (violent − quiet) in `miss` rate per play
+  with "violent" = V2. Pooled over SKILL, FRONT, DB, each with its own V2 rule. [unchanged otherwise]
@@ §6 Pre-specified sensitivities @@
-- `V_B` exposure;
+- `V2N` (narrow) exposure;
+- v1 `V_P` exposure;
+- evaluation-designation episodes kept as diagnosed;
 - BYE attribution (`newep_bye_head`);
 [all others unchanged]
@@ §8 What each outcome would mean @@
+- FRONT caveat (stated in advance): V2 flags at most ~28% of front-seven injury plays; FRONT's quiet plays contain
+  many unrecorded hits, so its contrast is attenuated toward 0. A FRONT null is weak evidence.
```

### Should the primary statistic switch to A5 (injured vs uninjured, all plays)?

A5 is the PRESPEC's existing (DECIDED − CLOSE) × (diagnosed − undiagnosed) per-play removal contrast, over all side plays of regulars. It needs no exposure. This is presented for the author to decide. **A5's DEV estimate and p-value play no part in the arguments below.**

**For A5 as primary:**
- **No exposure forking path at all.** Even an outcome-blind rule is a researcher choice, with E1–E6, thresholds and an amendment. A5 has none.
- **Uses every diagnosed regular, OL included.** That is 239 DEV and 88 SEALED player-games, against 159 and 56 for A4. OL is the group whose exposure cannot be measured at all.
- **Does not lean on pbp's recording of contact,** which is structurally absent for linemen and partial for the front seven (Y1 ≤ 0.29).
- **Already pre-specified,** with identical inference and code. Promoting it changes no definition.

**Against A5 as primary:**
- **It is not the QB S4 analog.** The QB finding was about removal *after a hit*, and the extension exists to test whether that generalises. A5 asks a broader question: do concussed starters come out more in decided games than uninjured starters? Its answer also reflects when in the game concussions occur, and when they become apparent, relative to the band path. It is not confined to decisions made at the moment of exposure.
- **Its effect scale is per play over all snaps,** a small fraction of a percentage point of a low base rate. It is harder to interpret and to compare with the QB +0.15.
- **The strongest objection is that it is not blind.** A5's DEV result has already been seen by everyone involved (it is in RESULTS_DEV). Promoting a statistic to primary after its DEV value is known is exactly the forking path this step was meant to avoid, whatever that value is.
  - The exposure refinement, by contrast, was chosen without any outcome under the new definition.
  - If A5 is promoted anyway, the promotion should be disclosed as post-DEV, and its confirmatory weight should rest on SEALED alone.

**Suggested middle path.**
- Keep A4 / A4-DDD with V2 as the co-primary hypothesis test (the S4 analog).
- Keep A5 exactly where it is, a pre-specified secondary.
- In the sealed run, report both with their directional checks.
- This changes nothing about A5 after seeing it, and it makes the A4 test estimable.

## 8. Limitations

- **Y1 measures what scorers write down.** Scorers note injuries for players who visibly go down. Injuries that become apparent later (cf. the QB audit: the 17 "finishers" had no notes) are missing from the yardstick. If those cluster on unrecorded contact, every role-based definition's true sensitivity is lower than Y1.
- **Y3 n is small for FRONT (34) and OL (27).** Y4 is unusable (n = 8).
- **The SEs are model-based** with assumed rates (§5).
- **Rule amendment.** One amendment (E6) was added after seeing the ranking. It only removed a degenerate OL pick.
