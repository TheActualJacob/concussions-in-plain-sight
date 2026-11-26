#!/usr/bin/env python3
"""A6 (Task 4): S4 definition sensitivity on DEV (frozen tables/).
Grid: bands (CLOSE<=, DECIDED>) in {(.15,.40), (.20,.35) prereg, (.25,.30)} plus a
continuous version (miss ~ violent * |wp-.5|, interaction scaled by the mean
|wp-.5| gap between the prereg DECIDED and CLOSE bands);
removal window in {next 2 (prereg), next 3, rest of game}; wp vs vegas_wp;
all quarters and Q1-3. 95% CIs are game-clustered (CR1).
Writes audit/out/a6_spec_curve_s4_dev.csv and audit/out/spec_curve_s4.png
(figure needs matplotlib)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

db, g, _ = load_tables()
dk = set(zip(g.loc[g.diag == 1, "game_id"], g.loc[g.diag == 1, "passer_player_id"]))
rows = []
for wname, kw in [("next2", dict(k=2)), ("next3", dict(k=3)), ("rest_of_game", dict(k=2, rest_of_game=True))]:
    d2 = removal_frame(db, **kw)
    d2 = d2[[k in dk for k in zip(d2.game_id, d2.passer_player_id)]].copy()
    for wpcol in ("wp", "vegas_wp"):
        d2["lev"] = (d2[wpcol] - 0.5).abs()
        for q in ("all", "Q1-3"):
            dq = d2[d2.qtr <= 3] if q == "Q1-3" else d2
            for bname, (c, dcut) in [("15/40", (.15, .40)), ("20/35", (.20, .35)), ("25/30", (.25, .30))]:
                x = dq.assign(band=band(dq["lev"], c, dcut))
                x = x[x.band != "MID"]
                r = did_cells(x)
                v = x.violent.values; de = (x.band == "DECIDED").astype(int).values
                X = np.column_stack([np.ones(len(x)), v, de, v * de])
                b, se, G = cluster_ols(x.miss.values, X, x.game_id.values)
                rows.append(dict(window=wname, wp=wpcol, quarters=q, bands=bname, est=b[3], se_cl=se[3],
                                 p_cl=pval(b[3] / se[3]), p_indep=r["p"], n_viol_decided=r["cells"][("DECIDED", 1)],
                                 n_viol_close=r["cells"][("CLOSE", 1)], G=G))
            x = dq[dq["lev"].notna()]
            ref = x.assign(band=band(x["lev"]))
            gap = ref.loc[ref.band == "DECIDED", "lev"].mean() - ref.loc[ref.band == "CLOSE", "lev"].mean()
            v = x.violent.values; L = x["lev"].values
            X = np.column_stack([np.ones(len(x)), v, L, v * L])
            b, se, G = cluster_ols(x.miss.values, X, x.game_id.values)
            rows.append(dict(window=wname, wp=wpcol, quarters=q, bands=f"continuous(x{gap:.2f})",
                             est=b[3] * gap, se_cl=se[3] * gap, p_cl=pval(b[3] / se[3]), p_indep=np.nan,
                             n_viol_decided=np.nan, n_viol_close=np.nan, G=G))
R = pd.DataFrame(rows)
R["prereg"] = ((R.window == "next2") & (R.wp == "wp") & (R.quarters == "all") & (R.bands == "20/35")).astype(int)
R.to_csv(os.path.join(OUT, "a6_spec_curve_s4_dev.csv"), index=False)
print("=== A6: S4 specification curve, DEV diagnosed games ===")
print(R.sort_values("est").to_string(index=False, float_format=lambda v: f"{v:+.4f}" if abs(v) < 10 else f"{v:.0f}"))
for q in ("all", "Q1-3"):
    s = R[R.quarters == q]
    print(f"\n[{q}] specs: {len(s)} | positive: {(s.est>0).sum()} | p_cl<0.05: {(s.p_cl<0.05).sum()} | "
          f"p_cl<0.10: {(s.p_cl<0.10).sum()} | median est {s.est.median():+.4f} | range [{s.est.min():+.4f}, {s.est.max():+.4f}]")

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
except ImportError:
    print("matplotlib not installed; skipping figure"); sys.exit(0)
fig, axes = plt.subplots(1, 2, figsize=(12, 4.8), sharey=True)
for ax, q in zip(axes, ("all", "Q1-3")):
    s = R[R.quarters == q].sort_values("est").reset_index(drop=True)
    for i, r in s.iterrows():
        col = "#c0392b" if r.prereg else ("#2c6fbb" if r.wp == "wp" else "#7f8c8d")
        mk = {"next2": "o", "next3": "s", "rest_of_game": "^"}[r.window]
        ax.errorbar(i, r.est * 100, yerr=1.96 * r.se_cl * 100, fmt=mk, color=col, ms=6 if r.prereg else 4,
                    elinewidth=1.6 if r.prereg else 0.8, capsize=0)
    ax.axhline(0, color="black", lw=0.7)
    ax.set_title(f"Diagnosed QB-games, {'all quarters' if q=='all' else 'quarters 1-3'} (dev 2009-2023)", fontsize=10)
    ax.set_xlabel("specifications, sorted by estimate")
    ax.set_xticks([])
axes[0].set_ylabel("removal DiD (pp), 95% CI clustered by game")
from matplotlib.lines import Line2D
h = [Line2D([], [], color="#c0392b", marker="o", ls="", label="pre-registered spec"),
     Line2D([], [], color="#2c6fbb", marker="o", ls="", label="wp"),
     Line2D([], [], color="#7f8c8d", marker="o", ls="", label="vegas_wp"),
     Line2D([], [], color="k", marker="o", ls="", label="next 2 dropbacks"),
     Line2D([], [], color="k", marker="s", ls="", label="next 3 dropbacks"),
     Line2D([], [], color="k", marker="^", ls="", label="rest of game")]
axes[1].legend(handles=h, fontsize=8, loc="upper left")
fig.suptitle("S4 specification curve: bands {.15/.40, .20/.35, .25/.30, continuous} x window x wp source", fontsize=10)
fig.tight_layout()
fig.savefig(os.path.join(OUT, "spec_curve_s4.png"), dpi=160)
print("saved audit/out/spec_curve_s4.png")
