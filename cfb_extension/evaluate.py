#!/usr/bin/env python3
"""
evaluate.py — score labeler models against the NFL injury report (dev window) and
write a disagreement review file.

Usage: evaluate.py <testset.parquet> <prompt_version> <model_a> <model_b>
"""
import os, sys, json, re
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache")
PRICE = {"claude-opus-5-5": (4.0, 20.0), "claude-sonnet-5-5": (2.0, 10.0)}  # $/MTok standard; batch = half
HEAD = {"confirmed_concussion", "probable_head_injury"}

ts = pd.read_parquet(sys.argv[1]).reset_index(drop=True); ts["row_id"] = ts.index
VER = sys.argv[2]
models = sys.argv[3:5]
norm = lambda s: re.sub(r"\s+", " ", (s or "")).strip().lower()

def load(model):
    rows = [json.loads(l) for l in open(os.path.join(CACHE, f"labels_{VER}_{model}.jsonl"))]
    d = pd.DataFrame(rows).drop_duplicates("row_id", keep="last").set_index("row_id")
    return d

L = {m: load(m) for m in models}
for m in models:
    d = L[m].reindex(ts.row_id)
    sent = d.stop_reason.notna()
    ok = d.stop_reason.eq("end_turn")
    lab = d.label.where(ok, "no_injury_evidence").fillna("no_injury_evidence")   # unsent / failed -> negative
    tim = d.timing.fillna("not_applicable")
    ts[f"{m}_label"], ts[f"{m}_timing"] = lab.values, tim.values
    ts[f"{m}_quote"] = d.evidence_quote.fillna("").values
    ts[f"{m}_note"] = d.note.fillna("").values
    ts[f"{m}_strict"] = (lab.eq("confirmed_concussion") & tim.isin(["this_game", "unclear"])).values
    ts[f"{m}_broad"] = (lab.isin(HEAD) & tim.isin(["this_game", "unclear"])).values
    src = (ts.head1 + " " + ts.pass1 + " " + ts.head2 + " " + ts.pass2).map(norm)
    q = ts[f"{m}_quote"].map(norm)
    ts[f"{m}_quote_ok"] = [(qq == "") or (qq in ss) for qq, ss in zip(q, src)]
    ts[f"{m}_sent"] = sent.values
    ts[f"{m}_cost"] = ((d.input_tokens.fillna(0) * PRICE[m][0] + d.output_tokens.fillna(0) * PRICE[m][1]) / 1e6).values

pos, neg = ts.stratum.eq("diagnosed"), ~ts.stratum.eq("diagnosed")
has_text = (ts.pass1.str.len() + ts.pass2.str.len()) > 0
print(f"Test set: {len(ts)} QB-games (2009-2023), {pos.sum()} diagnosed; {has_text.sum()} have any recap text; "
      f"{ts[models[0] + '_sent'].sum()} sent to models after keyword filter.\n")

def rate(x): return f"{x.mean():.0%} ({int(x.sum())}/{len(x)})"
for m in models:
    print(f"== {m}")
    for kind in ["strict", "broad"]:
        p = ts[f"{m}_{kind}"]
        print(f"  [{kind:6}] recall all diagnosed {rate(p[pos])} | recall where text exists {rate(p[pos & has_text])} | "
              f"false-positive rate {rate(p[neg])}")
    p = ts[f"{m}_broad"]
    print(f"  [broad ] recall by exit status (text exists): exited {rate(p[pos & has_text & ts.exited])} | finished {rate(p[pos & has_text & ~ts.exited])}")
    sent = ts[f"{m}_sent"]
    print(f"  quotes found verbatim in source: {rate(ts.loc[sent & ts[f'{m}_quote'].ne(''), f'{m}_quote_ok'])}")
    print(f"  label counts: {ts.loc[sent, f'{m}_label'].value_counts().to_dict()}")
    c = ts.loc[sent, f"{m}_cost"]
    print(f"  cost: ${c.sum():.2f} for {sent.sum()} calls = ${c.mean():.4f}/call standard, ${c.mean()/2:.4f}/call batch\n")

a, b = models
sent = ts[f"{a}_sent"] & ts[f"{b}_sent"]
agree_lab = ts[f"{a}_label"].eq(ts[f"{b}_label"]) & ts[f"{a}_timing"].eq(ts[f"{b}_timing"])
agree_bin = ts[f"{a}_broad"].eq(ts[f"{b}_broad"])
print(f"Agreement on {sent.sum()} games both labeled: exact label+timing {rate(agree_lab[sent])}, head-injury yes/no {rate(agree_bin[sent])}")
crit = sent & ~agree_bin
print(f"Disagreements that change the head-injury call: {crit.sum()} | other label/timing disagreements: {(sent & agree_bin & ~agree_lab).sum()}")

# review file: critical disagreements first, then other label disagreements
rev = ts[sent & ~agree_lab].copy()
rev["critical"] = ~agree_bin[rev.index]
rev = rev.sort_values(["critical", "stratum"], ascending=[False, True])
with open(os.path.join(CACHE, f"review_disagreements_{VER}.md"), "w") as f:
    f.write(f"# Labeler disagreements: {a} vs {b}\n\n"
            "For each case, read the passages and decide which label is right (or neither). "
            "'Injury report' is the NFL's own listing the following week - it is the truth about the diagnosis, "
            "but the text may simply not mention it.\n\n")
    for i, (_, r) in enumerate(rev.iterrows(), 1):
        f.write(f"---\n\n## {i}. {r.passer_player_name} ({r.posteam}) vs {r.opponent}, {r.gameday}"
                f"{'  - CHANGES HEAD-INJURY CALL' if r.critical else ''}\n\n"
                f"Injury report: {'**concussion listed next week**' if r.stratum == 'diagnosed' else 'no concussion listed'} | "
                f"exited early: {r.exited} | missed next game: {r.missed_next}\n\n")
        for m in models:
            f.write(f"- **{m}**: `{r[m + '_label']}` / `{r[m + '_timing']}`"
                    f"{'' if r[m + '_quote_ok'] else ' (QUOTE NOT FOUND IN SOURCE)'}\n"
                    f"  - quote: {r[m + '_quote'] or '-'}\n" + (f"  - note: {r[m + '_note']}\n" if r[m + '_note'] else ""))
        f.write(f"\n**Your call:** ____\n\n**Source A** ({r.head1}): {r.pass1 or '(none)'}\n\n**Source B** ({r.head2}): {r.pass2 or '(none)'}\n\n")
print(f"\nReview file: cfb_extension/cache/review_disagreements_{VER}.md ({len(rev)} cases, {int(rev.critical.sum())} critical)")
ts.to_parquet(os.path.join(CACHE, f"nfl_testset_scored_{VER}.parquet"))
