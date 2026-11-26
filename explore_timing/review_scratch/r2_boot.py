"""Bootstrap (resample concussed player-games; g0 cells fixed, they are ~40k pgs) of the real-data strat and reg
clock-adjusted A5 estimates, to compare with the CR1 SEs (strat 0.0041, reg 0.0047). Also: within-bin DiD restricted
to Q4 bins (9-11) and to bins 4-11 (where DECIDED overlap exists). Writes only to review_scratch/."""
import sys, os
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from r0_load import *
from r1_sim import estimators, det, n0c, n0d, r0c, r0d
pg, fr, D, U, NH = load()
f = fr[D[fr.pgid.values] & (fr.miss.values >= 0) & (fr.bcode.values < 2)].copy()
# drop OT rows (gsr counts down again in OT): OT rows are those after the first gsr increase within the pg
f = f.sort_values(["pgid", "pos"])
f["inc"] = f.groupby("pgid").game_seconds_remaining.diff().gt(0).astype(int).groupby(f.pgid).cumsum()
f = f[f.inc == 0]
f["bin"] = np.minimum(np.floor((3600 - f.game_seconds_remaining) / 300), 11).astype(int)
ids = f.pgid.unique()
C = np.zeros((len(ids), 12, 2, 2))
ix = pd.Series(np.arange(len(ids)), index=ids)
np.add.at(C, (ix[f.pgid].values, f.bin.values, f.bcode.values.astype(int), f.miss.values.astype(int)), 1)
print("real (reg-time only):", np.round(estimators(C.sum(0)), 5))
rng = np.random.default_rng(11)
bs = np.array([estimators(C[rng.integers(0, len(ids), len(ids))].sum(0)) for _ in range(4000)])
print("bootstrap SD  unadj %.4f  strat %.4f  reg %.4f" % tuple(bs.std(0, ddof=1)))
print("bootstrap 2.5/97.5%% strat [%.4f, %.4f]  reg [%.4f, %.4f]" % (*np.nanquantile(bs[:, 1], [.025, .975]), *np.nanquantile(bs[:, 2], [.025, .975])))
# late-game only DiD (where the hypothesis bites) with H weights
cnt = C.sum(0)
for lo, hi in ((4, 11), (6, 11), (9, 11)):
    sel = slice(lo, hi + 1)
    n1 = cnt[sel].sum(2); e1 = cnt[sel][:, :, 1]
    r1 = e1 / n1
    did = (r1[:, 1] - r0d[sel]) - (r1[:, 0] - r0c[sel])
    H = 1 / (1 / n0c[sel] + 1 / n0d[sel] + 1 / n1[:, 0] + 1 / n1[:, 1])
    est = (H * did).sum() / H.sum()
    b = []
    for _ in range(2000):
        cc = C[rng.integers(0, len(ids), len(ids))].sum(0)[sel]
        nn = cc.sum(2); rr = cc[:, :, 1] / np.maximum(nn, 1)
        dd = (rr[:, 1] - r0d[sel]) - (rr[:, 0] - r0c[sel])
        HH = 1 / (1 / n0c[sel] + 1 / n0d[sel] + 1 / np.maximum(nn[:, 0], 1) + 1 / np.maximum(nn[:, 1], 1))
        b.append((HH * dd).sum() / HH.sum())
    b = np.array(b)
    print(f"bins {lo}-{hi}: g1 events CLOSE {int(e1[:,0].sum())} / rows {int(n1[:,0].sum())}, DEC {int(e1[:,1].sum())} / {int(n1[:,1].sum())};"
          f" H-weighted DiD {est:+.4f}  boot SD {b.std(ddof=1):.4f}  95% [{np.quantile(b,.025):+.4f}, {np.quantile(b,.975):+.4f}]")
# events in the early bins that carry strat weight
print("g1 DEC rows/events bins 0-3:", cnt[:4, 1].sum(1).astype(int), cnt[:4, 1, 1].astype(int))
