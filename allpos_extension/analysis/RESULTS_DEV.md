# All-positions extension: DEV results (pre-specified, sealed holdout untouched)

**Run 2026-11-02**, following `allpos_extension/PRESPEC.md` (commit aaa2329). Every statistic below uses **DEV games only**: 70% of 2016–2023 games, chosen by sha256(game_id), `out/split.csv`. The SEALED 30% was used for counts only (§5), and the one-shot sealed run was **not** performed; it needs the author's explicit approval. No 2024+ file was read. Verdict for everything here: **EXPLORATORY-PRESPEC**. Nothing here is evidence of intent.

Code is in `analysis/a1_split.py` … `a7_tables.py` (shared code in `acommon.py`); outputs are in `analysis/out/`. Per-player check files are in `out/cache/` and `out/a3_miss_handcheck.txt`, both git-ignored.

## 1. Plain-English summary

- **A4.** Among concussed non-QB starters (159 player-games), the share removed right after a violent play was higher when the game was decided than when it was close, by **+0.14** (95% CI −0.24 to +0.52).
  - p-values: game-clustered 0.48, independent 0.46, permutation 0.17.
  - Label: **not detected**.
- **A4-DDD.** Subtracting what happens to uninjured starters (who also come out more in decided games) gives **+0.13** (95% CI −0.25 to +0.50).
  - p-values: game-clustered 0.52, independent 0.50, permutation 0.010.
  - The mechanical label is **suggestive** (one test below 0.05), but the result is also **uninformative**: its interval contains both zero and the A4 estimate.
- **Why both numbers are so weak.** The data record very few violent plays for non-QB starters: 26 in total, and only 5 in decided-game situations. One player being taken out after one of those 5 plays produces the whole positive estimate. SKILL players had no violent decided-game plays at all, so their group estimate cannot be computed.
  - The groups disagree: front-seven estimates are positive (+0.46, 28 games) and defensive-back estimates are negative (−0.17, 101 games).
  - Stricter or looser definitions move the pooled A4-DDD between −0.09 and +0.34, all with p > 0.10 under clustering.
  - This does **not** reproduce the QB pattern in a convincing way. It does not rule it out either.
- **A6 (concussion vs other injuries).** The A4-type comparison of concussions with other injuries is **+0.12** (95% CI −0.26 to +0.50; clustered p 0.54, permutation p 0.08).
  - The all-plays version (A6b) is **+0.004** (95% CI −0.003 to +0.012; clustered p 0.28, permutation p 0.09).
  - Both are **not detected and uninformative**: the data cannot tell whether concussion removal depends on the score more or less than removal after other injuries.
- **A5 (injured vs uninjured, all plays).** Concussed starters' per-play chance of coming out rose a little more from close to decided games than uninjured starters' did: **+0.0065** (+0.65 percentage points; 95% CI −0.001 to +0.014).
  - p-values: clustered 0.09, independent 0.11, permutation < 0.001.
  - Label: suggestive.
- **A1 (did not return).** About **4 in 5** concussed starters did not return to the game: 79% of regulars and 81% of all diagnosed. The rate for uninjured starters was 9%.
- **A2 (no injury mention).** **56%** of concussed regulars (61% of all diagnosed) had no "was injured" mention anywhere in the play-by-play of the game. By group this ranges from 42% (DBs) to 72.5% (offensive line).

## 2. Full tables

How to read these:
- `miss` = the player is absent from the rest of the current drive *and* the whole next drive on his side of the ball, scored on each play he was on the field for.
- Bands use possession-team win probability: CLOSE means |wp − 0.5| ≤ 0.20 and DECIDED means > 0.35.
- Violent = V_P (PRESPEC §3).
- Regulars = started, at least 2 prior games, and prior-4 side snap share ≥ 0.80.
- Labels follow the QB-study rules:
  - **supported:** p < 0.05 for independent, game-clustered and permutation;
  - **suggestive:** p < 0.10 under two, or p < 0.05 under one;
  - **UNINFORMATIVE:** a triple difference whose game-clustered 95% CI contains both 0 and HEAD's own estimate. The comparator is A4 for A4-DDD and A6a, and A5 (with OL) for A6b.

**Reading cautions (apply to every A4-type row):**
- **The violent cells are tiny.** In the pooled primary sample:
  - DECIDED-violent has 5 plays from 4 player-games, with 1 miss;
  - CLOSE-violent has 21 plays, with 1 miss.
  - Per group, DECIDED-violent has FRONT 2 plays, DB 3 and SKILL 0.
- **Degenerate fits.** FRONT Q1–3 (+0.98, "supported") rests on a **single** DECIDED-violent play that was followed by a removal. That cell has zero within-cell variance, so its independent and clustered SEs are degenerate and its "supported" label is a mechanical artefact. Pooled Q1–3 (+0.44) rests on 2 DECIDED-violent plays.
- **Permutation vs clustered p.** The label-shuffle permutation p-values (A4-DDD, A5, A6) are much smaller than the clustered ones. The shuffle null spreads diagnosed labels across ~17,000 undiagnosed player-games whose violent-play removal rate is ~1–3%, so one removal among 5 plays is rare under that null. That is a valid exact-type statement about this discrete configuration, but it rests on one event. The normal-approximation tests treat the same event as noise. Both are reported, as the spec requires.

### 2.1 Primary and secondary statistics, pooled (DEV, regulars, primary specification)

Estimates are differences in the per-play probability of `miss`. CI = game-clustered 95% (normal). p-values: independent (e2b z), CR1 clustered by game / player / team-season, permutation (5,000 draws, seed 20261102; two-sided share |sim| ≥ |obs|). n = player-games (group 1 / reference).

