#!/usr/bin/env python3
"""
cfb_labelset.py — build the CFB labeling set from cached ESPN recaps.

send  = has recap text AND passes the tight keyword filter (goes to the model)
audit = seeded random 5% of games WITH text that the filter drops (also goes to the model,
        to measure what the filter misses in college text — it was only validated on NFL)
Writes cache/cfb_labelset.parquet and prints the exact call count and projected cost.
"""
import os
import numpy as np, pandas as pd
from textutil import recap, passages, tight_filter, last_name

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache"); ESPN = os.path.join(CACHE, "espn_cfb")
AUDIT_FRAC, SEED = 0.05, 20261031
# measured by cfb_cost_probe.py (count_tokens, calibrated on NFL billed tokens)
IN_TOK, OUT_TOK, PRICE = 2756, 102, {"claude-opus-5-5": (4.0, 20.0)}

qg = pd.read_parquet(os.path.join(CACHE, "cfb_qbgames.parquet")).reset_index(drop=True)
rows = []
for r in qg.itertuples():
    ln = last_name(r.name)
    h1, s1, d1 = recap(os.path.join(ESPN, f"{int(r.game_id)}.json"))
    h2, s2, d2 = recap(os.path.join(ESPN, f"{int(r.next_game)}.json")) if pd.notna(r.next_game) else ("", "", "")
    p1, p2 = passages(s1, ln), passages(s2, ln)
    rows.append(dict(passer_player_name=r.name, last_name=ln, posteam=r.team, gameday=d1, next_gameday=d2,
                     head1=h1, pass1=p1, head2=h2, pass2=p2, has_text=bool(s1 or s2),
                     send=bool((s1 or s2) and tight_filter(p1, p2, ln))))
ls = pd.concat([qg, pd.DataFrame(rows)], axis=1)
ls["row_id"] = ls.index
rng = np.random.default_rng(SEED)
dropped = ls.index[ls.has_text & ~ls.send]
ls["audit"] = False
ls.loc[rng.choice(dropped, int(round(AUDIT_FRAC * len(dropped))), replace=False), "audit"] = True
ls.to_parquet(os.path.join(CACHE, "cfb_labelset.parquet"))

calls = int((ls.send | ls.audit).sum())
pin, pout = PRICE["claude-opus-5-5"]
cost = calls * (IN_TOK * pin + OUT_TOK * pout) / 1e6 / 2
print(f"starter QB-games: {len(ls)} | with recap text: {int(ls.has_text.sum())} ({ls.has_text.mean():.0%})")
print(f"sent by filter: {int(ls.send.sum())} | filter audit sample: {int(ls.audit.sum())} | TOTAL CALLS: {calls}")
print(f"projected Opus 5.5 batch cost: ${cost:.2f}")
print(ls.groupby("season").agg(games=("row_id", "size"), text=("has_text", "mean"), send=("send", "mean")).round(2).to_string())
