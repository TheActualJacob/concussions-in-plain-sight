#!/usr/bin/env python3
"""a6_figure.py — forest plot of A4-DDD (DEV, all quarters) by position group and pooled, game-clustered 95% CIs.
Run with /usr/local/bin/python3 -I (matplotlib). Reads out/a4_stats.csv (DEV-only aggregates)."""
import os
import pandas as pd, numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

AN = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(AN, "out")
df = pd.read_csv(os.path.join(OUT, "a4_stats.csv"))
p = df[(df.variant == "primary") & (df.stat == "A4-DDD") & (df.quarters == "all")].set_index("group")
order = [("POOLED", "All three groups (pooled)"), ("SKILL", "Skill offense (RB, WR, TE, FB)"),
         ("FRONT", "Front seven (DL, LB)"), ("DB", "Defensive backs")]
M = "−"


def f(x):
    return f"{x:+.2f}".replace("-", M)


fig, ax = plt.subplots(figsize=(9.6, 4.6), dpi=200)
ys = np.arange(len(order))[::-1]
for y, (g, lab) in zip(ys, order):
    r = p.loc[g]
    n1 = int(r.n_pg_1) if np.isfinite(r.n_pg_1) else int(df[(df.variant == "primary") & (df.stat == "A5") & (df.group == g)
                                                           & (df.quarters == "all")].n_pg_1.iloc[0])
    ax.text(-0.03, y, f"{lab}\n{n1} concussed starter-games", va="center", ha="right", fontsize=8.6,
            transform=ax.get_yaxis_transform())
    if not np.isfinite(r.est):
        ax.text(0.33, y, "not estimable: no violent plays in decided games", va="center", ha="center",
                fontsize=8.2, color="#666666", style="italic",
                bbox=dict(facecolor="white", edgecolor="none", pad=1.5), zorder=4)
        continue
    col = "#1f4e79" if g == "POOLED" else "#4a7fb0"
    ax.plot([r.ci_lo, r.ci_hi], [y, y], color=col, lw=2.0, solid_capstyle="butt")
    ax.plot(r.est, y, marker="D" if g == "POOLED" else "o", ms=8 if g == "POOLED" else 6.5, color=col, zorder=3)
    ax.text(1.02, y, f"{f(r.est)}  [{f(r.ci_lo)}, {f(r.ci_hi)}]\np = {r.p_cl_game:.2f} (clustered)",
            va="center", ha="left", fontsize=8.2, transform=ax.get_yaxis_transform())
ax.axvline(0, color="#999999", lw=1, zorder=0)
ax.set_ylim(-0.6, len(order) - 0.4)
ax.set_xlim(-0.6, 1.25)
ax.set_yticks([])
ticks = [-0.5, -0.25, 0, 0.25, 0.5, 0.75, 1.0]
ax.set_xticks(ticks)
ax.set_xticklabels([f"{t:+.2f}".replace("-", M).replace("+0.00", "0") for t in ticks], fontsize=8.5)
ax.set_xlabel("Extra removal after violent plays in decided vs close games, concussed minus uninjured starters\n"
              "(difference in probability of missing the rest of the drive and the next drive)", fontsize=8.6)
for s in ("top", "right", "left"):
    ax.spines[s].set_visible(False)
fig.suptitle("Concussed non-QB starters: were they taken out more after violent plays when the game was decided?",
             fontsize=10.5, fontweight="bold", x=0.5, y=0.985)
fig.text(0.5, 0.905, "NFL 2016–2023, development games only (70%); estimate and game-clustered 95% CI. "
         "A pattern in public data, not evidence of intent.", ha="center", fontsize=8.2, color="#444444")
fig.text(0.5, 0.035, "Very imprecise: the pooled estimate rests on 5 violent plays in decided games (1 removal). "
         "Permutation p for the pooled row = " + f"{p.loc['POOLED'].p_perm:.3f}" + "; independent p = "
         + f"{p.loc['POOLED'].p_ind:.2f}" + ".", ha="center", fontsize=7.8, color="#444444")
plt.subplots_adjust(left=0.27, right=0.77, top=0.86, bottom=0.22)
fig.savefig(os.path.join(OUT, "allpos_removal_by_group.png"))
print("saved out/allpos_removal_by_group.png")
