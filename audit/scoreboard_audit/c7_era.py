#!/usr/bin/env python3
"""C7: era split for the 'Head'-listing issue (DEV 2009-2023 only). 'Head' listings are common for all positions
in 2009-2012 and nearly vanish from 2013, when 'Concussion' listings jump; S4 by era under each label rule.
Usage: SB_CACHE=<scratch parquet> /usr/local/bin/python3 audit/scoreboard_audit/c7_era.py > out/c7_era.txt"""
import os, sys, warnings
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sb_common import *

p = pbp_cached(); inj = load_inj()
d = add_removal(dropbacks(p)); d["band"] = band(d.wp)
k0 = strict_keys(episodes(inj, conc_mask(inj)))
kh = strict_keys(episodes(inj, conc_mask(inj, FIELDS_ALL, r"oncussion|^Head$|^Headaches?$")))
c = conc_mask(inj, FIELDS_ALL); h = conc_mask(inj, FIELDS_ALL, r"^Head$|^Headaches?$")
t = pd.DataFrame(dict(season=inj.season, conc=c, head=h, qb=inj.position == "QB"))
print("=== C7: era split (DEV) ===")
print("listing rows with 'concussion' / exact 'Head' by season, all positions:")
print(t.groupby("season")[["conc", "head"]].sum().T.to_string())
print("QB rows:")
print(t[t.qb].groupby("season")[["conc", "head"]].sum().T.to_string())
for lab, ks in (("prereg labels", k0), ("+Head labels", kh)):
    x = d[[k in ks for k in zip(d.passer_player_id, d.season, d.week)]]
    g = x[["game_id", "passer_player_id", "season"]].drop_duplicates()
    print(f"\n[{lab}] diagnosed QB-games 2009-12: {int((g.season <= 2012).sum())}, 2013-23: {int((g.season >= 2013).sum())}")
    for era, sel in (("2009-2012", x.season <= 2012), ("2013-2023", x.season >= 2013), ("2009-2023", x.season > 0)):
        print(f"   {era}: {fmt(did(x[sel], cluster='game_id'))}")

# combined label corrections (HEAD + drop evaluation-only listing + bye W-2), by era
EVAL_TXT = "gameday concussion protocol evaluation"
m = conc_mask(inj, FIELDS_ALL, r"oncussion|^Head$|^Headaches?$")
m &= ~np.logical_or.reduce([inj[f].fillna("").str.lower().eq(EVAL_TXT).values for f in FIELDS_ALL])
q = episodes(inj, m); q = q[q.is_qb]
kc = set(zip(q.gsis_id, q.season, q.start_week - 1))
qbg = set(zip(d.passer_player_id, d.season, d.week))
tw = set(zip(p.home_team, p.season, p.week)) | set(zip(p.away_team, p.season, p.week))
qt = d.drop_duplicates(["passer_player_id", "season", "week"]).set_index(["passer_player_id", "season", "week"]).posteam
for r in q.itertuples():
    k1, k2 = (r.gsis_id, r.season, r.start_week - 1), (r.gsis_id, r.season, r.start_week - 2)
    if k1 not in qbg and k2 in qbg and (qt[k2], r.season, r.start_week - 1) not in tw:
        kc.add(k2)
x = d[[k in kc for k in zip(d.passer_player_id, d.season, d.week)]]
print("\n[HEAD + EVAL + BYE labels]")
for era, sel in (("2009-2012", x.season <= 2012), ("2013-2023", x.season >= 2013), ("2009-2023", x.season > 0)):
    print(f"   {era}: {fmt(did(x[sel], cluster='game_id'))}")

# stricter 'Head' rule: only Head listings whose report_status is Out / Doubtful / Questionable (drop Probable / blank)
hm = conc_mask(inj, FIELDS_ALL, r"^Head$|^Headaches?$") & inj.report_status.fillna("").isin(["Out", "Doubtful", "Questionable"]).values
ks = strict_keys(episodes(inj, conc_mask(inj) | hm))
x = d[[k in ks for k in zip(d.passer_player_id, d.season, d.week)]]
print(f"\n[+Head listings with status Out/Doubtful/Questionable only] QB-games {x[['game_id','passer_player_id']].drop_duplicates().shape[0]}")
for era, sel in (("2009-2012", x.season <= 2012), ("2013-2023", x.season >= 2013), ("2009-2023", x.season > 0)):
    print(f"   {era}: {fmt(did(x[sel], cluster='game_id'))}")
