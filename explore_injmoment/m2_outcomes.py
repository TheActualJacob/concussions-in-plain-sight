#!/usr/bin/env python3
"""m2_outcomes.py — RETURN and time out after the note (PLAN §4), forced absence k = 1 (primary) and k = 2 (S1).
Reads out/work/notes.parquet; writes out/work/notes_out.parquet and out/m2_outcomes.txt."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

tee(os.path.join(OUT, "m2_outcomes.txt"))
N = pd.read_parquet(os.path.join(WORK, "notes.parquet"))
assert N.season.max() <= 2023


def outcome(idx_after, present_after, el_after, el_note, k):
    """idx_after: side plays after the note (ordered). Returns ret, minutes out, plays out, present in forced window."""
    n = len(idx_after)
    if n < k + 1:
        return np.nan, np.nan, np.nan, np.nan
    forced = bool(present_after[:k].any())
    rest = np.flatnonzero(present_after[k:])
    if not len(rest):
        return 0, np.nan, np.nan, forced
    j = k + rest[0]
    return 1, (el_after[j] - el_note) / 60.0, int(j), forced


# ---------------- non-QB ----------------
A = N[N.pos_class == "NONQB"].copy()
tp = pd.read_parquet(os.path.join(APT, "team_plays.parquet"),
                     columns=["game_id", "play_id", "season", "team", "unit", "is_st", "qtr", "game_seconds_remaining",
                              "team_play_idx", "has_part"])
tp = guard(tp, 2016)
for c in ["game_id", "team"]:
    tp[c] = tp[c].astype(str)
tp["unit"] = tp.unit.astype(object)
tp = tp.drop_duplicates(["game_id", "play_id", "team"])
side = tp[tp.unit.isin(["O", "D"]) & ~tp.is_st.fillna(False).astype(bool) & tp.has_part.fillna(False).astype(bool)].copy()
q = side.qtr.astype(float).values; g = side.game_seconds_remaining.astype(float).values
side["el"] = elapsed(q, np.where(q <= 4, g - (4 - q) * 900, g))
side = side.sort_values(["game_id", "team", "unit", "team_play_idx"])
S = {k: (d.team_play_idx.values, d.play_id.values, d.el.values) for k, d in side.groupby(["game_id", "team", "unit"])}

games = set(A.game_id)
pp = pd.read_parquet(os.path.join(APT, "player_plays.parquet"), columns=["game_id", "play_id", "season", "gsis_id"])
pp = guard(pp, 2016)
pp["game_id"] = pp.game_id.astype(str); pp["gsis_id"] = pp.gsis_id.astype(str)
pp = pp[pp.game_id.isin(games)]
keys = set(zip(A.game_id, A.gsis_id))
pp = pp[[k in keys for k in zip(pp.game_id, pp.gsis_id)]].drop_duplicates(["game_id", "play_id", "gsis_id"])
P = {k: set(d.play_id.values) for k, d in pp.groupby(["game_id", "gsis_id"])}
del pp

res = []
for r in A.itertuples():
    idx, pid, el = S[(r.game_id, r.team, r.part_side)]
    m = idx > r.note_idx
    pres = np.array([p in P.get((r.game_id, r.gsis_id), set()) for p in pid[m]], bool)
    o1 = outcome(idx[m], pres, el[m], r.el, 1); o2 = outcome(idx[m], pres, el[m], r.el, 2)
    res.append(dict(game_id=r.game_id, gsis_id=r.gsis_id, ret1=o1[0], min_out1=o1[1], plays_out1=o1[2], forced_present1=o1[3],
                    ret2=o2[0], min_out2=o2[1], plays_out2=o2[2],
                    min_left=((el[m][-1] - r.el) / 60.0 if m.any() else 0.0)))
RA = pd.DataFrame(res)

# ---------------- QB ----------------
B = N[N.pos_class == "QB"].copy()
rem = guard(pd.read_parquet(os.path.join(FRAMES, "nfl_rem.parquet"),
                            columns=["game_id", "season", "play_id", "posteam", "passer_player_id", "qtr", "time"]), 2009)
mm = rem.time.str.split(":", expand=True)
rem["qsr"] = mm[0].astype(float) * 60 + mm[1].astype(float)
rem["el"] = elapsed(rem.qtr, rem.qsr)
print(f"QB frame rows with missing clock: {int(rem.el.isna().sum())}")
rem = rem.sort_values(["game_id", "posteam", "play_id"])
R = {k: (d.play_id.values, d.passer_player_id.values, d.el.values) for k, d in rem.groupby(["game_id", "posteam"])}
res = []
for r in B.itertuples():
    pid, qb, el = R[(r.game_id, r.team)]
    m = pid > r.play_id
    pres = qb[m] == r.gsis_id
    o1 = outcome(pid[m], pres, el[m], r.el, 1); o2 = outcome(pid[m], pres, el[m], r.el, 2)
    res.append(dict(game_id=r.game_id, gsis_id=r.gsis_id, ret1=o1[0], min_out1=o1[1], plays_out1=o1[2], forced_present1=o1[3],
                    ret2=o2[0], min_out2=o2[1], plays_out2=o2[2],
                    min_left=((np.nanmax(el[m]) - r.el) / 60.0 if m.any() else 0.0)))
RB = pd.DataFrame(res)

# QB participation cross-check (2016-2023): team offensive non-ST plays with participation
B16 = B[B.season >= 2016]
ppq = pd.read_parquet(os.path.join(APT, "player_plays.parquet"), columns=["game_id", "play_id", "season", "gsis_id"])
ppq = guard(ppq, 2016)
ppq["game_id"] = ppq.game_id.astype(str); ppq["gsis_id"] = ppq.gsis_id.astype(str)
kq = set(zip(B16.game_id, B16.gsis_id))
ppq = ppq[ppq.game_id.isin(set(B16.game_id))]
ppq = ppq[[k in kq for k in zip(ppq.game_id, ppq.gsis_id)]]
PQ = {k: set(d.play_id.values) for k, d in ppq.groupby(["game_id", "gsis_id"])}
tpi = tp.set_index(["game_id", "play_id", "team"]).team_play_idx
xc = []
for r in B16.itertuples():
    t = TEAM_MAP.get(r.team, r.team)
    if (r.game_id, t, "O") not in S:
        xc.append(np.nan); continue
    idx, pid, el = S[(r.game_id, t, "O")]
    ni = tpi.get((r.game_id, r.play_id, t))
    if ni is None or (isinstance(ni, float) and np.isnan(ni)):
        xc.append(np.nan); continue
    m = idx > ni
    pres = np.array([p in PQ.get((r.game_id, r.gsis_id), set()) for p in pid[m]], bool)
    xc.append(outcome(idx[m], pres, el[m], r.el, 1)[0])
B16 = B16.assign(ret_part=xc).merge(RB[["game_id", "gsis_id", "ret1"]], on=["game_id", "gsis_id"])
ok = B16.dropna(subset=["ret_part", "ret1"])
print(f"QB 2016-2023 cross-check (frame vs participation, k=1): n={len(ok)}, agree {int((ok.ret_part == ok.ret1).sum())}, "
      f"frame=1/part=0 {int(((ok.ret1 == 1) & (ok.ret_part == 0)).sum())}, frame=0/part=1 {int(((ok.ret1 == 0) & (ok.ret_part == 1)).sum())}")

O = N.merge(pd.concat([RA, RB], ignore_index=True), on=["game_id", "gsis_id"], how="left")
assert len(O) == len(N)
assert ((O.elig1 == O.ret1.notna())).all() and ((O.elig2 == O.ret2.notna())).all()
print(f"present on the forced-absence play (k=1), eligible: {int(O.forced_present1.fillna(False).astype(bool).sum())}/"
      f"{int(O.elig1.sum())}")
O.to_parquet(os.path.join(WORK, "notes_out.parquet"), index=False)
print("wrote out/work/notes_out.parquet")
