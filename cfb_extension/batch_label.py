#!/usr/bin/env python3
"""
batch_label.py — label a set with the Message Batches API (50% price), same prompt/schema as label.py.

Usage: batch_label.py <labelset.parquet> <model> <tag> [--max-cost DOLLARS]
Selects rows with send or audit. Submits once (batch id saved to cache/batch_<tag>.json, so
re-running resumes polling instead of resubmitting), polls until ended, writes
cache/labels_<tag>.jsonl in label.py's format. Refuses to submit if the projected cost exceeds --max-cost.
"""
import os, sys, json, time, argparse
import pandas as pd
from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
from anthropic.types.messages.batch_create_params import Request
ap = argparse.ArgumentParser(); ap.add_argument("labelset"); ap.add_argument("model"); ap.add_argument("tag")
ap.add_argument("--max-cost", type=float, default=45.0)
args = ap.parse_args()
sys.argv = sys.argv[:1]
import label

HERE = os.path.dirname(os.path.abspath(__file__)); CACHE = os.path.join(HERE, "cache")
PRICE = {"claude-opus-5-5": (4.0, 20.0), "claude-sonnet-5-5": (2.0, 10.0)}
client = label.client
state_fn, out_fn = os.path.join(CACHE, f"batch_{args.tag}.json"), os.path.join(CACHE, f"labels_{args.tag}.jsonl")

ls = pd.read_parquet(args.labelset)
todo = ls[ls.send | ls.audit]
if not os.path.exists(state_fn):
    est = len(todo) * (2756 * PRICE[args.model][0] + 102 * PRICE[args.model][1]) / 1e6 / 2
    if est > args.max_cost:
        sys.exit(f"projected ${est:.2f} exceeds --max-cost ${args.max_cost:.2f}; not submitting")
    reqs = [Request(custom_id=f"r{int(r.row_id)}", params=MessageCreateParamsNonStreaming(
                model=args.model, max_tokens=8000, system=label.SYSTEM,
                messages=[{"role": "user", "content": label.user_msg(r)}],
                output_config={"effort": "low", "format": {"type": "json_schema", "schema": label.SCHEMA}}))
            for r in todo.itertuples()]
    b = client.messages.batches.create(requests=reqs)
    json.dump({"batch_id": b.id, "n": len(reqs), "model": args.model, "projected_cost": round(est, 2),
               "submitted": time.strftime("%Y-%m-%d %H:%M:%S")}, open(state_fn, "w"))
    print(f"submitted batch {b.id}: {len(reqs)} requests, projected ${est:.2f}", flush=True)
bid = json.load(open(state_fn))["batch_id"]

while True:
    b = client.messages.batches.retrieve(bid)
    c = b.request_counts
    print(f"{time.strftime('%H:%M:%S')} {b.processing_status}: processing {c.processing}, succeeded {c.succeeded}, "
          f"errored {c.errored}, expired {c.expired}", flush=True)
    if b.processing_status == "ended": break
    time.sleep(60)

n_in = n_out = 0
with open(out_fn, "w") as f:
    for res in client.messages.batches.results(bid):
        row = {"row_id": int(res.custom_id[1:]), "model": args.model}
        if res.result.type == "succeeded":
            msg = res.result.message
            row.update(stop_reason=msg.stop_reason, input_tokens=msg.usage.input_tokens, output_tokens=msg.usage.output_tokens)
            n_in += msg.usage.input_tokens; n_out += msg.usage.output_tokens
            if msg.stop_reason == "end_turn":
                row.update(json.loads(next(b.text for b in msg.content if b.type == "text")))
        else:
            row["stop_reason"] = f"batch_{res.result.type}"
        f.write(json.dumps(row) + "\n")
pin, pout = PRICE[args.model]
print(f"BATCH DONE: wrote {out_fn} | actual cost ${(n_in * pin + n_out * pout) / 1e6 / 2:.2f} "
      f"({n_in:,} input, {n_out:,} output tokens)", flush=True)
