#!/usr/bin/env python3
"""d2_stats.py — EXPLORATORY decisive-moment event study (plan: explore_decisive/PLAN.md).

Non-QB: official v2 POOLED frames (read-only), 2016-2023, regular starters. QB: tables/qb_dropbacks + qb_games filtered to
season <= 2023 at load (asserted). Events from out/events.parquet (d1_events.py). Writes only to explore_decisive/out/.
Run: /opt/homebrew/bin/python3 -I explore_decisive/d2_stats.py [--only nonqb|qb] [--B 2000]"""
import sys, os, time, json, argparse
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from dcommon import *

ROOT = os.path.dirname(HERE)
ADIR = os.path.join(ROOT, "allpos_extension", "sealed_v2", "cache", "analysis_POOLED_V2")
OUT = os.path.join(HERE, "out")
ap = argparse.ArgumentParser(); ap.add_argument("--only", default="all"); ap.add_argument("--B", type=int, default=2000)
ARGS = ap.parse_args()
SEED, B = 20261102, ARGS.B
G4 = ["SKILL", "OL", "FRONT", "DB"]
t0 = time.time()


class Tee:
    def __init__(self, p): self.f = open(p, "w"); self.o = sys.stdout
    def write(self, s): self.o.write(s); self.f.write(s)
    def flush(self): self.o.flush(); self.f.flush()


sys.stdout = Tee(os.path.join(OUT, f"d2_log_{ARGS.only}.txt"))
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 50)

ev = pd.read_parquet(os.path.join(OUT, "events.parquet"))
gs = pd.read_parquet(os.path.join(OUT, "gameseq.parquet"))
assert ev.season.max() <= 2023 and gs.season.max() <= 2023


