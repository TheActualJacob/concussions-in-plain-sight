#!/usr/bin/env python3
"""
label.py — run the extraction-only concussion labeler over a test set.

Usage: label.py <testset.parquet> <model> [<model> ...]
Results append to cache/labels_<model>.jsonl (resumable: rows already labeled are skipped).
Reads ANTHROPIC_API_KEY from ../.env (never printed).

No refusal fallback is configured: a fallback would answer with a different
model and contaminate the model comparison. Refusals are recorded as such.
"""
import os, re, sys, json, threading
import pandas as pd
import anthropic
from dotenv import dotenv_values
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache")
KEY = (dotenv_values(os.path.join(HERE, "..", ".env")).get("ANTHROPIC_API_KEY") or "").strip()
client = anthropic.Anthropic(api_key=KEY, max_retries=4)
# v1: first comparison run. v2: clarified timing for Source-B-only evidence; stingers/neck are other_injury.
PROMPT_VERSION = "v2"

SYSTEM = """You label news text for a sports-medicine research project. For one target quarterback and one target game, you report what the provided text EXPLICITLY says about that player being injured. You are an extractor, not a detective.

Rules:
1. Only explicit statements about an injury count. Never infer an injury from poor play, statistics, a benching, a quarterback change, or a missed game when no injury is stated.
2. Use only the provided text. Ignore anything you may already know about this player or game.
3. The target is the named quarterback on the named team. Ignore injuries to anyone else, including the opposing quarterback or teammates.
4. Timing is relative to the target game:
   - this_game: the injury happened in the target game.
   - earlier_game: the injury predates the target game (e.g. "returned from a concussion suffered two weeks ago").
   - after_this_game: the text says the injury happened after the target game (e.g. in the next game itself, or in practice).
   - unclear: the text does not let you tell.
   - not_applicable: no injury is mentioned.
   Source B describes the team's NEXT game; a statement there such as "missed the game with a concussion sustained last week" refers to the target game (this_game). If Source B says the player missed the next game, is in the concussion protocol, or was in it during the week, but does not say when the injury happened, use unclear. When the player became unavailable, or when the protocol was reported, is not when the injury happened.
5. Labels (if several injuries to the target player are mentioned, label the most head-related one that happened in the target game; if none happened in the target game, label the most relevant one and set timing accordingly):
   - confirmed_concussion: the text says the player suffered or has a concussion, is in the concussion protocol, or missed or was limited because of a concussion.
   - probable_head_injury: a head injury, "concussion-like symptoms", or a hit to the head followed by an evaluation or an exit, without a stated concussion and without being cleared. Stingers, burners, and neck or spine injuries are other_injury unless the text also describes a head injury.
   - evaluated_cleared: evaluated for a concussion or head injury and explicitly cleared or returned to the game.
   - unspecified_injury: injured or hurt with no body part stated, or a vague description such as "upper-body injury".
   - other_injury: a specific injury that is not to the head or neck.
   - no_injury_evidence: the text does not say the target player was injured.
6. evidence_quote: copy one exact contiguous span (at most 40 words) from the provided text that supports your label. Copy it character for character. Use an empty string for no_injury_evidence.
7. note: at most 25 words on anything ambiguous (name confusion, timing doubt). Empty string if nothing."""

SCHEMA = {
    "type": "object",
    "properties": {
        "label": {"type": "string", "enum": ["confirmed_concussion", "probable_head_injury", "evaluated_cleared",
                                             "unspecified_injury", "other_injury", "no_injury_evidence"]},
        "timing": {"type": "string", "enum": ["this_game", "earlier_game", "after_this_game", "unclear", "not_applicable"]},
        "evidence_source": {"type": "string", "enum": ["source_a", "source_b", "none"]},
        "evidence_quote": {"type": "string"},
        "note": {"type": "string"},
    },
    "required": ["label", "timing", "evidence_source", "evidence_quote", "note"],
    "additionalProperties": False,
}

def user_msg(r):
    a = f"Headline: {r.head1}\nPassages: {r.pass1}" if r.pass1 else "(no text available)"
    b = f"Headline: {r.head2}\nPassages: {r.pass2}" if r.pass2 else "(no text available)"
    # nflverse names are abbreviated ("T.Tagovailoa"); CFB names are full ("Caleb Williams")
    hint = f"abbreviated first name; last name {r.last_name}" if re.match(r"^[A-Za-z]{1,3}\.[A-Za-z]", r.passer_player_name) else f"last name {r.last_name}"
    return (f"Target quarterback: {r.passer_player_name} ({hint}), team {r.posteam}.\n"
            f"Target game: {r.gameday}, {r.posteam} vs {r.opponent}.\n\n"
            f"SOURCE A - news recap of the target game (excerpts):\n{a}\n\n"
            f"SOURCE B - news recap of {r.posteam}'s next game, played {r.next_gameday} (excerpts):\n{b}")

def label_one(model, r):
    resp = client.messages.create(
        model=model, max_tokens=8000, system=SYSTEM,
        messages=[{"role": "user", "content": user_msg(r)}],
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
    )
    out = {"row_id": int(r.row_id), "model": model, "stop_reason": resp.stop_reason,
           "input_tokens": resp.usage.input_tokens, "output_tokens": resp.usage.output_tokens}
    if resp.stop_reason == "end_turn":
        out.update(json.loads(next(b.text for b in resp.content if b.type == "text")))
    return out

def main():
    ts = pd.read_parquet(sys.argv[1]).reset_index(drop=True)
    ts["row_id"] = ts.index
    todo_rows = ts[ts.prefilter & (ts.pass1.str.len() + ts.pass2.str.len() > 0)]
    lock = threading.Lock()
    for model in sys.argv[2:]:
        fn = os.path.join(CACHE, f"labels_{PROMPT_VERSION}_{model}.jsonl")
        done = {json.loads(l)["row_id"] for l in open(fn)} if os.path.exists(fn) else set()
        todo = [r for r in todo_rows.itertuples() if r.row_id not in done]
        print(f"{model}: {len(todo)} to label ({len(done)} already done)", flush=True)
        def work(r):
            try:
                out = label_one(model, r)
            except anthropic.APIStatusError as e:
                out = {"row_id": int(r.row_id), "model": model, "stop_reason": f"api_error_{e.status_code}"}
            with lock:
                with open(fn, "a") as f: f.write(json.dumps(out) + "\n")
        with ThreadPoolExecutor(6) as ex: list(ex.map(work, todo))
        print(f"{model}: finished", flush=True)

if __name__ == "__main__":
    main()
