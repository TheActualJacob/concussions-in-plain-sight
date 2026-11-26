"""Semi-synthetic check: plant a known score effect into concussed exits on the REAL band paths of the 326 concussed
player-games and see what the clock-adjusted estimators (strat, reg) recover. g0 = real A5 cells per 5-min bin.
Read-only on the cache; writes only to review_scratch/."""
import sys, os
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from r0_load import *
OUTD = os.path.dirname(os.path.abspath(__file__))
pg, fr, D, U, NH = load()
g1 = np.flatnonzero(D)
g1 = g1[np.isin(g1, fr.pgid.values[(fr.miss.values >= 0)])]
keys = {(str(pg.game_id.iat[k]), str(pg.team.iat[k]), pg.part_side.iat[k]) for k in g1}
P = paths_for(keys)
paths = []
for k in g1:
    gsr, bc = P[(str(pg.game_id.iat[k]), str(pg.team.iat[k]), pg.part_side.iat[k])]
    # regulation only: cut at first increase in gsr (OT restart)
    inc = np.flatnonzero(np.diff(gsr) > 0)
    end = inc[0] + 1 if len(inc) else len(gsr)
    t = 3600 - gsr[:end]
    paths.append((np.minimum(np.floor(t / 300), 11).astype(int), bc[:end]))
det = pd.read_csv(os.path.join(ROOT, "explore_timing/out/t1_bin_detail.csv"))
det = det[(det.stat == "A5") & (det.scheme == "5min") & (det.quarters == "all")].set_index("bin").loc[range(12)]
n0c, n0d, r0c, r0d = det.n_close_g0.values, det.n_dec_g0.values, det.r_close_g0.values, det.r_dec_g0.values

def estimators(cnt):
    """cnt[bin, band(0/1), y(0/1)] for g1 -> unadjusted, strat, reg"""
    n1 = cnt.sum(2); e1 = cnt[:, :, 1]
    # unadjusted
    N1 = n1.sum(0); E1 = e1.sum(0)
    R0c = (n0c * r0c).sum() / n0c.sum(); R0d = (n0d * r0d).sum() / n0d.sum()
    un = (E1[1] / N1[1] - R0d) - (E1[0] / N1[0] - R0c)
    ok = (n1 > 0).all(1)
    r1 = np.where(n1 > 0, e1 / np.maximum(n1, 1), np.nan)
    did = (r1[:, 1] - r0d) - (r1[:, 0] - r0c)
    w = n1.sum(1)
    st = np.nansum((w * did)[ok]) / w[ok].sum()
    H = 1 / (1 / n0c + 1 / n0d + 1 / np.maximum(n1[:, 0], 1) + 1 / np.maximum(n1[:, 1], 1))
    rg = np.nansum((H * did)[ok]) / H[ok].sum()
    return un, st, rg

def simulate(rng, p_inj, h_close, h_dec, mode="hazard", lag=0):
    """Each concussed pg: with prob p_inj an in-game injury at a uniformly random play; after injury the per-play
    removal hazard is h_close or h_dec by the CURRENT band (MID uses h_close). Before injury (and if never injured):
    routine exit with the g0 rate of that bin x band. Rows stop after the exit play."""
    cnt = np.zeros((12, 2, 2))
    for bins, bc in paths:
        n = len(bins)
        tau = rng.integers(0, n) if rng.random() < p_inj else n + 1
        u = rng.random(n)
        for i in range(n):
            b = bc[i]; k = bins[i]
            if i >= tau:
                h = h_dec if b == 1 else h_close
            else:
                h = r0d[k] if b == 1 else r0c[k]
            y = u[i] < h
            if b < 2:
                cnt[k, b, int(y)] += 1
            if y:
                break
    return estimators(cnt)

if __name__ == "__main__":
    rng = np.random.default_rng(7)
    S = 300
    rows = []
    scen = [("null", 0.8, 0.30, 0.30), ("null h=.15", 0.8, 0.15, 0.15), ("null h=.6", 0.8, 0.60, 0.60),
            ("DEC hazard x1.5 (h .15->.225)", 0.8, 0.15, 0.225), ("DEC hazard x2 (h .15->.30)", 0.8, 0.15, 0.30),
            ("DEC hazard x2 (h .30->.60)", 0.8, 0.30, 0.60), ("CLOSE plays-through (h .05 vs .30)", 0.8, 0.05, 0.30),
            ("DEC hazard x3 (h .10->.30)", 0.8, 0.10, 0.30)]
    for name, p, hc, hd in scen:
        x = np.array([simulate(rng, p, hc, hd) for _ in range(S)])
        m, s = x.mean(0), x.std(0, ddof=1)
        rows.append(dict(scenario=name, unadj_mean=m[0], unadj_sd=s[0], strat_mean=m[1], strat_sd=s[1], reg_mean=m[2], reg_sd=s[2],
                         power_strat=np.mean(x[:, 1] / 0.0041 > 1.96), power_reg=np.mean(x[:, 2] / 0.0047 > 1.96)))
        print(rows[-1], flush=True)
    pd.DataFrame(rows).to_csv(os.path.join(OUTD, "r1_sim.csv"), index=False)
