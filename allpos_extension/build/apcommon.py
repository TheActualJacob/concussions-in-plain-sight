"""apcommon.py — shared loaders and frozen definitions for the all-positions data layer.

DATA LAYER ONLY. Nothing in allpos_extension/build computes an outcome statistic.

Seasons 2009-2023 ONLY. Every loader filters to SEASONS at read time and asserts it.
No 2024+ file is opened: file lists are generated from SEASONS, never globbed.

Frozen definitions reused (copied, and source-checked at run time by verify_frozen()):
  * concussion row flag + episode collapse   -> prepare.py
  * injury categories (regexes, classify)    -> explore_otherinj/ycommon.py (PRESPEC.md §1.2)
  * 'was injured' regex PAT                  -> prereg/final_run.py
"""
import os, re, math, ast
import numpy as np, pandas as pd

BUILD = os.path.dirname(os.path.abspath(__file__))
AP = os.path.dirname(BUILD)
ROOT = os.path.dirname(AP)
RAW_OLD = os.path.join(ROOT, "data_raw", "nflverse")      # read-only, existing
RAW_NEW = os.path.join(AP, "data_raw")                   # downloaded by 00_fetch.py
TAB = os.path.join(AP, "tables")
OUT = os.path.join(AP, "out")
FROZEN_TAB = os.path.join(ROOT, "tables")
SEASONS = list(range(2009, 2024))
PART_SEASONS = list(range(2016, 2024))
SNAP_SEASONS = list(range(2012, 2024))
assert max(SEASONS) <= 2023 and min(SEASONS) >= 2009
os.makedirs(TAB, exist_ok=True); os.makedirs(OUT, exist_ok=True)

# Historical / GSIS team codes -> nflverse pbp codes (pbp uses LA, LAC, LV throughout).
TEAM_MAP = {"OAK": "LV", "SD": "LAC", "STL": "LA", "SL": "LA", "ARZ": "ARI", "HST": "HOU",
            "CLV": "CLE", "BLT": "BAL", "JAC": "JAX", "LAR": "LA"}


def fix_team(s):
    return s.replace(TEAM_MAP)


def guard(df, col="season", lo=2009, hi=2023):
    df = df[df[col].isin(range(lo, hi + 1))].copy()
    assert len(df), "empty after season guard"
    assert df[col].max() <= 2023 and df[col].min() >= 2009, "data outside 2009-2023"
    return df


def _years(years):
    years = list(years)
    assert all(2009 <= y <= 2023 for y in years), "sealed year requested"
    return years


# ---------------- loaders ----------------
def load_injuries(years=SEASONS):
    fr = [pd.read_parquet(os.path.join(RAW_OLD, f"injuries_{y}.parquet")) for y in _years(years)]
    inj = guard(pd.concat(fr, ignore_index=True))
    inj["team_std"] = fix_team(inj["team"])
    return inj


def load_pbp(years=SEASONS, cols=None):
    fr = [pd.read_parquet(os.path.join(RAW_OLD, f"pbp_{y}.parquet"), columns=cols) for y in _years(years)]
    return guard(pd.concat(fr, ignore_index=True))


def load_participation(years=PART_SEASONS, cols=None):
    fr = []
    for y in _years(years):
        assert y >= 2016
        d = pd.read_parquet(os.path.join(RAW_OLD, f"participation_{y}.parquet"), columns=cols)
        d["season"] = y
        assert (d["nflverse_game_id"].str[:4].astype(int) == y).all(), "participation season mismatch"
        fr.append(d)
    return guard(pd.concat(fr, ignore_index=True))


def load_rosters(years=SEASONS, cols=None):
    fr = [pd.read_parquet(os.path.join(RAW_NEW, f"roster_weekly_{y}.parquet"), columns=cols) for y in _years(years)]
    r = guard(pd.concat(fr, ignore_index=True))
    if "team" in r: r["team"] = fix_team(r["team"])
    return r


