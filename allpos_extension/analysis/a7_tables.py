#!/usr/bin/env python3
"""a7_tables.py — renders out/a4_stats.csv, out/a5_*.csv, out/a1_counts.csv as Markdown tables (out/tables_dev.md),
pasted verbatim into RESULTS_DEV.md §2. Aggregates only; no names."""
import os
import numpy as np, pandas as pd

AN = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(AN, "out")
M = "−"


def f(x, d=3, sign=True):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "n/a"
    s = f"{x:+.{d}f}" if sign else f"{x:.{d}f}"
    return s.replace("-", M)


def fp(x):
    if not np.isfinite(x):
        return "n/a"
    return "<0.001" if x < 0.001 else f"{x:.3f}"


def md(rows, cols):
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


d = pd.read_csv(os.path.join(OUT, "a4_stats.csv"))
L = []
NAME = {"A4": "A4", "A4-DDD": "A4-DDD", "A5": "A5", "A6a": "A6a", "A6b": "A6b"}

L.append("### 2.1 Primary and secondary statistics, pooled (DEV, regulars, primary specification)\n")
L.append("Estimates are differences in the per-play probability of `miss`. CI = game-clustered 95% (normal). "
         f"p-values: independent (e2b z), CR1 clustered by game / player / team-season, permutation "
         f"({int(d.B_perm.iloc[0]):,} draws, seed 20261102; two-sided share |sim| ≥ |obs|). n = player-games (group 1 / reference).\n")
rows = []
p = d[d.variant == "primary"]
for q in ("all", "Q1-3"):
    for st, g in (("A4", "POOLED"), ("A4-DDD", "POOLED"), ("A5", "POOLED+OL"), ("A5", "POOLED-noOL"),
                  ("A6a", "POOLED"), ("A6b", "POOLED+OL")):
        r = p[(p.stat == st) & (p.group == g) & (p.quarters == q)].iloc[0]
        rows.append([st, g, q, f(r.est), f"[{f(r.ci_lo)}, {f(r.ci_hi)}]", fp(r.p_ind), fp(r.p_cl_game), fp(r.p_cl_player),
                     fp(r.p_cl_teamseason), fp(r.p_perm), f(r.perm_null_mean), r.label,
                     f"{int(r.n_pg_1)} / {int(r.n_pg_0) if r.n_pg_0 else '–'}"])
L.append(md(rows, ["stat", "sample", "quarters", "estimate", "95% CI (game)", "p indep", "p game", "p player",
                   "p team-season", "p perm", "perm null mean", "label", "n"]))

L.append("\n\n### 2.2 Heterogeneity by position group (descriptive, not tests; PRESPEC §4)\n")
rows = []
for q in ("all", "Q1-3"):
    for st in ("A4", "A4-DDD", "A5"):
        for g in (["SKILL", "FRONT", "DB"] + (["OL"] if st == "A5" else [])):
            r = p[(p.stat == st) & (p.group == g) & (p.quarters == q)]
            if not len(r):
                continue
            r = r.iloc[0]
            if not np.isfinite(r.est):
                rows.append([st, g, q, "not estimable", "", "", "", "", "", "", str(r.detail).replace("NOT ESTIMABLE: ", ""), ""])
                continue
            rows.append([st, g, q, f(r.est), f"[{f(r.ci_lo)}, {f(r.ci_hi)}]", fp(r.p_ind), fp(r.p_cl_game), fp(r.p_cl_player),
                         fp(r.p_cl_teamseason), fp(r.p_perm), r.label, f"{int(r.n_pg_1)} / {int(r.n_pg_0) if r.n_pg_0 else '–'}"])
L.append(md(rows, ["stat", "group", "quarters", "estimate", "95% CI (game)", "p indep", "p game", "p player",
                   "p team-season", "p perm", "label", "n"]))

L.append("\n\n### 2.3 Cell rates behind the main estimates (miss rate, plays)\n")
rows = []
for st, g, q, var in (("A4", "POOLED", "all", "primary"), ("A4", "POOLED", "Q1-3", "primary"), ("A4", "FRONT", "all", "primary"),
                      ("A4", "FRONT", "Q1-3", "primary"), ("A4", "DB", "all", "primary"),
                      ("A4", "POOLED", "all", "component:undiagnosed"), ("A4", "SKILL", "all", "component:undiagnosed"),
                      ("A4", "FRONT", "all", "component:undiagnosed"), ("A4", "DB", "all", "component:undiagnosed"),
                      ("A4", "POOLED", "all", "component:ALL-NON-HEAD"),
                      ("A5", "POOLED+OL", "all", "primary"), ("A6b", "POOLED+OL", "all", "primary")):
    r = d[(d.stat == st) & (d.group == g) & (d.quarters == q) & (d.variant == var)].iloc[0]
    import re, ast
    dd = ast.literal_eval(re.sub(r"np\.float64\(([^)]*)\)", r"\1", str(r.detail)))
    det = "; ".join(f"{k} {v[0]:.4f} (n={v[1]:,})" for k, v in dd.items())
    rows.append([st, var, g, q, f(r.est), det])