| stat | sample | quarters | estimate | 95% CI (game) | p indep | p game | p player | p team-season | p perm | perm null mean | label | n |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A4 | POOLED | all | +0.138 | [−0.243, +0.518] | 0.457 | 0.478 | 0.476 | 0.478 | 0.172 | −0.002 | not detected | 159 / – |
| A4-DDD | POOLED | all | +0.125 | [−0.254, +0.504] | 0.499 | 0.518 | 0.515 | 0.517 | 0.010 | −0.000 | suggestive; UNINFORMATIVE | 159 / 17126 |
| A5 | POOLED+OL | all | +0.006 | [−0.001, +0.014] | 0.110 | 0.091 | 0.075 | 0.087 | <0.001 | −0.000 | suggestive | 239 / 28193 |
| A5 | POOLED-noOL | all | +0.008 | [−0.003, +0.019] | 0.142 | 0.136 | 0.124 | 0.137 | <0.001 | −0.001 | suggestive | 159 / 17126 |
| A6a | POOLED | all | +0.118 | [−0.263, +0.498] | 0.526 | 0.545 | 0.542 | 0.544 | 0.081 | +0.005 | not detected; UNINFORMATIVE | 159 / 1776 |
| A6b | POOLED+OL | all | +0.004 | [−0.003, +0.012] | 0.308 | 0.284 | 0.259 | 0.285 | 0.088 | +0.000 | not detected; UNINFORMATIVE | 239 / 2839 |
| A4 | POOLED | Q1-3 | +0.442 | [−0.263, +1.146] | 0.216 | 0.219 | 0.219 | 0.220 | 0.037 | +0.085 | suggestive | 159 / – |
| A4-DDD | POOLED | Q1-3 | +0.434 | [−0.268, +1.136] | 0.224 | 0.225 | 0.225 | 0.226 | <0.001 | +0.001 | suggestive; UNINFORMATIVE | 159 / 17126 |
| A5 | POOLED+OL | Q1-3 | +0.007 | [−0.001, +0.015] | 0.115 | 0.093 | 0.075 | 0.105 | <0.001 | −0.000 | suggestive | 239 / 28193 |
| A5 | POOLED-noOL | Q1-3 | +0.008 | [−0.003, +0.018] | 0.166 | 0.143 | 0.138 | 0.155 | <0.001 | −0.000 | suggestive | 159 / 17126 |
| A6a | POOLED | Q1-3 | +0.427 | [−0.275, +1.130] | 0.232 | 0.233 | 0.233 | 0.234 | 0.002 | +0.006 | suggestive; UNINFORMATIVE | 159 / 1776 |
| A6b | POOLED+OL | Q1-3 | +0.005 | [−0.003, +0.013] | 0.240 | 0.213 | 0.191 | 0.232 | 0.056 | +0.000 | not detected; UNINFORMATIVE | 239 / 2839 |


### 2.2 Heterogeneity by position group (descriptive, not tests; PRESPEC §4)

| stat | group | quarters | estimate | 95% CI (game) | p indep | p game | p player | p team-season | p perm | label | n |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A4 | SKILL | all | not estimable |  |  |  |  |  |  | empty cell(s) {(0, 0): 648, (0, 1): 1, (1, 0): 251, (1, 1): 0} (band, violent) |  |
| A4 | FRONT | all | +0.472 | [−0.237, +1.181] | 0.182 | 0.192 | 0.192 | 0.192 | 0.002 | suggestive | 28 / – |
| A4 | DB | all | −0.155 | [−0.415, +0.105] | 0.241 | 0.242 | 0.243 | 0.242 | 0.698 | not detected | 101 / – |
| A4-DDD | SKILL | all | not estimable |  |  |  |  |  |  | empty cell(s) diagnosed {(0, 0): 648, (0, 1): 1, (1, 0): 251, (1, 1): 0} / reference {(0, 0): 92754, (0, 1): 301, (1, 0): 57864, (1, 1): 217} |  |
| A4-DDD | FRONT | all | +0.459 | [−0.236, +1.154] | 0.194 | 0.195 | 0.196 | 0.196 | 0.002 | suggestive; UNINFORMATIVE | 28 / 5052 |
| A4-DDD | DB | all | −0.165 | [−0.424, +0.094] | 0.212 | 0.211 | 0.211 | 0.211 | 0.018 | suggestive; UNINFORMATIVE | 101 / 8308 |
| A5 | SKILL | all | −0.003 | [−0.026, +0.021] | 0.826 | 0.832 | 0.828 | 0.828 | 0.702 | not detected | 30 / 3766 |
| A5 | FRONT | all | +0.024 | [+0.002, +0.047] | 0.062 | 0.034 | 0.034 | 0.034 | <0.001 | suggestive | 28 / 5052 |
| A5 | DB | all | +0.007 | [−0.006, +0.020] | 0.305 | 0.272 | 0.277 | 0.264 | 0.002 | suggestive | 101 / 8308 |
| A5 | OL | all | +0.004 | [−0.006, +0.014] | 0.494 | 0.432 | 0.397 | 0.424 | 0.017 | suggestive | 80 / 11067 |
| A4 | SKILL | Q1-3 | not estimable |  |  |  |  |  |  | empty cell(s) {(0, 0): 634, (0, 1): 1, (1, 0): 162, (1, 1): 0} (band, violent) |  |
| A4 | FRONT | Q1-3 | +0.980 | [+0.953, +1.007] | <0.001 | <0.001 | <0.001 | <0.001 | 0.022 | supported | 28 / – |
| A4 | DB | Q1-3 | −0.149 | [−0.409, +0.111] | 0.260 | 0.261 | 0.261 | 0.261 | 0.846 | not detected | 101 / – |
| A4-DDD | SKILL | Q1-3 | not estimable |  |  |  |  |  |  | empty cell(s) diagnosed {(0, 0): 634, (0, 1): 1, (1, 0): 162, (1, 1): 0} / reference {(0, 0): 83642, (0, 1): 267, (1, 0): 33316, (1, 1): 127} |  |
| A4-DDD | FRONT | Q1-3 | +0.976 | [+0.949, +1.004] | <0.001 | <0.001 | <0.001 | <0.001 | <0.001 | supported | 28 / 5052 |
| A4-DDD | DB | Q1-3 | −0.162 | [−0.421, +0.097] | 0.221 | 0.220 | 0.220 | 0.220 | 0.035 | suggestive; UNINFORMATIVE | 101 / 8308 |
| A5 | SKILL | Q1-3 | +0.002 | [−0.021, +0.025] | 0.863 | 0.865 | 0.866 | 0.871 | 0.729 | not detected | 30 / 3766 |
| A5 | FRONT | Q1-3 | +0.024 | [−0.002, +0.051] | 0.095 | 0.070 | 0.076 | 0.071 | <0.001 | suggestive | 28 / 5052 |
| A5 | DB | Q1-3 | +0.005 | [−0.008, +0.018] | 0.490 | 0.459 | 0.441 | 0.471 | 0.020 | suggestive | 101 / 8308 |
| A5 | OL | Q1-3 | +0.005 | [−0.007, +0.017] | 0.437 | 0.387 | 0.342 | 0.377 | 0.007 | suggestive | 80 / 11067 |