def load_snaps(years=SNAP_SEASONS):
    fr = [pd.read_parquet(os.path.join(RAW_NEW, f"snap_counts_{y}.parquet")) for y in _years(years)]
    s = pd.concat(fr, ignore_index=True)
    s = guard(s) if len(s) else s
    s["team"] = fix_team(s["team"]); s["opponent"] = fix_team(s["opponent"])
    return s


def load_players():
    return pd.read_parquet(os.path.join(RAW_NEW, "players.parquet"))


def load_frozen_conc_episodes():
    ep = pd.read_parquet(os.path.join(FROZEN_TAB, "conc_episodes.parquet"))
    ep = ep[ep["season"].isin(SEASONS)].copy()       # sealed rows dropped at read, never inspected
    ep["season"] = ep["season"].astype(int)
    return guard(ep)


# ---------------- position groups ----------------
POS_GROUP = {"QB": "QB", "RB": "RB", "FB": "RB", "HB": "RB", "WR": "WR", "TE": "TE",
             "T": "OL", "G": "OL", "C": "OL", "OL": "OL", "OT": "OL", "OG": "OL", "LT": "OL", "RT": "OL", "LG": "OL", "RG": "OL",
             "DE": "DL", "DT": "DL", "NT": "DL", "DL": "DL",
             "LB": "LB", "ILB": "LB", "OLB": "LB", "MLB": "LB",
             "CB": "DB", "S": "DB", "FS": "DB", "SS": "DB", "DB": "DB", "SAF": "DB",
             "K": "ST", "P": "ST", "LS": "ST", "KR": "ST", "PR": "ST"}
POS_GROUPS = ["QB", "RB", "WR", "TE", "OL", "DL", "LB", "DB", "ST"]


def pos_group(s):
    return s.map(POS_GROUP).fillna("OTHER")


# ============ FROZEN (prepare.py): concussion flag and episode collapse ============
def conc_mask(inj):
    return (inj["report_primary_injury"].str.contains("oncussion", na=False)
            | inj["report_secondary_injury"].str.contains("oncussion", na=False)
            | inj["practice_primary_injury"].str.contains("oncussion", na=False))


def collapse(rows):
    """prepare.py episode collapse: sort (gsis_id, season, week); gap > 2 weeks within
    player-season (or first row) starts an episode; attributes taken from the first row."""
    conc = rows.sort_values(["gsis_id", "season", "week"]).copy()
    conc["gap"] = conc.groupby(["gsis_id", "season"])["week"].diff().fillna(99)
    conc["episode_id"] = (conc["gap"] > 2).cumsum()
    ep = (conc.groupby("episode_id")
          .agg(gsis_id=("gsis_id", "first"), season=("season", "first"),
               start_week=("week", "first"), end_week=("week", "max"),
               position=("position", "first"), full_name=("full_name", "first"),
               team=("team", "first"), n_weeks=("week", "nunique"),
               first_report_status=("report_status", "first")))
    return ep.reset_index(drop=True), conc


# ============ FROZEN (explore_otherinj/ycommon.py, PRESPEC §1.2): categories ============
EXCL_RE = re.compile(r"illness|not injury|personal|\brest|coach|\bflu\b|non-football", re.I)
CONC = "oncussion"
HEADO_RE = re.compile(r"\bhead\b|\bneck\b|\bjaw\b|\bnose\b|\bear\b|\bface\b|\bfacial\b|\beye\b|\bthroat\b", re.I)
LOW = "nkle|nee|amstring|roin|alf|uadric|oot |oot$|oe"   # experiments/e3_power.py, case-sensitive, verbatim
LOW_RE = re.compile(LOW)
UPPER_RE = re.compile(r"shoulder|\barm\b|forearm|upper arm|elbow|hand|wrist|finger|thumb|collarbone|clavicle|bicep|tricep", re.I)
TORSO_RE = re.compile(r"\bribs?\b|rib cage|chest|\bback\b|abdom|oblique|\bcore\b|\bhips?\b|pectoral|glute|spleen|kidney|sternum|lumbar|pelvi", re.I)
BODY = ["LOWER", "UPPER", "TORSO", "RESIDUAL"]
CATS = ["HEAD-OTHER"] + BODY


