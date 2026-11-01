# Pre-registration: college football replication (CFB 2014–2025)

**Committed BEFORE the official run. Date: 2026-11-01.**
Project: "Concussions in Plain Sight" (SSAC 2027), out-of-sample replication of the NFL design in FBS football.
The NFL pre-registration (`prereg/PREREGISTRATION.md`) and its sealed run are untouched. Nothing here reads 2024–2025 NFL data.

## Design decisions (made by the author before any real-label result was computed)
1. **Primary labels: broad** (confirmed concussion + probable head injury in the target game; 119 QB-games). **Strict** (explicit concussion only; 50) is a pre-declared sensitivity check.
2. **One run on all of 2014–2025.** No CFB holdout: every specification is ported unchanged from the frozen NFL spec, so nothing is tuned on CFB.
3. **Hand-check after the run, under a rule fixed now** (see below).

## Labels (frozen inputs)
CFB has no public injury reports that name the injury and no injury annotations in play-by-play, so labels come from text:
- Text: ESPN game summaries (AP recaps) for each starter's game and the team's next game, trimmed to passages around the QB and injury language (`textutil.py`); keyword pre-filter `tight_filter()`.
- Labeler: Claude Opus 5.5, prompt v2 (`label.py`, extraction only, verbatim evidence quote checked in code), Batch API run `msgbatch_01AdoU72XcMXmNBc4XPcWEvE` (5,366 calls, all succeeded).
- Validation before CFB: on 300 NFL dev-window QB-games (2009–2023, 78 diagnosed), prompt v2 recalled 95% of injury-report concussions where text existed (98% exited / 87% finished), with 0 real false alarms (`evaluate.py`). Prompt v2's rules were refined on those same cases, so those numbers are optimistic.
- Filter audit: 0 head-injury labels in a random 5% (678) of filter-dropped games.

Frozen input files (git-ignored; SHA-256 recorded here so they cannot change after commitment):

| file | sha256 |
|---|---|
| cache/labels_cfb_v2_claude-opus-5-5.jsonl | ea77f4c3482b611cca9e5163d6c7ac5dd5d1f2a40d74d30adda1813858e40e5b |
| cache/cfb_labelset.parquet | 4fb5156113ce05f24de3c5583e82522f2eda61bc463cf0bbd7cab7b0c2dba7e0 |
| cache/cfb_games.parquet | 61b31066ab4a6f260d8fe35de9c14b5bed8a530f47f4d9532428e925b64e0490 |
| cache/cfb_dropbacks.parquet | 09333d89d615a49e499c3df76793b4e7b271c25cb19b1022de4769ce5a468b8a |

## Ported specifications (NFL spec → CFB)
- Statistics code: `e1()` and `e2b()` copied **verbatim** from `prereg/final_run.py` into `stats_frozen.py` (diff-verified). Port check (`port_check_nfl.py`, NFL 2009–2023 only) reproduces the NOTES dev values exactly: E1 −0.3325 (n=35, z=−3.15); diagnosed DiD +0.1548 (p=0.054).
- Data: sportsdataverse `espn_cfb_pbp`, FBS teams (≥8 games in season), 629,456 dropbacks (`cfb_prepare.py`).
- Dropback: pass attempt or sack with an identified passer. Outcome: play EPA (`qb_epa` ← cfbfastR `EPA`). Win probability: possession team's `wp_before`.
- Violent event: sack, OR Roughing the Passer, OR Unnecessary Roughness / Targeting on the defense. Targeting replaces the NFL's Lowering-the-Head foul.
- Diagnosed: the labeled QB-game itself (labels attribute timing directly), replacing the NFL's W+1 injury-report attribution.
- Event anchor, ≥3 dropbacks each side, exit, removal outcome (absent from the team's next 2 dropbacks) and leverage bands (CLOSE |wp−0.5|≤0.20; DECIDED >0.35): unchanged.

## Pre-registered statistics
- **C1** labeled QB-games: count; finished-game share.
- **C2** share of labeled QB-games with no injury text in the QB's own play-by-play (descriptive; CFB play-by-play carries essentially no injury annotations).
- **C3 (primary)** E1 DIAG−STAY difference in post-event EPA/dropback delta, broad labels. Sensitivities: **C3-FE** (same deltas, OLS with season fixed effects, HC1 SE: label rates fall after 2019); **C3 strict**.
- **C3-NEG** negative control: E1 for QB-games with a lower-body injury labeled in that game vs hit-but-unlabeled games (expected null).
- **C4 (primary)** diagnosed-game removal DiD (excess removal after violent vs quiet snaps, DECIDED−CLOSE), broad labels. Sensitivities: **C4-DDD** (diagnosed DiD minus the same DiD in undiagnosed games); **C4 strict**.
- **C4-NULL** all-games Q1–3 DiD.

## Already observed before commitment (disclosed)
- Label-summary counts: 119 broad / 50 strict; among broad labels 83% exited and 17% finished under the label-summary exit flag (this is C1 in substance).
- Sample sizes: 61 broad / 28 strict E1-eligible; diagnosed violent snaps 66 CLOSE / 87 DECIDED.
- **C4-NULL does not use labels, so its real value appeared in the plumbing check: +0.0068 (z=2.65, p≈0.008).** Unlike the NFL (+0.0001, p=0.96), CFB shows a small population-wide garbage-time removal pattern. Across 40 label permutations the frozen C4 averaged −0.003 (sd 0.045) against an undiagnosed-game DiD of about +0.010, so the bias it induces in C4 is about 1 point against an NFL effect of 15.5 points. C4 stays primary as frozen; C4-DDD was added for this reason before any real-label statistic was computed.
- Plumbing check (`PLUMBING=1`, all labels permuted) outputs only. No real-label C3/C4 value has been computed.

## Interpretation map (stated in advance)
- **C3:** *replicates* if DIAG−STAY < 0 with p < 0.05; *directionally consistent* if < 0 with p ≥ 0.05; *does not replicate* if ≥ 0. Label error (unlabeled concussions in STAY, about 1/3 if CFB's true rate matches the NFL's) biases C3 toward zero.
- **C3-NEG:** if LOWER−STAY < 0 with p < 0.05, head-specificity is not supported in CFB and C3 is reported with that caveat.
- **C4:** *replicates* if > 0 with p < 0.05; *consistent* if > 0; *does not replicate* if ≤ 0. If C4 replicates but C4-DDD is not > 0 with p < 0.05, the removal finding is reported as not distinguishable from population garbage-time removal.
- Every statistic is reported, whatever it shows, and next to its NFL value.

## Hand-check rule (fixed now, applied after the run)
The author marks the 80 cases in `cache/review_cfb_sample.md` (40 head-injury labels, 20 other-injury/cleared, 20 no-evidence).
- **Precision** = share of the 40 head-injury labels judged correct (a head injury in the target game per the text).
- Precision ≥ 80% (≥ 32/40): broad stays primary. Precision < 80%: **strict becomes primary** and broad is reported as secondary.
- If ≥ 3 of the 20 no-evidence cases contain a target-game head injury, a recall caveat is reported.
- The judgments are not blind to the run's results; the rule is mechanical so they cannot choose the primary tier any other way.

## Commitments
1. One run: `final_run_cfb.py` executes once after this commit; its output is committed verbatim as `OUTPUT_cfb_run.txt`.
2. No relabeling, re-prompting or specification change after the run, except the hand-check rule above. Anything further is labeled exploratory.
