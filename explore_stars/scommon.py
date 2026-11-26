"""scommon.py — loaders, star construction and event construction for explore_stars (plan: explore_stars/PLAN.md).

Reads (never writes) the official v2 POOLED cache, allpos_extension/tables/team_plays.parquet,
allpos_extension/data_raw/{players,snap_counts_*}.parquet and explore_stars/data_raw/historical_contracts.parquet.
Seasons: 2016-2023 for every analysed row; contracts with year_signed > 2023 are dropped at load (asserted);
snap counts are read for prior seasons 2015-2022 only. Nothing here touches `miss` values except the censoring flag
(miss >= 0), which the counts step uses to define the analysable rows."""
import os, sys
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ADIR = os.path.join(ROOT, "allpos_extension", "sealed_v2", "cache", "analysis_POOLED_V2")
TAB = os.path.join(ROOT, "allpos_extension", "tables")
RAW = os.path.join(ROOT, "allpos_extension", "data_raw")
CONTRACTS = os.path.join(HERE, "data_raw", "historical_contracts.parquet")
OUT = os.path.join(HERE, "out")
PRIV = os.path.join(OUT, "private")
os.makedirs(PRIV, exist_ok=True)
SEASONS = list(range(2016, 2024))
assert max(SEASONS) <= 2023
G4 = ["SKILL", "OL", "FRONT", "DB"]
W = 300.0  # event-study half window, seconds


class Tee:
    def __init__(self, p): self.f = open(p, "w"); self.o = sys.stdout
    def write(self, s): self.o.write(s); self.f.write(s)
    def flush(self): self.o.flush(); self.f.flush()


# ------------------------------------------------------------------ base frames
def load_base():
    pg = pd.read_parquet(os.path.join(ADIR, "pg_dev.parquet"))
    assert (pg.pgid.values == np.arange(len(pg))).all()
    assert pg.season.min() >= 2016 and pg.season.max() <= 2023
    fr = pd.concat([pd.read_parquet(os.path.join(ADIR, f"frame_{y}.parquet"),
                                    columns=["pgid", "game_id", "play_id", "game_seconds_remaining", "bcode", "q13", "miss"])
                    for y in SEASONS], ignore_index=True)
    tp = pd.read_parquet(os.path.join(TAB, "team_plays.parquet"),
                         columns=["game_id", "play_id", "season", "is_home", "qtr", "game_seconds_remaining", "wp",
                                  "team_score_diff", "play_type"],
                         filters=[("season", ">=", 2016), ("season", "<=", 2023)])
    assert tp.season.min() >= 2016 and tp.season.max() <= 2023
    tp["game_id"] = tp.game_id.astype(str)
    tq = tp[["game_id", "play_id", "qtr"]].dropna().drop_duplicates()
    assert not tq.duplicated(["game_id", "play_id"]).any()
    otmax = tp[tp.qtr == 5].groupby("game_id").game_seconds_remaining.max()
    otL = dict(zip(otmax.index, np.where(otmax <= 600, 600.0, 900.0)))

    def elapsed(gid, gsr, qtr):
        gsr = np.asarray(gsr, float); qtr = np.asarray(qtr, float)
        L = np.array([otL.get(g, 900.0) for g in gid])
        return np.where(qtr <= 4, 3600 - gsr, np.where(qtr == 5, 3600 + (L - gsr), np.nan))

    fr["game_id"] = fr.game_id.astype(str)
    n0 = len(fr)
    fr = fr.merge(tq, on=["game_id", "play_id"], how="left")
    assert len(fr) == n0
    fr["t"] = elapsed(fr.game_id.values, fr.game_seconds_remaining.values, fr.qtr.values)
    chk = fr.qtr.notna()
    assert ((fr.q13.values[chk] == 1) == (fr.qtr.values[chk] <= 3)).all()
    gsr = fr.game_seconds_remaining.values.astype(float)
    b = np.minimum(np.floor((3600 - gsr) / 300), 11)
    b = np.where(fr.qtr.values == 5, 12, b)
    b = np.where(np.isfinite(fr.qtr.values) & np.isfinite(gsr), b, -1)
    fr["bin5"] = b.astype(np.int64)
    # game sequence (one row per pbp play)
    seq = tp[tp.is_home.astype(bool)].copy()
    assert not seq.duplicated(["game_id", "play_id"]).any()
    seq = seq.sort_values(["game_id", "play_id"]).reset_index(drop=True)
    seq["t"] = elapsed(seq.game_id.values, seq.game_seconds_remaining.values, seq.qtr.values)
    seq["lev"] = (seq.wp - 0.5).abs()
    elig = (pg.in_part & pg.part_side.isin(["O", "D"]) & ~pg.dq & pg.grp.isin(G4)).values
    regular = (pg.part_started & (pg.prev4_n >= 2) & (pg.share4 >= 0.80)).values
    base = elig & regular
    return pg, fr, seq, base