### 2.3 Cell rates behind the main estimates (miss rate, plays)

| stat | sample | group | quarters | estimate | cells {cell: (rate, plays)}; V = violent, Q = quiet; 1 = diagnosed/HEAD, 0 = reference |
|---|---|---|---|---|---|
| A4 | primary | POOLED | all | +0.138 | CLOSE_Q 0.0165 (n=3,389); CLOSE_V 0.0476 (n=21); DEC_Q 0.0314 (n=1,243); DEC_V 0.2000 (n=5) |
| A4 | primary | POOLED | Q1-3 | +0.442 | CLOSE_Q 0.0157 (n=3,246); CLOSE_V 0.0500 (n=20); DEC_Q 0.0241 (n=911); DEC_V 0.5000 (n=2) |
| A4 | primary | FRONT | all | +0.472 | CLOSE_Q 0.0087 (n=576); CLOSE_V 0.0000 (n=13); DEC_Q 0.0364 (n=247); DEC_V 0.5000 (n=2) |
| A4 | primary | FRONT | Q1-3 | +0.980 | CLOSE_Q 0.0092 (n=544); CLOSE_V 0.0000 (n=12); DEC_Q 0.0292 (n=171); DEC_V 1.0000 (n=1) |
| A4 | primary | DB | all | −0.155 | CLOSE_Q 0.0185 (n=2,165); CLOSE_V 0.1429 (n=7); DEC_Q 0.0309 (n=745); DEC_V 0.0000 (n=3) |
| A4 | component:undiagnosed | POOLED | all | +0.012 | CLOSE_Q 0.0029 (n=442,966); CLOSE_V 0.0058 (n=3,644); DEC_Q 0.0102 (n=275,899); DEC_V 0.0254 (n=2,359) |
| A4 | component:undiagnosed | SKILL | all | +0.017 | CLOSE_Q 0.0046 (n=92,754); CLOSE_V 0.0066 (n=301); DEC_Q 0.0180 (n=57,864); DEC_V 0.0369 (n=217) |
| A4 | component:undiagnosed | FRONT | all | +0.013 | CLOSE_Q 0.0035 (n=126,543); CLOSE_V 0.0077 (n=2,343); DEC_Q 0.0106 (n=79,165); DEC_V 0.0279 (n=1,507) |
| A4 | component:undiagnosed | DB | all | +0.010 | CLOSE_Q 0.0019 (n=223,669); CLOSE_V 0.0010 (n=1,000); DEC_Q 0.0066 (n=138,870); DEC_V 0.0157 (n=635) |
| A4 | component:ALL-NON-HEAD | POOLED | all | +0.020 | CLOSE_Q 0.0070 (n=43,362); CLOSE_V 0.0181 (n=387); DEC_Q 0.0164 (n=23,281); DEC_V 0.0474 (n=190) |
| A5 | primary | POOLED+OL | all | +0.006 | CLOSE_0 0.0022 (n=753,127); CLOSE_1 0.0166 (n=5,108); DEC_0 0.0074 (n=471,585); DEC_1 0.0283 (n=2,087) |
| A6b | primary | POOLED+OL | all | +0.004 | CLOSE_0 0.0064 (n=71,697); CLOSE_1 0.0166 (n=5,108); DEC_0 0.0138 (n=38,236); DEC_1 0.0283 (n=2,087) |


### 2.4 Components (context for A4-DDD and A6; same inference)

| stat | sample | group | quarters | estimate | 95% CI (game) | p indep | p game | p player | n |
|---|---|---|---|---|---|---|---|---|---|
| A4 | ALL-NON-HEAD | POOLED | all | +0.020 | [−0.012, +0.052] | 0.239 | 0.227 | 0.240 | 1776 / – |
| A5 | ALL-NON-HEAD-vs-undiag | POOLED+OL | all | +0.002 | [+0.001, +0.004] | <0.001 | <0.001 | <0.001 | 2839 / 28193 |
| A4 | undiagnosed | POOLED | all | +0.012 | [+0.006, +0.019] | <0.001 | <0.001 | <0.001 | 17126 / – |
| A4 | undiagnosed | SKILL | all | +0.017 | [−0.010, +0.043] | 0.218 | 0.215 | 0.181 | 3766 / – |
| A4 | undiagnosed | FRONT | all | +0.013 | [+0.004, +0.022] | 0.005 | 0.005 | 0.006 | 5052 / – |
| A4 | undiagnosed | DB | all | +0.010 | [+0.000, +0.020] | 0.046 | 0.045 | 0.043 | 8308 / – |
| A4 | ALL-NON-HEAD | POOLED | Q1-3 | +0.014 | [−0.023, +0.051] | 0.472 | 0.457 | 0.473 | 1776 / – |
| A5 | ALL-NON-HEAD-vs-undiag | POOLED+OL | Q1-3 | +0.002 | [+0.000, +0.003] | 0.018 | 0.020 | 0.018 | 2839 / 28193 |
| A4 | undiagnosed | POOLED | Q1-3 | +0.007 | [+0.000, +0.015] | 0.046 | 0.049 | 0.029 | 17126 / – |
| A4 | undiagnosed | SKILL | Q1-3 | +0.014 | [−0.015, +0.042] | 0.339 | 0.341 | 0.343 | 3766 / – |
| A4 | undiagnosed | FRONT | Q1-3 | +0.004 | [−0.005, +0.012] | 0.404 | 0.394 | 0.340 | 5052 / – |
| A4 | undiagnosed | DB | Q1-3 | +0.013 | [−0.000, +0.026] | 0.055 | 0.053 | 0.052 | 8308 / – |


