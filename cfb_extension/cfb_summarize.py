#!/usr/bin/env python3
"""
cfb_summarize.py — summarize CFB labels: counts by season, finished-game share, filter audit,
quote verification, and a hand-check review sample.

Usage: cfb_summarize.py <tag>   (reads cache/cfb_labelset.parquet + cache/labels_<tag>.jsonl)
"""
import os, sys, json, re
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); CACHE = os.path.join(HERE, "cache")
TAG = sys.argv[1]
HEAD = {"confirmed_concussion", "probable_head_injury"}
norm = lambda s: re.sub(r"\s+", " ", (s or "")).strip().lower()

ls = pd.read_parquet(os.path.join(CACHE, "cfb_labelset.parquet")).set_index("row_id")
lab = pd.DataFrame([json.loads(l) for l in open(os.path.join(CACHE, f"labels_{TAG}.jsonl"))]).set_index("row_id")
d = ls.join(lab[["stop_reason", "label", "timing", "evidence_source", "evidence_quote", "note"]], how="left")
d["labeled"] = d.stop_reason.eq("end_turn")
d["label"] = d.label.where(d.labeled, "no_injury_evidence").fillna("no_injury_evidence")
d["timing"] = d.timing.fillna("not_applicable")
d["strict"] = d.label.eq("confirmed_concussion") & d.timing.isin(["this_game", "unclear"])
d["broad"] = d.label.isin(HEAD) & d.timing.isin(["this_game", "unclear"])
src = (d.head1.fillna("") + " " + d.pass1.fillna("") + " " + d.head2.fillna("") + " " + d.pass2.fillna("")).map(norm)
d["quote_ok"] = [(norm(q) == "") or (norm(q) in s) for q, s in zip(d.evidence_quote.fillna(""), src)]

sent = d.send | d.audit
print(f"Calls: {int(sent.sum())} | completed: {int(d.labeled.sum())} | other outcomes: "
      f"{d.loc[sent & ~d.labeled, 'stop_reason'].value_counts().to_dict()}")
q = d[d.labeled & d.evidence_quote.fillna("").ne("")]
print(f"Quotes found verbatim in source: {q.quote_ok.mean():.1%} ({int(q.quote_ok.sum())}/{len(q)})")
print(f"Label counts (filter-sent games): {d.loc[d.send & d.labeled, 'label'].value_counts().to_dict()}\n")

by =d.groupby("season").agg(starters=("name", "size"), strict=("strict", "sum"), broad=("broad", "sum"))
by["broad_per_100"] = (100 * by.broad / by.starters).round(2)
print(by.to_string())
tot = d[["strict", "broad"]].sum()
print(f"\nTOTAL 2014-2025: strict {int(tot.strict)} | broad {int(tot.broad)} labeled concussion QB-games "
      f"of {len(d)} starters ({100 * tot.broad / len(d):.2f} per 100; NFL injury-report rate was ~0.96 per 100)")

pos = d[d.broad & d.send]
print(f"\nAmong broad-labeled (filter-sent) games: exited early {pos.exited.mean():.0%} | finished the game {(~pos.exited).mean():.0%} "
      f"(n={len(pos)}); with a violent hit {(pos.n_violent > 0).mean():.0%}; evidence only in next-game recap "
      f"{pos.evidence_source.eq('source_b').mean():.0%}")

aud = d[d.audit]
dropped = int((d.has_text & ~d.send).sum())
k = int(aud.broad.sum())
print(f"\nFilter audit: {k} head-injury labels in {len(aud)} randomly sampled filtered-out games -> "
      f"est. {k / max(len(aud), 1) * dropped:.0f} missed of {dropped} filtered-out games "
      f"(vs {int(pos.shape[0])} found by the filter)")
for r in aud[aud.broad].itertuples():
    print(f"   audit hit: {r.name} ({r.team}) {r.gameday}: {r.label} | {str(r.evidence_quote)[:150]}")

# hand-check sample: 40 positives, 20 non-head injuries / cleared, 20 no-evidence (filter-sent)
rng = np.random.default_rng(20261031)
def pick(mask, n):
    idx = d.index[mask]; return list(rng.choice(idx, min(n, len(idx)), replace=False))
ids = pick(d.broad & d.send, 40) + pick(d.send & d.labeled & ~d.broad & d.label.ne("no_injury_evidence"), 20) + \
      pick(d.send & d.label.eq("no_injury_evidence"), 20)
with open(os.path.join(CACHE, "review_cfb_sample.md"), "w") as f:
    f.write("# College labels: hand-check sample\n\nFor each case, read the passages and mark whether the model's label is "
            "right. 40 head-injury labels, 20 other-injury/cleared, 20 no-evidence. This sample is the final validation "
            "for the college labels (prompt v2 was tuned on NFL cases).\n\n")
    for i, rid in enumerate(ids, 1):
        r = d.loc[rid]
        f.write(f"---\n\n## {i}. {r['name']} ({r.team}) vs {r.opponent}, {r.gameday}\n\n"
                f"exited early: {r.exited} | missed next game: {r.missed_next} | violent hits: {int(r.n_violent)}\n\n"
                f"- **Model label:** `{r.label}` / `{r.timing}`{'' if r.quote_ok else ' (QUOTE NOT FOUND)'}\n"
                f"  - quote: {r.evidence_quote or '-'}\n" + (f"  - note: {r.note}\n" if r.note else "") +
                f"\n**Correct?** ____\n\n**Source A** ({r.head1}): {r.pass1 or '(none)'}\n\n"
                f"**Source B** ({r.head2}): {r.pass2 or '(none)'}\n\n")
print(f"\nHand-check sample: cfb_extension/cache/review_cfb_sample.md ({len(ids)} cases)")
d.reset_index().to_parquet(os.path.join(CACHE, f"cfb_labels_scored_{TAG}.parquet"))