# =====================================================================================================================
class Engine:
    """Rows = on-field player(-game) plays. Per design: per-game event (pid, t); windows; at-risk; DiD + permutation."""

    def __init__(self, name, games, rows, npg, comps, seqs, gseq):
        self.name = name
        self.games = np.asarray(games)                       # game ids, index = gi
        self.gi = rows["gi"]; self.pid = rows["pid"]; self.t = rows["t"]; self.y = rows["y"]; self.pg = rows["pg"]
        self.si = rows["si"]; self.pos = rows["pos"]; self.hz = rows.get("hz")
        self.npg = npg; self.comps = comps                   # comps: name -> int8 per pg (1 / 0 / -1 excluded)
        self.pg_game = rows["pg_game"]                       # gi per pg
        self.seq_gi, self.seq_start, self.seq_pid = seqs     # side / dropback sequences: game index, start offsets, play ids
        self.gseq = gseq                                     # per-game sorted (t, pid) for nearest-play lookup
        self.clg = self.gi                                   # cluster = game
        self.qtr = rows["qtr"]
        self.gK = gseq[1] * 1e5 + gseq[0]                    # global key: game index * 1e5 + t (sorted)
        assert (np.diff(self.gK) >= 0).all()
        ns = len(self.seq_gi)
        self.sK = np.repeat(np.arange(ns), np.diff(np.r_[self.seq_start, len(self.seq_pid)])) * 1e5 + self.seq_pid

    # ------------------------------------------------------------------
    def nearest_play(self, gsel, tstar):
        """for games gsel, the sequence play nearest to tstar (tie -> later play). Returns (pid, t)."""
        key_t, key_g, key_pid, gstart, gend = self.gseq
        out_p = np.empty(len(gsel), np.int64); out_t = np.empty(len(gsel))
        K = self.gK
        q = gsel * 1e5 + tstar
        i = np.searchsorted(K, q, side="right")
        lo = np.clip(i - 1, gstart[gsel], gend[gsel] - 1); hi = np.clip(i, gstart[gsel], gend[gsel] - 1)
        dlo = np.abs(key_t[lo] - tstar); dhi = np.abs(key_t[hi] - tstar)
        pick = np.where(dhi <= dlo, hi, lo)
        # among plays with identical t, take the latest (highest pid) — key sorted by (g, t, pid)
        return key_pid[pick], key_t[pick]

    def periods(self, EP, ET, spec):
        """period per row: 0 pre, 1 post, -1 outside. EP/ET indexed by gi (pid -1 / NaN = no event)."""
        ep = EP[self.gi]; et = ET[self.gi]
        has = ep >= 0
        if spec["kind"] == "time":
            W = spec["W"] * 60.0
            pre = has & (self.pid < ep) & (self.t >= et - W)
            post = has & (self.pid > ep) & (self.t <= et + W)
            if spec.get("horizon_clean"):
                pre &= self.hz < ep
        else:
            k = spec["k"]
            # per sequence: number of sequence plays with pid < ep (cnt_lt) and <= ep (cnt_le)
            sep = EP[self.seq_gi]
            ns = len(self.seq_gi); K = self.sK
            q = np.arange(ns) * 1e5 + sep
            cl = np.searchsorted(K, q, side="left") - self.seq_start
            ce = np.searchsorted(K, q, side="right") - self.seq_start
            cl_r = cl[self.si]; ce_r = ce[self.si]; hs = sep[self.si] >= 0
            pre = hs & (self.pos >= cl_r - k) & (self.pos <= cl_r - 1)
            post = hs & (self.pos >= ce_r) & (self.pos <= ce_r + k - 1)
        per = np.full(len(self.gi), -1, np.int8)
        per[pre] = 0; per[post] = 1
        return per

    def cells(self, per):
        atrisk = np.bincount(self.pg[per == 0], minlength=self.npg) > 0
        use = (per >= 0) & (self.y >= 0) & atrisk[self.pg]
        return atrisk, use

    def stat(self, per, comp):
        atrisk, use = self.cells(per)
        h = self.comps[comp][self.pg]
        u = use & (h >= 0)
        cell = per[u].astype(np.int64) * 2 + h[u]
        n = np.bincount(cell, minlength=4); s = np.bincount(cell, weights=self.y[u], minlength=4)
        with np.errstate(invalid="ignore", divide="ignore"):
            r = s / n
        return (r[3] - r[1]) - (r[2] - r[0]), r, n

    # ------------------------------------------------------------------
    def observed(self, EP, ET, spec, comps, detail=True):
        per = self.periods(EP, ET, spec)
        atrisk, use = self.cells(per)
        res = {}
        for comp in comps:
            h = self.comps[comp][self.pg]
            u = use & (h >= 0)
            idx = np.flatnonzero(u)
            b = per[idx].astype(np.int64); v = h[idx].astype(np.int64); y = self.y[idx].astype(float)
            cl = self.clg[idx]
            d = {}
            n_pg1 = int((atrisk & (self.comps[comp] == 1)).sum()); n_pg0 = int((atrisk & (self.comps[comp] == 0)).sum())
            d.update(n_pg1=n_pg1, n_pg0=n_pg0, n_rows1=int((v == 1).sum()), n_rows0=int((v == 0).sum()),
                     n_post_pg1=int(len(np.unique(self.pg[idx][(v == 1) & (b == 1)]))))
            cnt = np.bincount(b * 2 + v, minlength=4)
            if (cnt == 0).any() or len(np.unique(cl)) < 3:
                d.update(est=np.nan); res[comp] = d; continue
            beta, se, G = cr1_cells(b * 2 + v, y, cl, D2)
            d.update(est=float(beta[3]), se=float(se[3]), p=pval(beta[3] / se[3]), lo=float(beta[3] - 1.959964 * se[3]),
                     hi=float(beta[3] + 1.959964 * se[3]), G=G)
            for gg in (1, 0):
                m = v == gg
                bb, ss, _ = cr1_cells(b[m], y[m], cl[m], np.array([[1, 0], [1, 1.]]))
                d[f"pre{gg}"] = float(bb[0]); d[f"post{gg}"] = float(bb[0] + bb[1])
                d[f"chg{gg}"] = float(bb[1]); d[f"chg{gg}_se"] = float(ss[1]); d[f"chg{gg}_p"] = pval(bb[1] / ss[1])
            if detail:
                # (a) clock-bin control: 5-min elapsed bins + OT bin
                tt = self.t[idx]; qq = self.qtr[idx]
                kb = np.where(qq == 5, 12, np.minimum(np.floor(tt / 300), 11)).astype(np.int64)
                cellk = kb * 4 + b * 2 + v
                nk = np.bincount(cellk, minlength=13 * 4).reshape(13, 4)
                keep = (nk > 0).all(1); kk = np.flatnonzero(keep); K = len(kk)
                remap = -np.ones(13, np.int64); remap[kk] = np.arange(K)
                sel = keep[kb]
                c2 = remap[kb[sel]] * 4 + b[sel] * 2 + v[sel]
                Dm = []
                for j in range(K):
                    for bb_ in (0, 1):
                        for hh in (0, 1):
                            e = np.zeros(K - 1)
                            if j > 0:
                                e[j - 1] = 1
                            Dm.append(np.r_[1, hh, bb_, hh * bb_, e, e * hh, e * bb_])
                Dm = np.array(Dm, float)
                try:
                    bt, st, _ = cr1_cells(c2, y[sel], cl[sel], Dm)
                    d.update(bin_est=float(bt[3]), bin_se=float(st[3]), bin_p=pval(bt[3] / st[3]), bin_kept=K,
                             bin_dropped=str([int(x) for x in np.flatnonzero((nk > 0).any(1) & ~keep)]))
                except np.linalg.LinAlgError:
                    d.update(bin_est=np.nan)
                # (b) RD-style: group-specific linear slope in relative minutes
                et = ET[self.gi[idx]]
                rr = (tt - et) / 60.0
                X = np.column_stack([np.ones(len(y)), v, b, v * b, rr, v * rr])
                bt, st, _ = cluster_ols(y, X, cl)
                d.update(rd_est=float(bt[3]), rd_se=float(st[3]), rd_p=pval(bt[3] / st[3]))
            res[comp] = d
        return res, per, atrisk

    def permutation(self, EP, ET, spec, comps, seed, B):
        gsel = np.flatnonzero(EP >= 0)
        times = ET[gsel].copy()
        rng = np.random.default_rng(seed)
        NUL = {c: np.empty(B) for c in comps}
        EPp = np.full(len(EP), -1, np.int64); ETp = np.full(len(ET), np.nan)
        for bdraw in range(B):
            ts = times[rng.permutation(len(times))]
            p_, t_ = self.nearest_play(gsel, ts)
            EPp[gsel] = p_; ETp[gsel] = t_
            per = self.periods(EPp, ETp, spec)
            for c in comps:
                NUL[c][bdraw] = self.stat(per, c)[0]
        return NUL