### 2.5 Pre-specified sensitivities (independent and clustered p only; PRESPEC §6)

| sensitivity | stat | sample | quarters | estimate | 95% CI (game) | p indep | p game | p player | p team-season | n |
|---|---|---|---|---|---|---|---|---|---|---|
| BYE attribution | A4 | POOLED | all | +0.139 | [−0.240, +0.519] | 0.450 | 0.471 | 0.469 | 0.471 | 169 / – |
| BYE attribution | A4-DDD | POOLED | all | +0.127 | [−0.251, +0.505] | 0.491 | 0.511 | 0.508 | 0.510 | 169 / 17116 |
| BYE attribution | A5 | POOLED+OL | all | +0.006 | [−0.001, +0.013] | 0.123 | 0.096 | 0.086 | 0.100 | 256 / 28176 |
| BYE attribution | A5 | POOLED-noOL | all | +0.008 | [−0.002, +0.018] | 0.124 | 0.114 | 0.109 | 0.115 | 169 / 17116 |
| BYE attribution | A6a | POOLED | all | +0.120 | [−0.260, +0.499] | 0.518 | 0.537 | 0.534 | 0.537 | 169 / 1776 |
| BYE attribution | A6b | POOLED+OL | all | +0.004 | [−0.004, +0.011] | 0.338 | 0.306 | 0.289 | 0.317 | 256 / 2839 |
| regulars cut 0.65 | A4 | POOLED | all | +0.095 | [−0.131, +0.321] | 0.405 | 0.411 | 0.409 | 0.412 | 229 / – |
| regulars cut 0.65 | A4-DDD | POOLED | all | +0.088 | [−0.137, +0.314] | 0.438 | 0.443 | 0.441 | 0.444 | 229 / 26263 |
| regulars cut 0.65 | A5 | POOLED+OL | all | +0.008 | [+0.001, +0.015] | 0.030 | 0.017 | 0.016 | 0.014 | 315 / 38273 |
| regulars cut 0.65 | A5 | POOLED-noOL | all | +0.011 | [+0.002, +0.020] | 0.027 | 0.017 | 0.018 | 0.015 | 229 / 26263 |
| regulars cut 0.65 | A6a | POOLED | all | +0.090 | [−0.137, +0.318] | 0.429 | 0.436 | 0.432 | 0.435 | 229 / 2793 |
| regulars cut 0.65 | A6b | POOLED+OL | all | +0.006 | [−0.001, +0.013] | 0.144 | 0.113 | 0.107 | 0.102 | 315 / 3954 |
| regulars cut 0.90 | A4 | POOLED | all | −0.078 | [−0.192, +0.036] | 0.174 | 0.178 | 0.176 | 0.178 | 116 / – |
| regulars cut 0.90 | A4-DDD | POOLED | all | −0.092 | [−0.206, +0.021] | 0.109 | 0.110 | 0.108 | 0.110 | 116 / 10576 |
| regulars cut 0.90 | A5 | POOLED+OL | all | +0.009 | [+0.001, +0.018] | 0.039 | 0.028 | 0.017 | 0.020 | 188 / 20420 |
| regulars cut 0.90 | A5 | POOLED-noOL | all | +0.013 | [+0.002, +0.025] | 0.038 | 0.026 | 0.017 | 0.018 | 116 / 10576 |
| regulars cut 0.90 | A6a | POOLED | all | −0.089 | [−0.209, +0.032] | 0.147 | 0.148 | 0.145 | 0.149 | 116 / 1086 |
| regulars cut 0.90 | A6b | POOLED+OL | all | +0.006 | [−0.002, +0.015] | 0.155 | 0.132 | 0.102 | 0.109 | 188 / 2025 |
| all players | A4 | POOLED | all | +0.091 | [−0.112, +0.294] | 0.367 | 0.382 | 0.374 | 0.378 | 533 / – |
| all players | A4-DDD | POOLED | all | +0.089 | [−0.114, +0.292] | 0.378 | 0.393 | 0.385 | 0.389 | 533 / 83200 |
| all players | A5 | POOLED+OL | all | +0.010 | [+0.002, +0.017] | 0.010 | 0.008 | 0.013 | 0.013 | 639 / 99784 |
| all players | A5 | POOLED-noOL | all | +0.012 | [+0.003, +0.021] | 0.010 | 0.009 | 0.018 | 0.018 | 533 / 83200 |
| all players | A6a | POOLED | all | +0.080 | [−0.124, +0.284] | 0.431 | 0.444 | 0.435 | 0.442 | 533 / 6691 |
| all players | A6b | POOLED+OL | all | +0.006 | [−0.001, +0.013] | 0.105 | 0.100 | 0.120 | 0.120 | 639 / 8126 |
| postseason dropped | A4 | POOLED | all | +0.137 | [−0.243, +0.518] | 0.458 | 0.479 | 0.477 | 0.479 | 156 / – |
| postseason dropped | A4-DDD | POOLED | all | +0.124 | [−0.255, +0.503] | 0.502 | 0.521 | 0.519 | 0.521 | 156 / 16241 |
| postseason dropped | A5 | POOLED+OL | all | +0.006 | [−0.001, +0.014] | 0.113 | 0.098 | 0.083 | 0.093 | 236 / 26727 |
| postseason dropped | A5 | POOLED-noOL | all | +0.008 | [−0.003, +0.019] | 0.140 | 0.142 | 0.130 | 0.143 | 156 / 16241 |
| postseason dropped | A6a | POOLED | all | +0.114 | [−0.266, +0.495] | 0.538 | 0.556 | 0.553 | 0.556 | 156 / 1735 |
| postseason dropped | A6b | POOLED+OL | all | +0.004 | [−0.004, +0.012] | 0.306 | 0.288 | 0.264 | 0.287 | 236 / 2785 |
| next-k plays k=2 | A4 | POOLED | all | +0.352 | [−0.139, +0.842] | 0.105 | 0.160 | 0.152 | 0.161 | 159 / – |
| next-k plays k=2 | A4-DDD | POOLED | all | +0.341 | [−0.148, +0.831] | 0.116 | 0.172 | 0.163 | 0.173 | 159 / 17126 |
| next-k plays k=2 | A5 | POOLED+OL | all | +0.004 | [−0.005, +0.013] | 0.371 | 0.402 | 0.377 | 0.376 | 239 / 28193 |
| next-k plays k=2 | A5 | POOLED-noOL | all | +0.005 | [−0.009, +0.019] | 0.419 | 0.474 | 0.444 | 0.445 | 159 / 17126 |
| next-k plays k=2 | A6a | POOLED | all | +0.334 | [−0.155, +0.823] | 0.126 | 0.181 | 0.171 | 0.178 | 159 / 1776 |
| next-k plays k=2 | A6b | POOLED+OL | all | +0.001 | [−0.009, +0.010] | 0.889 | 0.897 | 0.890 | 0.894 | 239 / 2839 |
| next-k plays k=5 | A4 | POOLED | all | +0.294 | [−0.212, +0.799] | 0.197 | 0.255 | 0.249 | 0.256 | 159 / – |
| next-k plays k=5 | A4-DDD | POOLED | all | +0.288 | [−0.215, +0.792] | 0.206 | 0.262 | 0.257 | 0.264 | 159 / 17126 |
| next-k plays k=5 | A5 | POOLED+OL | all | +0.009 | [+0.001, +0.016] | 0.029 | 0.023 | 0.021 | 0.019 | 239 / 28193 |
| next-k plays k=5 | A5 | POOLED-noOL | all | +0.012 | [+0.001, +0.022] | 0.037 | 0.035 | 0.039 | 0.032 | 159 / 17126 |
| next-k plays k=5 | A6a | POOLED | all | +0.278 | [−0.227, +0.782] | 0.223 | 0.281 | 0.275 | 0.282 | 159 / 1776 |
| next-k plays k=5 | A6b | POOLED+OL | all | +0.006 | [−0.002, +0.014] | 0.136 | 0.123 | 0.115 | 0.113 | 239 / 2839 |
| next-k plays k=10 | A4 | POOLED | all | +0.141 | [−0.239, +0.522] | 0.445 | 0.467 | 0.464 | 0.467 | 159 / – |
| next-k plays k=10 | A4-DDD | POOLED | all | +0.138 | [−0.241, +0.517] | 0.455 | 0.475 | 0.473 | 0.475 | 159 / 17126 |
| next-k plays k=10 | A5 | POOLED+OL | all | +0.008 | [+0.001, +0.015] | 0.035 | 0.023 | 0.017 | 0.019 | 239 / 28193 |
| next-k plays k=10 | A5 | POOLED-noOL | all | +0.009 | [−0.000, +0.019] | 0.069 | 0.055 | 0.051 | 0.051 | 159 / 17126 |
| next-k plays k=10 | A6a | POOLED | all | +0.128 | [−0.253, +0.508] | 0.492 | 0.511 | 0.508 | 0.511 | 159 / 1776 |
| next-k plays k=10 | A6b | POOLED+OL | all | +0.006 | [−0.001, +0.013] | 0.125 | 0.098 | 0.085 | 0.091 | 239 / 2839 |
| V_B broad exposure | A4 | POOLED | all | +0.039 | [−0.030, +0.108] | 0.246 | 0.267 | 0.287 | 0.296 | 159 / – |
| V_B broad exposure | A4-DDD | POOLED | all | +0.040 | [−0.028, +0.109] | 0.228 | 0.247 | 0.267 | 0.276 | 159 / 17126 |
| V_B broad exposure | A6a | POOLED | all | +0.036 | [−0.033, +0.105] | 0.283 | 0.302 | 0.323 | 0.330 | 159 / 1776 |
| V_B broad exposure | A4 | SKILL | all | +0.040 | [−0.110, +0.191] | 0.587 | 0.601 | 0.605 | 0.604 | 30 / – |
| V_B broad exposure | A4-DDD | SKILL | all | +0.043 | [−0.104, +0.191] | 0.557 | 0.564 | 0.570 | 0.567 | 30 / 3766 |
| V_B broad exposure | A4 | FRONT | all | −0.009 | [−0.125, +0.108] | 0.880 | 0.885 | 0.886 | 0.885 | 28 / – |
| V_B broad exposure | A4-DDD | FRONT | all | −0.006 | [−0.120, +0.108] | 0.916 | 0.918 | 0.919 | 0.918 | 28 / 5052 |
| V_B broad exposure | A4 | DB | all | +0.053 | [−0.044, +0.150] | 0.243 | 0.282 | 0.317 | 0.323 | 101 / – |
| V_B broad exposure | A4-DDD | DB | all | +0.054 | [−0.043, +0.150] | 0.238 | 0.276 | 0.309 | 0.316 | 101 / 8308 |
| OL proxy exposure | A4 | OL | all | +0.000 | [−0.056, +0.057] | 0.989 | 0.989 | 0.989 | 0.990 | 80 / – |
| OL proxy exposure | A4-DDD | OL | all | +0.001 | [−0.055, +0.057] | 0.978 | 0.978 | 0.978 | 0.979 | 80 / 11067 |
| OL proxy exposure | A4 | POOLED+OL | all | +0.003 | [−0.055, +0.061] | 0.928 | 0.930 | 0.929 | 0.925 | 239 / – |
| OL proxy exposure | A4-DDD | POOLED+OL | all | +0.004 | [−0.054, +0.062] | 0.893 | 0.896 | 0.894 | 0.888 | 239 / 28193 |
| primary-spec controls | A6a | POOLED | all | +0.125 | [−0.257, +0.507] | 0.503 | 0.522 | 0.519 | 0.522 | 159 / 1087 |
| primary-spec controls | A6b | POOLED+OL | all | +0.003 | [−0.005, +0.011] | 0.434 | 0.416 | 0.386 | 0.412 | 239 / 1731 |
| primary-spec controls | A6a | POOLED | Q1-3 | +0.434 | [−0.270, +1.138] | 0.225 | 0.226 | 0.227 | 0.227 | 159 / 1087 |
| primary-spec controls | A6b | POOLED+OL | Q1-3 | +0.004 | [−0.004, +0.013] | 0.343 | 0.320 | 0.287 | 0.345 | 239 / 1731 |

