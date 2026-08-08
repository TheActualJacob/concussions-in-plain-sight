# program.md — loop spec for "Concussions in Plain Sight"

Target: MIT Sloan SSAC 2027. Abstract (with RESULTS) due Oct 1, 2026; full paper Dec 4, 2026.

## Structure
- `prepare.py` — FIXED. Downloads nflverse raw data, builds tables/. Never edited after 2026-08-07 freeze except for bug fixes logged in NOTES.md.
- `experiments/` — EDITABLE. One script per experiment (e1_*, e2_*, ...). Read tables/, write results/.
- `NOTES.md` — the baton: best findings, refuted list (do-not-re-run), next hypotheses.
- `results.tsv` — append-only log: date, experiment, spec, headline number, keep/discard + reason.
- Sealed lockbox: seasons 2024–2025. prepare.py refuses to build them without env var UNSEAL_FINAL=I_UNDERSTAND.

## Loop rule
Edit an experiment → run → append to results.tsv → keep iff it (a) improves precision or robustness of a finding AND (b) passes its honesty control (placebo, Q1-3 restriction, quiet-snap baseline). A "win" that fails its control is discarded even if the headline number improves.

## Honesty controls (mandatory per experiment)
- E1 family: placebo pseudo-events; pre-trend check; non-head-injury (lower-body) diagnosed games as negative control (leg 2+).
- E2 family: quiet-snap baseline DiD; Q1–3 restriction; non-diagnosed interaction.

## §5 Unseal protocol (pre-register before touching 2024–25)
1. Freeze exact experiment specs (git-style: copy scripts to `prereg/` with SHA-stamped README).
2. Write prereg doc: metrics, all comparison bars, interpretation map for every outcome.
3. Run prepare.py with UNSEAL_FINAL, run frozen scripts ONCE, commit outputs verbatim.
4. No new experiment on sealed windows after unsealing — ever. Analysis of already-produced outputs is allowed; scoring anything new is not.
Timing: unseal in week of Sept 21, 2026, after specs freeze.
