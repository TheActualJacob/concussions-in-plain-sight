#!/usr/bin/env python3
"""E4: pin the injury play via '[Player] was injured during the play' mentions.

For each diagnosed QB-game: search that QB's dropback descriptions for an
injury mention naming the QB (format 'TEAM-##-F.Last was injured').
Outputs:
  - visibility split of the 109 diagnosed games: mention vs none x exited
  - overlap of mention plays with violent-flagged plays (proxy validation)
  - injury-anchored deltas where window allows
Limitation (log): designed QB runs are not in qb_dropbacks; mentions on those
plays are missed. Scrambles/sacks/passes are covered.
"""
import os, re, math
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
db = pd.read_parquet(os.path.join(HERE, "tables", "qb_dropbacks.parquet"))
g = pd.read_parquet(os.path.join(HERE, "tables", "qb_games.parquet"))

PAT = re.compile(r"([A-Z]{2,3})-(\d+)-([A-Z]\.[A-Za-z'\-\. ]+?) was injured")

def qb_mention_plays(plays, qb_name):
    """plays of one qb-game; qb_name like 'A.Rodgers'"""
    hits = []
    for _, p in plays.iterrows():
        d = p["desc"] or ""
        for m in PAT.finditer(d):
            if m.group(3).strip().lower() == str(qb_name).lower():
                hits.append(p)
    return hits

diag = g[g["diagnosed"] == 1]
rows = []
for _, gi in diag.iterrows():
    plays = db[(db["game_id"] == gi["game_id"])
               & (db["passer_player_id"] == gi["passer_player_id"])].sort_values("qb_db_idx")
    ments = qb_mention_plays(plays, gi["passer_player_name"])
    ev = ments[0] if ments else None
    rows.append(dict(game_id=gi["game_id"], qb=gi["passer_player_id"],
                     name=gi["passer_player_name"], exited=gi["exited"],
                     has_mention=int(ev is not None),
                     mention_violent=int(ev["violent"]) if ev is not None else np.nan,
                     mention_hit=int(ev["hit_any"]) if ev is not None else np.nan,
                     mention_pos=ev["qb_db_idx"] if ev is not None else np.nan,
                     n_db=len(plays)))
r = pd.DataFrame(rows)

print("=== E4: in-game injury-mention visibility of the 109 diagnosed QB-games ===")
tab = r.pivot_table(index="exited", columns="has_mention", values="game_id", aggfunc="size").fillna(0).astype(int)
tab.columns = ["no_mention", "mention"]
tab.index = ["finished_game", "exited_midgame"]
print(tab.to_string())
print(f"\nTotal with mention: {int(r['has_mention'].sum())}/{len(r)}")
m = r[r["has_mention"] == 1]
print(f"Mention play flagged violent (sack/penalty-hit): {int(m['mention_violent'].sum())}/{len(m)}")
print(f"Mention play flagged any hit: {int(m['mention_hit'].sum())}/{len(m)}")

# deltas anchored at the mention play, where >=3 both sides
MIN_SIDE = 3
deltas = []
for _, row in m.iterrows():
    plays = db[(db["game_id"] == row["game_id"]) & (db["passer_player_id"] == row["qb"])]
    pre = plays[plays["qb_db_idx"] < row["mention_pos"]]
    post = plays[plays["qb_db_idx"] > row["mention_pos"]]
    if len(pre) >= MIN_SIDE and len(post) >= MIN_SIDE:
        deltas.append(post["qb_epa"].mean() - pre["qb_epa"].mean())
d = pd.Series(deltas)
if len(d):
    print(f"\nInjury-anchored EPA delta (n={len(d)} games with >=3/>=3 window): "
          f"mean {d.mean():+.4f}  se {d.std()/math.sqrt(len(d)):.4f}")
    print("(small n expected: most mention-QBs exit immediately)")
r.to_csv(os.path.join(HERE, "results", "e4_mentions.csv"), index=False)
print("\nsaved results/e4_mentions.csv")