# ------------------------------------------------------------------ stars
def rank_group(pg, players):
    """Ranking position group per player-game (WR, TE, RB, OL, DL, LB, CB, S)."""
    pu = pg.pos_used.astype(str).values; grp = pg.grp.astype(str).values
    pos_pl = pg.gsis_id.map(players.set_index("gsis_id").position).astype(object).values
    out = np.full(len(pg), None, object)
    out[(grp == "SKILL") & (pu == "WR")] = "WR"
    out[(grp == "SKILL") & (pu == "TE")] = "TE"
    out[(grp == "SKILL") & np.isin(pu, ["RB", "FB"])] = "RB"
    out[grp == "OL"] = "OL"
    out[(grp == "FRONT") & np.isin(pu, ["DL", "DE", "DT", "NT"])] = "DL"
    out[(grp == "FRONT") & (pu == "LB")] = "LB"
    db = grp == "DB"
    out[db & (pu == "CB")] = "CB"
    out[db & (pu == "S")] = "S"
    und = db & (pu == "DB")
    out[und & (pos_pl == "CB")] = "CB"
    out[und & np.isin(pos_pl, ["S", "SS", "FS", "SAF"])] = "S"
    return out


def load_contracts(players):
    c = pd.read_parquet(CONTRACTS, columns=["position", "year_signed", "years", "apy", "apy_cap_pct", "otc_id", "gsis_id",
                                            "draft_round"])
    n_all = len(c)
    c = c[(c.year_signed > 0) & (c.year_signed <= 2023)].copy()
    assert c.year_signed.max() <= 2023
    # link: contract gsis_id, else otc_id -> players gsis_id
    pl = players.dropna(subset=["otc_id"]).copy()
    pl["otc_int"] = pd.to_numeric(pl.otc_id, errors="coerce")
    pl = pl.dropna(subset=["otc_int"]).drop_duplicates("otc_int")
    m = dict(zip(pl.otc_int.astype(np.int64), pl.gsis_id))
    via_otc = c.otc_id.map(m)
    c["gsis_link"] = c.gsis_id.where(c.gsis_id.notna() & (c.gsis_id.astype(str) != ""), via_otc)
    c["link_src"] = np.where(c.gsis_id.notna() & (c.gsis_id.astype(str) != ""), "gsis", np.where(via_otc.notna(), "otc", "none"))
    # implied cap per signing year from the rounded apy_cap_pct (rows with pct >= 3% so rounding error < 2%)
    big = c[c.apy_cap_pct >= 0.03]
    cap = (big.apy / big.apy_cap_pct).groupby(big.year_signed).median()
    c["cap_implied"] = c.year_signed.map(cap)
    c["key"] = c.apy / c.cap_implied
    return c, n_all, cap


def contract_in_force(c, pairs, lag=0):
    """pairs: DataFrame gsis_id, season. Returns key (apy/cap) of most recent contract with year_signed <= season - lag
    (ties in year -> largest apy), plus the contract year and position."""
    cc = c.dropna(subset=["gsis_link"])[["gsis_link", "year_signed", "apy", "key", "position", "years"]]
    cc = cc.sort_values(["gsis_link", "year_signed", "apy"])
    res = []
    g = {k: v for k, v in cc.groupby("gsis_link")}
    for gid, s in zip(pairs.gsis_id.values, pairs.season.values):
        d = g.get(gid)
        if d is None:
            res.append((np.nan, np.nan, None, np.nan)); continue
        d = d[d.year_signed <= s - lag]
        if not len(d):
            res.append((np.nan, np.nan, None, np.nan)); continue
        r = d.iloc[-1]
        res.append((r.key, r.year_signed, r.position, r.years))
    out = pairs.copy()
    out[["ckey", "cyear", "cpos", "cyears"]] = pd.DataFrame(res, index=pairs.index)
    return out


