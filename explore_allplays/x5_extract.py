#!/usr/bin/env python3
"""x5_extract.py — EXPLORATORY Part B: extract the timing/play facts of the head injury from cached recaps (PRESPEC §2).

Usage:
  x5_extract.py build                 build request texts for NFL (78 dev diagnosed, 2009-2023) and CFB (119 broad)
  x5_extract.py estimate              count_tokens for every request -> projected batch cost (no spend)
  x5_extract.py submit <nfl|cfb>      submit one Message Batch (refuses if cumulative projected cost > $30 cap)
  x5_extract.py collect <nfl|cfb>     poll until ended, write out/x5_extract_<league>.jsonl with token usage + actual cost
Reads ANTHROPIC_API_KEY from the repo-root .env (git-ignored; never printed). Model claude-opus-5-5, effort low.
Circularity guard: the prompt asks ONLY for quarter / clock / play type / yardage / defender of the injury play,
never performance descriptions."""
import os, sys, re, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cfb_extension"))
from xcommon import *
from textutil import recap, last_name

MODEL = "claude-opus-5-5"
PRICE_IN, PRICE_OUT = 4.0, 20.0          # $/MTok standard (claude-api skill, cached 2026-10-06); batch = 50%
CAP = 30.0
SCHEMA_OVERHEAD_TOK = 700                # conservative allowance for structured-output schema tokens not in count_tokens
EST_OUT_TOK = 800                        # conservative output allowance incl. low-effort thinking
STATE = os.path.join(OUT, "x5_state.json")

SYSTEM = """You extract facts from news text for a sports-medicine research project. For one target quarterback and one target game, you report WHEN and ON WHAT KIND OF PLAY the provided text says the target quarterback suffered his head injury (a concussion, a head injury, or the hit that led to his head-injury evaluation or exit) during the target game. You are an extractor, not a detective.

Rules:
1. Use only the provided text. Ignore anything you may already know about this player or game.
2. The target is the named quarterback on the named team. Ignore injuries to anyone else, including the opposing quarterback.
3. Report only facts about the moment of the injury: the quarter, the game clock, the kind of play, the yardage of that play, and the opposing player who made the hit, when the text states them. Never report, and never reason from, descriptions of how well or badly anyone played (statistics, completions, interceptions thrown, scores, benchings, quarterback changes). A quarterback change or a missed game is not evidence of when an injury happened.
4. If the text mentions several injuries to the target quarterback in the target game, report the head injury. If the text does not say when or on what play the head injury happened, set injury_moment_stated to false and leave every other field empty or "unknown".
5. Source B is a recap of the team's NEXT game. It may describe the target game's injury (for example "he was hurt in the third quarter of last week's game"); use it only for that.
6. quarter: "1", "2", "3", "4" or "OT" when the text states the quarter or uses an unambiguous equivalent ("late in the first half" = "2"; "on the opening drive of the second half" = "3"; "on the game's first possession" = "1"; "with 8 minutes left in the game" = "4"). Use "first_half" or "second_half" when only the half is known (for example "he did not return after halftime" means the injury happened in the first half). Otherwise "unknown". quarter_phrase: the exact words of the text that state the quarter or half, copied character for character, or "" if unknown.
7. game_clock: the time remaining in that quarter as M:SS, only when the text gives a specific time ("with 4:12 left in the third quarter" = "4:12"; "with 11 1/2 minutes remaining" in the fourth quarter = "11:30"). Otherwise "". clock_phrase: the exact words stating the time, or "".
8. play_type, what the target quarterback was doing on the play on which he was hurt:
   - pass: he threw the ball on that play (including hits while or after throwing, and plays ending in an interception)
   - sack: he was sacked
   - scramble: he dropped back to pass and ran instead (including a slide at the end of a scramble)
   - designed_run: a called quarterback run, sneak, or option keeper
   - run_unspecified: he was hurt running with the ball and the text does not say whether it was a scramble or a designed run
   - other: anything else (blocking, catching a pass, tackling after a turnover, recovering a fumble)
   - unknown: the text does not say
   play_phrase: the exact words describing that play, or "".
9. play_yards: the yards gained on that play as an integer written as text (negative for a loss, e.g. "-7"), only if the text states it; otherwise "".
10. defender: the last name of the opposing player who made the hit or sack, only if the text names him; otherwise "".
11. quote: one exact contiguous span of the text (at most 60 words) containing the facts you report, copied character for character; "" if injury_moment_stated is false.
12. note: at most 25 words on anything ambiguous; "" if nothing."""

