#!/usr/bin/env python3
"""
cfb_cost_probe.py — project the cost of labeling CFB 2014–2025 without paying for it.

Samples violent-hit starter QB-games per season, fetches their ESPN recaps (game + team's next game),
measures recap coverage, passage length and tight-filter pass rate, then counts tokens with the free
count_tokens endpoint. Calibrated against the NFL v2 run's actual billed tokens.
"""
import os, sys, json
import numpy as np, pandas as pd
from concurrent.futures import ThreadPoolExecutor
sys.argv = sys.argv[:1]
import label
from textutil import fetch_summary, recap, passages, tight_filter, last_name

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache"); ESPN = os.path.join(CACHE, "espn_cfb"); os.makedirs(ESPN, exist_ok=True)
PER_SEASON, SEED = 50, 20261031
PRICE = {"claude-opus-5-5": (4.0, 20.0), "claude-sonnet-5-5": (2.0, 10.0)}
MODELS = list(PRICE)

qg = pd.read_parquet(os.path.join(CACHE, "cfb_qbgames.parquet"))
viol = qg[qg.n_violent > 0]
samp = viol.groupby("season").sample(n=PER_SEASON, random_state=SEED)
ids = sorted(set(samp.game_id) | set(samp.next_game.dropna().astype("int64")))
print(f"sample: {len(samp)} QB-games, {len(ids)} ESPN summaries to fetch", flush=True)
with ThreadPoolExecutor(3) as ex: list(ex.map(lambda e: fetch_summary("college-football", e, ESPN), ids))

rows = []
for r in samp.itertuples():
    ln = last_name(r.name)
    h1, s1, d1 = recap(os.path.join(ESPN, f"{int(r.game_id)}.json"))
    h2, s2, d2 = recap(os.path.join(ESPN, f"{int(r.next_game)}.json")) if pd.notna(r.next_game) else ("", "", "")
    p1, p2 = passages(s1, ln), passages(s2, ln)
    rows.append(dict(season=r.season, passer_player_name=r.name, last_name=ln, posteam=r.team, opponent=r.opponent,
                     gameday=d1, next_gameday=d2, head1=h1, pass1=p1, head2=h2, pass2=p2,
                     has_text=bool(s1 or s2), send=bool((s1 or s2) and tight_filter(p1, p2, ln))))
sm = pd.DataFrame(rows)

# free token counts: CFB sample prompts, plus NFL prompts to calibrate against actual billed tokens
def count(model, r):
    return client_count(model, label.user_msg(r))
def client_count(model, msg):
    return label.client.messages.count_tokens(model=model, system=label.SYSTEM,
                                              messages=[{"role": "user", "content": msg}]).input_tokens
send = sm[sm.send]
nfl = pd.read_parquet(os.path.join(CACHE, "nfl_testset.parquet")).reset_index(drop=True); nfl["row_id"] = nfl.index
proj = {}
for m in MODELS:
    act = pd.DataFrame([json.loads(l) for l in open(os.path.join(CACHE, f"labels_v2_{m}.jsonl"))]).set_index("row_id")
    cal = nfl.loc[act.index[:40]]
    with ThreadPoolExecutor(4) as ex:
        counted = list(ex.map(lambda r: count(m, r), cal.itertuples()))
        cfb_counts = list(ex.map(lambda r: count(m, r), send.itertuples()))
    overhead = float(np.mean(act.loc[cal.index, "input_tokens"].values - np.array(counted)))
    proj[m] = dict(in_tok=float(np.mean(cfb_counts)) + overhead, out_tok=float(act.output_tokens.mean()),
                   overhead=overhead, nfl_in=float(act.input_tokens.mean()))

by = sm.groupby("season").agg(coverage=("has_text", "mean"), send_rate=("send", "mean"))
n = qg.groupby("season").agg(all_starters=("pid", "size"), violent=("n_violent", lambda x: int((x > 0).sum())))
by = by.join(n)
by["calls_violent"] = by.violent * by.send_rate
by["calls_all"] = by.all_starters * by.send_rate
print("\nper season (sampled rates applied to full counts):")
print(by.round(2).to_string())
print(f"\npassage words per sent game: {send.pass1.str.split().str.len().add(send.pass2.str.split().str.len()).mean():.0f}")
for m in MODELS:
    p = proj[m]; pin, pout = PRICE[m]
    per_call = (p["in_tok"] * pin + p["out_tok"] * pout) / 1e6
    print(f"\n{m}: ~{p['in_tok']:.0f} input + {p['out_tok']:.0f} output tokens/call "
          f"(schema overhead {p['overhead']:.0f}; NFL actual input {p['nfl_in']:.0f}) -> ${per_call:.4f} standard, ${per_call/2:.4f} batch")
    for scope in ["violent", "all"]:
        calls = by[f"calls_{scope}"].sum()
        print(f"   {scope:7} starters: {calls:,.0f} calls -> ${calls*per_call:,.0f} standard | ${calls*per_call/2:,.0f} batch")
sm.to_parquet(os.path.join(CACHE, "cfb_cost_probe_sample.parquet"))