def build_stars(pg, base):
    players = pd.read_parquet(os.path.join(RAW, "players.parquet"),
                              columns=["gsis_id", "otc_id", "pfr_id", "position", "draft_round"])
    c, n_all, cap = load_contracts(players)
    pg = pg.copy()
    pg["rgrp"] = rank_group(pg, players)
    b = pg[base].copy()
    # unresolved DB -> contract position, else CB (plan)
    und = b.rgrp.isna() & (b.grp == "DB")
    if und.any():
        cp = c.dropna(subset=["gsis_link"]).sort_values("year_signed").groupby("gsis_link").position.last()
        cpos = b.loc[und, "gsis_id"].map(cp)
        b.loc[und, "rgrp"] = np.where(cpos == "S", "S", "CB")
    n_db_fallback = int(und.sum())
    assert b.rgrp.notna().all(), b[b.rgrp.isna()][["grp", "pos_used"]].value_counts()
    # player-season modal group and side
    ps = (b.groupby(["gsis_id", "season"]).agg(rgrp=("rgrp", lambda s: s.value_counts().index[0]),
                                               side=("part_side", lambda s: s.value_counts().index[0]))
          .reset_index())
    for lag, nm in ((0, "ckey"), (1, "ckey_lag1")):
        ci = contract_in_force(c, ps[["gsis_id", "season"]], lag)
        ps[nm] = ci.ckey.values
        if lag == 0:
            ps["cyear"] = ci.cyear.values; ps["cpos"] = ci.cpos.values; ps["cyears"] = ci.cyears.values

    def star_of(col, drop_unmatched=False):
        out = np.zeros(len(ps), bool); valid = np.ones(len(ps), bool)
        for (gname, s), idx in ps.groupby(["rgrp", "season"]).groups.items():
            v = ps.loc[idx, col].values.astype(float)
            if drop_unmatched:
                ok = np.isfinite(v)
                thr = np.quantile(v[ok], 0.8) if ok.any() else np.inf
                out[ps.index.get_indexer(idx)] = ok & (np.nan_to_num(v, nan=-1) >= thr)
                valid[ps.index.get_indexer(idx)] = ok
            else:
                v0 = np.nan_to_num(v, nan=0.0)
                thr = np.quantile(v0, 0.8)
                out[ps.index.get_indexer(idx)] = v0 >= thr
        return out, valid

    ps["star_c"], _ = star_of("ckey")
    ps["star_c_lag1"], _ = star_of("ckey_lag1")
    ps["star_c_drop"], ps["valid_c_drop"] = star_of("ckey", drop_unmatched=True)
    # secondary A: first-round pick (players, fallback contract file)
    dr = players.set_index("gsis_id").draft_round
    cdr = c.dropna(subset=["gsis_link", "draft_round"]).groupby("gsis_link").draft_round.first()
    r1 = ps.gsis_id.map(dr)
    r1 = r1.where(r1.notna(), ps.gsis_id.map(cdr))
    ps["star_r1"] = (r1 == 1).values
    ps["draft_known"] = r1.notna().values
    # secondary B: prior-season workload
    pfr = players.dropna(subset=["pfr_id"]).drop_duplicates("pfr_id").set_index("pfr_id").gsis_id
    rows = []
    for y in range(2015, 2023):
        sc = pd.read_parquet(os.path.join(RAW, f"snap_counts_{y}.parquet"),
                             columns=["season", "game_type", "pfr_player_id", "offense_pct", "defense_pct"])
        assert (sc.season == y).all()
        sc = sc[sc.game_type == "REG"]
        sc["gsis_id"] = sc.pfr_player_id.map(pfr)
        sc = sc.dropna(subset=["gsis_id"])
        for side, col in (("O", "offense_pct"), ("D", "defense_pct")):
            v = sc[sc[col] > 0].groupby("gsis_id")[col].agg(n50=lambda x: int((x >= 0.5).sum()), mean="mean").reset_index()
            v["season"] = y + 1; v["side"] = side
            rows.append(v)
    pr = pd.concat(rows, ignore_index=True)
    ps = ps.merge(pr, on=["gsis_id", "season", "side"], how="left")
    ps["star_snap"] = ((ps.n50 >= 12) & (ps["mean"] >= 0.90)).fillna(False).astype(bool).values
    info = dict(n_contract_rows_all=n_all, n_contract_rows_used=len(c), cap=cap, n_db_fallback=n_db_fallback,
                link_src=c.link_src.value_counts().to_dict())
    pg = pg.merge(ps[["gsis_id", "season", "rgrp", "star_c", "star_c_lag1", "star_c_drop", "valid_c_drop", "star_r1",
                      "star_snap", "ckey", "cyear"]].rename(columns={"rgrp": "rgrp_ps"}),
                  on=["gsis_id", "season"], how="left")
    assert (pg.pgid.values == np.arange(len(pg))).all()
    return pg, ps, info


