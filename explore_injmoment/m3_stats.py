#!/usr/bin/env python3
"""m3_stats.py — descriptives, main LPM estimate, sensitivities (PLAN §6-§8).
Reads out/work/notes_out.parquet. Writes out/m3_*.csv and out/m3_stats.txt (aggregate counts only, no ids/names)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

tee(os.path.join(OUT, "m3_stats.txt"))
verify_verbatim()
O = pd.read_parquet(os.path.join(WORK, "notes_out.parquet"))
assert O.season.max() <= 2023 and O[O.pos_class == "NONQB"].season.min() >= 2016
O["grp3"] = O.grp4
O["dec"] = (O.band == "DECIDED").astype(int)
GL = {"CONC": "Concussed", "OTHER": "Other injury", "MINOR": "Minor knock", "HEADOTHER": "Head-other (no conc.)"}
E1 = O[O.elig1].copy()


def rate(x):
    x = x.dropna()
    return f"{int(x.sum())}/{len(x)} ({x.mean():.1%})" if len(x) else "—"


def q(x):
    x = x.dropna()
    return f"{x.median():.1f} [{x.quantile(.25):.1f}–{x.quantile(.75):.1f}], mean {x.mean():.1f}" if len(x) else "—"


# ================= descriptives =================
rows = []
for gname in GROUPS:
    d = E1[E1.grp4 == gname]
    rows.append(dict(group=GL[gname], n=len(d), returned=rate(d.ret1), ret_close=rate(d.ret1[d.band == "CLOSE"]),
                     ret_mid=rate(d.ret1[d.band == "MID"]), ret_decided=rate(d.ret1[d.band == "DECIDED"]),
                     ret_k2=rate(d.ret2), min_out=q(d.min_out1), plays_out=q(d.plays_out1),
                     min_left_nonreturners=q(d.min_left[d.ret1 == 0])))
D1 = pd.DataFrame(rows); D1.to_csv(os.path.join(OUT, "m3_desc_groups.csv"), index=False)
print("=== Return after a noted injury (k=1), eligible noted player-games, POOLED ===")
print(D1.to_string(index=False))
for pc in ["NONQB", "QB"]:
    rows = []
    for gname in GROUPS:
        d = E1[(E1.grp4 == gname) & (E1.pos_class == pc)]
        rows.append(dict(group=GL[gname], n=len(d), returned=rate(d.ret1), ret_close=rate(d.ret1[d.band == "CLOSE"]),
                         ret_mid=rate(d.ret1[d.band == "MID"]), ret_decided=rate(d.ret1[d.band == "DECIDED"]),
                         min_out=q(d.min_out1)))
    t = pd.DataFrame(rows); t.to_csv(os.path.join(OUT, f"m3_desc_groups_{pc}.csv"), index=False)
    print(f"\n--- {pc} ---"); print(t.to_string(index=False))

print("\n=== Return rate by era x group (k=1) ===")
ER = pd.DataFrame({GL[g]: [rate(E1.ret1[(E1.grp4 == g) & (E1.era == e)]) for e, _, _ in ERAS] for g in GROUPS},
                  index=[e for e, _, _ in ERAS])
print(ER.to_string()); ER.to_csv(os.path.join(OUT, "m3_desc_era.csv"))

print("\n=== CONCUSSED players who returned after a noted in-game injury (k=1) ===")
C = E1[E1.grp4 == "CONC"]
rows = [dict(subset="All (pooled)", returned=rate(C.ret1), k2=rate(C.ret2))]
for pc in ["QB", "NONQB"]:
    rows.append(dict(subset=pc, returned=rate(C.ret1[C.pos_class == pc]), k2=rate(C.ret2[C.pos_class == pc])))
for e, _, _ in ERAS:
    for pc in ["QB", "NONQB", None]:
        m = (C.era == e) & ((C.pos_class == pc) if pc else True)
        if m.sum():
            rows.append(dict(subset=f"{e} {pc or 'pooled'}", returned=rate(C.ret1[m]), k2=rate(C.ret2[m])))
for b in ["CLOSE", "MID", "DECIDED"]:
    rows.append(dict(subset=f"band {b}", returned=rate(C.ret1[C.band == b]), k2=rate(C.ret2[C.band == b])))
rows.append(dict(subset="note says 'He is Out'", returned=rate(C.ret1[C.status == "Out"]), k2=""))
rows.append(dict(subset="head/concussion wording", returned=rate(C.ret1[C.head_word]), k2=""))
rows.append(dict(subset="excluding Q4<5:00 and OT notes", returned=rate(C.ret1[~C.late]), k2=""))
rows.append(dict(subset="regular starters (non-QB, share4>=0.80, started)",
                 returned=rate(C.ret1[(C.pos_class == "NONQB") & C.part_started.fillna(False).astype(bool)
                                      & (C.prev4_n >= 2) & (C.share4 >= 0.8)]), k2=""))
CR = pd.DataFrame(rows); print(CR.to_string(index=False)); CR.to_csv(os.path.join(OUT, "m3_conc_returns.csv"), index=False)
print("\nConcussed returners: minutes out", q(C.min_out1[C.ret1 == 1]), "| side plays out", q(C.plays_out1[C.ret1 == 1]))
print("Concussed returners by position group:", C[C.ret1 == 1].posg.value_counts().to_dict(),
      "| noted by position group:", C.posg.value_counts().to_dict())
print("Concussed returners, quarter of note:", C[C.ret1 == 1].qtr.value_counts().sort_index().to_dict())

print("\n=== Return rate by note status x group (k=1) ===")
ST = pd.DataFrame({GL[g]: [rate(E1.ret1[(E1.grp4 == g) & (E1.status == s)]) for s in ["Out", "Doubtful", "Questionable", "Probable", "none"]]
                   for g in GROUPS}, index=["Out", "Doubtful", "Questionable", "Probable", "none"])
print(ST.to_string()); ST.to_csv(os.path.join(OUT, "m3_desc_status.csv"))
print("\nstatus 'none' by era (share of notes with no status text):",
      E1.groupby("era").status.apply(lambda s: f"{(s == 'none').mean():.0%}").to_dict())

print("\n=== Minutes out among returners, by group x band (k=1) ===")
MO = pd.DataFrame({GL[g]: [q(E1.min_out1[(E1.grp4 == g) & (E1.band == b) & (E1.ret1 == 1)]) for b in ["CLOSE", "MID", "DECIDED"]]
                   for g in GROUPS}, index=["CLOSE", "MID", "DECIDED"])
print(MO.to_string()); MO.to_csv(os.path.join(OUT, "m3_desc_minout.csv"))
print("\nNote clock: mean elapsed minutes at note by group x band:")
print((E1.groupby(["grp4", "band"]).el.mean() / 60).round(1).unstack().to_string())

print("\n=== Return rate by clock bin x group (k=1; bins 0-11 = 5-min regulation, 12 = OT) ===")
CB = pd.DataFrame({GL[g]: [rate(E1.ret1[(E1.grp4 == g) & (E1.cbin == b)]) for b in range(13)] for g in MODEL_GROUPS}, index=range(13))
print(CB.to_string()); CB.to_csv(os.path.join(OUT, "m3_desc_clock.csv"))

# raw (unadjusted) DiD for context
def raw_did(d, y="ret1"):
    r = d.groupby(["grp3", "band"])[y].mean()
    return (r["CONC", "CLOSE"] - r["CONC", "DECIDED"]) - (r["OTHER", "CLOSE"] - r["OTHER", "DECIDED"])


# ================= models =================
gate = pd.read_csv(os.path.join(OUT, "m1_gate.csv")).set_index("sample").gate.to_dict()


def msample(df, y="ret1"):
    d = df[df.grp3.isin(MODEL_GROUPS) & df.band.isin(["CLOSE", "DECIDED"]) & df[y].notna()].copy()
    d["ret"] = d[y].astype(float)
    return d


def gate_of(d):
    c = d[d.grp3 == "CONC"]
    return min(int((c.band == "CLOSE").sum()), int((c.band == "DECIDED").sum()))


specs = [
    ("PRIMARY", "POOLED", lambda: msample(E1), {}),
    ("PRIMARY", "NON-QB", lambda: msample(E1[E1.pos_class == "NONQB"]), dict(ref_pos="SKILL")),
    ("S1 forced absence k=2", "POOLED", lambda: msample(O[O.elig2], "ret2"), {}),
    ("S1 forced absence k=2", "NON-QB", lambda: msample(O[O.elig2 & (O.pos_class == "NONQB")], "ret2"), dict(ref_pos="SKILL")),
    ("S2 excl. Q4<5:00 and OT", "POOLED", lambda: msample(E1[~E1.late]), {}),
    ("S2 excl. Q4<5:00 and OT", "NON-QB", lambda: msample(E1[~E1.late & (E1.pos_class == "NONQB")]), dict(ref_pos="SKILL")),
    ("S3 concussed: head wording only", "POOLED", lambda: msample(E1[(E1.grp4 != "CONC") | E1.head_word]), {}),
    ("S3 concussed: head wording only", "NON-QB", lambda: msample(E1[((E1.grp4 != "CONC") | E1.head_word) & (E1.pos_class == "NONQB")]), dict(ref_pos="SKILL")),
    ("S4 group x clock-bin FE", "POOLED", lambda: msample(E1), dict(group_clock=True)),
    ("S4 group x clock-bin FE", "NON-QB", lambda: msample(E1[E1.pos_class == "NONQB"]), dict(group_clock=True, ref_pos="SKILL")),
    ("S5 + era FE", "POOLED", lambda: msample(E1), dict(extra_fe=("era",))),
    ("S5 + era FE", "NON-QB", lambda: msample(E1[E1.pos_class == "NONQB"]), dict(extra_fe=("era",), ref_pos="SKILL")),
]
rows = []
print("\n=== MODELS: theta = (CLOSE - DECIDED) x (CONCUSSED - OTHER-INJURY), return probability; CR1 by game ===")
for name, samp, f, kw in specs:
    d = f()
    gs = gate_of(d)
    row = dict(spec=name, sample=samp, n=len(d), n_conc=int((d.grp3 == "CONC").sum()), conc_smaller_cell=gs,
               gate="PASS" if gs >= 40 else "FAIL")
    if gs < 40:
        row.update(note="uninformative: gate failed (PLAN §6); estimate not reported")
        rows.append(row); print(f"{name:34s} {samp:7s} n={len(d)} gate FAIL ({gs}) -> uninformative"); continue
    r = fit_theta(d, **kw)
    th = r["theta"]
    row.update(G=r["G"], k=r["k"], theta=th["est"], se=th["se"], lo=th["lo"], hi=th["hi"], p=th["p"],
               verdict=verdict(th["p"]), raw_did=raw_did(d, "ret"),
               gap_conc=r["gap_conc"]["est"], gap_conc_p=r["gap_conc"]["p"],
               gap_other=r["gap_other"]["est"], gap_other_p=r["gap_other"]["p"],
               gap_minor=r["gap_minor"]["est"], gap_minor_p=r["gap_minor"]["p"],
               theta_minor=r["theta_minor"]["est"], theta_minor_lo=r["theta_minor"]["lo"], theta_minor_hi=r["theta_minor"]["hi"],
               theta_minor_p=r["theta_minor"]["p"], dropped=";".join(r["dropped"]))
    rows.append(row)
    print(f"{name:34s} {samp:7s} n={len(d)} G={r['G']} theta={th['est']:+.3f} [{th['lo']:+.3f}, {th['hi']:+.3f}] p={th['p']:.3f} "
          f"({verdict(th['p'])}) | gaps C-D: conc {r['gap_conc']['est']:+.3f} (p {r['gap_conc']['p']:.2f}), other "
          f"{r['gap_other']['est']:+.3f} (p {r['gap_other']['p']:.2f}), minor {r['gap_minor']['est']:+.3f} (p {r['gap_minor']['p']:.2f}) "
          f"| theta vs minor {r['theta_minor']['est']:+.3f} (p {r['theta_minor']['p']:.2f}) | raw DiD {raw_did(d, 'ret'):+.3f}"
          + (f" | dropped {r['dropped']}" if r["dropped"] else ""))
M = pd.DataFrame(rows); M.to_csv(os.path.join(OUT, "m3_models.csv"), index=False)

# cell rates for the primary samples
for samp, d in (("POOLED", msample(E1)), ("NON-QB", msample(E1[E1.pos_class == "NONQB"]))):
    print(f"\ncell return rates, {samp} (CLOSE / DECIDED):")
    for gname in MODEL_GROUPS:
        x = d[d.grp3 == gname]
        print(f"  {GL[gname]:14s} CLOSE {rate(x.ret[x.band == 'CLOSE'])}  DECIDED {rate(x.ret[x.band == 'DECIDED'])}")

# secondary: minutes out among returners
print("\n=== SECONDARY: minutes out among returners (conditional on return; selected sample) ===")
rows = []
for samp, base, kw in (("POOLED", E1, {}), ("NON-QB", E1[E1.pos_class == "NONQB"], dict(ref_pos="SKILL"))):
    d = msample(base[base.ret1 == 1], "min_out1")
    gs = gate_of(d)
    if gs < 40:
        print(f"{samp}: gate FAIL ({gs})"); rows.append(dict(sample=samp, n=len(d), gate="FAIL")); continue
    r = fit_theta(d, **kw); th = r["theta"]
    print(f"{samp}: n={len(d)} theta(minutes)={th['est']:+.2f} [{th['lo']:+.2f}, {th['hi']:+.2f}] p={th['p']:.3f} | "
          f"gaps C-D: conc {r['gap_conc']['est']:+.2f}, other {r['gap_other']['est']:+.2f}, minor {r['gap_minor']['est']:+.2f}")
    rows.append(dict(sample=samp, n=len(d), gate="PASS", theta=th["est"], lo=th["lo"], hi=th["hi"], p=th["p"],
                     gap_conc=r["gap_conc"]["est"], gap_other=r["gap_other"]["est"], gap_minor=r["gap_minor"]["est"]))
pd.DataFrame(rows).to_csv(os.path.join(OUT, "m3_minutes_model.csv"), index=False)

# QB-only descriptive table (gate fails by design)
print("\n=== QB-only (descriptive; gate failed) return by group x band ===")
dq_ = E1[E1.pos_class == "QB"]
print(pd.DataFrame({GL[g]: [rate(dq_.ret1[(dq_.grp4 == g) & (dq_.band == b)]) for b in ["CLOSE", "MID", "DECIDED"]] for g in GROUPS},
                   index=["CLOSE", "MID", "DECIDED"]).to_string())

# ADDED (deviation 3, descriptive only): crude CLOSE/DECIDED ratio of return rates, because concussed return rates sit
# near the floor, where an absolute-scale interaction is compressed.
print("\n=== ADDED (descriptive): crude CLOSE/DECIDED return-rate ratio by group ===")
for samp, d in (("POOLED", msample(E1)), ("NON-QB", msample(E1[E1.pos_class == "NONQB"])), ("POOLED S2", msample(E1[~E1.late]))):
    s = []
    for gname in MODEL_GROUPS:
        x = d[d.grp3 == gname]
        c, dd = x.ret[x.band == "CLOSE"].mean(), x.ret[x.band == "DECIDED"].mean()
        s.append(f"{GL[gname]} {c:.3f}/{dd:.3f} = {c / dd:.2f}")
    print(f"  {samp}: " + " | ".join(s))