def perm_summary(obs, nul):
    nul = nul[np.isfinite(nul)]
    m = nul.mean()
    p = (1 + np.sum(np.abs(nul - m) >= abs(obs - m) - 1e-15)) / (len(nul) + 1)
    return dict(null_mean=float(m), null_sd=float(nul.std(ddof=1)), null_lo=float(np.percentile(nul, 2.5)),
                null_hi=float(np.percentile(nul, 97.5)), trend_corr=float(obs - m), perm_p=float(p),
                p_one_sided=float((1 + np.sum(nul - m >= obs - m - 1e-15)) / (len(nul) + 1)), B_eff=len(nul))


def build_gseq(games):
    g = gs[gs.game_id.isin(set(games)) & gs.t.notna()].copy()
    gmap = pd.Series(np.arange(len(games)), index=games)
    g["gi"] = g.game_id.map(gmap).astype(np.int64)
    g = g.sort_values(["gi", "t", "play_id"]).reset_index(drop=True)
    kg = g.gi.values; kt = g.t.values.astype(float); kp = g.play_id.values.astype(np.int64)
    gstart = np.searchsorted(kg, np.arange(len(games)), "left"); gend = np.searchsorted(kg, np.arange(len(games)), "right")
    assert (gend > gstart).all()
    return (kt, kg.astype(float), kp, gstart, gend)


def event_arrays(games, col_pid, col_t, mask=None):
    e = ev.set_index("game_id").reindex(games)
    pid = e[col_pid].fillna(-1).astype(np.int64).values
    t = e[col_t].astype(float).values
    ok = (pid >= 0) & np.isfinite(t)
    if mask is not None:
        ok &= e[mask].fillna(False).astype(bool).values if isinstance(mask, str) else mask
    pid = np.where(ok, pid, -1); t = np.where(ok, t, np.nan)
    return pid, t