def classify(s):
    """Set of non-HEAD categories a single field string belongs to (PRESPEC §1.2)."""
    if s is None or (isinstance(s, float) and math.isnan(s)) or not str(s).strip():
        return set()
    s = str(s)
    if EXCL_RE.search(s) or CONC in s:
        return set()
    out = set()
    if HEADO_RE.search(s):
        out.add("HEAD-OTHER")
    low = bool(LOW_RE.search(s))
    if low:
        out.add("LOWER")
    if UPPER_RE.search(s):
        out.add("UPPER")
    if TORSO_RE.search(s) and not low:
        out.add("TORSO")
    if not out:
        out.add("RESIDUAL")
    return out
# ============ END FROZEN ============


def is_excluded(s):
    """EXCLUDED category (PRESPEC §1.2 first row): explicit non-injury reason. Missing/empty strings
    are NOT turned into EXCLUDED episodes here (they carry no category, PRESPEC §1.1)."""
    if s is None or (isinstance(s, float) and math.isnan(s)) or not str(s).strip():
        return False
    s = str(s)
    return bool(EXCL_RE.search(s)) and CONC not in s


# ============ FROZEN (prereg/final_run.py) ============
PAT = re.compile(r"([A-Z]{2,3})-(\d+)-([A-Z]\.[A-Za-z'\-\. ]+?) was injured")
# Looser companion used only for the jersey-number match (catches 'Jos.Allen'-style names PAT cannot).
PAT_LOOSE = re.compile(r"([A-Z]{2,3})-(\d+)-([A-Za-z][^\s(]*?(?: [A-Z][A-Za-z'\-\.]*)?) was injured")


def _src(path, name, kind="func"):
    src = open(path).read()
    for node in ast.parse(src).body:
        if kind == "func" and isinstance(node, ast.FunctionDef) and node.name == name:
            return ast.get_source_segment(src, node)
        if kind == "assign" and isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets):
            return ast.get_source_segment(src, node)
    raise KeyError(name)


def verify_frozen():
    me = os.path.abspath(__file__)
    yc = os.path.join(ROOT, "explore_otherinj", "ycommon.py")
    assert _src(yc, "classify") == _src(me, "classify"), "classify not verbatim"
    for v in ["EXCL_RE", "CONC", "HEADO_RE", "LOW", "LOW_RE", "UPPER_RE", "TORSO_RE"]:
        assert _src(yc, v, "assign") == _src(me, v, "assign"), f"{v} not verbatim"
    fr = os.path.join(ROOT, "prereg", "final_run.py")
    assert _src(fr, "PAT", "assign") == _src(me, "PAT", "assign"), "PAT not verbatim"
    prep = open(os.path.join(ROOT, "prepare.py")).read()
    for line in ['conc["gap"] = conc.groupby(["gsis_id", "season"])["week"].diff().fillna(99)',
                 'conc["episode_id"] = (conc["gap"] > 2).cumsum()',
                 'inj["report_primary_injury"].str.contains("oncussion", na=False)',
                 'inj["report_secondary_injury"].str.contains("oncussion", na=False)',
                 'inj["practice_primary_injury"].str.contains("oncussion", na=False))']:
        assert line in prep, f"prepare.py line not found: {line}"
    return True


def tee(path):
    """Mirror prints to a log file in out/."""
    import sys
    class T:
        def __init__(self, f): self.f = open(f, "w"); self.o = sys.stdout
        def write(self, s): self.o.write(s); self.f.write(s)
        def flush(self): self.o.flush(); self.f.flush()
    sys.stdout = T(path)
