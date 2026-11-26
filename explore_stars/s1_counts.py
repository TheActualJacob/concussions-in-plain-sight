#!/usr/bin/env python3
"""s1_counts.py — PRE-OUTCOME step: star construction, match rates, counts and power (plan: explore_stars/PLAN.md).
Uses only the censoring flag (miss >= 0), band codes, clock and event windows; no miss value is tabulated.
Run: /opt/homebrew/bin/python3 -I explore_stars/s1_counts.py"""
import sys, os, time
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scommon import *

t0 = time.time()
sys.stdout = Tee(os.path.join(OUT, "s1_log.txt"))
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40)
pg, fr, seq, base = load_base()
pg, ps, info = build_stars(pg, base)
print(f"contract rows: file {info['n_contract_rows_all']:,}; used (0 < year_signed <= 2023) {info['n_contract_rows_used']:,}; "
      f"link source {info['link_src']}")
print("implied cap by signing year ($M):", {int(k): round(v, 1) for k, v in info["cap"].items() if k >= 2008})
print(f"DB player-games resolved by contract-position fallback: {info['n_db_fallback']}")

D = base & pg.conc.values.astype(bool)
U = base & pg.uninj.values.astype(bool)
print(f"\nbase regular player-games {base.sum():,}; concussed {D.sum()}; uninjured {U.sum():,}")

# ---------------- match rates
ps["matched"] = ps.ckey.notna()
mr = ps.groupby("season").matched.mean()
print(f"\nContract match (contract in force, year_signed <= season), ranking-pool player-seasons: "
      f"{ps.matched.mean():.3f} ({ps.matched.sum():,}/{len(ps):,})")
print("  by season:", {int(k): round(v, 3) for k, v in mr.items()})
print("  by group:", {k: round(v, 3) for k, v in ps.groupby("rgrp").matched.mean().items()})
cm = pg.loc[D, "ckey"].notna()
print(f"  concussed player-games with a contract: {cm.mean():.3f} ({cm.sum()}/{D.sum()})")
anyc = pg.loc[D, "gsis_id"].isin(load_contracts(pd.read_parquet(os.path.join(RAW, 'players.parquet'),
                                                                columns=['gsis_id', 'otc_id']))[0].gsis_link)
print(f"  concussed player-games whose player has ANY contract row (<= 2023): {anyc.mean():.3f}")
stale = (pg.loc[D, "season"] - pg.loc[D, "cyear"])
print(f"  concussed: years since contract signed: median {stale.median():.0f}, share >= 4 yrs {np.mean(stale >= 4):.3f}")

# ---------------- star shares
pool = ps.groupby(["rgrp", "season"]).size()
print(f"\nRanking pools: {len(pool)} group-seasons, size median {int(pool.median())} (min {pool.min()}, max {pool.max()})")
for col in ["star_c", "star_c_lag1", "star_c_drop", "star_r1", "star_snap"]:
    print(f"  {col}: share of ranking-pool player-seasons {ps[col].mean():.3f}")

rows = []
for col in ["star_c", "star_c_lag1", "star_c_drop", "star_r1", "star_snap"]:
    m = pg[col].fillna(False).astype(bool).values
    valid = pg["valid_c_drop"].fillna(False).astype(bool).values if col == "star_c_drop" else np.ones(len(pg), bool)
    rows.append(dict(definition=col, conc_star=int((D & m & valid).sum()), conc_nonstar=int((D & ~m & valid).sum()),
                     uninj_star=int((U & m & valid).sum()), uninj_nonstar=int((U & ~m & valid).sum())))
cnt = pd.DataFrame(rows)
print("\nCounts of player-games (before any outcome):")
print(cnt.to_string(index=False))
cnt.to_csv(os.path.join(OUT, "s1_counts.csv"), index=False)
print("\nConcussed player-games by group x primary star:")
print(pd.crosstab(pg.loc[D, "rgrp_ps"], pg.loc[D, "star_c"].astype(bool), margins=True))
print("\nOverlap among concussed (primary vs secondary):")
print(pd.crosstab(pg.loc[D, "star_c"].astype(bool), [pg.loc[D, "star_r1"].astype(bool), pg.loc[D, "star_snap"].astype(bool)]))