def run_designs(E, designs, comps, tag):
    ALL = []
    for dn, (EP, ET, spec, perm) in designs.items():
        t1 = time.time()
        res, per, atrisk = E.observed(EP, ET, spec, comps)
        if perm:
            NUL = E.permutation(EP, ET, spec, comps, SEED, B)
            # self-alignment: placebo machinery with each game's own event time (nearest play, tie -> later play)
            gsel = np.flatnonzero(EP >= 0); EPs = np.full(len(EP), -1, np.int64); ETs = np.full(len(ET), np.nan)
            EPs[gsel], ETs[gsel] = E.nearest_play(gsel, ET[gsel])
            pers = E.periods(EPs, ETs, spec)
            SELF = {c: E.stat(pers, c)[0] for c in comps}
        for c in comps:
            d = dict(sample=tag, design=dn, comparison=c, n_events=int((EP >= 0).sum()), **res[c])
            if perm and np.isfinite(d.get("est", np.nan)):
                d.update(perm_summary(d["est"], NUL[c]))
                d["self_align_est"] = float(SELF[c])
                np.save(os.path.join(OUT, f"null_{tag}_{dn}_{c}.npy"), NUL[c])
            ALL.append(d)
            print(f"  [{tag} | {dn} | {c}] events {d['n_events']}, at-risk pg1 {d['n_pg1']} / pg0 {d['n_pg0']}, "
                  f"est {d.get('est', np.nan):+.4f} [{d.get('lo', np.nan):+.4f}, {d.get('hi', np.nan):+.4f}] p {d.get('p', np.nan):.3f}; "
                  f"null mean {d.get('null_mean', np.nan):+.4f} -> trend-corr {d.get('trend_corr', np.nan):+.4f} perm p {d.get('perm_p', np.nan):.3f}; "
                  f"bin {d.get('bin_est', np.nan):+.4f} (p {d.get('bin_p', np.nan):.3f}); rd {d.get('rd_est', np.nan):+.4f} (p {d.get('rd_p', np.nan):.3f}) "
                  f"[{time.time() - t1:.0f}s]", flush=True)
    return ALL


def figure_data(E, EP, ET, atrisk, comps_fig, tag):
    """miss rate per 2-min relative bin (−10..+10) among the primary at-risk player-games; play order sets the side."""
    ep = EP[E.gi]; et = ET[E.gi]
    has = ep >= 0
    r = (E.t - et) / 60.0
    m = has & atrisk[E.pg] & (E.y >= 0) & (E.pid != ep) & (np.abs(r) <= 10)
    pre = E.pid < ep
    b = np.where(pre, np.maximum(np.floor(r / 2), -5), np.minimum(np.ceil(r / 2), 5))
    b = np.where(pre & (b >= 0), -1, b); b = np.where(~pre & (b <= 0), 1, b)
    out = []
    for c, lab in comps_fig.items():
        h = E.comps[c][E.pg]
        for gg, gl in ((1, lab[1]), (0, lab[0])):
            mm = m & (h == gg)
            for bb in list(range(-5, 0)) + list(range(1, 6)):
                q = mm & (b == bb)
                idx = np.flatnonzero(q)
                if len(idx) < 2:
                    continue
                y = E.y[idx].astype(float)
                bt, st, G = cr1_cells(np.zeros(len(idx), np.int64), y, E.gi[idx], np.ones((1, 1)))
                out.append(dict(sample=tag, comparison=c, group=gl, bin=int(bb), mid=(bb - 0.5) * 2 if bb < 0 else (bb - 0.5) * 2,
                                n=len(idx), rate=float(bt[0]), se=float(st[0]), n_pg=len(np.unique(E.pg[idx]))))
    return pd.DataFrame(out)


