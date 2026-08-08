# Concussions in Plain Sight

**Impaired play and scoreboard-dependent removal after head hits in the NFL.**
Research paper submission for the MIT Sloan Sports Analytics Conference 2027 (American Football track).

Author: Robert Jacob Ryan

## Summary

Using only public data (2009–2025), this project shows that NFL concussions are
detectable in play-by-play records before diagnosis:

- **21 of 90 QBs (23%)** finished the game that placed them on the concussion report.
- **77% of those games** — including all 21 finished ones — contain no in-game
  injury annotation in the official play-by-play record.
- QBs later diagnosed declined by **−0.33 EPA per dropback** after their first
  violent hit relative to hit-but-undiagnosed QBs (p < 0.001). The decline is
  head-specific: lower-body-injury games show no excess decline (p = 0.47).
- Removal decisions track stakes where medical need was real: within diagnosed
  games, removal after a violent hit was **+15.6 pp** more likely when the game
  was already decided than when close (p = 0.04); the same comparison across
  all games is null (p = 0.83).

## Repository structure

```
prepare.py              Fixed data preparation: downloads nflverse raw data,
                        builds analysis tables in tables/ (dev window 2009-2023;
                        sealed 2024-25 requires UNSEAL_FINAL=I_UNDERSTAND)
experiments/            Analysis scripts (e1-e7): event studies, DiD, controls,
                        sensitivity checks. Each reads tables/, writes results/
prereg/                 Pre-registration: frozen specs and interpretation map
                        (PREREGISTRATION.md), frozen runner (final_run.py), and
                        the verbatim sealed-run output (OUTPUT_sealed_run.txt)
results/                Experiment outputs (CSV)
results.tsv             Append-only experiment log with keep/discard verdicts
NOTES.md                Working research notes: findings, refuted specs, decisions
program.md              Research protocol, including the sealed-window rules
abstract_draft.md       Abstract text (markdown)
make_abstract_pdf.py    Renders the formatted abstract PDF
abstract_ssac2027.pdf   Formatted abstract
```

## Pre-registration integrity

Specifications were frozen on the 2009–2023 development window. The
pre-registration (specs, statistics, and an interpretation map for every
outcome) was committed **before** the held-out 2024–2025 seasons were built or
touched; the sealed run then executed once and its output was committed
verbatim. The git history preserves this ordering — see the commits
"Pre-registration: …" and "OFFICIAL sealed run …". No analysis has touched
2024–2025 outside that single run.

## Reproducing

Requires Python 3 with pandas, numpy, and pyarrow (reportlab for the PDF).

```
python3 prepare.py                          # downloads nflverse data, builds dev tables
python3 experiments/e1_event_study.py       # performance event study
python3 experiments/e2b_did.py              # removal-vs-leverage DiD + falsification
python3 experiments/e3_power.py             # anchors, FE regression, negative control
python3 experiments/e4_injury_mentions.py   # in-game injury-mention visibility
python3 experiments/e7_attribution.py       # attribution-window sensitivity
UNSEAL_FINAL=I_UNDERSTAND python3 prepare.py && python3 prereg/final_run.py
                                            # sealed-window build + frozen runner
                                            # (already run once; see prereg/)
```

## Data sources

All data is public:

- **nflverse** play-by-play, weekly injury reports, and contracts
  (https://github.com/nflverse/nflverse-data) — downloaded automatically by
  `prepare.py`.
- **NFL Kaggle competition data** (Punt Analytics; player contact detection),
  used for head-impact calibration context: downloadable with a free Kaggle
  account from the respective competition pages. Not redistributed here per
  competition rules.

No raw data is committed to this repository; `prepare.py` rebuilds every
analysis table from the public sources above.