# ---------------- design 1 cell counts
P = fr.pgid.values; B_ = fr.bcode.values; Y_ok = fr.miss.values >= 0; K = fr.bin5.values


def d1_counts(starcol, valid=None):
    s = pg[starcol].fillna(False).astype(bool).values
    v = np.ones(len(pg), bool) if valid is None else valid
    out = {}
    for sname, sm in (("star", s), ("nonstar", ~s)):
        m1 = D & sm & v; m0 = U & sm & v
        idx = np.flatnonzero((m1 | m0)[P] & Y_ok & (B_ < 2) & (K >= 0))
        h = m1[P[idx]].astype(int); b = B_[idx].astype(int); k = K[idx]
        n = np.bincount(k * 4 + b * 2 + h, minlength=13 * 4).reshape(13, 4)
        keep = (n > 0).all(1)
        r = keep[k]
        c_close = len(np.unique(P[idx][r & (h == 1) & (b == 0)]))
        c_dec = len(np.unique(P[idx][r & (h == 1) & (b == 1)]))
        npg = len(np.unique(P[idx][r & (h == 1)]))
        out[sname] = dict(n_conc_pg=npg, conc_pg_close=c_close, conc_pg_dec=c_dec, conc_rows_close=int(n[keep, 1].sum()),
                          conc_rows_dec=int(n[keep, 3].sum()), bins_kept=int(keep.sum()), bins_dropped=str(list(np.flatnonzero((n > 0).any(1) & ~keep))))
    return out


# ---------------- design 2 counts
fwd = forward_events(seq)
plc = placebo_events(seq, fwd)
ngames = seq.game_id.nunique()
print(f"\nEvents: games {ngames:,}; forward crossings {len(fwd):,}; placebo score changes {len(plc):,}")
print(f"  forward event time (min): median {np.median(fwd.t_e) / 60:.1f}, IQR {np.percentile(fwd.t_e, 25) / 60:.1f}-{np.percentile(fwd.t_e, 75) / 60:.1f}")
print(f"  placebo event time (min): median {np.median(plc.t_e) / 60:.1f}, IQR {np.percentile(plc.t_e, 25) / 60:.1f}-{np.percentile(plc.t_e, 75) / 60:.1f}")
fwd.to_csv(os.path.join(OUT, "s1_forward_events.csv"), index=False)
plc.to_csv(os.path.join(OUT, "s1_placebo_events.csv"), index=False)


def d2_counts(starcol, ev, valid=None):
    s = pg[starcol].fillna(False).astype(bool).values
    v = np.ones(len(pg), bool) if valid is None else valid
    idx, per = window_rows(fr, ((D | U) & v)[P], ev)
    p = P[idx]
    out = {}
    for sname, sm in (("star", s), ("nonstar", ~s)):
        r1 = (D & sm & v)[p]
        out[sname] = dict(conc_pg_atrisk=len(np.unique(p[r1])), conc_pg_pre=len(np.unique(p[r1 & (per == 0)])),
                          conc_pg_post=len(np.unique(p[r1 & (per == 1)])), conc_rows_pre=int((r1 & (per == 0)).sum()),
                          conc_rows_post=int((r1 & (per == 1)).sum()),
                          un_rows_pre=int(((U & sm & v)[p] & (per == 0)).sum()), un_rows_post=int(((U & sm & v)[p] & (per == 1)).sum()),
                          un_pg_atrisk=len(np.unique(p[(U & sm & v)[p]])))
    return out


