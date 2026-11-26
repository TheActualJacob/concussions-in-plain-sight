#!/usr/bin/env python3
"""d4_figure.py — event-study figure (non-QB primary events). Reads out/d2_figdata_all.csv only.
Run: /usr/local/bin/python3 -I explore_decisive/d4_figure.py"""
import os
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
d = pd.read_csv(os.path.join(OUT, "d2_figdata_all.csv"))
d = d[(d["sample"] == "nonqb") & (d.comparison == "conc_vs_uninj")].copy()
# bin b < 0 covers [2b, 2b+2) min before the event; b > 0 covers (2b-2, 2b] after it
d["x"] = d["bin"].apply(lambda b: 2 * b + 1 if b < 0 else 2 * b - 1)
MINUS = "−"
fmt = lambda v: (MINUS + f"{abs(v):g}") if v < 0 else f"{v:g}"

fig, ax = plt.subplots(figsize=(8, 4.8), dpi=150)
ax.axvspan(-5, 5, color="#e9e8e4", zorder=0, lw=0)
ax.axvline(0, color="#6b6a63", lw=1, ls="--", zorder=1)
col = {"concussed": "#2a78d6", "uninjured": "#eb6834"}
off = {"concussed": -0.18, "uninjured": 0.18}
for g in ("uninjured", "concussed"):
    s = d[d.group == g].sort_values("x")
    y = 100 * s.rate; e = 100 * 1.96 * s.se
    lo = (y - e).clip(lower=0); hi = y + e
    for side in (s.x < 0, s.x > 0):
        ax.plot(s.x[side] + off[g], y[side], color=col[g], lw=2, marker="o", ms=6, zorder=3,
                mec="white", mew=1.2, label=None)
    ax.vlines(s.x + off[g], lo, hi, color=col[g], lw=1.2, alpha=0.8, zorder=2)
# direct labels + legend
ax.plot([], [], color=col["concussed"], lw=2, marker="o", ms=6, label="Concussed regulars (54 player-games)")
ax.plot([], [], color=col["uninjured"], lw=2, marker="o", ms=6, label="Uninjured regulars (10,391 player-games)")
ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, frameon=False, fontsize=9, borderaxespad=0.2)
ax.set_xticks(range(-10, 11, 2))
ax.set_xticklabels([fmt(v) for v in range(-10, 11, 2)])
ax.set_xlim(-10.6, 10.6)
yt = ax.get_yticks()
ax.set_yticks(yt); ax.set_yticklabels([fmt(v) for v in yt])
ax.set_ylim(bottom=-0.3)
ax.set_xlabel("Game minutes relative to the decisive score or turnover (2-minute bins)")
ax.set_ylabel("Removal rate per play (%)")
fig.suptitle("Removal around the moment a game becomes decided", fontsize=11, x=0.01, ha="left")
ax.text(0.15, 0.90, "event", transform=ax.get_xaxis_transform(), fontsize=8, color="#6b6a63", va="top")
ax.text(-4.85, 0.97, "primary ±5-min window", transform=ax.get_xaxis_transform(), fontsize=8, color="#6b6a63", va="top")
for sp in ("top", "right"):
    ax.spines[sp].set_visible(False)
ax.grid(axis="y", color="#e2e1dc", lw=0.6); ax.set_axisbelow(True)
fig.text(0.01, 0.01, "Points: per-play miss rate in the bin; bars: 95% CI clustered by game. Player-games = primary at-risk set "
         "(on field in the 5 min before the event).\nBins beyond " + MINUS + "5 min are biased low by construction (being on field in the "
         "5-min pre-window partly rules out an earlier removal). 2016" + "–" + "2023, exploratory.", fontsize=7, color="#6b6a63")
fig.tight_layout(rect=(0, 0.07, 1, 1))
fig.savefig(os.path.join(OUT, "fig_event_study.png"))
print("saved")