Team-season clustering (a §6 sensitivity) is the `p team-season` column in every table.


### 2.6 A1 and A2 descriptives by group (DEV)

Share (k / n). A1: did not return (≥ 4 team side plays after his last on-field side play). A2: no injury mention for the player anywhere in the game's pbp `desc` (frozen regex, name match, full game).

| measure | sample | SKILL | OL | FRONT | DB | pooled (3, no OL) | pooled (4) |
|---|---|---|---|---|---|---|---|
| A1 did not return (>=4 side plays after last) | diagnosed (all on-field) | 87.1% (202/232) | 69.2% (74/107) | 74.4% (87/117) | 84.1% (164/195) | 83.3% (453/544) | 81.0% (527/651) |
| A1 sensitivity: counting all side plays incl. no-participation rows | diagnosed (all on-field) | 87.1% (202/232) | 69.2% (74/107) | 74.4% (87/117) | 84.1% (164/195) | 83.3% (453/544) | 81.0% (527/651) |
| A1 did not return (>=4 side plays after last) | diagnosed regulars | 80.0% (24/30) | 72.5% (58/80) | 75.0% (21/28) | 84.2% (85/101) | 81.8% (130/159) | 78.7% (188/239) |
| A1 sensitivity: counting all side plays incl. no-participation rows | diagnosed regulars | 80.0% (24/30) | 72.5% (58/80) | 75.0% (21/28) | 84.2% (85/101) | 81.8% (130/159) | 78.7% (188/239) |
| A1 did not return (>=4 side plays after last) | undiagnosed regulars | 16.1% (605/3767) | 5.6% (617/11068) | 12.2% (616/5052) | 9.8% (811/8308) | 11.9% (2032/17127) | 9.4% (2649/28195) |
| A1 sensitivity: counting all side plays incl. no-participation rows | undiagnosed regulars | 16.1% (606/3767) | 5.6% (617/11068) | 12.2% (616/5052) | 9.8% (812/8308) | 11.9% (2034/17127) | 9.4% (2651/28195) |
| A2 no in-game injury mention (frozen regex, name, full game) | diagnosed (all on-field) | 60.8% (141/232) | 74.8% (80/107) | 70.1% (82/117) | 48.2% (94/195) | 58.3% (317/544) | 61.0% (397/651) |
| A2 sensitivity: no mention by name OR team+jersey (loose regex) | diagnosed (all on-field) | 59.1% (137/232) | 74.8% (80/107) | 68.4% (80/117) | 45.1% (88/195) | 56.1% (305/544) | 59.1% (385/651) |
| A2 no in-game injury mention (frozen regex, name, full game) | diagnosed regulars | 53.3% (16/30) | 72.5% (58/80) | 60.7% (17/28) | 41.6% (42/101) | 47.2% (75/159) | 55.6% (133/239) |
| A2 sensitivity: no mention by name OR team+jersey (loose regex) | diagnosed regulars | 53.3% (16/30) | 72.5% (58/80) | 57.1% (16/28) | 36.6% (37/101) | 43.4% (69/159) | 53.1% (127/239) |
| A2 no in-game injury mention (frozen regex, name, full game) | undiagnosed regulars | 96.5% (3636/3767) | 96.9% (10727/11068) | 95.3% (4815/5052) | 94.5% (7855/8308) | 95.2% (16306/17127) | 95.9% (27033/28195) |
| A2 sensitivity: no mention by name OR team+jersey (loose regex) | undiagnosed regulars | 96.5% (3634/3767) | 96.9% (10727/11068) | 95.3% (4814/5052) | 94.3% (7836/8308) | 95.1% (16284/17127) | 95.8% (27011/28195) |