# ---------------- power
SE_FULL, N_FULL = 0.0047, 326     # explore_timing A5 same-clock regression SE (game clusters), 326 concussed pg
PC, PU, DEFF = 0.035, 0.005, 1.5
prow = []
for col in ["star_c", "star_c_lag1", "star_c_drop", "star_r1", "star_snap"]:
    valid = pg["valid_c_drop"].fillna(False).astype(bool).values if col == "star_c_drop" else None
    c1 = d1_counts(col, valid)
    se_s = SE_FULL * np.sqrt(N_FULL / max(c1["star"]["n_conc_pg"], 1))
    se_n = SE_FULL * np.sqrt(N_FULL / max(c1["nonstar"]["n_conc_pg"], 1))
    se_t = np.hypot(se_s, se_n)
    small1 = min(c1["star"]["conc_pg_close"], c1["star"]["conc_pg_dec"])
    prow.append(dict(definition=col, design="D1 same-clock", star_conc_pg=c1["star"]["n_conc_pg"], nonstar_conc_pg=c1["nonstar"]["n_conc_pg"],
                     star_smaller_cell_pg=small1, star_rows_close=c1["star"]["conc_rows_close"], star_rows_dec=c1["star"]["conc_rows_dec"],
                     star_bins_kept=c1["star"]["bins_kept"], star_bins_dropped=c1["star"]["bins_dropped"],
                     se_star=se_s, se_nonstar=se_n, se_triple=se_t, mde_star=2.8 * se_s, mde_triple=2.8 * se_t,
                     informative=small1 >= 40))
    for evname, ev in (("D2 event study", fwd), ("D2 placebo", plc)):
        c2 = d2_counts(col, ev, valid)
        ses = {}
        for sname in ("star", "nonstar"):
            x = c2[sname]
            var = PC * (1 - PC) * (1 / max(x["conc_rows_pre"], 1) + 1 / max(x["conc_rows_post"], 1)) + \
                  PU * (1 - PU) * (1 / max(x["un_rows_pre"], 1) + 1 / max(x["un_rows_post"], 1))
            ses[sname] = np.sqrt(DEFF * var)
        small2 = min(c2["star"]["conc_pg_pre"], c2["star"]["conc_pg_post"])
        se_t = np.hypot(ses["star"], ses["nonstar"])
        prow.append(dict(definition=col, design=evname, star_conc_pg=c2["star"]["conc_pg_atrisk"], nonstar_conc_pg=c2["nonstar"]["conc_pg_atrisk"],
                         star_smaller_cell_pg=small2, star_rows_close=c2["star"]["conc_rows_pre"], star_rows_dec=c2["star"]["conc_rows_post"],
                         star_bins_kept=np.nan, star_bins_dropped="", se_star=ses["star"], se_nonstar=ses["nonstar"], se_triple=se_t,
                         mde_star=2.8 * ses["star"], mde_triple=2.8 * se_t, informative=small2 >= 40))
pw = pd.DataFrame(prow)
print("\nPower (pre-outcome). D1: rows_close/rows_dec = concussed CLOSE/DECIDED rows in retained bins; "
      "D2: = concussed pre/post rows. SE/MDE in probability units per play.")
print(pw.to_string(index=False, float_format=lambda x: f"{x:.4f}"))
pw.to_csv(os.path.join(OUT, "s1_power.csv"), index=False)

pg[["pgid", "rgrp_ps", "star_c", "star_c_lag1", "star_c_drop", "valid_c_drop", "star_r1", "star_snap", "ckey", "cyear"]] \
    .to_parquet(os.path.join(OUT, "s1_pg_stars.parquet"), index=False)
# private sanity check (names) — git-ignored
nm = pd.read_parquet(os.path.join(RAW, "players.parquet"), columns=["gsis_id", "display_name"]).drop_duplicates("gsis_id")
chk = pg[D].merge(nm, on="gsis_id", how="left")[["season", "rgrp_ps", "display_name", "ckey", "cyear", "star_c", "star_r1", "star_snap"]]
chk.sort_values(["rgrp_ps", "ckey"], ascending=[True, False]).to_csv(os.path.join(PRIV, "s1_concussed_star_check.csv"), index=False)
top = ps.sort_values("ckey", ascending=False).groupby(["rgrp", "season"]).head(3).merge(nm, on="gsis_id", how="left")
top[["season", "rgrp", "display_name", "ckey", "cyear"]].sort_values(["rgrp", "season"]).to_csv(os.path.join(PRIV, "s1_top_paid_check.csv"), index=False)
print(f"\ndone {time.time() - t0:.0f}s")