# =====================================================================================================================
RESULTS = []
FIG = []
if ARGS.only in ("all", "nonqb"):
    print("=== NON-QB (v2 POOLED frames, regular starters, 2016-2023) ===")
    pg = pd.read_parquet(os.path.join(ADIR, "pg_dev.parquet"))
    assert (pg.pgid.values == np.arange(len(pg))).all()
    assert pg.season.min() >= 2016 and pg.season.max() <= 2023
    elig = (pg.in_part & pg.part_side.isin(["O", "D"]) & ~pg.dq & pg.grp.isin(G4)).values
    regular = (pg.part_started & (pg.prev4_n >= 2) & (pg.share4 >= 0.80)).values
    base = elig & regular
    Dm_ = base & pg.conc.values.astype(bool); Um = base & pg.uninj.values.astype(bool); Nm = base & pg.nonhead_any.values.astype(bool)
    assert not (Dm_ & Um).any() and not (Dm_ & Nm).any() and not (Um & Nm).any()
    keep_pg = Dm_ | Um | Nm
    print(f"regular player-games: concussed {Dm_.sum()}, uninjured {Um.sum()}, other-injury {Nm.sum()}")
    fr = pd.concat([pd.read_parquet(os.path.join(ADIR, f"frame_{y}.parquet"),
                                    columns=["pgid", "game_id", "play_id", "pos", "game_seconds_remaining", "miss"])
                    for y in range(2016, 2024)], ignore_index=True)
    fr = fr[keep_pg[fr.pgid.values]].copy()
    fr["game_id"] = fr.game_id.astype(str)
    n0 = len(fr)
    fr = fr.merge(gs[["game_id", "play_id", "t", "qtr", "season"]], on=["game_id", "play_id"], how="left")
    assert len(fr) == n0 and fr.season.max() <= 2023
    print(f"frame rows (3 groups) {len(fr):,}; missing t {int(fr.t.isna().sum())}; ({time.time() - t0:.0f}s)")
    games = np.array(sorted(fr.game_id.unique()))
    gmap = pd.Series(np.arange(len(games)), index=games)
    # player-game compact index
    upg = np.unique(fr.pgid.values)
    pgmap = -np.ones(len(pg), np.int64); pgmap[upg] = np.arange(len(upg))
    pgc = pg.iloc[upg].reset_index(drop=True)
    npg = len(upg)
    comps = {"conc_vs_uninj": np.where(Dm_[upg], 1, np.where(Um[upg], 0, -1)).astype(np.int8),
             "conc_vs_other": np.where(Dm_[upg], 1, np.where(Nm[upg], 0, -1)).astype(np.int8),
             "uninj_vs_other": np.where(Um[upg], 1, np.where(Nm[upg], 0, -1)).astype(np.int8)}
    # side sequences (paths) for k-play windows and horizon
    paths = pd.concat([pd.read_parquet(os.path.join(ADIR, f"paths_{y}.parquet")) for y in range(2016, 2024)], ignore_index=True)
    paths["game_id"] = paths.game_id.astype(str); paths["team"] = paths.team.astype(str); paths["unit"] = paths.unit.astype(str)
    paths = paths[paths.game_id.isin(set(games))].sort_values(["game_id", "team", "unit", "pos"]).reset_index(drop=True)
    sk = paths.game_id + "|" + paths.team + "|" + paths.unit
    seq_keys, seq_first = np.unique(sk.values, return_index=True)
    order = np.argsort(seq_first); seq_keys = seq_keys[order]; seq_first = seq_first[order]
    assert (np.diff(seq_first) > 0).all()
    seq_gi = gmap.reindex([k.split("|")[0] for k in seq_keys]).values.astype(np.int64)
    seq_pid = paths.play_id.values.astype(np.int64)
    # sequences must be pid-increasing in pos order
    chk = pd.Series(seq_pid).groupby(sk.values).apply(lambda s: s.is_monotonic_increasing)
    print(f"side sequences {len(seq_keys):,}; pid monotone in pos: {chk.mean():.4f}")
    skmap = pd.Series(np.arange(len(seq_keys)), index=seq_keys)
    pgteam = pgc.team.astype(str).values; pgside = pgc.part_side.astype(str).values
    # map each frame row to its side sequence via (game, play, unit = part_side): each play has exactly one O and one D
    # sequence (a2 matched rows on the per-play team, which for a few player-games differs from pg.team)
    paths["si"] = np.repeat(np.arange(len(seq_keys)), np.diff(np.r_[seq_first, len(paths)]))
    lk = paths[["game_id", "play_id", "unit", "si", "pos"]].rename(columns={"unit": "part_side", "pos": "spos"})
    assert not lk.duplicated(["game_id", "play_id", "part_side"]).any()
    tmp = pd.DataFrame(dict(game_id=fr.game_id.values, play_id=fr.play_id.values, part_side=pgside[pgmap[fr.pgid.values]]))
    tmp = tmp.merge(lk, on=["game_id", "play_id", "part_side"], how="left")
    assert len(tmp) == len(fr) and tmp.si.notna().all()
    si = tmp.si.values.astype(np.int64)
    rk = fr.game_id.values + "|" + pgteam[pgmap[fr.pgid.values]] + "|" + pgside[pgmap[fr.pgid.values]]
    team_mis = np.asarray(seq_keys[si] != np.asarray(rk, dtype=object))
    print(f"frame rows whose side sequence team != pg.team: {int(team_mis.sum())} rows, "
          f"{len(np.unique(fr.pgid.values[team_mis]))} player-games (sequence taken from the play, as a2_frames.py)")
    # pos check: frame pos must point to the same play in paths
    assert (seq_pid[seq_first[si] + fr.pos.values.astype(np.int64)] == fr.play_id.values).all(), "frame pos != paths pos"
    print("frame pos <-> paths pos: consistent")
    # horizon (end of the team's next drive on his side), reconstructed exactly as a2_frames.py
    tpl = pd.read_parquet(os.path.join(ROOT, "allpos_extension", "tables", "team_plays.parquet"),
                          columns=["game_id", "play_id", "season", "team", "unit", "is_st", "has_part", "fixed_drive", "side_idx"],
                          filters=[("season", ">=", 2016), ("season", "<=", 2023)])
    assert tpl.season.max() <= 2023
    for c in ["game_id", "team", "unit"]:
        tpl[c] = tpl[c].astype(str)
    tpl = tpl[tpl.game_id.isin(set(games))]
    seq = tpl[(~tpl.is_st.fillna(False).astype(bool)) & tpl.unit.isin(["O", "D"]) & tpl.has_part.fillna(False).astype(bool)].copy()
    seq = seq.sort_values(["game_id", "team", "unit", "side_idx"]).reset_index(drop=True)
    gk = ["game_id", "team", "unit"]
    seq["pos"] = seq.groupby(gk).cumcount().astype(np.int32)
    newrun = (seq.fixed_drive != seq.groupby(gk).fixed_drive.shift(1)) | (seq.pos == 0)
    seq["run"] = newrun.groupby([seq.game_id, seq.team, seq.unit]).cumsum().astype(np.int32)
    runend = seq.groupby(gk + ["run"]).pos.max().rename("run_end").reset_index()
    nxt = runend.copy(); nxt["run"] = nxt["run"] - 1; nxt = nxt.rename(columns={"run_end": "next_end"})
    seq = seq.merge(runend, on=gk + ["run"], how="left").merge(nxt, on=gk + ["run"], how="left")
    seq["next_end"] = seq.next_end.fillna(-1).astype(np.int64)
    seq = seq.sort_values(gk + ["pos"]).reset_index(drop=True)
    assert len(seq) == len(paths) and (seq.play_id.values == paths.play_id.values).all() and (seq.pos.values == paths.pos.values).all(), \
        "rebuilt side sequence != cached paths"
    print("rebuilt side sequence == cached paths: OK")
    ne = seq.next_end.values
    hz_seq = np.where(ne >= 0, seq_pid[np.where(ne >= 0, np.arange(len(seq)) - seq.pos.values + ne, 0)], 10 ** 9)
    hz = hz_seq[seq_first[si] + fr.pos.values.astype(np.int64)]
    rows = dict(gi=gmap.reindex(fr.game_id.values).values.astype(np.int64), pid=fr.play_id.values.astype(np.int64),
                t=fr.t.values.astype(float), y=fr.miss.values.astype(np.int64), pg=pgmap[fr.pgid.values],
                si=si, pos=fr.pos.values.astype(np.int64), hz=hz.astype(np.int64), qtr=fr.qtr.values.astype(float))
    rows["pg_game"] = None
    E = Engine("nonqb", games, rows, npg, comps, (seq_gi, seq_first, seq_pid), build_gseq(games))
    # events
    fwP, fwT = event_arrays(games, "fw_pid", "fw_t", "fw_primary")
    faP, faT = event_arrays(games, "fw_pid", "fw_t")
    csP, csT = event_arrays(games, "cs_pid", "cs_t")
    rvP, rvT = event_arrays(games, "rv_pid", "rv_t")
    e_ = ev.set_index("game_id").reindex(games)
    rsP, rsT = event_arrays(games, "rv_pid", "rv_t", e_.rv_cause.isin(["score", "turnover", "score_seq"]).values)
    TW = lambda W: dict(kind="time", W=W)
    # ---- power check first ----
    _, per0, atr0 = E.observed(fwP, fwT, TW(5), ["conc_vs_uninj"], detail=False)
    print(f"\n[POWER] games with a primary (score/turnover) decisive event: {int((fwP >= 0).sum())} of {len(games)}")
    n_conc_game = int(len(np.unique(E.pg[(comps['conc_vs_uninj'][E.pg] == 1) & (fwP[E.gi] >= 0)])))
    n_conc_risk = int((atr0 & (comps["conc_vs_uninj"] == 1)).sum())
    print(f"[POWER] concussed regular player-games in a game with a primary event: {n_conc_game}; "
          f"on field in the 5-min pre-window (at risk): {n_conc_risk}  (threshold ~60)", flush=True)
    designs = {
        "primary_W5": (fwP, fwT, TW(5), True),
        "W3": (fwP, fwT, TW(3), True),
        "W8": (fwP, fwT, TW(8), True),
        "k6": (fwP, fwT, dict(kind="k", k=6), True),
        "allcross_W5": (faP, faT, TW(5), True),
        "horizonclean_W8": (fwP, fwT, dict(kind="time", W=8, horizon_clean=True), True),
        "placebo_closescore_W5": (csP, csT, TW(5), True),
        "placebo_reverse_all_W5": (rvP, rvT, TW(5), True),
        "placebo_reverse_scoreTO_W5": (rsP, rsT, TW(5), True),
    }
    RESULTS += run_designs(E, designs, ["conc_vs_uninj", "conc_vs_other", "uninj_vs_other"], "nonqb")
    _, _, atrP = E.observed(fwP, fwT, TW(5), ["conc_vs_uninj"], detail=False)
    FIG.append(figure_data(E, fwP, fwT, atrP, {"conc_vs_uninj": ("uninjured", "concussed"), "conc_vs_other": ("other-injury", "concussed")}, "nonqb"))
    # descriptive: event timing of at-risk concussed pgs
    pg_g = np.zeros(npg, np.int64); pg_g[E.pg] = E.gi
    tc = fwT[pg_g[atrP & (comps["conc_vs_uninj"] == 1)]] / 60
    tu = fwT[pg_g[atrP & (comps["conc_vs_uninj"] == 0)]] / 60
    print(f"[timing] primary event elapsed min, at-risk concussed: median {np.median(tc):.1f} IQR {np.percentile(tc, 25):.1f}-{np.percentile(tc, 75):.1f}; "
          f"uninjured: median {np.median(tu):.1f} IQR {np.percentile(tu, 25):.1f}-{np.percentile(tu, 75):.1f}")