L.append(md(rows, ["stat", "sample", "group", "quarters", "estimate", "cells {cell: (rate, plays)}; V = violent, Q = quiet; 1 = diagnosed/HEAD, 0 = reference"]))

L.append("\n\n### 2.4 Components (context for A4-DDD and A6; same inference)\n")
rows = []
for _, r in d[d.variant.str.startswith("component")].iterrows():
    rows.append([r.stat, r.variant.replace("component:", ""), r.group, r.quarters, f(r.est), f"[{f(r.ci_lo)}, {f(r.ci_hi)}]",
                 fp(r.p_ind), fp(r.p_cl_game), fp(r.p_cl_player), f"{int(r.n_pg_1)} / {int(r.n_pg_0) if r.n_pg_0 else '–'}"])
L.append(md(rows, ["stat", "sample", "group", "quarters", "estimate", "95% CI (game)", "p indep", "p game", "p player", "n"]))

L.append("\n\n### 2.5 Pre-specified sensitivities (independent and clustered p only; PRESPEC §6)\n")
rows = []
s = d[~d.variant.isin(["primary"]) & ~d.variant.str.startswith("component")]
for _, r in s.iterrows():
    if not np.isfinite(r.est):
        rows.append([r.variant, r.stat, r.group, r.quarters, "not estimable", "", "", "", "", "", ""]); continue
    rows.append([r.variant, r.stat, r.group, r.quarters, f(r.est), f"[{f(r.ci_lo)}, {f(r.ci_hi)}]", fp(r.p_ind),
                 fp(r.p_cl_game), fp(r.p_cl_player), fp(r.p_cl_teamseason), f"{int(r.n_pg_1)} / {int(r.n_pg_0) if r.n_pg_0 else '–'}"])
L.append(md(rows, ["sensitivity", "stat", "sample", "quarters", "estimate", "95% CI (game)", "p indep", "p game",
                   "p player", "p team-season", "n"]))
L.append("\nTeam-season clustering (a §6 sensitivity) is the `p team-season` column in every table.")

a = pd.read_csv(os.path.join(OUT, "a5_A1_A2.csv"))
L.append("\n\n### 2.6 A1 and A2 descriptives by group (DEV)\n")
L.append("Share (k / n). A1: did not return (≥ 4 team side plays after his last on-field side play). "
         "A2: no injury mention for the player anywhere in the game's pbp `desc` (frozen regex, name match, full game).\n")
rows = []
for (m, smp), x in a.groupby(["measure", "sample"], sort=False):
    x = x.set_index("group")
    rows.append([m, smp] + [f"{x.loc[g, 'share']:.1%} ({int(x.loc[g, 'k'])}/{int(x.loc[g, 'n'])})"
                            for g in ["SKILL", "OL", "FRONT", "DB", "POOLED-3", "POOLED-4"]])
L.append(md(rows, ["measure", "sample", "SKILL", "OL", "FRONT", "DB", "pooled (3, no OL)", "pooled (4)"]))

gl = pd.read_csv(os.path.join(OUT, "a5_gamelevel_snapshare.csv"))
L.append("\n\n### 2.7 Game-level descriptive, 2013–2023 DEV games: in-game side snap share minus prior-4 baseline\n")
L.append("Regulars here = prior-4 side share ≥ 0.80 with ≥ 2 prior games (no starter flag exists before 2016). "
         "Descriptive only; it cannot be split by band.\n")
rows = []
for _, r in gl.iterrows():
    rows.append([r["sample"], r.era, r.group, int(r.n), f"{r.mean_share:.3f}", f"{r.mean_baseline:.3f}",
                 f(r.mean_delta), f(r.median_delta)])
L.append(md(rows, ["sample", "seasons", "group", "n player-games", "mean in-game share", "mean prior-4 share",
                   "mean change", "median change"]))

c = pd.read_csv(os.path.join(OUT, "a1_counts.csv"))
L.append("\n\n### 2.8 Diagnosed player-games by group (counts; DEV and SEALED)\n")
rows = []
for g in ["SKILL", "OL", "FRONT", "DB", "POOLED-3", "POOLED-4"]:
    r = [g]
    for sp in ("DEV", "SEALED"):
        for cut in ("all", "0.65", "0.8", "0.9"):
            x = c[(c.split == sp) & (c.group == g) & (c.cut.astype(str) == cut)]
            if not len(x) and g == "POOLED-3":
                x = c[(c.split == sp) & c.group.isin(["SKILL", "FRONT", "DB"]) & (c.cut.astype(str) == cut)]
                r.append(int(x.diagnosed_regulars.sum())); continue
            r.append(int(x.diagnosed_regulars.iloc[0]) if len(x) else "–")
    rows.append(r)
L.append(md(rows, ["group", "DEV all on-field", "DEV regulars 0.65", "DEV regulars 0.80 (primary)", "DEV regulars 0.90",
                   "SEALED all on-field", "SEALED regulars 0.65", "SEALED regulars 0.80 (primary)", "SEALED regulars 0.90"]))
with open(os.path.join(OUT, "tables_dev.md"), "w") as fh:
    fh.write("\n".join(L) + "\n")
print("wrote out/tables_dev.md")