SCHEMA = {
    "type": "object",
    "properties": {
        "injury_moment_stated": {"type": "boolean"},
        "quarter": {"type": "string", "enum": ["1", "2", "3", "4", "OT", "first_half", "second_half", "unknown"]},
        "quarter_phrase": {"type": "string"},
        "game_clock": {"type": "string"},
        "clock_phrase": {"type": "string"},
        "play_type": {"type": "string", "enum": ["pass", "sack", "scramble", "designed_run", "run_unspecified", "other", "unknown"]},
        "play_phrase": {"type": "string"},
        "play_yards": {"type": "string"},
        "defender": {"type": "string"},
        "quote": {"type": "string"},
        "note": {"type": "string"},
    },
    "required": ["injury_moment_stated", "quarter", "quarter_phrase", "game_clock", "clock_phrase", "play_type",
                 "play_phrase", "play_yards", "defender", "quote", "note"],
    "additionalProperties": False,
}


def user_msg(r):
    a = f"Headline: {r['head1']}\nText: {r['story1']}" if r["story1"] else "(no text available)"
    b = f"Headline: {r['head2']}\nText: {r['story2']}" if r["story2"] else "(no text available)"
    return (f"Target quarterback: {r['qb_name']} (last name {r['last']}), team {r['team']}.\n"
            f"Target game: {r['gameday']}, {r['team']} vs {r['opponent']}.\n\n"
            f"SOURCE A - news recap of the target game:\n{a}\n\n"
            f"SOURCE B - news recap of {r['team']}'s next game, played {r['next_gameday']}:\n{b}")


def build():
    rows = []
    ts = pd.read_parquet(os.path.join(CFBCACHE, "nfl_testset.parquet"))
    ts = ts[(ts.stratum == "diagnosed") & (ts.season <= 2023) & (ts.season >= 2009)]
    for r in ts.itertuples():
        p1 = os.path.join(CFBCACHE, "espn_nfl", f"{int(r.espn)}.json") if pd.notna(r.espn) else None
        p2 = os.path.join(CFBCACHE, "espn_nfl", f"{int(r.next_espn)}.json") if pd.notna(r.next_espn) else None
        h1, s1, _ = recap(p1); h2, s2, _ = recap(p2)
        rows.append(dict(league="nfl", cid=f"n_{r.game_id}_{r.passer_player_id}", game_id=r.game_id, qb=r.passer_player_id,
                         season=int(r.season), qb_name=r.passer_player_name, last=r.last_name, team=r.posteam, opponent=r.opponent,
                         gameday=str(r.gameday), next_gameday=str(r.next_gameday), head1=h1, story1=s1, head2=h2, story2=s2))
    sc = pd.read_parquet(os.path.join(CFBCACHE, "cfb_labels_scored_cfb_v2_claude-opus-5-5.parquet"))
    sc = sc[sc.broad]
    for r in sc.itertuples():
        p1 = os.path.join(CFBCACHE, "espn_cfb", f"{int(r.game_id)}.json")
        p2 = os.path.join(CFBCACHE, "espn_cfb", f"{int(r.next_game)}.json") if pd.notna(r.next_game) else None
        h1, s1, _ = recap(p1); h2, s2, _ = recap(p2)
        rows.append(dict(league="cfb", cid=f"c_{int(r.game_id)}_{int(r.pid)}", game_id=str(int(r.game_id)), qb=str(int(r.pid)),
                         season=int(r.season), qb_name=r.name, last=last_name(r.name), team=r.team, opponent=r.opponent,
                         gameday=str(r.gameday), next_gameday=str(r.next_gameday), head1=h1, story1=s1, head2=h2, story2=s2,
                         strict=bool(r.strict)))
    df = pd.DataFrame(rows)
    df["has_text"] = (df.story1.str.len() + df.story2.str.len()) > 0
    assert df[df.league == "nfl"].season.max() <= 2023
    df.to_parquet(os.path.join(OUT, "x5_requests.parquet"))
    print(df.groupby("league").agg(n=("cid", "size"), has_text=("has_text", "sum"),
                                   has_A=("story1", lambda s: int((s.str.len() > 0).sum()))).to_string())


def client():
    import anthropic
    from dotenv import dotenv_values
    key = (dotenv_values(os.path.join(ROOT, ".env")).get("ANTHROPIC_API_KEY") or "").strip()
    assert key, "no ANTHROPIC_API_KEY in repo-root .env"
    return anthropic.Anthropic(api_key=key, max_retries=4)


def load_state():
    return json.load(open(STATE)) if os.path.exists(STATE) else {}


