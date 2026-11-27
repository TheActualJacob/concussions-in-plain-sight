# Concussions in Plain Sight

**NFL quarterbacks who finished the game with an undiagnosed concussion.**
Research paper submission for the MIT Sloan Sports Analytics Conference 2027 (American Football track).

Author: Robert Jacob Ryan

## Summary

Using public NFL play-by-play and weekly injury reports (2009–2025), this project
identifies quarterbacks listed with a new concussion the week after a game, and
studies that game.

- **Finishing.** About one in five of these quarterbacks played to the end of the
  game in which they were hurt: 19 of 95 in 2009–2023 with audited labels (20%,
  95% CI 13% to 29%), and 18 of 90 over 2009–2025 with the pre-registered labels
  after a check of exits (21 of 90 by the pre-registered exit rule). In none of
  the 19 was the concussion identified during the game. In the held-out
  2024–2025 seasons 1 of 10 finished (2 of 10 by the pre-registered rule), which
  met the pre-registered criterion of at least one.
- **Injury notes.** The play-by-play has no injury note naming the quarterback in
  52 of the 95 games (55%), and in 18 of the 19 games he finished.
- **Performance after a violent hit (exploratory).** Against a model's expected
  play, diagnosed quarterbacks who stayed in lost 0.24 more expected points added
  per dropback than quarterbacks who were hit but not diagnosed (95% CI 0.13 to
  0.35; 43 games). This comparison was chosen after the pre-registered one proved
  sensitive to single games, and it cannot separate impairment from the kind of
  game in which concussions happen.
- **Removal and the scoreboard (exploratory).** With the pre-registered labels, a
  violent hit raised the chance of removal by 15.5 percentage points more in
  decided games than in close ones (p = 0.037). With corrected labels the
  difference is 7.0 points (95% CI −5.7 to +19.6).
- **Other positions.** In an extension to non-quarterbacks (2016–2023), 19% of 326
  concussed starters finished the game. Their removal showed no clear dependence
  on the score once game timing was accounted for.
- **College football.** A replication with concussion labels that a language
  model extracted from game recaps did not reproduce the performance result
  (+0.08, p = 0.50, 61 games). Its removal estimate was +4.9 points (p = 0.34),
  and 20 of 119 concussed quarterbacks finished. The quality of those labels is
  unverified.

## What changed since the August 2026 version of this page

The first version of this page reported the pre-registered run. An audit of the
2009–2023 labels and exits in November 2026 changed its headline numbers.

| | August 2026 | Now |
|---|---|---|
| Finished the game | 21 of 90 (23%) | 19 of 95 (20%) with corrected labels; 18 of 90 with the pre-registered labels after an exit check |
| No in-game injury note | 77% of games, including every game the quarterback finished | 55% of games when every play is searched; 18 of the 19 he finished |
| Performance after the hit | −0.33 EPA per dropback, described as specific to head injury | −0.24 against expected play. The pre-registered comparison gives −0.26 with corrected labels (p = 0.024) and −0.16 when one repeat concussion is counted separately (p = 0.28). The paper does not claim the gap is specific to head injury. |
| Removal, decided against close games | +15.6 points (p = 0.04) | +7.0 points with corrected labels (95% CI −5.7 to +19.6) |

The reasons are in the paper and in `audit/` and `explore_headlabels/`:

- The pre-registered exit rule read exits from dropbacks only, so it missed three
  quarterbacks who had left while a backup only handed off.
- The pre-registered search for injury notes covered the quarterback's own
  dropbacks. Notes on runs and scrambles were missed.
- Before 2013 the injury report often listed a concussion as "Head". The
  pre-registered rule searched for the word "concussion" and missed 14
  quarterback concussions. Two more were first listed after a bye week, and one
  listing recorded only an in-game evaluation.

## How the analysis was fixed in advance, and what came after

- **The plan.** Every definition and test was developed on 2009–2023 and frozen in
  `prereg/PREREGISTRATION.md` (commit `10e6d66`, 2026-08-07). The frozen runner
  was then run once on 2024–2025 and its output committed verbatim (commit
  `de3fbe2`, the same day, minutes later). The 2024–2025 data were already
  public, so the hold-out depended on our not loading them. `prepare.py` does not
  build those seasons unless a flag is set.
- **The criteria.** The plan named the finishing share and the share of games with
  no injury note as its primary checks, and gave the other two statistics a
  directional check only. All four met their criteria. The plan also named the
  pooled 2009–2025 estimates as its headline numbers.
- **After the run.** The label audit came later, and its corrections were made
  with their effects on the estimates already known. The paper therefore reports
  every statistic under both the pre-registered and the corrected labels, leads
  with the corrected 2009–2023 estimates, and treats the performance and
  scoreboard results as exploratory.
- **The sealed seasons since the run.** The 10 sealed games were checked against
  news reports, to confirm each was a concussion and whether the quarterback
  finished. Listing those games meant re-running the frozen label lookup on
  2024–2025. No statistic has been computed on those seasons since the sealed
  run.
- **The expected-play comparison.** Its plan (`explore_mlbaseline/PRESPEC.md`) was
  written before any model was scored, and after the other performance results
  were known.
- **The non-quarterback extension.** Plan `aaa2329`, revised plan `2cb5063`
  (written after a first run on development games), runner fix `52f751d`, and the
  single run on development and sealed games `aff4b0d`. Its sealed games are a
  random 30% of the same seasons.
