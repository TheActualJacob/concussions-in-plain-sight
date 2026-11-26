#!/usr/bin/env python3
"""A9 (Task 2): assemble audit/out/manual_audit_dev.csv for the 80 DEV diagnosed
QB-games: algorithmic labels (exited_v1/v2, participation, mention_v1/v2) joined to
the news-check columns in audit/news/*.csv (filled from public reporting; '?' where
no source was found). Summarises 'manual audit reclassified X of N'."""
import sys, os, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

ex = pd.read_csv(os.path.join(OUT, "a4_exit_allsnaps_dev.csv"))
me = pd.read_csv(os.path.join(OUT, "a3_mentions_by_game_dev.csv"))
news = pd.concat([pd.read_csv(f, dtype=str) for f in sorted(glob.glob(os.path.join(HERE, "audit", "news", "*.csv")))],
                 ignore_index=True)
news["team"] = news["team"].replace({"STL": "LA", "OAK": "LV", "SD": "LAC"})   # nflverse codes
news = news.drop_duplicates(["game_id", "team"])
m = ex.merge(me[["game_id", "team", "mention_v1", "mention_v2", "mention_v2_or_sub", "first_mention_play_type"]],
             on=["game_id", "team"]).merge(news, on=["game_id", "team"], how="left", suffixes=("", "_news"))
m = m.rename(columns={"qb": "qb"})
for c in ["news_finished", "news_injury_reported_in_game", "news_injury_play_described", "news_when_identified",
          "source_url", "notes"]:
    m[c] = m[c].fillna("?") if c in m else "?"
cols = ["season", "week", "game_id", "team", "qb", "exited_v1", "exited_v2", "exited_part", "mention_v1", "mention_v2",
        "mention_v2_or_sub", "news_finished", "news_injury_reported_in_game", "news_injury_play_described",
        "news_when_identified", "source_url", "notes"]
m = m[cols].sort_values(["season", "week", "game_id"])
m.to_csv(os.path.join(OUT, "manual_audit_dev.csv"), index=False)

print("=== A9: manual label audit, DEV diagnosed QB-games ===")
n = len(m); known = m[m.news_finished.isin(["Y", "N"])]
print(f"QB-games: {n}; news check resolved finished/exited for {len(known)}")
alg_fin = lambda col: (known[col] == 0)
news_fin = known.news_finished == "Y"
for col in ("exited_v1", "exited_v2"):
    dis = known[alg_fin(col) != news_fin]
    print(f"\n{col}: news disagrees on {len(dis)} of {len(known)}")
    for r in dis.itertuples():
        print(f"  {r.game_id} {r.qb}: {col}={getattr(r, col)} news_finished={r.news_finished} | {str(r.notes)[:160]}")
print(f"\nfinished per news: {int(news_fin.sum())}/{len(known)}  | v1 finished {int((m.exited_v1==0).sum())} | v2 finished {int((m.exited_v2==0).sum())}")
fin = known[news_fin]
print("news-finished games: injury known in-game? ", fin.news_injury_reported_in_game.value_counts().to_dict())
print("all games: when identified ", m.news_when_identified.str.extract(r"^(in-game|postgame|next day|later in week|\?)")[0].value_counts().to_dict())
print("\nsaved audit/out/manual_audit_dev.csv")