### 2.7 Game-level descriptive, 2013–2023 DEV games: in-game side snap share minus prior-4 baseline

Regulars here = prior-4 side share ≥ 0.80 with ≥ 2 prior games (no starter flag exists before 2016). Descriptive only; it cannot be split by band.

| sample | seasons | group | n player-games | mean in-game share | mean prior-4 share | mean change | median change |
|---|---|---|---|---|---|---|---|
| diagnosed | 2013-23 | SKILL | 46 | 0.542 | 0.894 | −0.353 | −0.375 |
| diagnosed | 2013-23 | OL | 118 | 0.637 | 0.977 | −0.340 | −0.351 |
| diagnosed | 2013-23 | FRONT | 42 | 0.621 | 0.918 | −0.297 | −0.315 |
| diagnosed | 2013-23 | DB | 144 | 0.581 | 0.943 | −0.362 | −0.358 |
| diagnosed | 2013-23 | POOLED-4 | 350 | 0.600 | 0.945 | −0.345 | −0.353 |
| diagnosed | 2013-15 | SKILL | 13 | 0.508 | 0.907 | −0.399 | −0.378 |
| diagnosed | 2013-15 | OL | 37 | 0.631 | 0.973 | −0.343 | −0.382 |
| diagnosed | 2013-15 | FRONT | 11 | 0.702 | 0.910 | −0.208 | −0.080 |
| diagnosed | 2013-15 | DB | 39 | 0.601 | 0.945 | −0.344 | −0.352 |
| diagnosed | 2013-15 | POOLED-4 | 100 | 0.611 | 0.947 | −0.336 | −0.356 |
| diagnosed | 2016-23 | SKILL | 33 | 0.555 | 0.889 | −0.334 | −0.332 |
| diagnosed | 2016-23 | OL | 81 | 0.640 | 0.979 | −0.338 | −0.350 |
| diagnosed | 2016-23 | FRONT | 31 | 0.592 | 0.921 | −0.328 | −0.353 |
| diagnosed | 2016-23 | DB | 105 | 0.574 | 0.943 | −0.369 | −0.360 |
| diagnosed | 2016-23 | POOLED-4 | 250 | 0.595 | 0.945 | −0.349 | −0.353 |
| undiagnosed | 2013-23 | SKILL | 5767 | 0.849 | 0.883 | −0.033 | −0.002 |
| undiagnosed | 2013-23 | OL | 15479 | 0.964 | 0.975 | −0.011 | +0.000 |
| undiagnosed | 2013-23 | FRONT | 7572 | 0.885 | 0.912 | −0.027 | +0.000 |
| undiagnosed | 2013-23 | DB | 11914 | 0.924 | 0.947 | −0.023 | +0.005 |
| undiagnosed | 2013-23 | POOLED-4 | 40732 | 0.921 | 0.942 | −0.021 | +0.000 |
| undiagnosed | 2013-15 | SKILL | 1678 | 0.860 | 0.890 | −0.031 | +0.000 |
| undiagnosed | 2013-15 | OL | 4194 | 0.966 | 0.980 | −0.013 | +0.000 |
| undiagnosed | 2013-15 | FRONT | 2342 | 0.894 | 0.919 | −0.025 | +0.002 |
| undiagnosed | 2013-15 | DB | 3118 | 0.923 | 0.947 | −0.024 | +0.007 |
| undiagnosed | 2013-15 | POOLED-4 | 11332 | 0.924 | 0.945 | −0.021 | +0.000 |
| undiagnosed | 2016-23 | SKILL | 4089 | 0.845 | 0.880 | −0.035 | −0.002 |
| undiagnosed | 2016-23 | OL | 11285 | 0.964 | 0.974 | −0.010 | +0.000 |
| undiagnosed | 2016-23 | FRONT | 5230 | 0.880 | 0.909 | −0.029 | +0.000 |
| undiagnosed | 2016-23 | DB | 8796 | 0.924 | 0.947 | −0.022 | +0.005 |
| undiagnosed | 2016-23 | POOLED-4 | 29400 | 0.921 | 0.941 | −0.020 | +0.000 |