# ------------------------------------------------------------------ events
def forward_events(seq):
    """First forward crossing per game: j = first finite-wp play with lev > 0.35 whose preceding finite-wp play has
    lev <= 0.35; event play e = the sequence play immediately before j. Returns game_id, pid_e, t_e, pid_j, t_j."""
    ev = []
    for gid, g in seq.groupby("game_id", sort=False):
        pid = g.play_id.values; lev = g.lev.values; t = g.t.values
        fin = np.flatnonzero(np.isfinite(lev))
        if len(fin) < 2:
            continue
        hit = None
        for a, bb in zip(fin[:-1], fin[1:]):
            if lev[bb] > 0.35 and lev[a] <= 0.35:
                hit = bb; break
            if lev[a] > 0.35:      # game already decided before any crossing (should not happen at kickoff)
                break
        if hit is None or hit == 0:
            continue
        e = hit - 1
        if not np.isfinite(t[e]):
            continue
        ev.append((gid, pid[e], t[e], pid[hit], t[hit]))
    return pd.DataFrame(ev, columns=["game_id", "pid_e", "t_e", "pid_j", "t_j"])


def placebo_events(seq, fwd):
    """Score changes that do not cross the band: per game, plays k with team_score_diff != previous play's; event play
    = k-1 (the scoring play), t_c = its time. Qualifies if every finite-wp play with t in [t_c-W, t_c+W] has
    lev <= 0.35 and t_c + W < t_j of the game's first forward crossing (if any). Last qualifying per game."""
    tj = dict(zip(fwd.game_id, fwd.t_j))
    ev = []
    for gid, g in seq.groupby("game_id", sort=False):
        pid = g.play_id.values; lev = g.lev.values; t = g.t.values; sd = g.team_score_diff.values
        ok_sd = np.isfinite(sd)
        cand = [k for k in range(1, len(g)) if ok_sd[k] and ok_sd[k - 1] and sd[k] != sd[k - 1]]
        lim = tj.get(gid, np.inf)
        best = None
        for k in cand:
            e = k - 1; tc = t[e]
            if not np.isfinite(tc) or tc + W >= lim:
                continue
            w = (t >= tc - W) & (t <= tc + W) & np.isfinite(lev)
            if (lev[w] <= 0.35).all():
                best = (gid, pid[e], tc)
        if best is not None:
            ev.append(best)
    return pd.DataFrame(ev, columns=["game_id", "pid_e", "t_e"])


def window_rows(fr, rowmask, ev):
    """For frame rows (boolean mask) in event games: period 0 = pre, 1 = post, -1 = outside. At-risk player-games =
    >= 1 row (any miss) in the pre-window. Returns (idx of analysable rows [miss>=0, in window, at-risk pg], period)."""
    e = ev.set_index("game_id")
    idx = np.flatnonzero(rowmask & fr.game_id.isin(e.index).values)
    g = fr.game_id.values[idx]
    pe = e.pid_e.reindex(g).values; te = e.t_e.reindex(g).values
    pid = fr.play_id.values[idx]; t = fr.t.values[idx]
    pre = (pid < pe) & (t >= te - W)
    post = (pid > pe) & (t <= te + W)
    per = np.where(pre, 0, np.where(post, 1, -1))
    pgid = fr.pgid.values[idx]
    atrisk = np.unique(pgid[per == 0])
    keep = (per >= 0) & np.isin(pgid, atrisk) & (fr.miss.values[idx] >= 0)
    return idx[keep], per[keep]
