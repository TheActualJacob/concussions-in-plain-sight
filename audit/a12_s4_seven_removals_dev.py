"""S4 development-window check of the 7 removals behind the estimate (referee review, 2026-11-03). DEV 2009-2023 ONLY.

Rebuilds S4 from raw nflverse pbp/injuries (reproduces cells 916/81/311/31), lists the 7 violent-DECIDED removals,
and reports the DiD after dropping the doubtful-concussion game (2023_08_ATL_TEN), the apparent-arm-injury exit
(2018_08_NE_BUF), both, snaps within 0.02 of a band cutoff, and quarters 1-3 only. p-values here treat plays as
independent (the paper reports clustered inference); estimates are the point of this check.
Usage: /usr/local/bin/python3 audit/a12_s4_seven_removals_dev.py "$PWD" > audit/out/a12_s4_seven_removals_dev.txt
"""
import sys, math, pandas as pd, numpy as np
R=sys.argv[1]; Y=range(2009,2024)
inj=pd.concat([pd.read_parquet(f"{R}/data_raw/nflverse/injuries_{y}.parquet") for y in Y])
m=(inj.report_primary_injury.str.contains("oncussion",na=False)|inj.report_secondary_injury.str.contains("oncussion",na=False)
   |inj.practice_primary_injury.str.contains("oncussion",na=False))
c=inj[m].sort_values(["gsis_id","season","week"]).copy()
c["gap"]=c.groupby(["gsis_id","season"]).week.diff().fillna(99); c["eid"]=(c.gap>2).cumsum()
ep=c.groupby("eid").agg(gsis_id=("gsis_id","first"),season=("season","first"),sw=("week","first"),pos=("position","first"))
strict=set(zip(ep[ep.pos=="QB"].gsis_id,ep[ep.pos=="QB"].season,ep[ep.pos=="QB"].sw-1))
cols=["game_id","season","week","play_id","posteam","defteam","qb_dropback","sack","qb_hit","passer_player_id",
      "penalty_type","penalty_team","wp","fixed_drive","qtr"]
p=pd.concat([pd.read_parquet(f"{R}/data_raw/nflverse/pbp_{y}.parquet",columns=cols) for y in Y],ignore_index=True)
assert p.season.max()<=2023
db=p[(p.qb_dropback==1)&p.passer_player_id.notna()].sort_values(["game_id","play_id"]).copy()
vp=db.penalty_type.fillna("").str.contains("Roughing the Passer|Unnecessary Roughness|Lowering the Head",case=False)
db["violent"]=((db.sack==1)|((db.qb_hit==1)&vp&(db.penalty_team==db.defteam))).astype(int)
g=db.groupby(["game_id","posteam"])
db["n1"]=g.passer_player_id.shift(-1); db["n2"]=g.passer_player_id.shift(-2); db["d1"]=g.fixed_drive.shift(-1)
db=db[db.n2.notna()].copy()
db["miss"]=((db.passer_player_id!=db.n1)&(db.passer_player_id!=db.n2)).astype(int)
db["drive_end"]=(db.d1!=db.fixed_drive).astype(int)
lev=(db.wp-0.5).abs(); db["band"]=np.where(lev<=0.2,"CLOSE",np.where(lev>0.35,"DECIDED","MID"))
db=db[db.band!="MID"]
db["diag"]=[int(k in strict) for k in zip(db.passer_player_id,db.season,db.week)]
d=db[db.diag==1]
def did(x,lab):
    o={}
    for b in ("CLOSE","DECIDED"):
        for v in (0,1):
            cc=x[(x.band==b)&(x.violent==v)]; o[(b,v)]=(cc.miss.mean() if len(cc) else np.nan,len(cc),int(cc.miss.sum()))
    e=(o["DECIDED",1][0]-o["DECIDED",0][0])-(o["CLOSE",1][0]-o["CLOSE",0][0])
    var=sum(r*(1-r)/n for r,n,_ in o.values() if n>0)
    z=e/math.sqrt(var) if var>0 else float('nan')
    print(f"{lab}: DiD {100*e:+.1f}pp z={z:.2f} p={math.erfc(abs(z)/2**.5):.3f} cells(n,miss)={ {k:(v[1],v[2]) for k,v in o.items()} }")
print("diag QB-games:",d.groupby(["game_id","passer_player_id"]).ngroups)
did(d,"S4 dev reproduction")
did(d[d.drive_end==1],"S4 | next dropback on new drive")
did(d,"ALL (reproduction)")
did(d[d.game_id!="2023_08_ATL_TEN"],"drop Ridder game (concussion doubtful)")
did(d[d.game_id!="2018_08_NE_BUF"],"drop Anderson game (exit for apparent arm injury)")
did(d[~d.game_id.isin(["2023_08_ATL_TEN","2018_08_NE_BUF"])],"drop both")
lv=(d.wp-0.5).abs()
did(d[((lv-0.20).abs()>0.02)&((lv-0.35).abs()>0.02)],"drop snaps within 0.02 of either band cutoff")
did(d[d.qtr<=3],"quarters 1-3 only")