### 2.8 Diagnosed player-games by group (counts; DEV and SEALED)

| group | DEV all on-field | DEV regulars 0.65 | DEV regulars 0.80 (primary) | DEV regulars 0.90 | SEALED all on-field | SEALED regulars 0.65 | SEALED regulars 0.80 (primary) | SEALED regulars 0.90 |
|---|---|---|---|---|---|---|---|---|
| SKILL | 232 | 65 | 30 | 15 | 93 | 20 | 13 | 5 |
| OL | 107 | 86 | 80 | 72 | 45 | 38 | 32 | 27 |
| FRONT | 117 | 45 | 28 | 21 | 54 | 18 | 9 | 4 |
| DB | 195 | 119 | 101 | 80 | 82 | 46 | 34 | 28 |
| POOLED-3 | 544 | 229 | 159 | 116 | 229 | 84 | 56 | 37 |
| POOLED-4 | 651 | 315 | 239 | 188 | 274 | 122 | 88 | 64 |

## 3. Pipeline checks (PRESPEC §7)

All checks were run before any non-QB statistic was computed or read (`a3_checks.py` → `out/a3_checks.txt`). `a4_stats.py` refuses to run unless they pass.

| # | Check | Result |
|---|---|---|
| 1 | **QB reference.** Same DiD/CR1 code on QB dropbacks of 2016–23 DEV games, frozen `miss` (next 2 team dropbacks) and frozen `violent`; 32 diagnosed QB-games | **+0.157** (independent p 0.32; game-clustered p 0.30, G = 31). Positive: **PASS** (direction only; the sample differs from the frozen frame) |
| 2a | **Cell-aggregated CR1 = row-level `cluster_ols`** (audit/common.py, verbatim), 2×2 and 2×2×2, game and player clusters, on 59k DEV rows | max abs difference 1.5e−16: **PASS** |
| 2b | **Interaction coefficient = cell DiD** for every fit | asserted in all 105 fits in `a4_stats.py` (2×2: coefficient 3; 3-way: coefficient 7): **PASS** |
| 2c | **Label-permutation identity** (observed statistic recomputed from count vectors = cell DiD) | asserted for every primary row: **PASS**. The band-path identity matches the cell DiD to 1e−4 (FRONT 0.4723 vs 0.4722, a time tie), as in a2/y2 |
| 3 | **Counts:** diagnosed regulars by group, DEV and SEALED | §5 and table 2.8. The data layer reproduces 1,001 non-QB on-field diagnosed player-games 2016–23 (DESIGN_NOTES §2) |
| 4 | **Hand-check of `miss`** on 5 random undiagnosed regular DEV player-games (seed 20261102), using an independent naive loop over the raw `team_plays` / `player_plays` | 5/5 agree on every play (330 plays: 1 miss, 12 censored). Full sequences are in `out/a3_miss_handcheck.txt` (git-ignored). I read them by eye: e.g. a SKILL player's last play of drive 21 followed by absence from both plays of drive 23 gives miss = 1, and the play before it (still present later in drive 21) gives 0 |
| – | **A2 consistency:** every diagnosed player-game whose own on-field plays carry `inj_mention` also has a full-game mention | 0 exceptions: **PASS** |

Other diagnostics:
- **Exposure rates.** V_P rates on the undiagnosed reference look plausible: violent plays per starter-game are FRONT 1.11, DB 0.29 and SKILL 0.20 (OL has none by design).
- **Unmatched rows.** 795 of 4.53M DEV player-play rows (0.02%) could not be matched to their team's side sequence and were dropped.

## 4. Deviations and implementation choices

None of these changes a pre-specified definition to improve a result. Each is the closest faithful implementation where the spec could not be applied literally.