- **The college-football replication.** Plan `4842f5c` and run `20ec970`.
- **Files added on 2026-11-26.** The audit and robustness folders were committed
  on that date, after the work was done. Git records only the commit date, so
  `EVIDENCE_MANIFEST.tsv` lists each file's SHA-256 and last-modified time. Those
  times are self-reported.

## Repository structure

```
prepare.py              Fixed data preparation: downloads nflverse raw data and
                        builds the analysis tables in tables/ (2009-2023; the
                        sealed 2024-25 seasons need UNSEAL_FINAL=I_UNDERSTAND)
experiments/            Analysis scripts behind the pre-registration (e1-e7)
results/, results.tsv   Their outputs, and the experiment log
prereg/                 The pre-registration, the frozen runner and the verbatim
                        output of the sealed run
audit/                  Audit of the four pre-registered statistics on 2009-2023:
                        exits, injury notes, inference, specification curve,
                        leave-one-out. Summary in ROBUSTNESS_RESULTS.md
explore_headlabels/     The label corrections: RULE.md, RESULTS.md, code, outputs
explore_bigscreen/      A broader screen for unlisted concussions, recall against
                        an independent news search, and checks on the
                        pre-registered performance comparison
explore_mlbaseline/     Performance against expected play: PRESPEC.md, RESULTS.md,
                        scripts 01-07, logs and cached inputs
explore_timing_qb/      Game-clock checks of the quarterback removal estimate
explore_allplays/       The performance comparison counting every quarterback play
                        (its news-matching outputs are withheld)
explore_injuryplay/     Case-by-case check of when finishers were hurt (plan, one
                        script and one output; the rest are news files)
allpos_extension/       Non-quarterback extension: plans, build and analysis code,
                        and the output of its single run (sealed_v2/)
explore_timing/         Game-clock check of the extension's first two tests
explore_injmoment/      Return to the game after a visible injury
explore_decisive/       Event study around the play that decides a game
explore_stakes/         Pre-game playoff stakes
explore_stars/          The highest-paid starters
cfb_extension/          College-football replication: labelling code, plan and
                        run output (prereg_cfb/)
explore_otherinj/       Plans for two side analyses that the paper does not
explore_soccer_injstate/  report; their results are not in this repository
video_coding/           Protocol and play list for a blinded video-coding study,
                        which the paper lists as a next step
EVIDENCE_MANIFEST.tsv   Hash and last-modified time of every file in the audit
                        and robustness folders, including the withheld ones
NOTES.md, program.md    Working notes and research protocol from August 2026
abstract_draft.md,      The abstract as drafted in August 2026. Its numbers are
abstract_ssac2027.pdf,  superseded by the table above
make_abstract_pdf.py
```

## What is not in the repository

- **Raw downloads and large intermediate tables.** The scripts rebuild them from
  the public sources below.
- **News files.** The label audit, the exit checks and the independent news search
  rest on files of news excerpts and links, compiled with AI assistance. They are
  withheld, along with the list of the 10 sealed games used for the news check,
  a few folders marked private, and logs that carry API batch identifiers.
  `EVIDENCE_MANIFEST.tsv` lists each withheld file with its hash. Scripts that
  read those files cannot be rerun from this repository alone; their outputs are
  included.

## Reproducing

Requires Python 3 with pandas, numpy and pyarrow. `explore_mlbaseline/` also needs
scikit-learn, the figure scripts need matplotlib, the abstract PDF needs
reportlab, and the college labelling code calls the Anthropic API.

```
python3 prepare.py                          # downloads nflverse data, builds 2009-2023 tables
python3 experiments/e1_event_study.py       # pre-registered performance comparison
python3 experiments/e2b_did.py              # removal by game state
python3 experiments/e3_power.py             # anchors, fixed effects, lower-body comparison
python3 experiments/e4_injury_mentions.py   # in-game injury notes
python3 experiments/e7_attribution.py       # attribution-window sensitivity
UNSEAL_FINAL=I_UNDERSTAND python3 prepare.py && python3 prereg/final_run.py
                                            # sealed-season build and frozen runner
                                            # (already run once; see prereg/)
python3 audit/a1_fetch_raw_dev.py           # raw 2009-2023 files for the audit and
                                            # the later folders (never 2024-25)
```

In each later folder the scripts are numbered in the order they were run, and
the outputs they produced are in its `out/` folder.

## Data sources

All data is public:

- **nflverse** play-by-play, weekly injury reports, on-field participation and
  contracts (https://github.com/nflverse/nflverse-data), downloaded by
  `prepare.py`, `audit/a1_fetch_raw_dev.py` and the fetch scripts in the
  extension folders.
- **sportsdataverse** college football play-by-play
  (https://github.com/sportsdataverse/sportsdataverse-data), downloaded by
  `cfb_extension/cfb_prepare.py`. The college game recaps are fetched by
  `cfb_extension/cfb_fetch.py` and are not committed.
- **NFL Kaggle competition data** (Punt Analytics; player contact detection) is
  referred to in the working notes for context on head impacts. No result in the
  paper uses it, and it is not redistributed here.

No raw data is committed. `explore_mlbaseline/out/` and a few other `out/`
folders hold cached tables derived from the nflverse files, with ids and numbers
only.