if ARGS.only in ("all", "qb"):
    print("\n=== QB (frozen dropback frame, 2009-2023) ===")
    db = pd.read_parquet(os.path.join(ROOT, "tables", "qb_dropbacks.parquet"),
                         columns=["game_id", "season", "posteam", "play_id", "qtr", "game_seconds_remaining", "passer_player_id", "team_db_idx"],
                         filters=[("season", "<=", 2023)])
    assert db.season.max() <= 2023 and db.season.min() >= 2009
    qg = pd.read_parquet(os.path.join(ROOT, "tables", "qb_games.parquet"),
                         columns=["game_id", "season", "posteam", "passer_player_id", "first_db", "diagnosed"], filters=[("season", "<=", 2023)])
    assert qg.season.max() <= 2023
    db["game_id"] = db.game_id.astype(str); qg["game_id"] = qg.game_id.astype(str)
    ndup = int(qg.duplicated(["game_id", "posteam", "passer_player_id"]).sum())
    qg = qg.groupby(["game_id", "posteam", "passer_player_id"], as_index=False).agg(first_db=("first_db", "min"), diagnosed=("diagnosed", "max"))
    print(f"qb_games rows split by name variants merged: {ndup}")
    db = db.sort_values(["game_id", "posteam", "team_db_idx"]).reset_index(drop=True)
    grp = db.groupby(["game_id", "posteam"])["passer_player_id"]
    n1 = grp.shift(-1); n2 = grp.shift(-2)
    db["miss"] = np.where(n2.isna(), -1, ((db.passer_player_id != n1) & (db.passer_player_id != n2)).astype(int))   # frozen e2b
    db = db.merge(qg[["game_id", "posteam", "passer_player_id", "first_db", "diagnosed"]], on=["game_id", "posteam", "passer_player_id"], how="left")
    assert db.diagnosed.notna().all() and len(db) == len(db.drop_duplicates(["game_id", "play_id", "posteam"]))
    n0 = len(db)
    db = db.merge(gs[["game_id", "play_id", "t"]], on=["game_id", "play_id"], how="left")
    assert len(db) == n0
    print(f"dropbacks {len(db):,}; missing t {int(db.t.isna().sum())}; censored miss {np.mean(db.miss < 0):.3f}")
    games = np.array(sorted(db.game_id.unique()))
    gmap = pd.Series(np.arange(len(games)), index=games)
    qkey = db.game_id + "|" + db.posteam.astype(str) + "|" + db.passer_player_id.astype(str)
    uq, pgi = np.unique(qkey.values, return_inverse=True)
    npg = len(uq)
    first = np.zeros(npg); first[pgi] = db.first_db.values
    diag = np.zeros(npg, np.int64); diag[pgi] = db.diagnosed.values.astype(np.int64)
    starter = first == 0
    comps = {"diag_vs_undiag_starters": np.where(starter, diag, -1).astype(np.int8),
             "diag_vs_undiag_allqb": diag.astype(np.int8)}
    print(f"QB-games: {npg}; diagnosed {int(diag.sum())} (starters {int(((diag == 1) & starter).sum())}); starter QB-games {int(starter.sum())}")
    # team dropback sequences
    tk = (db.game_id + "|" + db.posteam.astype(str)).values
    o = np.lexsort((db.team_db_idx.values, tk))
    assert (o == np.arange(len(db))).all()
    seq_keys, seq_first = np.unique(tk, return_index=True)
    oo = np.argsort(seq_first); seq_keys = seq_keys[oo]; seq_first = seq_first[oo]
    skmap = pd.Series(np.arange(len(seq_keys)), index=seq_keys)
    si = skmap.reindex(tk).values.astype(np.int64)
    assert (db.team_db_idx.values == np.arange(len(db)) - seq_first[si]).all()
    seq_gi = gmap.reindex([k.split("|")[0] for k in seq_keys]).values.astype(np.int64)
    seq_pid = db.play_id.values.astype(np.int64)
    rows = dict(gi=gmap.reindex(db.game_id.values).values.astype(np.int64), pid=seq_pid.copy(), t=db.t.values.astype(float),
                y=db.miss.values.astype(np.int64), pg=pgi.astype(np.int64), si=si, pos=db.team_db_idx.values.astype(np.int64),
                hz=np.zeros(len(db), np.int64), qtr=db.qtr.values.astype(float))
    rows["pg_game"] = None
    E = Engine("qb", games, rows, npg, comps, (seq_gi, seq_first, seq_pid), build_gseq(games))
    fwP, fwT = event_arrays(games, "fw_pid", "fw_t", "fw_primary")
    faP, faT = event_arrays(games, "fw_pid", "fw_t")
    csP, csT = event_arrays(games, "cs_pid", "cs_t")
    rvP, rvT = event_arrays(games, "rv_pid", "rv_t")
    e_ = ev.set_index("game_id").reindex(games)
    rsP, rsT = event_arrays(games, "rv_pid", "rv_t", e_.rv_cause.isin(["score", "turnover", "score_seq"]).values)
    TW = lambda W: dict(kind="time", W=W)
    _, _, atr0 = E.observed(fwP, fwT, TW(5), ["diag_vs_undiag_starters"], detail=False)
    n_d_game = int(len(np.unique(E.pg[(comps['diag_vs_undiag_starters'][E.pg] == 1) & (fwP[E.gi] >= 0)])))
    print(f"\n[POWER-QB] games with a primary event: {int((fwP >= 0).sum())} of {len(games)}; diagnosed starter QB-games in such a game: "
          f"{n_d_game}; at risk (dropback in 5-min pre-window): {int((atr0 & (comps['diag_vs_undiag_starters'] == 1)).sum())} (threshold ~60)", flush=True)
    designs = {
        "primary_W5": (fwP, fwT, TW(5), True),
        "W3": (fwP, fwT, TW(3), True),
        "W8": (fwP, fwT, TW(8), True),
        "k6": (fwP, fwT, dict(kind="k", k=6), True),
        "allcross_W5": (faP, faT, TW(5), True),
        "placebo_closescore_W5": (csP, csT, TW(5), True),
        "placebo_reverse_all_W5": (rvP, rvT, TW(5), True),
        "placebo_reverse_scoreTO_W5": (rsP, rsT, TW(5), True),
    }
    RESULTS += run_designs(E, designs, ["diag_vs_undiag_starters", "diag_vs_undiag_allqb"], "qb")
    _, _, atrP = E.observed(fwP, fwT, TW(5), ["diag_vs_undiag_starters"], detail=False)
    FIG.append(figure_data(E, fwP, fwT, atrP, {"diag_vs_undiag_starters": ("undiagnosed", "diagnosed")}, "qb"))

R = pd.DataFrame(RESULTS)
R.to_csv(os.path.join(OUT, f"d2_results_{ARGS.only}.csv"), index=False)
pd.concat(FIG, ignore_index=True).to_csv(os.path.join(OUT, f"d2_figdata_{ARGS.only}.csv"), index=False)
print(f"\nwrote d2_results_{ARGS.only}.csv ({len(R)} rows); total {time.time() - t0:.0f}s")
