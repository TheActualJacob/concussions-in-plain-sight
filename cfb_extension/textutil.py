"""textutil.py — shared ESPN recap fetching and passage trimming (NFL and CFB use identical rules)."""
import os, re, json, time, urllib.request

INJ = re.compile(r"concuss|\bhead\b(?!\s+coach)|protocol|injur|hurt|upper[- ]body|evaluat|helmet|"
                 r"dazed|woozy|wobbl|locker room|x-ray|medical tent|blue tent|knocked (out|from)|"
                 r"did not return|didn't return|left the game|sidelined|ruled out", re.I)
SUFFIX = {"jr", "jr.", "sr", "sr.", "ii", "iii", "iv", "v"}

def last_name(name):
    toks = [t for t in re.split(r"[\s.]+", name or "") if t]
    toks = [t for t in toks if t.lower() not in SUFFIX]
    return toks[-1] if toks else ""

def fetch_summary(league, eid, outdir):
    """league: 'nfl' or 'college-football'. Caches raw JSON; returns path or None."""
    fn = os.path.join(outdir, f"{int(eid)}.json")
    if os.path.exists(fn): return fn
    url = f"https://site.api.espn.com/apis/site/v2/sports/football/{league}/summary?event={int(eid)}"
    req = urllib.request.Request(url, headers={"User-Agent": "research-feasibility/0.1"})
    for attempt in range(3):
        try:
            data = urllib.request.urlopen(req, timeout=30).read()
            open(fn, "wb").write(data); time.sleep(0.4); return fn
        except Exception:
            time.sleep(2 + 3 * attempt)
    return None

def recap(path):
    if not path or not os.path.exists(path): return "", "", ""
    j = json.load(open(path))
    art = j.get("article") or {}
    story = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", art.get("story", "") or "")).strip()
    try: date = j["header"]["competitions"][0]["date"][:10]
    except (KeyError, IndexError): date = ""
    return (art.get("headline") or "").strip(), story, date

def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z\"'(])", text or "") if s.strip()]

def passages(story, last):
    """Sentences naming the QB (or 'quarterback') or containing injury language, +-1 neighbor."""
    ss = sentences(story)
    hit = [i for i, s in enumerate(ss) if re.search(rf"\b{re.escape(last)}\b|quarterback|\bQB\b", s) or INJ.search(s)]
    keep = sorted({j for i in hit for j in (i - 1, i, i + 1) if 0 <= j < len(ss)})
    out, prev = [], None
    for j in keep:
        if prev is not None and j != prev + 1: out.append("[...]")
        out.append(ss[j]); prev = j
    return " ".join(out)

def tight_filter(p1, p2, last):
    """Send to the model only if injury language appears in a sentence naming the QB or the next sentence.
    On the NFL test set this kept 100% of the concussions the models caught and cut calls ~20%."""
    for t in (p1, p2):
        ss = sentences(t)
        for i, s in enumerate(ss):
            if re.search(rf"\b{re.escape(last)}\b", s) and any(INJ.search(x) for x in ss[i:i + 2]):
                return True
    return False