1. **SKILL A4 / A4-DDD are not estimable.** The DECIDED × violent cell is empty: only 3 V_P plays among 30 diagnosed regular SKILL player-games, none in a DECIDED band. They are reported as not estimable, and SKILL rows still enter the pooled A4/A4-DDD as specified.
2. **"Tackled for loss" (rusher) and "opponent forced fumble."** `player_plays` has no per-play `tackled_for_loss` flag. I used "any defender on the play is credited with a TFL" and "any defender is credited with a forced fumble", which is the play-level reading in DESIGN_NOTES §3.
3. **Accepted penalties.** I used pbp `penalty_type` as recorded; pbp stores one penalty per play. No PF-type string needed remapping. 2023's "Lowering the Head to Make Forcible Contact" matches `lowering the head`. In 2019, 24 of 461 PF-type plays mention "declined" somewhere in `desc` (possibly another penalty on the same play); they were not filtered.
4. **Disqualification / Ejection.** No "Ejection" `penalty_type` exists in 2016–23, so I used "Disqualification". The penalized player comes from raw pbp `penalty_player_id` on any play of the game, not only his on-field plays. One diagnosed player-game (all splits) was excluded.
5. **Position group for injured player-games.** The listed position at the episode's first row is used for every player-game with a new episode: HEAD, then anyfield, then primary non-head categories, in that priority. Undiagnosed player-games use the weekly-roster position, which is coarse from 2016 (OL/DL/DB). Eight diagnosed player-games have a group/side mismatch (e.g. listed LB, mostly on offense). They are kept: the sequence uses `part_side` and the exposure rule follows the group.
6. **Special teams.** `part_side == "ST"` (no scrimmage snaps) excluded 75 non-QB diagnosed player-games of non-K/P/LS players, beyond the 8 K/P/LS listed in DESIGN_NOTES. None of them is a regular.
7. **"Uninformative" comparator.** "HEAD's own estimate" was read as A4 for A4-DDD and A6a, and A5 (with OL) for A6b.
8. **CR1 p-values and CIs** use the normal reference, as `audit/a2` does. CR1 is computed from per-(cluster, cell) sufficient statistics, which is algebraically identical to the row-level OLS (check 2a); this avoids building 1.2M-row design matrices.
9. **Band-path permutation (A4).**
   - The path source is the donor team's side-of-ball sequence (participation plays) in the donor's game, matched by nearest `game_seconds_remaining`.
   - Target plays include originally-MID plays, as in a2/y2.
   - Donors are drawn within position group, and the pooled statistic sums the within-group permutations.
   - Draws with an empty cell were dropped; the valid counts are reported (e.g. DB 4,656 of 5,000).
10. **Label permutation for A5 without OL** uses its own shuffle within the 3 groups.
11. **Permutation size.** All permutations used **5,000 draws** (runtime was seconds; no reduction needed).
12. **BYE sensitivity.**
    - diagnosed = strict ∪ `newep_bye_head`; appearance is implicit, because the W−2 player-game must exist in participation;
    - bye-attributed HEAD player-games are removed from the undiagnosed and non-head references.
13. **A1.** The threshold counts participation side plays (`team_side_plays_after_last_part`). The `_all` version is shown as a check and is identical to within 2 player-games.
14. **A2 name map.** The map is not stored by the build, so it was rebuilt with the build's exact logic (copied from `build/03_player_plays.py`). The mention search reads raw pbp `desc` of DEV games only. The jersey match (loose regex, team + weekly-roster jersey) is reported as a sensitivity (DESIGN_NOTES §9.3).
15. **Game-level descriptive (2013–23).**
    - Regulars are defined without the started flag, which does not exist before 2016.
    - Side is taken from group (SKILL/OL offense, FRONT/DB defense).
    - The player must have > 0 side snaps.
    - The DQ exclusion is not applied, because the pbp lookup is restricted to 2016+.
16. **QB reference input.** `tables/qb_dropbacks.parquet` was read with a pyarrow `season` filter of 2016–2023 at read time; the frozen table also holds sealed-run rows, and none was surfaced. `tables/conc_episodes.parquet` was **not read at all**: `injury_episodes` reproduces it exactly.
17. **Split file** covers all 2013–2023 games: 2,992 games, SEALED share 0.309. Play-level work uses its 2016–23 subset.
18. **Statistics added for context.** Some statistics are not named in the PRESPEC but are needed to read A4-DDD and A6. They are labelled "component" and have no verdict:
    - the undiagnosed A4-type DiD, by group;
    - the ALL-NON-HEAD A4-type DiD;
    - ALL-NON-HEAD vs undiagnosed.
19. **No Q1–3 sensitivities** were run beyond the primary Q1–3 rows and the Q1–3 primary-spec A6 rows. The PRESPEC lists the sensitivities as pooled and all-quarters.

## 5. SEALED counts (counts only; no outcome computed)

**Games:**

| Seasons | SEALED games | DEV games |
|---|---|---|
| 2016–2023 | 683 | 1,508 |
| 2013–2023 | 924 | 2,068 |

**Diagnosed player-games by group** (on the field in W−1 per participation, HEAD episode the next week, non-QB, not ST-only, no own DQ):

| Group | SEALED regulars (primary, 0.80) | SEALED all on-field | DEV regulars (primary, 0.80) | DEV all on-field |
|---|---|---|---|---|
| SKILL | 13 | 93 | 30 | 232 |
| OL | 32 | 45 | 80 | 107 |
| FRONT | 9 | 54 | 28 | 117 |
| DB | 34 | 82 | 101 | 195 |
| Pooled, no OL | 56 | 229 | 159 | 544 |
| Pooled, with OL | 88 | 274 | 239 | 651 |

The 0.65 and 0.90 cut-offs are in table 2.8.

**Power implication.** The sealed check would have even fewer violent plays than DEV: about 56 pooled regular player-games, against the 159 that produced only 5 DECIDED-violent plays. The S4-type directional checks (A4, A4-DDD, A5) on SEALED would therefore be close to uninformative for A4 and A4-DDD; A5 has more support. The author should weigh this before approving the one-shot run.
