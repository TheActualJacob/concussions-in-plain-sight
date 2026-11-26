#!/bin/sh
# Re-runs the scoreboard (S4) audit. DEV 2009-2023 only; nothing reads tables/, prereg/ data or 2024-25 files.
# SB_CACHE: optional scratch parquet of the dev pbp subset (written by c1, read by the rest; raw files otherwise).
set -e
cd "$(dirname "$0")/../.."
PY=/usr/local/bin/python3
export SB_CACHE="${SB_CACHE:-${TMPDIR:-/tmp}/sb_audit_pbp_dev.parquet}"
$PY -W ignore audit/scoreboard_audit/c1_reproduce.py       > audit/scoreboard_audit/out/c1_reproduce.txt
$PY -W ignore audit/scoreboard_audit/c2_labels.py          > audit/scoreboard_audit/out/c2_labels.txt
$PY -W ignore audit/scoreboard_audit/c3_dropbacks.py       > audit/scoreboard_audit/out/c3_dropbacks.txt
$PY -W ignore audit/scoreboard_audit/c3b_nullified.py      > audit/scoreboard_audit/out/c3b_nullified.txt
$PY -W ignore audit/scoreboard_audit/c4_removal.py         > audit/scoreboard_audit/out/c4_removal.txt
$PY -W ignore audit/scoreboard_audit/c5_bands_inference.py > audit/scoreboard_audit/out/c5_bands_inference.txt
$PY -W ignore audit/scoreboard_audit/c6_combined.py        > audit/scoreboard_audit/out/c6_combined.txt
$PY -W ignore audit/scoreboard_audit/c7_era.py             > audit/scoreboard_audit/out/c7_era.txt
echo done