def estimate():
    from concurrent.futures import ThreadPoolExecutor
    df = pd.read_parquet(os.path.join(OUT, "x5_requests.parquet"))
    df = df[df.has_text]
    c = client()
    def cnt(r):
        return c.messages.count_tokens(model=MODEL, system=SYSTEM, messages=[{"role": "user", "content": user_msg(r)}]).input_tokens
    with ThreadPoolExecutor(4) as ex:
        toks = list(ex.map(cnt, [r for _, r in df.iterrows()]))
    df = df.assign(in_tok=toks)
    st = load_state(); st["estimate"] = {}
    tot = 0.0
    for lg, d in df.groupby("league"):
        cost = (d.in_tok.sum() + SCHEMA_OVERHEAD_TOK * len(d)) * PRICE_IN / 1e6 + EST_OUT_TOK * len(d) * PRICE_OUT / 1e6
        cost /= 2   # batch discount
        st["estimate"][lg] = dict(n=len(d), mean_in_tok=float(d.in_tok.mean()), projected_batch_cost=round(cost, 3))
        tot += cost
        print(f"{lg}: {len(d)} requests | mean counted input {d.in_tok.mean():.0f} tok (+{SCHEMA_OVERHEAD_TOK} schema allowance) "
              f"| output allowance {EST_OUT_TOK} | projected batch cost ${cost:.2f}")
    print(f"TOTAL projected ${tot:.2f} vs hard cap ${CAP:.2f} -> {'OK' if tot <= CAP else 'EXCEEDS CAP: do not submit'}")
    st["estimate_total"] = round(tot, 3)
    json.dump(st, open(STATE, "w"), indent=1)


def submit(lg):
    from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
    from anthropic.types.messages.batch_create_params import Request
    st = load_state()
    assert "estimate" in st, "run estimate first"
    if st.get(f"batch_{lg}"):
        sys.exit(f"{lg} already submitted: {st[f'batch_{lg}']['id']}")
    spent = sum(v.get("actual_cost", 0) for k, v in st.items() if k.startswith("batch_") and isinstance(v, dict))
    unfinished = sum(v.get("projected_cost", 0) for k, v in st.items()
                     if k.startswith("batch_") and isinstance(v, dict) and "actual_cost" not in v)
    proj = spent + unfinished + st["estimate"][lg]["projected_batch_cost"]
    if proj > CAP:
        sys.exit(f"projected cumulative ${proj:.2f} exceeds ${CAP} cap; not submitting")
    df = pd.read_parquet(os.path.join(OUT, "x5_requests.parquet"))
    df = df[(df.league == lg) & df.has_text]
    reqs = [Request(custom_id=r["cid"], params=MessageCreateParamsNonStreaming(
                model=MODEL, max_tokens=8000, system=SYSTEM,
                messages=[{"role": "user", "content": user_msg(r)}],
                output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}}))
            for _, r in df.iterrows()]
    b = client().messages.batches.create(requests=reqs)
    st[f"batch_{lg}"] = {"id": b.id, "n": len(reqs), "submitted": time.strftime("%Y-%m-%d %H:%M:%S"),
                         "projected_cost": st["estimate"][lg]["projected_batch_cost"]}
    json.dump(st, open(STATE, "w"), indent=1)
    print(f"submitted {lg} batch {b.id}: {len(reqs)} requests (projected ${st['estimate'][lg]['projected_batch_cost']:.2f}; "
          f"spent so far ${spent:.2f})")


def collect(lg):
    st = load_state()
    bid = st[f"batch_{lg}"]["id"]
    c = client()
    while True:
        b = c.messages.batches.retrieve(bid)
        rc = b.request_counts
        print(f"{time.strftime('%H:%M:%S')} {b.processing_status}: processing {rc.processing}, succeeded {rc.succeeded}, "
              f"errored {rc.errored}, expired {rc.expired}", flush=True)
        if b.processing_status == "ended":
            break
        time.sleep(30)
    n_in = n_out = 0
    with open(os.path.join(OUT, f"x5_extract_{lg}.jsonl"), "w") as f:
        for res in c.messages.batches.results(bid):
            row = {"cid": res.custom_id}
            if res.result.type == "succeeded":
                m = res.result.message
                row.update(stop_reason=m.stop_reason, input_tokens=m.usage.input_tokens, output_tokens=m.usage.output_tokens)
                n_in += m.usage.input_tokens; n_out += m.usage.output_tokens
                if m.stop_reason == "end_turn":
                    row.update(json.loads(next(x.text for x in m.content if x.type == "text")))
            else:
                row["stop_reason"] = f"batch_{res.result.type}"
            f.write(json.dumps(row) + "\n")
    cost = (n_in * PRICE_IN + n_out * PRICE_OUT) / 1e6 / 2
    st[f"batch_{lg}"].update(actual_cost=round(cost, 4), input_tokens=n_in, output_tokens=n_out,
                             ended=time.strftime("%Y-%m-%d %H:%M:%S"))
    json.dump(st, open(STATE, "w"), indent=1)
    print(f"{lg} DONE: actual cost ${cost:.4f} ({n_in:,} input, {n_out:,} output tokens)")


if __name__ == "__main__":
    cmd = sys.argv[1]
    {"build": build, "estimate": estimate}.get(cmd, lambda: None)()
    if cmd == "submit":
        submit(sys.argv[2])
    elif cmd == "collect":
        collect(sys.argv[2])
