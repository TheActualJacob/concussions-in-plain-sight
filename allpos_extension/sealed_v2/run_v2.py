#!/usr/bin/env python3
"""run_v2.py — FROZEN ONE-SHOT RUNNER for allpos_extension/PRESPEC_v2.md (commit 2cb5063).
v1 PRESPEC.md (commit aaa2329) governs wherever v2 is silent.

Modes (exactly one flag):
  --execute-sealed-once  THE official run (PHASE 2). Refuses to start if OUTPUT_v2_run.txt exists, if this file differs
                         from the version committed at git HEAD, or if any pinned v1 source / input differs. Computes
                         PRESPEC_v2 §4 (A4, A4-DDD, A5, A6a, A6b; per group; Q1-3; independent, CR1 game / player /
                         team-season, permutation 5,000 draws seed 20261102) and §5 sensitivities for SEALED, POOLED
                         (DEV+SEALED) and DEV-under-v2, plus A1/A2 (and the v1 game-level snap-share descriptive).
                         Writes out/v2_stats.csv, out/v2_A1_A2.csv, out/v2_gamelevel_snapshare.csv and, LAST, in one
                         temp-file + rename, OUTPUT_v2_run.txt (the official record). No statistic is printed before
                         that file exists; progress lines on stderr carry stage names and timings only.
  --selftest-v1          PHASE-1 check (a): the runner's code path with exposure = v1 V_P and v1 labels on DEV only
                         must reproduce analysis/out/a4_stats.csv, a5_A1_A2.csv, a5_gamelevel_snapshare.csv byte for
                         byte; the pooling path is checked on two pseudo-splits of DEV. Writes selftest/selftest_v1.txt.
  --synthetic            PHASE-1 check (b): planted-DiD synthetic worlds through the full analysis + output path.
  --counts               PHASE-1 checks (c)+(d): outcome-blind counts (labels, players, flagged plays), DEV and SEALED.

Reuse of v1 code (not reinvented): analysis/acommon.py is imported; analysis/a2_frames.py, a4_stats.py and
a5_descriptives.py are EXECUTED VERBATIM (bytes read from disk, SHA-256 pinned in PINS) in a namespace whose
`acommon` module is a shim identical to acommon except:
  CACHE / OUT       redirected into allpos_extension/sealed_v2/{cache,selftest/cache}/...
  load_split        returns (the games of the analysis' sample, {}) — the "DEV" variable of v1 code = analysis sample
  assert_dev        asserts every game belongs to that sample (and, outside the official run, that none is SEALED)
  tee               no-op (stdout is captured by the runner and placed in the official log)
  load_json/save_json  per-analysis cache; permutation results are cached together with the RNG state, so a run
                    resumed after an interruption draws exactly what an uninterrupted run draws
  cr1_cells         unchanged, except a fit with < 2 clusters returns the same beta with NaN SE (v1 would divide by 0)
  load_pg           (a5 only, v2 label rule) drops evaluation-designation player-games (PRESPEC_v2 §1)
  B_PERM            5,000 in the official run and the v1 self-test
NEW code (PRESPEC_v2 §1-§2, split handling, reporting): eval_designation_keys(), v2_flags() [V2, V2N],
build_split() / build_exposure() / materialize() [DEV, SEALED, POOLED], the extra §5 rows, verdicts, output.
Exposure columns seen by the v1 code under config "v2": vp := V2 (primary), vb := V2N (so v1's "V_B broad exposure"
rows ARE the V2N sensitivity and are relabelled), vp_v1 := v1 V_P (extra sensitivity rows), olp unchanged.
Label rule under config "v2": evaluation-designation player-games are removed from every sample by OR-ing them into
the v1 eligibility exclusion column `dq` (own DQ kept as `dq_own`); "episodes kept" sensitivity uses `dq_own`.
"""
import os, sys, io, re, json, math, time, types, shutil, hashlib, argparse, platform, subprocess, contextlib
import datetime, importlib.util, traceback, textwrap
from fractions import Fraction
import numpy as np, pandas as pd
import pyarrow.parquet as pq

HERE = os.path.dirname(os.path.abspath(__file__))
AP = os.path.dirname(HERE)
ROOT = os.path.dirname(AP)
AN = os.path.join(AP, "analysis")
EV = os.path.join(AP, "exposure_v2")
TAB = os.path.join(AP, "tables")
RAW = os.path.join(ROOT, "data_raw", "nflverse")
OUTPUT = os.path.join(HERE, "OUTPUT_v2_run.txt")
OUTD = os.path.join(HERE, "out")
SELF = os.path.join(HERE, "selftest")
REAL_CACHE = os.path.join(HERE, "cache")
SELF_CACHE = os.path.join(SELF, "cache")
ATTEMPTS = os.path.join(HERE, "run_attempts.log")
REL_SELF = "allpos_extension/sealed_v2/run_v2.py"

PLAY_SEASONS = list(range(2016, 2024))
assert min(PLAY_SEASONS) == 2016 and max(PLAY_SEASONS) == 2023
SEED = 20261102
B_OFFICIAL = 5000

# ---------------- pins (paths relative to the repo root) ----------------
PINS = {
    # v1 code executed / imported verbatim, and the v1 reference outputs used by the gates
    "allpos_extension/analysis/acommon.py": "a1a797b2d83de4a7fe77fde900e86f5a26934123a48e8a8af2b6193cbc87b98e",
    "allpos_extension/analysis/a2_frames.py": "0976eb86420ab5a8391a6785c07178d1434f2bda673ab5731e54319957b832bd",
    "allpos_extension/analysis/a4_stats.py": "6c94a2b7eebf0a33d1be749ff64e04b00ca75da42476b3ddbd0a5b6afefe53cb",
    "allpos_extension/analysis/a5_descriptives.py": "78eeec634ee41c20f01e41c50fc0e9e2e3fffd46790b8b85ecd1d3a0991db8d2",
    "allpos_extension/analysis/out/split.csv": "0dfab93a51ff622a16f663236f9817dc23a589857afdf12a689ac9022a302028",
    "allpos_extension/analysis/out/a4_stats.csv": "b2c3f670d5f67a3122783f5b01cc93fc7fa0217986001d404919ce89e773b2d6",
    "allpos_extension/analysis/out/a5_A1_A2.csv": "be880064a30c268ba595daa631850bddba1b79bdf9be04439e07c9fdfcbe91f4",
    "allpos_extension/analysis/out/a5_gamelevel_snapshare.csv": "eeb135ed3e7d195fea78f5e27b12821ad1d70ad6e49b86f824d0444347d9fb59",
    "allpos_extension/exposure_v2/ecommon.py": "4a4fb61043401dc50a87af5457b4e5cb3ef673b365af5760c6b772efad560dc7",
    "allpos_extension/PRESPEC_v2.md": "30f8c926430723209a1a0b6d284b3fc6943905938b3809daa0ccc52168625208",
    "allpos_extension/PRESPEC.md": "8a9f0dfdda06305e1eea3425d128d4786e1caa4236fbb741654e23c371e05c4d",
    # data
    "allpos_extension/tables/injury_episodes.parquet": "96bce64c3067244a2e6def57cafca2d0acf789040a9488fb5c097acc47fda6d4",
    "allpos_extension/tables/player_games.parquet": "a88aaffc95f2ea1093b7e0b322626f886ded618380869195f670dcb6a967a570",
    "allpos_extension/tables/player_plays.parquet": "cc703b0efb96ab8ad25df595c0d9092402bf2e05518aee8a5d2a5b675f04f06c",
    "allpos_extension/tables/team_plays.parquet": "05a2a9fdd91ef8d60522e8667d66445eb3264eba39bdacfe3db5f50f3bc24a37",
    "data_raw/nflverse/pbp_2016.parquet": "95eba04e2145e3c1c8ca502f2a3a76cfb0a5990680c3fb480f02a74a45f54a3b",
    "data_raw/nflverse/pbp_2017.parquet": "84eacd963c1fdd45965f6222c62e9329a7f3412f029d92c1ac5e34a1bb4d3710",
    "data_raw/nflverse/pbp_2018.parquet": "2e6f2dce7c7ebd46e985cabe0c17eb72b39a77f98cb4478409294f50b5820150",
    "data_raw/nflverse/pbp_2019.parquet": "60c3067017db2d28a78f66a79b657268be8578d9a5288e6a827efdcd7fe42540",
    "data_raw/nflverse/pbp_2020.parquet": "8889f5d8782b5c5dce3c3644acdc0322b228a7e9cb13fa36cbac250e260e9f60",
    "data_raw/nflverse/pbp_2021.parquet": "333ad34378e5339d5172717cc83378e908daf02c8699416ab3e17c2ec10f78d8",
    "data_raw/nflverse/pbp_2022.parquet": "931121d8897779d7944e2a293e92ed8799c8e5cceef84096ac42339003fedc09",
    "data_raw/nflverse/pbp_2023.parquet": "bd3484731408def6b0ec93225bba2bd7b2c65769ca707a2b9444d891abdc6776",
    "data_raw/nflverse/injuries_2016.parquet": "0f771af175147ec1f782aafdc0561e2601f7d843494c533a43d2951115b8495c",
    "data_raw/nflverse/injuries_2017.parquet": "1838af2b2ff29eb5a0cf8da54a672ebc5835a0f430a0067528d675ea5f5c0a40",
    "data_raw/nflverse/injuries_2018.parquet": "2ab4c15d0ce8e3afc57fb147d978076cfef848eec0a02f8da14c39b4a4a6db9b",
    "data_raw/nflverse/injuries_2019.parquet": "b03af1ed05bd6327bb01ce9f12d91ce7eb01ddf605c5755f0643fcfe8702efb4",
    "data_raw/nflverse/injuries_2020.parquet": "fc8d9c2af770a1af11182a8a3203e8ead780bfb1c08874694f2a7a07b2a1f454",
    "data_raw/nflverse/injuries_2021.parquet": "14729f0b5debda57df4fce30465a1dd7a34509472669ea01900dbe611b5f9cd7",
    "data_raw/nflverse/injuries_2022.parquet": "e25a1bd89d5a0c8ac384beef9a08b18de73e4b2e9457e43b4cad7c696ae469a7",
    "data_raw/nflverse/injuries_2023.parquet": "5d8d881aabd613c3172231b33ac0b4397b3f383498f5e4509c31f3c77c3402a3",
    "allpos_extension/data_raw/roster_weekly_2016.parquet": "70d0ceab697860e946a2acdafcae48809015dcdaf06bd21d26777473cff7db8f",
    "allpos_extension/data_raw/roster_weekly_2017.parquet": "2f633cf331f561ea5346238a1808e8a68811eb280084e75f0dd09880535c5012",
    "allpos_extension/data_raw/roster_weekly_2018.parquet": "0fcd3c3f098dbb5350be2095959acf38202602c6b3c71475e883fabda23077a8",
    "allpos_extension/data_raw/roster_weekly_2019.parquet": "08ef64996cecdff2f4631ca26b21ed9a39bf5fba0b3379d902e531facf81e5c4",
    "allpos_extension/data_raw/roster_weekly_2020.parquet": "8d601bf5c5d669465481421ad5cd1a1470d51792054e84bdc04f3620785f7530",
    "allpos_extension/data_raw/roster_weekly_2021.parquet": "3e9f67569e940b54b3778ef2c9150850920b5bf93143bad3bd158e649825cf6b",
    "allpos_extension/data_raw/roster_weekly_2022.parquet": "063c0da93f612811e1c4a4c12727a56fd2716197864795f15aa2f10a591b00c0",
    "allpos_extension/data_raw/roster_weekly_2023.parquet": "0fa5abf9b462a087ecb17f3268ed7233ce9935e95d77be94ad6bac66adf8e281",
}

# Outcome-blind count gate (PHASE-1 checks (c)+(d), re-asserted at the start of the official run).
# DEV V2 / V2N flagged plays among diagnosed regulars match exposure_v2/PROPOSAL.md §4 / out/e3_projection.csv
# (V2 166/155/460 = 781; V2N 97/150/417 = 664). Filled from `--counts`.
EXPECTED_COUNTS = json.loads(
    '{"DEV":{"diag_all_evalx|DB":0,"diag_all_evalx|FRONT":1,"diag_all_evalx|OL":0,"diag_all_evalx|POOLED-3":4,"diag_all_evalx|POOLED-4":4,"diag_all_evalx|SKILL":3,"diag_all|DB":195,"diag_all|FRONT":117,"diag_all|OL":107,"diag_all|POOLED-3":544,"diag_all|POOLED-4":651,"diag_all|SKILL":232,"diag_reg_bye_extra|DB":8,"diag_reg_bye_extra|FRONT":1,"diag_reg_bye_extra|OL":7,"diag_reg_bye_extra|POOLED-3":10,"diag_reg_bye_extra|POOLED-4":17,"diag_reg_bye_extra|SKILL":1,"diag_reg_evalx|DB":0,"diag_reg_evalx|FRONT":0,"diag_reg_evalx|OL":0,"diag_reg_evalx|POOLED-3":1,"diag_reg_evalx|POOLED-4":1,"diag_reg_evalx|SKILL":1,"diag_reg_offside|DB":0,"diag_reg_offside|FRONT":0,"diag_reg_offside|OL":0,"diag_reg_offside|POOLED-3":0,"diag_reg_offside|POOLED-4":0,"diag_reg_offside|SKILL":0,"diag_reg|DB":101,"diag_reg|FRONT":28,"diag_reg|OL":80,"diag_reg|POOLED-3":159,"diag_reg|POOLED-4":239,"diag_reg|SKILL":30,"dreg_plays_after_label_rule|DB":4094,"dreg_plays_after_label_rule|FRONT":1257,"dreg_plays_after_label_rule|OL":3595,"dreg_plays_after_label_rule|POOLED-3":6510,"dreg_plays_after_label_rule|SKILL":1159,"dreg_plays|DB":4094,"dreg_plays|FRONT":1257,"dreg_plays|OL":3595,"dreg_plays|POOLED-3":6548,"dreg_plays|SKILL":1197,"dreg_v2_after_label_rule|DB":460,"dreg_v2_after_label_rule|FRONT":155,"dreg_v2_after_label_rule|OL":0,"dreg_v2_after_label_rule|POOLED-3":773,"dreg_v2_after_label_rule|SKILL":158,"dreg_v2n|DB":417,"dreg_v2n|FRONT":150,"dreg_v2n|OL":0,"dreg_v2n|POOLED-3":664,"dreg_v2n|SKILL":97,"dreg_v2|DB":460,"dreg_v2|FRONT":155,"dreg_v2|OL":0,"dreg_v2|POOLED-3":781,"dreg_v2|SKILL":166,"evalx_bye|DB":0,"evalx_bye|FRONT":0,"evalx_bye|OL":0,"evalx_bye|POOLED-3":0,"evalx_bye|POOLED-4":0,"evalx_bye|SKILL":0,"undiag_reg|DB":8308,"undiag_reg|FRONT":5052,"undiag_reg|OL":11068,"undiag_reg|POOLED-3":17127,"undiag_reg|POOLED-4":28195,"undiag_reg|SKILL":3767},"SEALED":{"diag_all_evalx|DB":0,"diag_all_evalx|FRONT":0,"diag_all_evalx|OL":0,"diag_all_evalx|POOLED-3":0,"diag_all_evalx|POOLED-4":0,"diag_all_evalx|SKILL":0,"diag_all|DB":82,"diag_all|FRONT":54,"diag_all|OL":45,"diag_all|POOLED-3":229,"diag_all|POOLED-4":274,"diag_all|SKILL":93,"diag_reg_bye_extra|DB":2,"diag_reg_bye_extra|FRONT":0,"diag_reg_bye_extra|OL":3,"diag_reg_bye_extra|POOLED-3":2,"diag_reg_bye_extra|POOLED-4":5,"diag_reg_bye_extra|SKILL":0,"diag_reg_evalx|DB":0,"diag_reg_evalx|FRONT":0,"diag_reg_evalx|OL":0,"diag_reg_evalx|POOLED-3":0,"diag_reg_evalx|POOLED-4":0,"diag_reg_evalx|SKILL":0,"diag_reg_offside|DB":0,"diag_reg_offside|FRONT":0,"diag_reg_offside|OL":0,"diag_reg_offside|POOLED-3":0,"diag_reg_offside|POOLED-4":0,"diag_reg_offside|SKILL":0,"diag_reg|DB":34,"diag_reg|FRONT":9,"diag_reg|OL":32,"diag_reg|POOLED-3":56,"diag_reg|POOLED-4":88,"diag_reg|SKILL":13,"dreg_plays_after_label_rule|DB":1283,"dreg_plays_after_label_rule|FRONT":320,"dreg_plays_after_label_rule|OL":1238,"dreg_plays_after_label_rule|POOLED-3":2143,"dreg_plays_after_label_rule|SKILL":540,"dreg_plays|DB":1283,"dreg_plays|FRONT":320,"dreg_plays|OL":1238,"dreg_plays|POOLED-3":2143,"dreg_plays|SKILL":540,"dreg_v2_after_label_rule|DB":152,"dreg_v2_after_label_rule|FRONT":38,"dreg_v2_after_label_rule|OL":0,"dreg_v2_after_label_rule|POOLED-3":269,"dreg_v2_after_label_rule|SKILL":79,"dreg_v2n|DB":144,"dreg_v2n|FRONT":36,"dreg_v2n|OL":0,"dreg_v2n|POOLED-3":230,"dreg_v2n|SKILL":50,"dreg_v2|DB":152,"dreg_v2|FRONT":38,"dreg_v2|OL":0,"dreg_v2|POOLED-3":269,"dreg_v2|SKILL":79,"evalx_bye|DB":0,"evalx_bye|FRONT":0,"evalx_bye|OL":0,"evalx_bye|POOLED-3":0,"evalx_bye|POOLED-4":0,"evalx_bye|SKILL":0,"undiag_reg|DB":3770,"undiag_reg|FRONT":2333,"undiag_reg|OL":4950,"undiag_reg|POOLED-3":7826,"undiag_reg|POOLED-4":12776,"undiag_reg|SKILL":1723}}')

# ---------------- small utilities ----------------
T0 = time.time()
STATE = dict(real=False, stage="init")


def progress(msg):
    print(f"[{time.time() - T0:7.0f}s] {msg}", file=sys.stderr, flush=True)


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_pins():
    bad = []
    for rel, h in PINS.items():
        p = os.path.join(ROOT, rel)
        if not os.path.exists(p) or sha256_file(p) != h:
            bad.append(rel)
    return bad


def atomic_write_text(path, s):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(s); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path)


def atomic_parquet(df, path):
    tmp = path + ".tmp"
    df.to_parquet(tmp, index=False)
    os.replace(tmp, path)


def clean_partial(d):
    """Remove temp files and unreadable (partially written) parquet files left by an interrupted run."""
    if not os.path.isdir(d):
        return []
    gone = []
    for f in sorted(os.listdir(d)):
        p = os.path.join(d, f)
        if f.endswith(".tmp"):
            os.remove(p); gone.append(f); continue
        if f.endswith(".parquet"):
            try:
                pq.read_metadata(p)
            except Exception:
                os.remove(p); gone.append(f)
    return gone


class Log:
    def __init__(self, echo=True):
        self.lines, self.echo = [], echo

    def __call__(self, *a):
        s = " ".join(str(x) for x in a)
        self.lines.append(s)
        if self.echo:
            print(s, flush=True)

    def text(self):
        return "\n".join(self.lines) + "\n"


def _load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


AC = None   # analysis/acommon.py (v1), loaded after the pins are checked
EC = None   # exposure_v2/ecommon.py (outcome-blind loaders), loaded lazily
SPLIT_GAMES = {}


def load_v1():
    global AC
    if AC is None:
        AC = _load_module("acommon_v1_frozen", os.path.join(AN, "acommon.py"))
        assert AC.SEED == SEED and AC.B_PERM == B_OFFICIAL and AC.PLAY_SEASONS == PLAY_SEASONS
    return AC


def load_ec():
    global EC
    if EC is None:
        EC = _load_module("ecommon_v2_frozen", os.path.join(EV, "ecommon.py"))
    return EC


def no_sealed(game_ids):
    """PHASE-1 guard: outside the official run no SEALED game may enter any computation."""
    if STATE["real"]:
        return
    g = pd.unique(np.asarray(list(game_ids), dtype=object))
    bad = sum(AC.sealed(str(x)) for x in g)
    assert bad == 0, f"PHASE-1 GUARD: {bad} SEALED game(s) reached a computation outside the official run"


# ======================================================================================================
# v1 code, executed verbatim inside a shim
# ======================================================================================================
class Ctx:
    def __init__(self, cache, games, b_perm, drop_keys=None):
        self.cache = cache
        self.out = os.path.join(cache, "out")
        os.makedirs(self.out, exist_ok=True)
        self.games = frozenset(games)
        self.b_perm = b_perm
        self.drop_keys = drop_keys          # evaluation-designation keys dropped by the a5 load_pg (v2 config)
        self.holder = {}
        self.resumed = []
        self.tab_override = None            # a2 only: directory with the de-duplicated player_plays (Deviation 1)
        self.pg_drop = frozenset()          # a2 only: (game_id, gsis_id, team) player-games removed (Deviation 1)


def _beta_only(cell, y, D):
    cell = np.asarray(cell, np.int64); y = np.asarray(y, float)
    C = D.shape[0]
    n_c = np.bincount(cell, minlength=C).astype(float)
    y_c = np.bincount(cell, weights=y, minlength=C)
    return np.linalg.inv((D.T * n_c) @ D) @ (D.T @ y_c)


def make_shim(ctx):
    sh = types.ModuleType("acommon")
    for k, v in vars(AC).items():
        if not k.startswith("__"):
            setattr(sh, k, v)
    sh.CACHE, sh.OUT, sh.B_PERM = ctx.cache, ctx.out, ctx.b_perm
    if ctx.tab_override:
        sh.TAB = ctx.tab_override
    games = ctx.games

    def load_split():
        return set(games), set()

    def assert_dev(game_ids, dev):
        g = pd.unique(np.asarray(game_ids, dtype=object))
        bad = [x for x in g if x not in games]
        assert not bad, f"games outside this analysis' sample: {len(bad)}"
        no_sealed(g)
        return True

    def tee(path):
        return None

    def save_json(obj, name):
        p = os.path.join(ctx.cache, name)
        ns = ctx.holder.get("ns")
        if name.startswith("perm_") and ns is not None and "rng" in ns:
            atomic_write_text(p + ".rng", json.dumps(ns["rng"].bit_generator.state))
        atomic_write_text(p, json.dumps(obj))

    def load_json(name):
        p = os.path.join(ctx.cache, name)
        if not os.path.exists(p):
            return None
        if name.startswith("perm_"):
            if not os.path.exists(p + ".rng"):
                return None
            with open(p + ".rng") as f:
                ctx.holder["ns"]["rng"].bit_generator.state = json.load(f)
            ctx.resumed.append(name)
        with open(p) as f:
            return json.load(f)

    def cr1_cells(cell, y, cl, D):
        G = len(pd.unique(np.asarray(cl)))
        k = D.shape[1]
        if G < 2 or len(y) - k <= 0:
            return _beta_only(cell, y, D), np.full(k, np.nan), G
        return AC.cr1_cells(cell, y, cl, D)

    def load_pg(lo=2016, games=None):
        pg = AC.load_pg(lo, games)
        if ctx.pg_drop:
            k = list(zip(pg.game_id.astype(str), pg.gsis_id.astype(str), pg.team.astype(str)))
            pg = pg[~np.array([x in ctx.pg_drop for x in k], bool)].copy()
        if ctx.drop_keys:
            k = [(str(a), int(b), int(c)) for a, b, c in zip(pg.gsis_id, pg.season, pg.week)]
            drop = pg.conc.values & np.array([x in ctx.drop_keys for x in k], bool)
            pg = pg[~drop].copy()
        return pg

    sh.load_split, sh.assert_dev, sh.tee = load_split, assert_dev, tee
    sh.save_json, sh.load_json, sh.cr1_cells, sh.load_pg = save_json, load_json, cr1_cells, load_pg
    return sh


def exec_v1(script, ctx):
    """Execute analysis/<script> verbatim with `acommon` = shim(ctx). Returns (namespace, captured stdout)."""
    path = os.path.join(AN, script)
    with open(path, "rb") as f:
        raw = f.read()
    assert sha256_bytes(raw) == PINS[f"allpos_extension/analysis/{script}"], f"{script} differs from its pin"
    shim = make_shim(ctx)
    ns = {"__name__": f"__v1_{script[:-3]}__", "__file__": path, "__builtins__": __builtins__}
    ctx.holder["ns"] = ns
    saved_mod, saved_path = sys.modules.get("acommon"), list(sys.path)
    sys.modules["acommon"] = shim
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            exec(compile(raw.decode("utf-8"), path, "exec"), ns)
    finally:
        sys.path[:] = saved_path
        if saved_mod is None:
            sys.modules.pop("acommon", None)
        else:
            sys.modules["acommon"] = saved_mod
        ctx.holder["captured"] = buf.getvalue()
    return ns, buf.getvalue()


# ======================================================================================================
# NEW: PRESPEC_v2 §1 label rule (evaluation designations)
# ======================================================================================================
F3 = ["report_primary_injury", "report_secondary_injury", "practice_primary_injury"]
EVAL_RX = re.compile(r"evaluation|protocol", re.I)


def is_eval_only(field_values):
    """field_values: every F3 field value (str or None) of every injury-report row of one HEAD episode.
    True iff every concussion-matching string also matches evaluation|protocol (case-insensitive) and no field
    equals 'Concussion'."""
    vals = [v for v in field_values if isinstance(v, str)]
    conc = [v for v in vals if "oncussion" in v]                  # frozen 3-field flag (apcommon.conc_mask)
    if not conc:
        return False
    if any(v.strip().lower() == "concussion" for v in vals):
        return False
    return all(EVAL_RX.search(v) is not None for v in conc)


def eval_designation_keys():
    """(gsis_id, season, attributed week) keys of HEAD episodes (2016-2023) resting only on evaluation designations.
    A key is excluded only if no other (non-evaluation) HEAD episode maps to the same key."""
    inj = []
    for y in PLAY_SEASONS:
        d = pd.read_parquet(os.path.join(RAW, f"injuries_{y}.parquet"), columns=["season", "week", "gsis_id"] + F3)
        inj.append(AC.guard(d, 2016))
    inj = pd.concat(inj, ignore_index=True)
    s = inj[F3].astype(object)
    cm = np.logical_or.reduce([s[c].fillna("").astype(str).str.contains("oncussion").values for c in F3])
    rows = inj[cm].copy()
    rows["gsis_id"] = rows.gsis_id.astype(str)
    ep = pd.read_parquet(os.path.join(TAB, "injury_episodes.parquet"),
                         columns=["spec", "category", "gsis_id", "season", "start_week", "end_week", "attr_week_strict",
                                  "attr_week_bye", "bye_applied", "position"])
    ep = ep[(ep.spec.astype(str) == "primary") & (ep.category.astype(str) == "HEAD")]
    ep = AC.guard(ep, 2016).reset_index(drop=True)
    ep["gsis_id"] = ep.gsis_id.astype(str)
    ep["eid"] = np.arange(len(ep))
    m = rows.merge(ep[["eid", "gsis_id", "season", "start_week", "end_week"]], on=["gsis_id", "season"])
    m = m[(m.week >= m.start_week) & (m.week <= m.end_week)]
    vals = {}
    for r in m[["eid"] + F3].astype(object).itertuples(index=False):
        vals.setdefault(r[0], []).extend(list(r[1:]))
    ep["eval_only"] = [is_eval_only(vals.get(e, [])) for e in ep.eid]
    ep["n_rows"] = [len(vals.get(e, [])) // 3 for e in ep.eid]
    assert (ep.n_rows > 0).all(), "a HEAD episode with no concussion-matching injury row"
    ks = lambda e, col: {(str(a), int(b), int(c)) for a, b, c in zip(e.gsis_id, e.season, e[col])}
    strict = ks(ep[ep.eval_only], "attr_week_strict") - ks(ep[~ep.eval_only], "attr_week_strict")
    byeb = ep[ep.bye_applied.fillna(False).astype(bool)]
    bye = ks(byeb[byeb.eval_only], "attr_week_bye") - ks(byeb[~byeb.eval_only], "attr_week_bye")
    return dict(strict=strict, bye=bye, n_eval_episodes=int(ep.eval_only.sum()),
                eval_positions=sorted(ep.position[ep.eval_only].astype(str).tolist()))


def apply_label_rule(pg, config, strict_keys):
    pg = pg.copy()
    pg["dq_own"] = pg.dq.astype(bool)
    k = [(str(a), int(b), int(c)) for a, b, c in zip(pg.gsis_id, pg.season, pg.week)]
    pg["evalx"] = pg.conc.astype(bool).values & np.array([x in strict_keys for x in k], bool)
    if config == "v2":
        pg["dq"] = pg.dq_own | pg.evalx       # removed from diagnosed AND undiagnosed (and every other) sample
    return pg


# ======================================================================================================
# NEW: PRESPEC_v2 §2 exposure (V2, V2N), flag code as exposure_v2/e1_flags.py
# ======================================================================================================
TK = ["solo_tackle_1", "solo_tackle_2", "assist_tackle_1", "assist_tackle_2", "assist_tackle_3", "assist_tackle_4",
      "tackle_with_assist_1", "tackle_with_assist_2"]
PPV2 = ["game_id", "play_id", "season", "team", "side", "is_st", "gsis_id", "is_rusher", "is_receiver", "complete_pass",
        "solo_tackle", "assist_tackle", "sack_player", "qb_hit_player", "forced_fumble", "tfl", "pass_defense",
        "interception", "penalty_player", "penalty_type_own"]


def v2_flags(x):
    """x: player-play rows (his side == part_side, not ST) with role flags, def_tkl, part_side, grp.
    V2  : offence -> O_INVOLVED (rusher or targeted receiver); defence FRONT -> D_TKL_VP (solo/assist tackle incl.
          tackle-with-assist, sack incl. half, QB hit, TFL, forced fumble, own accepted PF); defence other (DB, or any
          player listed off his side) -> D_INVOLVED (D_TKL_VP or pass defensed or interception). OL group: none.
    V2N : offence -> O_CARRY_TKL (rusher or catch-maker with a defender tackle credited); FRONT -> D_TKL;
          other defence -> D_TKL_VP. OL group: none."""
    b = lambda c: x[c].fillna(False).astype(bool).values
    rush, recv, comp = b("is_rusher"), b("is_receiver"), b("complete_pass")
    carrier = rush | (recv & comp)
    o_involved = rush | recv
    o_carry_tkl = carrier & b("def_tkl")
    pto = x["penalty_type_own"].astype(object)
    pto = pto.where(pto.notna(), "").astype(str)
    pf_own = b("penalty_player") & pto.str.contains(AC.PF_RE).values
    d_vp = b("sack_player") | b("qb_hit_player") | b("forced_fumble") | b("tfl") | pf_own
    d_tkl = b("solo_tackle") | b("assist_tackle")
    d_tkl_vp = d_tkl | d_vp
    d_involved = d_tkl_vp | b("pass_defense") | b("interception")
    side = x["part_side"].astype(object).values
    grp = x["grp"].astype(object).values
    off, de, front, ol = side == "O", side == "D", grp == "FRONT", grp == "OL"
    v2 = np.where(off, o_involved, np.where(de & front, d_tkl_vp, np.where(de, d_involved, False))) & ~ol
    v2n = np.where(off, o_carry_tkl, np.where(de & front, d_tkl, np.where(de, d_tkl_vp, False))) & ~ol
    return v2.astype(np.int8), v2n.astype(np.int8)


def read_pp(y, games):
    assert 2016 <= y <= 2023
    pp = pd.read_parquet(os.path.join(TAB, "player_plays.parquet"), columns=PPV2, filters=[("season", "==", y)])
    pp = AC.guard(pp, 2016)
    for c in ["game_id", "team", "side", "gsis_id", "penalty_type_own"]:
        pp[c] = pp[c].astype(object).where(pp[c].notna(), None)
    pp = pp[pp.game_id.isin(games)]
    pp = pp[~pp.is_st.fillna(False).astype(bool) & pp.side.isin(["O", "D"])].copy()
    pp["play_id"] = pp.play_id.astype(np.int64)
    return pp


def pbp_def_tkl(y, games):
    """Play-level: a tackle credited to a player of the defensive team (e1_flags n_def_tkl >= 1)."""
    assert 2016 <= y <= 2023
    cols = ["game_id", "play_id", "season", "defteam"] + [f"{t}_player_id" for t in TK] + [f"{t}_team" for t in TK]
    p = AC.guard(pd.read_parquet(os.path.join(RAW, f"pbp_{y}.parquet"), columns=cols), 2016)
    p = p[p.game_id.isin(games)]
    dteam = p.defteam.astype(object).values
    m = np.zeros(len(p), bool)
    for t in TK:
        m |= p[f"{t}_player_id"].notna().values & (p[f"{t}_team"].astype(object).values == dteam)
    return pd.DataFrame({"game_id": p.game_id.astype(object).values, "play_id": p.play_id.astype(np.int64).values,
                         "def_tkl": m})


def pp_with_flags(y, games):
    pp = read_pp(y, games)
    pb = pbp_def_tkl(y, games)
    pp = pp.merge(pb, on=["game_id", "play_id"], how="left")
    pp["def_tkl"] = pp.def_tkl.fillna(False).astype(bool)
    return pp


# ======================================================================================================
# NEW: split handling — build (v1 a2 verbatim + exposure pass), materialize analysis samples
# ======================================================================================================
def split_dir(root, name):
    return os.path.join(root, f"split_{name}")


def build_exposure(d, games, y):
    out = os.path.join(d, f"expo_{y}.parquet")
    if os.path.exists(out):
        return
    fr = pd.read_parquet(os.path.join(d, f"frame_{y}.parquet"), columns=["pgid", "game_id", "play_id", "pos"])
    pg = pd.read_parquet(os.path.join(d, "pg_dev.parquet"), columns=["pgid", "gsis_id", "part_side", "grp"])
    pp = pp_with_flags(y, games)
    x = fr.merge(pg, on="pgid", how="left", sort=False)
    x["play_id"] = x.play_id.astype(np.int64)
    x = x.merge(pp, on=["game_id", "play_id", "gsis_id"], how="left", sort=False)
    assert len(x) == len(fr) and (x.pgid.values == fr.pgid.values).all() and (x.pos.values == fr.pos.values).all()
    assert x.side.notna().all() and (x.side.values == x.part_side.values).all(), "frame row without its player-play"
    v2, v2n = v2_flags(x)
    atomic_parquet(pd.DataFrame({"pgid": fr.pgid.values, "pos": fr.pos.values, "v2": v2, "v2n": v2n}), out)


DEVIATION_1 = (
    "Deviation 1: SEALED duplicate rows (pipeline fix, decided 2026-11-02 after crash #1). "
    "Crash #1 (official attempt at commit c45ea52, run_v2.py sha256 421bfbca..., 16:20 UTC) stopped in stage "
    "'build split SEALED', season 2019, at the verbatim v1 a2_frames.py assertion 'duplicate player-play rows 2'. "
    "No statistic, rate, p-value or outcome summary had been computed or read; the partially built SEALED frame caches "
    "were deleted unread. CAUSE (diagnosed from keys and participation columns only): in SEALED game 2019_12_CAR_NO one "
    "gsis_id has non-special-teams participation rows for two teams (1 defensive play listed for CAR, 63 for NO) and "
    "player_games holds one row per team. v1 joins player_plays to player_games on (game_id, gsis_id) without the team, "
    "so each of his plays reaches both player-games, and the single CAR play takes the same sequence position (11) in "
    "CAR's defensive sequence as one of his NO plays in NO's -> 2 duplicate (player-game, position) rows. The same id "
    "appears as a CAR roster RB (special teams) and an opposing defender in other 2018-19 CAR games (DEV and SEALED), "
    "but there the CAR row is special-teams-only, so v1's side filter already keeps the join clean; no DEV game has the "
    "two-team pattern. RULE (outcome-blind, participation counts only): when a player has non-special-teams offence/"
    "defence player_plays rows for more than one team in a game, his rows for the minority team(s) are removed from "
    "player_plays, and his player_games row for that team (which then has no offence/defence participation) is removed, "
    "before the verbatim a2 build; ties would abort. Applied through the runner's stand-in (a de-duplicated copy of "
    "player_plays and a filtered load_pg seen only by a2_frames.py); pinned v1 code unchanged. ROWS AFFECTED: see the "
    "per-split counts below (SEALED: 1 player-play row, 1 player-game; DEV: 0, asserted). The affected player-games are "
    "never regular and never diagnosed (prior-4 games 0; no new injury episode), so only the 'all players' undiagnosed "
    "reference can contain them.")


def multi_team_fix(games):
    """Deviation 1. Keys/participation only: game_id, play_id, gsis_id, team, side, is_st."""
    pp = pd.read_parquet(os.path.join(TAB, "player_plays.parquet"),
                         columns=["game_id", "play_id", "season", "team", "side", "is_st", "gsis_id"])
    pp = AC.guard(pp, 2016)
    for c in ["game_id", "team", "side", "gsis_id"]:
        pp[c] = pp[c].astype(object).where(pp[c].notna(), None)
    pp = pp[pp.game_id.isin(games)]
    sc = pp[~pp.is_st.fillna(False).astype(bool) & pp.side.isin(["O", "D"])]
    cnt = sc.groupby(["game_id", "gsis_id", "team"]).size().reset_index(name="n")
    cnt = cnt[cnt.groupby(["game_id", "gsis_id"]).team.transform("nunique") > 1]
    drops = []
    for (g, i), grp in cnt.groupby(["game_id", "gsis_id"]):
        top = grp.n.max()
        assert int((grp.n == top).sum()) == 1, f"Deviation-1 rule: tie between teams in {g} (cannot decide)"
        drops += [(str(g), str(i), str(t)) for t in grp.team[grp.n < top]]
    ds = set(drops)
    rows = sc[[(g, i, t) in ds for g, i, t in zip(sc.game_id, sc.gsis_id, sc.team)]]
    return dict(drop=sorted(drops), n_pp_rows=int(len(rows)),
                pp_keys=sorted((str(g), int(p), str(i)) for g, p, i in zip(rows.game_id, rows.play_id, rows.gsis_id)))


def write_patched_tab(d, games, fix):
    """Copy of player_plays restricted to `games` minus the Deviation-1 rows; team_plays linked unchanged."""
    import pyarrow as pa
    td = os.path.join(d, "tables_patched")
    os.makedirs(td, exist_ok=True)
    tp_link = os.path.join(td, "team_plays.parquet")
    if not os.path.lexists(tp_link):
        os.symlink(os.path.join(TAB, "team_plays.parquet"), tp_link)
    out = os.path.join(td, "player_plays.parquet")
    if os.path.exists(out):
        return td
    t = pq.read_table(os.path.join(TAB, "player_plays.parquet"))
    k = t.select(["game_id", "gsis_id", "team", "side", "is_st", "season"]).to_pandas()
    for c in ["game_id", "gsis_id", "team", "side"]:
        k[c] = k[c].astype(object)
    ds = set(map(tuple, fix["drop"]))
    hit = np.array([(g, i, tm) in ds for g, i, tm in zip(k.game_id, k.gsis_id, k.team)], bool) & \
        ~k.is_st.fillna(False).astype(bool).values & k.side.isin(["O", "D"]).values
    keep = k.game_id.isin(games).values & ~hit & (k.season.values >= 2016) & (k.season.values <= 2023)
    assert int(hit.sum()) == fix["n_pp_rows"]
    tmp = out + ".tmp"
    pq.write_table(t.filter(pa.array(keep)), tmp)
    os.replace(tmp, out)
    return td


def build_split(name, games, root, fix_override=None):
    """v1 a2_frames.py verbatim on `games` (pg + frames + band paths), then the V2/V2N exposure pass.
    Deviation 1 (outcome-blind input fix) is applied through the stand-in only when it removes something."""
    if not STATE["real"]:
        assert not any(AC.sealed(g) for g in games), "PHASE-1 GUARD: SEALED games in build_split"
    d = split_dir(root, name)
    fix = multi_team_fix(games) if fix_override is None else fix_override     # override: self-test of the mechanism only
    sig = json.dumps(dict(deviation_1=fix["drop"], pp_keys=fix["pp_keys"]))
    marker = os.path.join(d, "input_fix.json")
    if os.path.isdir(d):
        old = open(marker).read() if os.path.exists(marker) else None
        if old != sig:                                   # cache built under another input rule: rebuild from scratch
            shutil.rmtree(d)
    os.makedirs(d, exist_ok=True)
    atomic_write_text(marker, sig)
    gone = clean_partial(d)
    ctx = Ctx(d, games, AC.B_PERM)
    if fix["drop"]:
        ctx.tab_override = write_patched_tab(d, games, fix)
        ctx.pg_drop = frozenset(map(tuple, fix["drop"]))
    _, txt = exec_v1("a2_frames.py", ctx)
    if fix["drop"]:
        pg = pd.read_parquet(os.path.join(d, "pg_dev.parquet"), columns=["game_id", "gsis_id", "team"])
        assert not any(k in ctx.pg_drop for k in zip(pg.game_id.astype(str), pg.gsis_id.astype(str), pg.team.astype(str)))
    for y in PLAY_SEASONS:
        build_exposure(d, games, y)
    info = f"Deviation-1 input fix for {name}: {len(fix['drop'])} (game, player, team) group(s); " \
           f"{fix['n_pp_rows']} player_plays row(s) and {len(fix['drop'])} player_games row(s) removed\n"
    return info + txt + (f"(removed partial cache files: {gone})\n" if gone else "")


def input_prechecks(games, fix):
    """Outcome-blind replica of every INPUT-level assertion reachable in a2_frames / a4_stats / run_v2 on `games`,
    after Deviation 1. Reads keys only (player_games: game_id, season, team, gsis_id, part_side; team_plays: keys,
    is_st, has_part, side_idx; player_plays: keys, side, is_st). No wp, band, miss, outcome or injury text."""
    ds = set(map(tuple, fix["drop"])); dk = set(map(tuple, fix["pp_keys"]))
    pg = pd.read_parquet(os.path.join(TAB, "player_games.parquet"), columns=["game_id", "season", "team", "gsis_id", "part_side"])
    pg = AC.guard(pg, 2016)
    for c in ["game_id", "team", "gsis_id", "part_side"]:
        pg[c] = pg[c].astype(str).replace({"None": None, "nan": None, "<NA>": None})
    pg = pg[pg.game_id.isin(games) & pg.gsis_id.notna()]
    pg = pg[[(g, i, t) not in ds for g, i, t in zip(pg.game_id, pg.gsis_id, pg.team)]].reset_index(drop=True)
    pg["pgid"] = np.arange(len(pg))
    od = pg[pg.part_side.isin(["O", "D"])]
    R = dict(pg_two_scrimmage_rows_same_player_game=int(od.duplicated(["game_id", "gsis_id"]).sum()))
    tot = dict(pp_key_dups=0, seq_key_dups=0, pgid_pos_dups=0, missing_band_path=0, frame_rows=0)
    for y in PLAY_SEASONS:
        tp = pd.read_parquet(os.path.join(TAB, "team_plays.parquet"), filters=[("season", "==", y)],
                             columns=["game_id", "play_id", "season", "team", "unit", "is_st", "has_part", "side_idx"])
        for c in ["game_id", "team", "unit"]:
            tp[c] = tp[c].astype(str)
        tp = tp[tp.game_id.isin(games)]
        seq = tp[(~tp.is_st.fillna(False).astype(bool)) & tp.unit.isin(["O", "D"]) & tp.has_part.fillna(False).astype(bool)]
        seq = seq.sort_values(["game_id", "team", "unit", "side_idx"]).reset_index(drop=True)
        seq["pos"] = seq.groupby(["game_id", "team", "unit"]).cumcount()
        tot["seq_key_dups"] += int(seq.duplicated(["game_id", "team", "unit", "play_id"]).sum())
        pp = pd.read_parquet(os.path.join(TAB, "player_plays.parquet"), filters=[("season", "==", y)],
                             columns=["game_id", "play_id", "season", "team", "side", "is_st", "gsis_id"])
        for c in ["game_id", "team", "side", "gsis_id"]:
            pp[c] = pp[c].astype(object).where(pp[c].notna(), None)
        pp = pp[pp.game_id.isin(games)]
        tot["pp_key_dups"] += int(pp.duplicated(["game_id", "play_id", "gsis_id"]).sum())
        pp = pp[~pp.is_st.fillna(False).astype(bool) & pp.side.isin(["O", "D"])]
        pp = pp[[(g, int(p), i) not in dk for g, p, i in zip(pp.game_id, pp.play_id, pp.gsis_id)]]
        x = pp.merge(pg[["game_id", "gsis_id", "pgid", "part_side", "team"]].rename(columns={"team": "pg_team"}),
                     on=["game_id", "gsis_id"])
        x = x[x.side == x.part_side]
        x = x.merge(seq[["game_id", "team", "unit", "play_id", "pos"]].rename(columns={"unit": "side"}),
                    on=["game_id", "team", "side", "play_id"], how="left")
        x = x[x.pos.notna()]
        tot["pgid_pos_dups"] += int(x.duplicated(["pgid", "pos"]).sum())
        tot["frame_rows"] += len(x)
        keys = set(zip(seq.game_id, seq.team, seq.unit))
        used = x.drop_duplicates("pgid")
        tot["missing_band_path"] += int(sum((g, t, s_) not in keys for g, t, s_ in zip(used.game_id, used.pg_team, used.part_side)))
    R.update(tot)
    return R


def materialize(name, splits, config, strict_keys, root, frames=True):
    """Analysis directory in v1 cache layout: pg_dev.parquet, frame_{y}.parquet, paths_{y}.parquet.
    Several splits are stacked (pgid offset), in the order given."""
    assert config in ("v1", "v2")
    adir = os.path.join(root, f"analysis_{name}")
    sig = json.dumps(dict(splits=splits, config=config, frames=frames, keys=sorted(map(list, strict_keys))))
    marker = os.path.join(adir, "materialized.json")
    if os.path.exists(marker):
        with open(marker) as f:
            if json.load(f).get("sig") == sig:
                clean_partial(adir)
                return adir
    if os.path.exists(adir):
        shutil.rmtree(adir)
    os.makedirs(os.path.join(adir, "out"))
    pgs, offs, off = [], {}, 0
    for s in splits:
        p = pd.read_parquet(os.path.join(split_dir(root, s), "pg_dev.parquet"))
        assert (p.pgid.values == np.arange(len(p))).all()
        offs[s] = off
        p["pgid"] = (p.pgid + off).astype(p.pgid.dtype)
        p["split"] = s
        off += len(p)
        pgs.append(p)
    pg = pd.concat(pgs, ignore_index=True)
    assert (pg.pgid.values == np.arange(len(pg))).all()
    pg = apply_label_rule(pg, config, strict_keys)
    atomic_parquet(pg, os.path.join(adir, "pg_dev.parquet"))
    if frames:
        for y in PLAY_SEASONS:
            parts, paths = [], []
            for s in splits:
                sd = split_dir(root, s)
                f = pd.read_parquet(os.path.join(sd, f"frame_{y}.parquet"))
                e = pd.read_parquet(os.path.join(sd, f"expo_{y}.parquet"))
                assert (e.pgid.values == f.pgid.values).all() and (e.pos.values == f.pos.values).all()
                f["v2"], f["v2n"] = e.v2.values, e.v2n.values
                f["pgid"] = (f.pgid + offs[s]).astype(f.pgid.dtype)
                parts.append(f)
                paths.append(pd.read_parquet(os.path.join(sd, f"paths_{y}.parquet")))
            fr = pd.concat(parts, ignore_index=True)
            fr["vp_v1"], fr["vb_v1"] = fr.vp.values, fr.vb.values
            if config == "v2":
                fr["vp"], fr["vb"] = fr.v2.values, fr.v2n.values
            fr = fr.drop(columns=["v2", "v2n"])
            atomic_parquet(fr, os.path.join(adir, f"frame_{y}.parquet"))
            atomic_parquet(pd.concat(paths, ignore_index=True), os.path.join(adir, f"paths_{y}.parquet"))
    atomic_write_text(marker, json.dumps(dict(sig=sig)))
    return adir


# ======================================================================================================
# analysis = v1 a4_stats.py + a5_descriptives.py verbatim on a materialized sample, plus the v2 extras
# ======================================================================================================
def cr1_rows_check(adir):
    """a3_checks.py [2] analogue on this sample: cell-aggregated CR1 == row-level audit cluster_ols (2x2, 2x2x2)."""
    pg = pd.read_parquet(os.path.join(adir, "pg_dev.parquet"), columns=["pgid", "gsis_id", "grp"])
    parts, n = [], 0
    for y in [2019] + [x for x in PLAY_SEASONS if x != 2019]:     # 2019 as in a3_checks; more seasons only if tiny
        f = pd.read_parquet(os.path.join(adir, f"frame_{y}.parquet")).merge(pg, on="pgid")
        f = f[(f.miss >= 0) & (f.bcode < 2) & f.grp.isin(AC.G3)]
        parts.append(f); n += len(f)
        if n >= 500:
            break
    fr = pd.concat(parts, ignore_index=True)
    if len(fr) < 50:
        return False, f"only {len(fr)} rows"
    rng = np.random.default_rng(1)
    gm = fr.game_id.unique()
    sub = fr[fr.game_id.isin(rng.choice(gm, min(40, len(gm)), replace=False))]
    b_, v_, y_ = sub.bcode.values.astype(float), sub.vp.values.astype(float), sub.miss.values.astype(float)
    h_ = rng.integers(0, 2, sub.pgid.max() + 1)[sub.pgid.values].astype(float)
    worst = 0.0
    for cl in (sub.game_id.values, sub.gsis_id.values):
        X2 = np.column_stack([np.ones(len(sub)), v_, b_, v_ * b_])
        br, sr, _ = AC.cluster_ols(y_, X2, cl)
        bc, sc, _ = AC.cr1_cells((b_ * 2 + v_).astype(int), y_, cl, AC.D2)
        X3 = np.column_stack([np.ones(len(sub)), v_, b_, h_, v_ * b_, v_ * h_, b_ * h_, v_ * b_ * h_])
        br3, sr3, _ = AC.cluster_ols(y_, X3, cl)
        bc3, sc3, _ = AC.cr1_cells((h_ * 4 + b_ * 2 + v_).astype(int), y_, cl, AC.D3)
        worst = max(worst, np.abs(br - bc).max(), np.abs(sr - sc).max(), np.abs(br3 - bc3).max(), np.abs(sr3 - sc3).max())
    ok = bool(np.isfinite(worst) and worst < 1e-9)
    return ok, f"CR1 cells vs row-level cluster_ols on {len(sub):,} rows / 40 games, game and player clusters: max abs diff {worst:.2e}"


SENS_V2N = "V2N narrow exposure"
SENS_VP = "v1 V_P exposure"
SENS_EVAL = "evaluation-designation episodes kept"


def v2_extra_rows(ns):
    """PRESPEC_v2 §5 additions not already produced by the v1 code: v1 V_P exposure; evaluation episodes kept."""
    A4, DDD, GAP, samples = ns["stat_A4"], ns["stat_DDD"], ns["stat_GAP"], ns["samples"]
    D, U, NH, G3, G4 = ns["D"], ns["U"], ns["NH"], AC.G3, AC.G4
    rows = [A4(D, G3, SENS_VP, "POOLED", v="vp_v1"), DDD("A4-DDD", D, U, G3, SENS_VP, "POOLED", v="vp_v1"),
            DDD("A6a", D, NH, G3, SENS_VP, "POOLED", v="vp_v1")]
    for g in G3:
        rows += [A4(D, [g], SENS_VP, g, v="vp_v1"), DDD("A4-DDD", D, U, [g], SENS_VP, g, v="vp_v1")]
    pg = ns["pg"]
    elig0 = ns["elig"]
    ns["elig"] = (pg.in_part & pg.part_side.isin(["O", "D"]) & ~pg.dq_own.astype(bool) & pg.grp.isin(G4)).values
    try:
        d_, u_, n_ = samples()
        rows += [A4(d_, G3, SENS_EVAL, "POOLED"), DDD("A4-DDD", d_, u_, G3, SENS_EVAL, "POOLED"),
                 GAP("A5", d_, u_, G4, SENS_EVAL, "POOLED+OL"), GAP("A5", d_, u_, G3, SENS_EVAL, "POOLED-noOL"),
                 DDD("A6a", d_, n_, G3, SENS_EVAL, "POOLED"), GAP("A6b", d_, n_, G4, SENS_EVAL, "POOLED+OL")]
    finally:
        ns["elig"] = elig0
    return [r for r in rows if r is not None]


def run_analysis_dir(name, adir, games, config, b_perm, strict_keys, do_a4=True, do_a5=True):
    res = dict(name=name, config=config, b_perm=b_perm, adir=adir)
    if do_a4:
        t = time.time()
        ok, msg = cr1_rows_check(adir)
        res["cr1_check"] = msg
        assert ok, "pipeline check failed: " + msg
        atomic_write_text(os.path.join(adir, "checks_ok.json"), json.dumps(dict(ok=True, source="run_v2.cr1_rows_check")))
        ctx = Ctx(adir, games, b_perm)
        ns, txt = exec_v1("a4_stats.py", ctx)
        df = ns["df"].copy()
        n_fits_v1 = ns["CHECKS"]["fits"]
        if config == "v2":
            df["variant"] = df.variant.replace({"V_B broad exposure": SENS_V2N})
            extra = v2_extra_rows(ns)
            df = pd.concat([df, pd.DataFrame(extra)], ignore_index=True)
        res.update(df=df, a4_txt=txt, a4_csv=os.path.join(ctx.out, "a4_stats.csv"), n_fits=ns["CHECKS"]["fits"],
                   n_fits_v1code=n_fits_v1, resumed=list(ctx.resumed), t_a4=time.time() - t)
        res["samples"] = {k: {g: int((ns[k] & (ns["pg_grp"] == ns["GC"][g])).sum()) for g in AC.G4} for k in ("D", "U", "NH")}
        res["n_evalx_removed"] = int((ns["pg"].evalx & ns["pg"].in_part & ~ns["pg"].dq_own).sum()) if config == "v2" else 0
    if do_a5:
        t = time.time()
        ctx5 = Ctx(adir, games, b_perm, drop_keys=(strict_keys if config == "v2" else None))
        _, txt5 = exec_v1("a5_descriptives.py", ctx5)
        res.update(a5_txt=txt5, a5=pd.read_csv(os.path.join(ctx5.out, "a5_A1_A2.csv")),
                   gl=pd.read_csv(os.path.join(ctx5.out, "a5_gamelevel_snapshare.csv")),
                   a5_csv=os.path.join(ctx5.out, "a5_A1_A2.csv"), gl_csv=os.path.join(ctx5.out, "a5_gamelevel_snapshare.csv"),
                   t_a5=time.time() - t)
    return res


def run_analysis(name, splits, config, b_perm, root, strict_keys, do_a4=True, do_a5=True):
    games = set().union(*[SPLIT_GAMES[s] for s in splits])
    t = time.time()
    adir = materialize(name, splits, config, strict_keys, root, frames=do_a4)
    tm = time.time() - t
    r = run_analysis_dir(name, adir, games, config, b_perm, strict_keys, do_a4, do_a5)
    r["t_materialize"] = tm
    r["splits"] = splits
    return r


# ======================================================================================================
# reporting
# ======================================================================================================
S4 = ("A4", "A4-DDD", "A5")


def verdict(stat, est):
    """v1 §1 thresholds (unchanged in v2 §4): S4-type statistics only; A6 reported without threshold."""
    if stat not in S4:
        return "reported (no threshold)"
    if est is None or not np.isfinite(est):
        return "NOT ESTIMABLE"
    return "CONSISTENT" if est > 0 else ("INCONSISTENT" if est < -0.05 else "INDETERMINATE")


SHOW = ["stat", "variant", "group", "quarters", "est", "ci_lo", "ci_hi", "p_ind", "p_cl_game", "p_cl_player",
        "p_cl_teamseason", "p_perm", "perm_null_mean", "label", "n_pg_1", "n_pg_0"]
HEAD_ROWS = [("A4-DDD", "POOLED"), ("A4", "POOLED"), ("A5", "POOLED+OL"), ("A5", "POOLED-noOL"), ("A6a", "POOLED"),
             ("A6b", "POOLED+OL")]


def fmt_p(x):
    return "   n/a" if x is None or not np.isfinite(x) else f"{x:.4f}"


def headline_block(df, sample, with_verdict):
    L = []
    for q in ("all", "Q1-3"):
        L.append(f"  quarters = {q}")
        for st, grp in HEAD_ROWS:
            r = df[(df.stat == st) & (df.variant == "primary") & (df.group == grp) & (df.quarters == q)]
            if not len(r):
                L.append(f"    {st:7s} {grp:12s} NOT ESTIMABLE (no row)"); continue
            r = r.iloc[0]
            if not np.isfinite(r.est):
                L.append(f"    {st:7s} {grp:12s} NOT ESTIMABLE  {r.get('detail', '')}"); continue
            v = verdict(st, r.est) if with_verdict else ""
            L.append(f"    {st:7s} {grp:12s} est {r.est:+.4f}  95% CI(game) [{r.ci_lo:+.4f}, {r.ci_hi:+.4f}]  "
                     f"p_ind {fmt_p(r.p_ind)}  p_cl_game {fmt_p(r.p_cl_game)}  p_cl_player {fmt_p(r.p_cl_player)}  "
                     f"p_perm {fmt_p(r.p_perm)}  label: {r.label}  n_pg {int(r.n_pg_1)}/{int(r.n_pg_0)}"
                     + (f"  -> {v}" if v else ""))
    return L


def assemble_output(meta, gates, results, synthetic=False, deviations=None):
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 40); pd.set_option("display.max_rows", 2000)
    L = []
    bar = "=" * 118
    L += [bar, ("SYNTHETIC FORMAT SAMPLE — NOT REAL DATA" if synthetic else
                "PRESPEC_v2 ONE-SHOT SEALED RUN — OFFICIAL RECORD (allpos_extension/sealed_v2/OUTPUT_v2_run.txt)"), bar]
    for k, v in meta.items():
        L.append(f"{k}: {v}")
    if deviations:
        L += ["", "-- DEVIATIONS FROM THE FROZEN RUNNER (commit c45ea52), decided before any statistic was computed --"]
        for dv in deviations:
            L += ["  " + ln for ln in textwrap.wrap(dv, 114)]
    L += ["", "-- gates passed before any v2 statistic was computed --"] + [f"  {g}" for g in gates]
    sealed = results.get("SEALED")
    L += ["", bar, "HEADLINE — SEALED games only (confirmatory; PRESPEC_v2 §4). Headline number: SEALED clustered p "
          "(CR1 by game) for A4-DDD.", "Directional verdict (v1 §1): CONSISTENT if est > 0; INCONSISTENT if est < -0.05; "
          "otherwise INDETERMINATE. A6 reported without threshold.", bar]
    if sealed is not None:
        r = sealed["df"]
        h = r[(r.stat == "A4-DDD") & (r.variant == "primary") & (r.group == "POOLED") & (r.quarters == "all")]
        if len(h) and np.isfinite(h.est.iloc[0]):
            h = h.iloc[0]
            L.append(f"  >>> SEALED A4-DDD (pooled SKILL+FRONT+DB, all quarters): est {h.est:+.4f}, 95% CI(game) "
                     f"[{h.ci_lo:+.4f}, {h.ci_hi:+.4f}], CLUSTERED p (game) = {fmt_p(h.p_cl_game)}; "
                     f"verdict {verdict('A4-DDD', h.est)}")
        else:
            L.append("  >>> SEALED A4-DDD NOT ESTIMABLE")
        a4 = r[(r.stat == "A4") & (r.variant == "primary") & (r.group == "POOLED") & (r.quarters == "all")]
        if len(a4) and np.isfinite(a4.est.iloc[0]):
            a4 = a4.iloc[0]
            L.append(f"  >>> SEALED A4 (co-primary): est {a4.est:+.4f}, CLUSTERED p (game) = {fmt_p(a4.p_cl_game)}; "
                     f"verdict {verdict('A4', a4.est)}")
        L += [""] + headline_block(r, "SEALED", True)
    for nm, title in (("POOLED", "POOLED (DEV + SEALED) — precision"), ("DEV", "DEV only under v2 — completeness")):
        if nm in results:
            L += ["", f"-- {title} --"] + headline_block(results[nm]["df"], nm, False)
    for nm in ("SEALED", "POOLED", "DEV"):
        if nm not in results:
            continue
        R = results[nm]
        df = R["df"]
        L += ["", bar, f"SAMPLE {nm}: splits {R.get('splits')}, config {R['config']}, B_perm {R['b_perm']}, "
              f"fits {R['n_fits']} (every interaction coefficient asserted == cell DiD); {R.get('cr1_check', '')}", bar]
        L.append(f"primary samples (regular player-games, after the v2 label rule): {R['samples']}; "
                 f"evaluation-designation player-games removed: {R.get('n_evalx_removed')}")
        if R.get("resumed"):
            L.append(f"permutations restored from the resumable cache (RNG state restored): {R['resumed']}")
        prim = df[df.variant == "primary"]
        L += ["", "PRIMARY + per-group + Q1-3 (independent, CR1 game/player/team-season, permutation):",
              prim[SHOW].round(4).to_string(index=False)]
        if nm == "SEALED":
            v = prim[prim.stat.isin(S4)][["stat", "group", "quarters", "est"]].copy()
            v["verdict"] = [verdict(s, e) for s, e in zip(v.stat, v.est)]
            L += ["", "directional verdicts (SEALED, every S4-type primary row; pooled all-quarters rows are the "
                  "pre-stated checks, the rest are heterogeneity descriptives):", v.round(4).to_string(index=False)]
        sens = df[df.variant != "primary"]
        L += ["", "SENSITIVITIES (independent and clustered p only):",
              sens[SHOW[:11] + ["n_pg_1", "n_pg_0"]].round(4).to_string(index=False)]
        L += ["", "cell detail (rates, plays) for primary rows:"]
        for r in prim.itertuples():
            L.append(f"  {r.stat:7s} {r.group:12s} {r.quarters:5s} {r.detail}")
    for nm in ("SEALED", "POOLED", "DEV"):
        if nm in results and "a5" in results[nm]:
            a = results[nm]["a5"]
            L += ["", bar, f"A1 / A2 DESCRIPTIVES — {nm} (v1 a5_descriptives.py verbatim; v2 label rule)", bar,
                  a.pivot_table(index=["measure", "sample"], columns="group", values="share", aggfunc="first").round(3).to_string(),
                  a.pivot_table(index=["measure", "sample"], columns="group", values="n", aggfunc="first").to_string(),
                  "", "game-level in-game snap share minus prior-4 baseline (descriptive, 2013-2023 games of this sample):",
                  results[nm]["gl"].round(3).to_string(index=False)]
    L += ["", bar, "APPENDIX — stdout of the verbatim v1 code for each sample (the word 'DEV' in it = that sample)", bar]
    for nm in ("SEALED", "POOLED", "DEV"):
        if nm in results:
            L += [f"--- {nm}: a4_stats.py ---", results[nm].get("a4_txt", ""), f"--- {nm}: a5_descriptives.py ---",
                  results[nm].get("a5_txt", "")]
    L += [bar, "END OF OFFICIAL RECORD" if not synthetic else "END OF SYNTHETIC SAMPLE", bar]
    return "\n".join(L) + "\n"


def stats_table(results):
    parts = []
    for nm in ("SEALED", "POOLED", "DEV"):
        if nm in results:
            d = results[nm]["df"].copy()
            d.insert(0, "sample", nm)
            d["verdict"] = [verdict(s, e) if (nm == "SEALED" and v == "primary") else ""
                            for s, e, v in zip(d.stat, d.est, d.variant)]
            parts.append(d)
    return pd.concat(parts, ignore_index=True)


def write_outputs(text, results, output_path, outd):
    """CSV files to temp names, then the official text in ONE write + rename, then the CSV renames."""
    st = stats_table(results)
    a5 = pd.concat([r["a5"].assign(sample_split=nm) for nm, r in results.items()], ignore_index=True)
    gl = pd.concat([r["gl"].assign(sample_split=nm) for nm, r in results.items()], ignore_index=True)
    os.makedirs(outd, exist_ok=True)
    tmp = {}
    for name, d in (("v2_stats.csv", st), ("v2_A1_A2.csv", a5), ("v2_gamelevel_snapshare.csv", gl)):
        p = os.path.join(outd, name)
        d.to_csv(p + ".tmp", index=False)
        tmp[p] = p + ".tmp"
    if os.path.exists(output_path):
        raise RuntimeError("output file appeared during the run (concurrent execution?); nothing written")
    with open(output_path + ".tmp", "w", encoding="utf-8") as f:
        f.write(text); f.flush(); os.fsync(f.fileno())
    os.replace(output_path + ".tmp", output_path)          # the official record: one write, one rename
    for p, tp in tmp.items():
        os.replace(tp, p)
    return st


# ======================================================================================================
# outcome-blind counts (checks (c), (d); gate of the official run)
# ======================================================================================================
def outcome_blind_counts(games, keys, dq):
    """Counts only. Player-games: exposure_v2/ecommon.load_pg (never reads an outcome column). Plays: player_plays
    role flags + pbp tackle ids. No miss, no band, no wp."""
    ec = load_ec()
    pg = ec.load_pg(games)
    pg["elig"] = ec.eligible(pg, dq)
    pg["reg"] = pg.elig & ec.is_regular(pg)
    pg["diag"] = pg.elig & pg.conc
    pg["natural"] = pg.grp.map(ec.SIDE_OF) == pg.part_side
    k = [(str(a), int(b), int(c)) for a, b, c in zip(pg.gsis_id, pg.season, pg.week)]
    pg["evalx"] = pg.conc.values & np.array([x in keys["strict"] for x in k], bool)
    pg["evalx_bye"] = pg.concbye.values & np.array([x in keys["bye"] for x in k], bool)
    C = {}
    for g in AC.G4 + ["POOLED-3", "POOLED-4"]:
        gm = pg.grp.isin(AC.G3) if g == "POOLED-3" else pg.grp.isin(AC.G4) if g == "POOLED-4" else pg.grp == g
        C[f"diag_reg|{g}"] = int((pg.reg & pg.diag & gm).sum())
        C[f"diag_reg_evalx|{g}"] = int((pg.reg & pg.diag & pg.evalx & gm).sum())
        C[f"diag_all|{g}"] = int((pg.diag & gm).sum())
        C[f"diag_all_evalx|{g}"] = int((pg.diag & pg.evalx & gm).sum())
        C[f"diag_reg_offside|{g}"] = int((pg.reg & pg.diag & ~pg.natural & gm).sum())
        C[f"diag_reg_bye_extra|{g}"] = int((pg.reg & pg.concbye & ~pg.conc & gm).sum())
        C[f"evalx_bye|{g}"] = int((pg.elig & pg.evalx_bye & gm).sum())
        C[f"undiag_reg|{g}"] = int((pg.reg & pg.uninj & gm).sum())
    pgk = pg[pg.elig][["game_id", "gsis_id", "grp", "part_side", "reg", "diag", "natural", "evalx"]]
    acc = {}
    for y in PLAY_SEASONS:
        pp = pp_with_flags(y, games)
        pp = pp.merge(pgk, on=["game_id", "gsis_id"], how="inner")
        pp = pp[pp.side == pp.part_side]
        v2, v2n = v2_flags(pp)
        dreg = (pp.reg & pp.diag & pp.natural).values
        for g in AC.G4:
            m = dreg & (pp.grp.values == g)
            mx = m & ~pp.evalx.values
            for key, val in ((f"dreg_plays|{g}", m.sum()), (f"dreg_v2|{g}", v2[m].sum()), (f"dreg_v2n|{g}", v2n[m].sum()),
                             (f"dreg_v2_after_label_rule|{g}", v2[mx].sum()), (f"dreg_plays_after_label_rule|{g}", mx.sum())):
                acc[key] = acc.get(key, 0) + int(val)
    for kk in list(acc):
        if kk.split("|")[1] in AC.G3:
            p3 = kk.split("|")[0] + "|POOLED-3"
            acc[p3] = acc.get(p3, 0) + acc[kk]
    C.update(acc)
    return C


def counts_table(C):
    rows = {}
    for k, v in C.items():
        m, g = k.split("|")
        rows.setdefault(m, {})[g] = v
    cols = [c for c in AC.G4 + ["POOLED-3", "POOLED-4"]]
    return pd.DataFrame(rows).T.reindex(columns=cols).to_string()


# ======================================================================================================
# MODE (a): --selftest-v1
# ======================================================================================================
def half_of(gid):
    return int(hashlib.sha256(("pseudo-split:" + gid).encode()).hexdigest(), 16) % 2


def compare_csv(a, b, L, tol=0.0, cols=None, keys=("stat", "variant", "group", "quarters")):
    A, B = pd.read_csv(a), pd.read_csv(b)
    if cols is not None:
        A, B = A[[c for c in cols if c in A]], B[[c for c in cols if c in B]]
    A = A.set_index(list(keys)); B = B.set_index(list(keys))
    ok = A.index.equals(B.index) and list(A.columns) == list(B.columns)
    L(f"    shape {A.shape} vs {B.shape}; same index & columns: {ok}")
    if not ok:
        return False
    for c in A.columns:
        x, y = A[c], B[c]
        if pd.api.types.is_numeric_dtype(x) and pd.api.types.is_numeric_dtype(y):
            xv, yv = x.values.astype(float), y.values.astype(float)
            both_nan = np.isnan(xv) & np.isnan(yv)
            d = np.where(both_nan, 0.0, np.abs(xv - yv))
            mx = np.nanmax(np.where(np.isnan(d), np.inf, d)) if len(d) else 0.0
            if mx > tol:
                L(f"    column {c}: max abs diff {mx:.3e} > tol {tol}"); ok = False
        else:
            ne = int((x.astype(str).values != y.astype(str).values).sum())
            if ne:
                L(f"    column {c}: {ne} string mismatches"); ok = False
    return ok


def selftest_v1():
    L = Log()
    timings = {}
    L(f"run_v2.py --selftest-v1   {datetime.datetime.now().isoformat(timespec='seconds')}   sha256 {sha256_file(__file__)}")
    L("PHASE-1 check (a): exposure = v1 V_P, v1 labels, DEV games only. Every DEV number compared here is already "
      "published (analysis/out). No V2/V2N outcome and no SEALED game is touched (guarded).")
    dev, sea = SPLIT_GAMES["DEV"], SPLIT_GAMES["SEALED"]
    root = SELF_CACHE
    os.makedirs(root, exist_ok=True)
    keys = eval_designation_keys()
    allok = True

    t = time.time(); txt = build_split("DEV", dev, root); timings["build_split_DEV"] = time.time() - t
    L(f"\n[a1] build_split DEV (v1 a2_frames.py verbatim + V2/V2N pass): {timings['build_split_DEV']:.0f}s")
    L("    " + txt.strip().replace("\n", "\n    "))
    v1c = os.path.join(AN, "out", "cache")
    sd = split_dir(root, "DEV")
    eq_pg = pd.read_parquet(os.path.join(sd, "pg_dev.parquet")).equals(pd.read_parquet(os.path.join(v1c, "pg_dev.parquet")))
    eq_fr = all(pd.read_parquet(os.path.join(sd, f"frame_{y}.parquet")).equals(pd.read_parquet(os.path.join(v1c, f"frame_{y}.parquet")))
                for y in PLAY_SEASONS)
    eq_pa = all(pd.read_parquet(os.path.join(sd, f"paths_{y}.parquet")).equals(pd.read_parquet(os.path.join(v1c, f"paths_{y}.parquet")))
                for y in PLAY_SEASONS)
    L(f"    identical to the v1 DEV cache (analysis/out/cache): pg_dev {eq_pg}; frames 2016-23 {eq_fr}; band paths {eq_pa}")
    fxd = multi_team_fix(dev)
    byte_fr = all(sha256_file(os.path.join(sd, f"frame_{y}.parquet")) == sha256_file(os.path.join(v1c, f"frame_{y}.parquet"))
                  for y in PLAY_SEASONS)
    byte_pg = sha256_file(os.path.join(sd, "pg_dev.parquet")) == sha256_file(os.path.join(v1c, "pg_dev.parquet"))
    no_tab = not os.path.exists(os.path.join(sd, "tables_patched"))
    L(f"    Deviation 1 on DEV is a no-op: groups {len(fxd['drop'])}, rows {fxd['n_pp_rows']}, no patched input used {no_tab}; "
      f"frames 2016-23 and pg_dev BYTE-identical (sha256) to the v1 DEV cache: frames {byte_fr}, pg_dev {byte_pg}")
    allok &= eq_pg and eq_fr and eq_pa and not fxd["drop"] and no_tab and byte_fr and byte_pg

    t = time.time()
    r = run_analysis("V1DEV", ["DEV"], "v1", AC.B_PERM, root, keys["strict"])
    timings["materialize_V1DEV"] = r["t_materialize"]; timings["a4_V1DEV"] = r["t_a4"]; timings["a5_V1DEV"] = r["t_a5"]
    L(f"\n[a2] v1 a4_stats.py + a5_descriptives.py verbatim on the runner's DEV sample (B_perm {AC.B_PERM}, seed {SEED}): "
      f"materialize {r['t_materialize']:.0f}s, a4 {r['t_a4']:.0f}s, a5 {r['t_a5']:.0f}s; {r['cr1_check']}; fits {r['n_fits']}; "
      f"permutations restored from cache: {r['resumed']}")
    for mine, ref in ((r["a4_csv"], "a4_stats.csv"), (r["a5_csv"], "a5_A1_A2.csv"), (r["gl_csv"], "a5_gamelevel_snapshare.csv")):
        refp = os.path.join(AN, "out", ref)
        same = sha256_file(mine) == sha256_file(refp)
        L(f"    {ref}: byte-identical to the published v1 file: {same}  (sha256 {sha256_file(mine)[:16]}…)")
        if not same and ref == "a4_stats.csv":
            compare_csv(mine, refp, L, tol=0.0)
        allok &= same

    # [a3] v2 label rule through the a5 path on DEV, OUTPUT SUPPRESSED (only that it runs, and counts)
    t = time.time()
    r5 = run_analysis("V2LABEL_A5_DEV_SUPPRESSED", ["DEV"], "v2", AC.B_PERM, root, keys["strict"], do_a4=False, do_a5=True)
    timings["a5_v2label"] = time.time() - t
    a5ok = isinstance(r5.get("a5"), pd.DataFrame) and len(r5["a5"]) == len(pd.read_csv(os.path.join(AN, "out", "a5_A1_A2.csv")))
    pgm = pd.read_parquet(os.path.join(r5["adir"], "pg_dev.parquet"), columns=["evalx", "dq", "dq_own", "in_part", "grp", "part_side"])
    n_ev = int((pgm.evalx & pgm.in_part & ~pgm.dq_own & pgm.grp.isin(AC.G4) & pgm.part_side.isin(["O", "D"])).sum())
    shutil.rmtree(r5["adir"])
    L(f"\n[a3] v2 label rule via the a5 path (DEV; results NOT shown and deleted): ran OK with {len(r5['a5'])} rows: {a5ok}; "
      f"eligible player-games removed by the label rule: {n_ev} ({timings['a5_v2label']:.0f}s)")
    allok &= a5ok

    # [a4] pooling path on two pseudo-splits of DEV (exposure v1)
    ha = {g for g in dev if half_of(g) == 0}; hb = dev - ha
    SPLIT_GAMES["HALFA"], SPLIT_GAMES["HALFB"] = ha, hb
    t = time.time(); build_split("HALFA", ha, root); timings["build_split_HALFA"] = time.time() - t
    t = time.time(); build_split("HALFB", hb, root); timings["build_split_HALFB"] = time.time() - t
    L(f"\n[a4] pseudo-splits of DEV ({len(ha)} / {len(hb)} games): build {timings['build_split_HALFA']:.0f}s + "
      f"{timings['build_split_HALFB']:.0f}s")
    # frames + exposures of the two halves, stacked, equal the DEV ones row for row (keyed by game, player, play)
    pgD = pd.read_parquet(os.path.join(sd, "pg_dev.parquet"), columns=["pgid", "gsis_id"])
    same_rows = True
    for y in PLAY_SEASONS:
        fD = pd.read_parquet(os.path.join(sd, f"frame_{y}.parquet")).merge(pgD, on="pgid")
        eD = pd.read_parquet(os.path.join(sd, f"expo_{y}.parquet"))
        fD["v2"], fD["v2n"] = eD.v2.values, eD.v2n.values
        hs = []
        for h in ("HALFA", "HALFB"):
            hd = split_dir(root, h)
            pgh = pd.read_parquet(os.path.join(hd, "pg_dev.parquet"), columns=["pgid", "gsis_id"])
            f = pd.read_parquet(os.path.join(hd, f"frame_{y}.parquet")).merge(pgh, on="pgid")
            e = pd.read_parquet(os.path.join(hd, f"expo_{y}.parquet"))
            f["v2"], f["v2n"] = e.v2.values, e.v2n.values
            hs.append(f)
        fH = pd.concat(hs, ignore_index=True)
        cols = [c for c in fD.columns if c != "pgid"]
        a = fD[cols].sort_values(["game_id", "gsis_id", "play_id"]).reset_index(drop=True)
        b = fH[cols].sort_values(["game_id", "gsis_id", "play_id"]).reset_index(drop=True)
        same_rows &= a.equals(b)
    L(f"    stacked half-split frames (+ V2/V2N columns) == DEV frames for 2016-23 (all columns, keyed rows): {same_rows}")
    allok &= same_rows
    t = time.time()
    rp = run_analysis("PSEUDO_POOLED_V1", ["HALFA", "HALFB"], "v1", 200, root, keys["strict"], do_a5=False)
    timings["a4_pseudo_pooled_B200"] = time.time() - t
    fitcols = ["stat", "variant", "group", "quarters", "est", "se_ind", "p_ind", "se_cl_game", "ci_lo", "ci_hi",
               "p_cl_game", "G_game", "p_cl_player", "G_player", "p_cl_teamseason", "G_teamseason", "n_pg_1", "n_pg_0",
               "n_rows", "detail", "label"]
    L(f"    pooled path (HALFA + HALFB stacked) through v1 a4_stats.py, B_perm 200 ({timings['a4_pseudo_pooled_B200']:.0f}s); "
      f"every fit column vs the published DEV a4_stats.csv (tolerance 1e-10; perm columns differ by design: other "
      f"player-game order, B=200; 'label' excluded because it uses p_perm):")
    okp = compare_csv(rp["a4_csv"], os.path.join(AN, "out", "a4_stats.csv"), L, tol=1e-10,
                      cols=[c for c in fitcols if c != "label"])
    L(f"    -> {'PASS' if okp else 'FAIL'}")
    allok &= okp

    # [a4b] Deviation-1 MECHANISM on DEV data (patched player_plays copy + filtered load_pg inside the verbatim a2):
    # force a removal of one real (game, player, team) group of HALFA and check that exactly its rows disappear.
    hd = split_dir(root, "HALFA")
    pgA = pd.read_parquet(os.path.join(hd, "pg_dev.parquet"), columns=["pgid", "game_id", "gsis_id", "team", "part_side"])
    fr19 = pd.read_parquet(os.path.join(hd, "frame_2019.parquet"), columns=["pgid"])
    cand = pgA[pgA.pgid.isin(fr19.pgid.unique()) & pgA.part_side.isin(["O", "D"])].iloc[0]
    tk = (str(cand.game_id), str(cand.gsis_id), str(cand.team))
    ppk = pd.read_parquet(os.path.join(TAB, "player_plays.parquet"), filters=[("season", "==", 2019)],
                          columns=["game_id", "play_id", "team", "side", "is_st", "gsis_id"])
    for c in ["game_id", "team", "side", "gsis_id"]:
        ppk[c] = ppk[c].astype(object)
    hit = ppk[(ppk.game_id == tk[0]) & (ppk.gsis_id == tk[1]) & (ppk.team == tk[2]) & ~ppk.is_st.astype(bool) & ppk.side.isin(["O", "D"])]
    forced = dict(drop=[tk], n_pp_rows=len(hit), pp_keys=sorted((tk[0], int(p_), tk[1]) for p_ in hit.play_id))
    t = time.time()
    build_split("FORCEDFIX_TEST", ha, root, fix_override=forced)
    fd = split_dir(root, "FORCEDFIX_TEST")
    pgF = pd.read_parquet(os.path.join(fd, "pg_dev.parquet"), columns=["game_id", "gsis_id", "team"])
    okf = len(pgF) == len(pgA) - 1 and tk not in set(zip(pgF.game_id.astype(str), pgF.gsis_id.astype(str), pgF.team.astype(str)))
    pgAk = pd.read_parquet(os.path.join(hd, "pg_dev.parquet"), columns=["pgid", "gsis_id"])
    pgFk = pd.read_parquet(os.path.join(fd, "pg_dev.parquet"), columns=["pgid", "gsis_id"])
    for y in PLAY_SEASONS:
        a_ = pd.read_parquet(os.path.join(hd, f"frame_{y}.parquet")).merge(pgAk, on="pgid")
        b_ = pd.read_parquet(os.path.join(fd, f"frame_{y}.parquet")).merge(pgFk, on="pgid")
        a_ = a_[~((a_.game_id == tk[0]) & (a_.gsis_id == tk[1]))]
        cols = [c for c in a_.columns if c != "pgid"]
        okf &= a_[cols].sort_values(["game_id", "gsis_id", "play_id"]).reset_index(drop=True).equals(
            b_[cols].sort_values(["game_id", "gsis_id", "play_id"]).reset_index(drop=True))
        if y == 2019:
            okf &= int(((b_.game_id == tk[0]) & (b_.gsis_id == tk[1])).sum()) == 0
    shutil.rmtree(fd)
    L(f"\n[a4b] Deviation-1 mechanism (forced removal of one DEV player-game group with {len(hit)} plays, test only): "
      f"patched player_plays + filtered load_pg reach the verbatim a2; exactly that player-game and its rows vanish, "
      f"every other frame row identical: {'PASS' if okf else 'FAIL'} ({time.time() - t:.0f}s; directory deleted)")
    allok &= okf

    # [a5] v2 materialization on the pseudo-splits: column plumbing only (no statistic, no outcome read)
    t = time.time()
    mdir = materialize("PSEUDO_POOLED_V2_PLUMBING_ONLY", ["HALFA", "HALFB"], "v2", keys["strict"], root, frames=True)
    pgm = pd.read_parquet(os.path.join(mdir, "pg_dev.parquet"))
    okm = bool((pgm.dq == (pgm.dq_own | pgm.evalx)).all()) and int(pgm.evalx.sum()) == int(
        sum(1 for k in zip(pgm.gsis_id, pgm.season, pgm.week) if (str(k[0]), int(k[1]), int(k[2])) in keys["strict"]))
    for y in PLAY_SEASONS:
        f = pd.read_parquet(os.path.join(mdir, f"frame_{y}.parquet"), columns=["pgid", "pos", "vp", "vb", "vp_v1", "vb_v1"])
        offs = 0; ex = []; fv = []
        for h in ("HALFA", "HALFB"):
            hd = split_dir(root, h)
            e = pd.read_parquet(os.path.join(hd, f"expo_{y}.parquet")); ex.append(e)
            fv.append(pd.read_parquet(os.path.join(hd, f"frame_{y}.parquet"), columns=["vp", "vb"]))
        e = pd.concat(ex, ignore_index=True); fo = pd.concat(fv, ignore_index=True)
        okm &= bool((f.vp.values == e.v2.values).all() and (f.vb.values == e.v2n.values).all()
                    and (f.vp_v1.values == fo.vp.values).all() and (f.vb_v1.values == fo.vb.values).all())
    shutil.rmtree(mdir)
    L(f"\n[a5] v2 materialization (pseudo-splits, plumbing only, no statistic): vp == V2, vb == V2N, vp_v1 == v1 V_P, "
      f"dq == own DQ OR evaluation designation: {okm} ({time.time() - t:.0f}s; directory deleted)")
    allok &= okm
    # [a6] the official output writer, dry run on the PUBLIC v1 DEV results (labelled DEV), into the selftest cache
    dry = os.path.join(root, "dryrun_output")
    if os.path.exists(dry):
        shutil.rmtree(dry)
    os.makedirs(dry)
    txt = assemble_output({"note": "DRY RUN of the output writer on the published v1 DEV results"}, ["(dry run)"],
                          {"DEV": dict(r, splits=["DEV"])}, synthetic=True)
    st = write_outputs(txt, {"DEV": dict(r, splits=["DEV"])}, os.path.join(dry, "OUTPUT_dry.txt"), dry)
    okw = (os.path.exists(os.path.join(dry, "OUTPUT_dry.txt")) and len(st) == len(r["df"])
           and all(os.path.exists(os.path.join(dry, n)) for n in ("v2_stats.csv", "v2_A1_A2.csv", "v2_gamelevel_snapshare.csv"))
           and "A1 / A2 DESCRIPTIVES" in txt)
    try:
        write_outputs(txt, {"DEV": dict(r, splits=["DEV"])}, os.path.join(dry, "OUTPUT_dry.txt"), dry)
        okw = False
    except RuntimeError:
        pass
    L(f"[a6] output writer dry run (assemble_output incl. A1/A2 + game-level sections, 3 CSVs, temp+rename, refuses an "
      f"existing output file): {'PASS' if okw else 'FAIL'}")
    allok &= okw

    # [e] runtime estimate
    tb = max(timings["build_split_HALFA"], timings["build_split_HALFB"])
    t_counts = 180.0
    try:
        with open(os.path.join(SELF, "timings.json")) as f:
            t_counts = float(json.load(f)["measured"]["counts"])
    except Exception:
        pass
    est = dict(pins_sha256=15, counts_gate=t_counts, build_DEV=timings["build_split_DEV"],
               build_SEALED=tb, v1_gate=timings["materialize_V1DEV"] + timings["a4_V1DEV"] + timings["a5_V1DEV"],
               SEALED_v2=0.5 * timings["a4_V1DEV"] + timings["a5_V1DEV"] + 0.5 * timings["materialize_V1DEV"],
               POOLED_v2=2.0 * timings["a4_V1DEV"] + timings["a5_V1DEV"] + 1.5 * timings["materialize_V1DEV"],
               DEV_v2=timings["a4_V1DEV"] + timings["a5_V1DEV"] + timings["materialize_V1DEV"])
    tot = sum(est.values())
    L(f"\n[e] measured stage timings (s): { {k: round(v) for k, v in timings.items()} }")
    L(f"    projected official run (s): { {k: round(v) for k, v in est.items()} }  TOTAL ≈ {tot / 60:.0f} min "
      f"(POOLED a4 scaled x2 for the larger band-path permutation; see report)")
    L(f"\nSELFTEST-V1 OVERALL: {'PASS' if allok else 'FAIL'}")
    os.makedirs(SELF, exist_ok=True)
    atomic_write_text(os.path.join(SELF, "selftest_v1.txt"), L.text())
    atomic_write_text(os.path.join(SELF, "timings.json"),
                      json.dumps(dict(measured=dict(timings, counts=t_counts), projected=est), indent=1))
    return allok


# ======================================================================================================
# MODE (b): --synthetic
# ======================================================================================================
def _synth_ids(n, season, tag, start=0):
    out, i = [], start
    while len(out) < n:
        gid = f"{season}_{(i % 17) + 1:02d}_{tag}{i:05d}_SYN"
        if not AC.sealed(gid):
            out.append(gid)
        i += 1
    return out, i


def make_world(adir, spec, evalx_extra, seed):
    """spec: {(pop, group): (n_pg, {(b, v): (n, k)})}; pop in D (diagnosed), U (undiagnosed), NH (non-head injury).
    Rows of each (pop, group) cell table are spread round-robin over its player-games; every player-game also gets
    2 MID-band rows and 1 censored row (must be dropped). One player-game per (game, team, unit) so each has its own
    band path. evalx_extra: (group, cells) of one extra diagnosed player-game flagged as an evaluation designation."""
    rng = np.random.default_rng(seed)
    side_of = {"SKILL": "O", "OL": "O", "FRONT": "D", "DB": "D"}
    pgs, rows = [], []
    gi, pid = 0, 0
    items = list(spec.items()) + ([(("EVALX", evalx_extra[0]), (1, evalx_extra[1]))] if evalx_extra else [])
    for (pop, grp), (npg, cells) in items:
        rr = []
        for (b, v), (n, k) in cells.items():
            rr += [(b, v, 1)] * k + [(b, v, 0)] * (n - k)
        rr = [rr[i] for i in rng.permutation(len(rr))]
        per = [rr[i::npg] for i in range(npg)]
        for j in range(npg):
            season = PLAY_SEASONS[pid % 8]
            ids, gi = _synth_ids(1, season, "G", gi)
            my = per[j] + [(2, int(rng.integers(0, 2)), 0)] * 2 + [(0, 0, -1)]
            pgs.append(dict(pgid=pid, game_id=ids[0], season=season, week=(pid % 17) + 1, season_type="REG",
                            team="SYN", gsis_id=f"SYN-{pid:05d}", position=grp, in_part=True, part_side=side_of[grp],
                            part_started=True, prev4_n=4.0, share4=0.95, post=False, dq=False, grp=grp,
                            conc=pop in ("D", "EVALX"), concbye=False, uninj=pop == "U",
                            nonhead_any=pop == "NH", nonhead_prim=pop == "NH"))
            m = len(my)
            for pos, (b, v, y) in enumerate(my):
                rows.append(dict(pgid=pid, game_id=ids[0], season=season, play_id=pos + 1, pos=pos, fixed_drive=pos // 6 + 1,
                                 game_seconds_remaining=np.float32(3600.0 - pos * 3600.0 / m), bcode=np.int8(b),
                                 q13=np.int8(pos % 4 != 3), vp=np.int8(v), vb=np.int8(rng.random() < 0.3),
                                 olp=np.int8(rng.random() < 0.1), miss=np.int8(y), miss2=np.int8(y), miss5=np.int8(y),
                                 miss10=np.int8(y), vp_v1=np.int8(rng.random() < 0.05), vb_v1=np.int8(rng.random() < 0.2),
                                 team="SYN", unit=side_of[grp]))
            pid += 1
    pg = pd.DataFrame(pgs)
    pg["pgid"] = pg.pgid.astype(np.int32)
    fr = pd.DataFrame(rows)
    os.makedirs(os.path.join(adir, "out"), exist_ok=True)
    keys = set()
    if evalx_extra:
        last = pg.iloc[-1]
        keys = {(str(last.gsis_id), int(last.season), int(last.week))}
    pg = apply_label_rule(pg, "v2", keys)
    atomic_parquet(pg, os.path.join(adir, "pg_dev.parquet"))
    for y in PLAY_SEASONS:
        f = fr[fr.season == y]
        atomic_parquet(f.drop(columns=["season", "team", "unit"]).reset_index(drop=True), os.path.join(adir, f"frame_{y}.parquet"))
        atomic_parquet(f[["game_id", "team", "unit", "pos", "game_seconds_remaining", "bcode", "play_id"]].reset_index(drop=True),
                       os.path.join(adir, f"paths_{y}.parquet"))
    return set(pg.game_id), keys


def _rate(cells, b, v=None):
    n = sum(c[0] for (bb, vv), c in cells if bb == b and (v is None or vv == v))
    k = sum(c[1] for (bb, vv), c in cells if bb == b and (v is None or vv == v))
    return Fraction(k, n)


def _cells(spec, pop, groups, extra=None):
    out = [(bv, nk) for (p, g), (_, cells) in spec.items() if p == pop and g in groups for bv, nk in cells.items()]
    if extra and extra[0] in groups:
        out += list(extra[1].items())
    return out


def expected(spec, extra=None):
    did = lambda c: (_rate(c, 1, 1) - _rate(c, 1, 0)) - (_rate(c, 0, 1) - _rate(c, 0, 0))
    gap = lambda c1, c0: (_rate(c1, 1) - _rate(c0, 1)) - (_rate(c1, 0) - _rate(c0, 0))
    G3, G4 = ["SKILL", "FRONT", "DB"], ["SKILL", "OL", "FRONT", "DB"]
    E = {}
    def put(key, f):
        try:
            E[key] = f()
        except ZeroDivisionError:          # an empty cell: not estimable, nothing to compare
            pass
    base = {("A4", "POOLED"): did(_cells(spec, "D", G3)),
         ("A4-DDD", "POOLED"): did(_cells(spec, "D", G3)) - did(_cells(spec, "U", G3)),
         ("A5", "POOLED+OL"): gap(_cells(spec, "D", G4), _cells(spec, "U", G4)),
         ("A5", "POOLED-noOL"): gap(_cells(spec, "D", G3), _cells(spec, "U", G3)),
         ("A6a", "POOLED"): did(_cells(spec, "D", G3)) - did(_cells(spec, "NH", G3)),
         ("A6b", "POOLED+OL"): gap(_cells(spec, "D", G4), _cells(spec, "NH", G4))}
    E.update(base)
    for g in G3:
        put(("A4", g), lambda: did(_cells(spec, "D", [g])))
        put(("A4-DDD", g), lambda: did(_cells(spec, "D", [g])) - did(_cells(spec, "U", [g])))
    if extra:
        E[("EVALKEPT:A4", "POOLED")] = did(_cells(spec, "D", G3, extra))
        E[("EVALKEPT:A5", "POOLED+OL")] = gap(_cells(spec, "D", G4, extra), _cells(spec, "U", G4))
    return E


def cells_from_rates(n, r):
    """{(b,v): (n, k)} with k = rate * n exactly (rates chosen so that this is an integer)."""
    out = {}
    for (b, v), nn in n.items():
        k = Fraction(r[(b, v)]) * nn
        assert k.denominator == 1
        out[(b, v)] = (nn, int(k))
    return out


def synthetic():
    load_v1()
    L = Log()
    L(f"run_v2.py --synthetic   {datetime.datetime.now().isoformat(timespec='seconds')}   sha256 {sha256_file(__file__)}")
    root = os.path.join(SELF_CACHE, "synthetic")
    if os.path.exists(root):
        shutil.rmtree(root)
    os.makedirs(root)
    allok = True

    # ---- b0 unit tests of the new rule code ----
    T = pd.DataFrame([
        # rush recv comp solo ast sack qbh ff tfl pd int pen ptype deftkl side grp      V2 V2N
        (1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, None, 0, "O", "SKILL", 1, 0),
        (1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, None, 1, "O", "SKILL", 1, 1),
        (0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, None, 1, "O", "SKILL", 1, 0),       # incomplete target: V2 not V2N
        (0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, None, 1, "O", "SKILL", 1, 1),
        (0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, None, 1, "O", "SKILL", 0, 0),
        (0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, None, 0, "D", "FRONT", 1, 1),
        (0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, None, 0, "D", "FRONT", 1, 0),       # sack: V2 only
        (0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, None, 0, "D", "FRONT", 0, 0),       # PD: not FRONT V2
        (0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, None, 0, "D", "DB", 1, 0),          # PD: DB V2, not V2N
        (0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, None, 0, "D", "DB", 1, 1),          # QB hit: DB V2N (= D_TKL_VP)
        (0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, "Unnecessary Roughness", 0, "D", "FRONT", 1, 0),
        (0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, "Defensive Holding", 0, "D", "FRONT", 0, 0),
        (0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, None, 0, "D", "SKILL", 1, 0),       # listed SKILL on defence: DB rule
        (1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, None, 1, "O", "FRONT", 1, 1),       # listed FRONT on offence: SKILL rule
        (1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, None, 1, "O", "OL", 0, 0),          # OL: none
    ], columns=["is_rusher", "is_receiver", "complete_pass", "solo_tackle", "assist_tackle", "sack_player", "qb_hit_player",
                "forced_fumble", "tfl", "pass_defense", "interception", "penalty_player", "penalty_type_own", "def_tkl",
                "part_side", "grp", "e_v2", "e_v2n"])
    v2, v2n = v2_flags(T)
    ok = (v2 == T.e_v2.values).all() and (v2n == T.e_v2n.values).all()
    L(f"[b0] v2_flags truth table ({len(T)} cases, PRESPEC_v2 §2 table incl. part_side rule and OL): {'PASS' if ok else 'FAIL'}")
    allok &= ok
    cases = [(["gameday concussion protocol evaluation", None, None], True), (["Concussion", None, None], False),
             (["concussion protocol", "Concussion", None], False), (["Concussion Protocol", None, "Ankle"], True),
             (["Head, Concussion", None, None], False), (["concussion protocol", None, "Concussion"], False),
             ([None, None, "Concussion - evaluation"], True), (["Knee", None, None], False)]
    ok = all(is_eval_only(v) == e for v, e in cases)
    L(f"[b0] evaluation-designation rule ({len(cases)} cases): {'PASS' if ok else 'FAIL'}")
    allok &= ok
    vc = [("A4", 0.01, "CONSISTENT"), ("A4-DDD", -0.06, "INCONSISTENT"), ("A5", -0.05, "INDETERMINATE"),
          ("A5", 0.0, "INDETERMINATE"), ("A4", np.nan, "NOT ESTIMABLE"), ("A6a", 0.3, "reported (no threshold)")]
    ok = all(verdict(s, e) == x for s, e, x in vc)
    L(f"[b0] directional verdict thresholds (v1 §1): {'PASS' if ok else 'FAIL'}")
    allok &= ok

    # ---- b1 large world with a planted DiD, exact cell counts ----
    nD = {(0, 0): 400, (0, 1): 100, (1, 0): 200, (1, 1): 100}
    nU = {(0, 0): 8000, (0, 1): 1000, (1, 0): 4000, (1, 1): 1000}
    nOL = lambda n: {(0, 0): n[(0, 0)] + n[(0, 1)], (1, 0): n[(1, 0)] + n[(1, 1)]}
    rD = {"SKILL": {(0, 0): "1/50", (0, 1): "1/20", (1, 0): "1/20", (1, 1): "1/4"},     # DiD 0.17
          "FRONT": {(0, 0): "1/25", (0, 1): "1/20", (1, 0): "1/20", (1, 1): "3/20"},    # DiD 0.09
          "DB":    {(0, 0): "1/50", (0, 1): "1/25", (1, 0): "1/25", (1, 1): "1/5"}}     # DiD 0.14
    rU = {(0, 0): "1/50", (0, 1): "1/25", (1, 0): "1/20", (1, 1): "1/10"}               # DiD 0.03
    rNH = {(0, 0): "1/25", (0, 1): "2/25", (1, 0): "1/20", (1, 1): "1/10"}              # DiD 0.04
    spec = {}
    for g in ["SKILL", "FRONT", "DB"]:
        spec[("D", g)] = (5, cells_from_rates(nD, rD[g]))
        spec[("U", g)] = (40, cells_from_rates(nU, rU))
        spec[("NH", g)] = (10, cells_from_rates({k: v // 4 for k, v in nU.items()}, rNH))
    spec[("D", "OL")] = (5, cells_from_rates(nOL(nD), {(0, 0): "1/50", (1, 0): "1/10"}))
    spec[("U", "OL")] = (40, cells_from_rates(nOL(nU), {(0, 0): "1/50", (1, 0): "1/25"}))
    spec[("NH", "OL")] = (10, cells_from_rates({k: v // 4 for k, v in nOL(nU).items()}, {(0, 0): "1/25", (1, 0): "1/25"}))
    extra = ("SKILL", cells_from_rates({(0, 0): 20, (0, 1): 20, (1, 0): 20, (1, 1): 20},
                                       {(0, 0): 0, (0, 1): 0, (1, 0): 0, (1, 1): 1}))
    adir = os.path.join(root, "analysis_SYN_BIG")
    games, keys = make_world(adir, spec, extra, seed=7)
    SPLIT_GAMES["SYN_BIG"] = games
    t = time.time()
    R = run_analysis_dir("SYN_BIG", adir, games, "v2", 200, keys, do_a4=True, do_a5=False)
    df = R["df"]
    E = expected(spec, extra)
    worst, nchk = 0.0, 0
    for (st, grp), val in E.items():
        if st.startswith("EVALKEPT:"):
            r_ = df[(df.stat == st.split(":")[1]) & (df.variant == SENS_EVAL) & (df.group == grp)]
        else:
            r_ = df[(df.stat == st) & (df.variant == "primary") & (df.group == grp) & (df.quarters == "all")]
        assert len(r_) == 1, (st, grp)
        worst = max(worst, abs(r_.est.iloc[0] - float(val))); nchk += 1
    ok = worst < 1e-12
    L(f"[b1] planted world ({len(pd.read_parquet(os.path.join(adir, 'pg_dev.parquet')))} player-games, B_perm 200, "
      f"{time.time() - t:.0f}s): {nchk} estimates vs exact planted values (Fractions from the cell spec; incl. per-group A4 / "
      f"A4-DDD, A5 +-OL, A6a, A6b, and the 'evaluation episodes kept' sensitivity which must re-include the excluded "
      f"player-game): max abs error {worst:.1e} -> {'PASS' if ok else 'FAIL'}")
    L(f"     planted: A4 {float(E[('A4', 'POOLED')]):+.4f}, A4-DDD {float(E[('A4-DDD', 'POOLED')]):+.4f}, "
      f"A5+OL {float(E[('A5', 'POOLED+OL')]):+.4f}, A6a {float(E[('A6a', 'POOLED')]):+.4f}, A6b {float(E[('A6b', 'POOLED+OL')]):+.4f}")
    allok &= ok
    L(f"[b1] every fit asserted interaction coefficient == cell DiD inside the v1 code: {R['n_fits']} fits, no assertion "
      f"raised; {R['cr1_check']}")
    pr = df[(df.variant == "primary") & df.p_perm.notna()]
    okp = (df[(df.variant == "primary") & (df.stat != "A4")].perm_obs.dropna().sub(
        df[(df.variant == "primary") & (df.stat != "A4")].est).abs().max() < 1e-9) and len(pr) > 0
    L(f"[b1] permutation p attached to {len(pr)} primary rows; label-shuffle observed == estimate: {okp}; "
      f"evaluation player-game removed: {R['n_evalx_removed']} (expected 1); "
      f"variants present: {sorted(df.variant.unique())}")
    allok &= okp and R["n_evalx_removed"] == 1 and SENS_V2N in set(df.variant) and SENS_VP in set(df.variant)
    # resumability: rerun with cached permutations -> identical table
    R2 = run_analysis_dir("SYN_BIG", adir, games, "v2", 200, keys, do_a4=True, do_a5=False)
    same = R2["df"].round(15).astype(str).equals(df.round(15).astype(str)) and len(R2["resumed"]) == 6
    # simulate an interruption after the 3rd permutation: delete the later caches and rerun
    for tag in ("perm_A6a.json", "perm_A6b.json", "perm_A5noOL.json"):
        os.remove(os.path.join(adir, tag)); os.remove(os.path.join(adir, tag + ".rng"))
    R3 = run_analysis_dir("SYN_BIG", adir, games, "v2", 200, keys, do_a4=True, do_a5=False)
    same3 = R3["df"].round(15).astype(str).equals(df.round(15).astype(str)) and len(R3["resumed"]) == 3
    L(f"[b1] resume: full cache -> identical table {same}; interrupted after 3 of 6 permutations -> identical table "
      f"(RNG state restored) {same3}")
    allok &= same and same3

    # ---- b2 small degenerate world (SEALED-like sizes): empty cells, single-player group ----
    nS = {(0, 0): 60, (0, 1): 10, (1, 0): 30, (1, 1): 10}
    spec2 = {("D", "SKILL"): (2, cells_from_rates(nS, {(0, 0): "1/20", (0, 1): "1/10", (1, 0): "1/10", (1, 1): "3/10"})),
             ("D", "FRONT"): (3, cells_from_rates({(0, 0): 60, (0, 1): 10, (1, 0): 30, (1, 1): 0},
                                                  {(0, 0): "1/20", (0, 1): "1/10", (1, 0): "1/10", (1, 1): 0})),
             ("D", "DB"): (1, cells_from_rates(nS, {(0, 0): "1/20", (0, 1): "1/10", (1, 0): "1/10", (1, 1): "1/5"})),
             ("D", "OL"): (2, cells_from_rates(nOL(nS), {(0, 0): "1/35", (1, 0): "1/10"}))}
    for g in ["SKILL", "FRONT", "DB"]:
        spec2[("U", g)] = (8, cells_from_rates({k: v * 4 for k, v in nS.items()}, {(0, 0): "1/40", (0, 1): "1/20", (1, 0): "1/20", (1, 1): "1/10"}))
        spec2[("NH", g)] = (3, cells_from_rates(nS, {(0, 0): "1/20", (0, 1): "1/10", (1, 0): "1/10", (1, 1): "1/5"}))
    spec2[("U", "OL")] = (8, cells_from_rates(nOL({k: v * 4 for k, v in nS.items()}), {(0, 0): "1/40", (1, 0): "1/20"}))
    spec2[("NH", "OL")] = (3, cells_from_rates(nOL(nS), {(0, 0): "1/35", (1, 0): "1/10"}))
    adir2 = os.path.join(root, "analysis_SYN_SMALL")
    games2, keys2 = make_world(adir2, spec2, None, seed=11)
    SPLIT_GAMES["SYN_SMALL"] = games2
    R_small = run_analysis_dir("SYN_SMALL", adir2, games2, "v2", 200, keys2, do_a4=True, do_a5=False)
    d2 = R_small["df"]
    na_front = d2[(d2.stat == "A4") & (d2.variant == "primary") & (d2.group == "FRONT") & (d2.quarters == "all")]
    db1 = d2[(d2.stat == "A4") & (d2.variant == "primary") & (d2.group == "DB") & (d2.quarters == "all")]
    E2 = expected(spec2)
    okA = abs(d2[(d2.stat == "A4") & (d2.variant == "primary") & (d2.group == "POOLED") & (d2.quarters == "all")].est.iloc[0]
              - float(E2[("A4", "POOLED")])) < 1e-12
    ok2 = (len(na_front) == 1 and "NOT ESTIMABLE" in str(na_front.detail.iloc[0]) and len(db1) == 1
           and np.isfinite(db1.est.iloc[0]) and np.isnan(db1.p_cl_game.iloc[0]) and okA)
    L(f"[b2] small world (SKILL 2, FRONT 3 with an empty DECIDED-violent cell, DB 1 player): runs end to end; FRONT A4 "
      f"-> NOT ESTIMABLE row; DB A4 with one cluster -> estimate {db1.est.iloc[0]:+.4f} (planted "
      f"{float(E2[('A4', 'DB')]):+.4f}) with NaN clustered p instead of a crash; pooled A4 exact: {okA} -> "
      f"{'PASS' if ok2 else 'FAIL'}")
    allok &= ok2

    # ---- b3 the official output path on synthetic samples ----
    results = {"SEALED": dict(R_small, splits=["SYN_SMALL"]), "POOLED": dict(R, splits=["SYN_BIG"]),
               "DEV": dict(R, splits=["SYN_BIG"])}
    meta = {"note": "synthetic data; exercises assemble_output() and stats_table() only"}
    txt = assemble_output(meta, ["(synthetic)"], results, synthetic=True)
    st = stats_table(results)
    atomic_write_text(os.path.join(SELF, "synthetic_output_sample.txt"), txt)
    ok3 = ("HEADLINE" in txt and "SEALED A4-DDD" in txt and len(st) == sum(len(r["df"]) for r in results.values())
           and set(st[st["sample"] == "SEALED"].verdict.unique()) >= {"reported (no threshold)"})
    L(f"[b3] assemble_output + stats_table on synthetic results: {len(txt.splitlines())} lines, {len(st)} csv rows -> "
      f"{'PASS' if ok3 else 'FAIL'} (sample written to selftest/synthetic_output_sample.txt)")
    allok &= ok3
    L(f"\nSYNTHETIC OVERALL: {'PASS' if allok else 'FAIL'}")
    atomic_write_text(os.path.join(SELF, "synthetic.txt"), L.text())
    return allok


# ======================================================================================================
# MODE (c)+(d): --counts
# ======================================================================================================
def counts_mode():
    L = Log()
    L(f"run_v2.py --counts   {datetime.datetime.now().isoformat(timespec='seconds')}   sha256 {sha256_file(__file__)}")
    L("Outcome-blind: player-game labels via exposure_v2/ecommon.load_pg (asserts no outcome column), plays via "
      "player_plays role flags and pbp tackle ids. No miss, band, wp or removal quantity is read or built.")
    t = time.time()
    keys = eval_designation_keys()
    L(f"\nevaluation-designation HEAD episodes 2016-23 (all positions): {keys['n_eval_episodes']} "
      f"(positions {keys['eval_positions']}); excluded strict keys {len(keys['strict'])}; BYE-attributed keys {len(keys['bye'])}")
    dq = AC.dq_set(PLAY_SEASONS)
    okp = True
    L("\n[pre] Deviation 1 + outcome-blind replica of every input-level assertion (keys only; no miss/band/wp):")
    for nm in ("DEV", "SEALED"):
        fx = multi_team_fix(SPLIT_GAMES[nm])
        pc = input_prechecks(SPLIT_GAMES[nm], fx)
        bad = {k: v for k, v in pc.items() if k != "frame_rows" and v}
        L(f"  {nm}: Deviation-1 groups {len(fx['drop'])}, player_plays rows removed {fx['n_pp_rows']}, player_games rows "
          f"removed {len(fx['drop'])}; checks {pc} -> {'PASS' if not bad else 'FAIL ' + str(bad)}")
        okp &= not bad
        if nm == "DEV":
            okp &= not fx["drop"] and pc["frame_rows"] == 4525956
            L(f"  DEV: no-op ({not fx['drop']}); replica frame rows {pc['frame_rows']:,} == v1 DEV frame rows 4,525,956: "
              f"{pc['frame_rows'] == 4525956}")
    C = {}
    for nm in ("DEV", "SEALED"):
        C[nm] = outcome_blind_counts(SPLIT_GAMES[nm], keys, dq)
        L(f"\n=== {nm} (counts only) ===")
        L(counts_table(C[nm]))
    timing = time.time() - t
    D = C["DEV"]
    prop = {"dreg_v2": {"SKILL": 166, "FRONT": 155, "DB": 460}, "dreg_v2n": {"SKILL": 97, "FRONT": 150, "DB": 417},
            "diag_reg": {"SKILL": 30, "OL": 80, "FRONT": 28, "DB": 101}}
    okc = all(D[f"{m}|{g}"] == v for m, gv in prop.items() for g, v in gv.items())
    L(f"\n[c] DEV diagnosed regulars and flagged plays vs exposure_v2 PROPOSAL §4 / e3_projection.csv "
      f"(V2 166/155/460 = 781; V2N 97/150/417 = 664; diag regulars 30/80/28/101): "
      f"V2 {D['dreg_v2|SKILL']}/{D['dreg_v2|FRONT']}/{D['dreg_v2|DB']} = {D['dreg_v2|POOLED-3']}; "
      f"V2N {D['dreg_v2n|SKILL']}/{D['dreg_v2n|FRONT']}/{D['dreg_v2n|DB']} = {D['dreg_v2n|POOLED-3']} -> {'MATCH' if okc else 'MISMATCH'}")
    S = C["SEALED"]
    e4 = {"diag_reg": {"SKILL": 13, "OL": 32, "FRONT": 9, "DB": 34}}
    okd = all(S[f"{m}|{g}"] == v for m, gv in e4.items() for g, v in gv.items())
    L(f"[d] SEALED diagnosed regulars {S['diag_reg|SKILL']}/{S['diag_reg|OL']}/{S['diag_reg|FRONT']}/{S['diag_reg|DB']} "
      f"vs e4_label_counts.csv 13/32/9/34 -> {'MATCH' if okd else 'MISMATCH'}; SEALED V2-flagged plays "
      f"{S['dreg_v2|SKILL']}/{S['dreg_v2|FRONT']}/{S['dreg_v2|DB']} = {S['dreg_v2|POOLED-3']} (PROPOSAL §5 projected ≈ 72/50/155 = 277)")
    # sequence-matched (frame) counts on DEV, if the selftest built the DEV frames (exposure columns only)
    sd = split_dir(SELF_CACHE, "DEV")
    if os.path.exists(os.path.join(sd, "expo_2023.parquet")):
        pg = pd.read_parquet(os.path.join(sd, "pg_dev.parquet"))
        pg = apply_label_rule(pg, "v2", keys["strict"])
        el = pg.in_part & pg.part_side.isin(["O", "D"]) & ~pg.dq_own & pg.grp.isin(AC.G4)
        dr = (el & pg.conc & AC.is_regular(pg)).values
        drx = dr & ~pg.evalx.values
        agg = {}
        for y in PLAY_SEASONS:
            f = pd.read_parquet(os.path.join(sd, f"frame_{y}.parquet"), columns=["pgid", "vp"])
            e = pd.read_parquet(os.path.join(sd, f"expo_{y}.parquet"))
            gr = pg.grp.values[f.pgid.values]
            for g in AC.G3:
                for lab, msk in (("", dr), ("_after_label_rule", drx)):
                    m = msk[f.pgid.values] & (gr == g)
                    for c, arr in (("rows", np.ones(len(f), int)), ("vp_v1", f.vp.values), ("v2", e.v2.values), ("v2n", e.v2n.values)):
                        agg[(f"frame_{c}{lab}", g)] = agg.get((f"frame_{c}{lab}", g), 0) + int(arr[m].sum())
        tb = pd.Series(agg).unstack()
        tb["POOLED-3"] = tb.sum(axis=1)
        L("\n[c'] DEV diagnosed regulars, rows of the analysis frames (sequence-matched player-plays; no miss / band used):")
        L(tb.to_string())
    out = {nm: C[nm] for nm in C}
    atomic_write_text(os.path.join(SELF, "counts.json"), json.dumps(out, indent=1, sort_keys=True))
    if EXPECTED_COUNTS is not None:
        L(f"\nembedded EXPECTED_COUNTS (official-run gate) equal to these counts: {EXPECTED_COUNTS == out}")
    L(f"\ncounts runtime {timing:.0f}s")
    atomic_write_text(os.path.join(SELF, "counts.txt"), L.text())
    tj = os.path.join(SELF, "timings.json")
    j = {}
    if os.path.exists(tj):
        with open(tj) as f:
            j = json.load(f)
    j.setdefault("measured", {})["counts"] = timing
    atomic_write_text(tj, json.dumps(j, indent=1))
    return okc and okd and okp


# ======================================================================================================
# PHASE 2: --execute-sealed-once
# ======================================================================================================
def git(*args):
    return subprocess.run(["git", "-C", ROOT] + list(args), capture_output=True, check=True).stdout


def real_run():
    started = datetime.datetime.now(datetime.timezone.utc)
    if os.path.exists(OUTPUT):
        sys.exit(f"ABORT: {OUTPUT} exists — the official v2 run has already been executed. It is never run twice.")
    me = open(os.path.abspath(__file__), "rb").read()
    my_sha = sha256_bytes(me)
    try:
        head = git("rev-parse", "HEAD").decode().strip()
        committed = git("show", f"HEAD:{REL_SELF}")
        dirty = git("status", "--porcelain", "--", REL_SELF).decode().strip()
    except Exception as e:
        sys.exit(f"ABORT: cannot verify the frozen commit with git ({type(e).__name__}).")
    if committed != me or dirty:
        sys.exit("ABORT: run_v2.py differs from the version committed at HEAD (or is modified). Commit it first.")
    if EXPECTED_COUNTS is None:
        sys.exit("ABORT: EXPECTED_COUNTS is not set (PHASE-1 --counts not embedded).")
    progress("checking pins (v1 code, v1 reference outputs, prespecs, tables, raw inputs)")
    bad = check_pins()
    if bad:
        sys.exit(f"ABORT: pinned files differ: {bad}")
    load_v1()
    with open(ATTEMPTS, "a") as f:
        f.write(f"{started.isoformat(timespec='seconds')}  start  HEAD {head}  run_v2.py sha256 {my_sha}\n")
    STATE["real"] = True
    dev, sea = AC.load_split()
    SPLIT_GAMES.update(DEV=dev, SEALED=sea)
    root = REAL_CACHE
    os.makedirs(root, exist_ok=True)
    gates, results, timings = [], {}, {}
    try:
        STATE["stage"] = "evaluation-designation keys"; progress(STATE["stage"])
        keys = eval_designation_keys()
        STATE["stage"] = "outcome-blind count gate"; progress(STATE["stage"])
        dq = AC.dq_set(PLAY_SEASONS)
        cnt = {nm: outcome_blind_counts(SPLIT_GAMES[nm], keys, dq) for nm in ("DEV", "SEALED")}
        assert cnt == EXPECTED_COUNTS, "outcome-blind counts differ from the PHASE-1 values embedded in EXPECTED_COUNTS"
        gates.append(f"outcome-blind counts (labels, diagnosed regulars, V2/V2N flagged plays; DEV and SEALED) == PHASE-1 "
                     f"values: PASS (DEV V2 {cnt['DEV']['dreg_v2|POOLED-3']}, V2N {cnt['DEV']['dreg_v2n|POOLED-3']}; SEALED "
                     f"diagnosed regulars {cnt['SEALED']['diag_reg|POOLED-3']} pooled-3 / {cnt['SEALED']['diag_reg|POOLED-4']} with OL)")
        gates.append(f"evaluation-designation HEAD episodes 2016-23: {keys['n_eval_episodes']} ({keys['eval_positions']}); "
                     f"strict keys excluded {len(keys['strict'])}; BYE keys {len(keys['bye'])}")
        devcounts = []
        for nm in ("DEV", "SEALED"):
            STATE["stage"] = f"input pre-checks {nm}"; progress(STATE["stage"])
            fx = multi_team_fix(SPLIT_GAMES[nm])
            pc = input_prechecks(SPLIT_GAMES[nm], fx)
            assert not {k: v for k, v in pc.items() if k != "frame_rows" and v}, f"input pre-check failed for {nm}"
            if nm == "DEV":
                assert not fx["drop"] and pc["frame_rows"] == 4525956, "Deviation 1 must be a no-op on DEV"
            devcounts.append(f"{nm}: {fx['n_pp_rows']} player_plays row(s), {len(fx['drop'])} player_games row(s) removed")
            gates.append(f"input pre-checks {nm} (outcome-blind replica of the v1 input-level assertions, after "
                         f"Deviation 1): PASS {pc}")
        for nm in ("DEV", "SEALED"):
            STATE["stage"] = f"build split {nm}"; progress(STATE["stage"])
            t = time.time(); build_split(nm, SPLIT_GAMES[nm], root); timings[f"build_{nm}"] = time.time() - t
        STATE["stage"] = "v1 reproduction gate (DEV, V_P, B=5000)"; progress(STATE["stage"])
        t = time.time()
        g = run_analysis("V1DEV", ["DEV"], "v1", B_OFFICIAL, root, keys["strict"])
        for mine, ref in ((g["a4_csv"], "a4_stats.csv"), (g["a5_csv"], "a5_A1_A2.csv"), (g["gl_csv"], "a5_gamelevel_snapshare.csv")):
            assert sha256_file(mine) == sha256_file(os.path.join(AN, "out", ref)), f"v1 reproduction gate failed: {ref}"
        timings["v1_gate"] = time.time() - t
        gates.append("v1 reproduction: the same code path with exposure = v1 V_P and v1 labels on DEV reproduces "
                     "analysis/out/a4_stats.csv, a5_A1_A2.csv and a5_gamelevel_snapshare.csv BYTE-FOR-BYTE: PASS")
        for nm, splits in (("SEALED", ["SEALED"]), ("POOLED", ["DEV", "SEALED"]), ("DEV", ["DEV"])):
            STATE["stage"] = f"v2 analysis {nm}"; progress(STATE["stage"])
            t = time.time()
            results[nm] = run_analysis(f"{nm}_V2", splits, "v2", B_OFFICIAL, root, keys["strict"])
            timings[f"v2_{nm}"] = time.time() - t
        STATE["stage"] = "write outputs"; progress(STATE["stage"])
        finished = datetime.datetime.now(datetime.timezone.utc)
        meta = {
            "started (UTC)": started.isoformat(timespec="seconds"), "finished (UTC)": finished.isoformat(timespec="seconds"),
            "git HEAD (code frozen at)": head, "run_v2.py sha256": my_sha,
            "command": "python3 -I allpos_extension/sealed_v2/run_v2.py --execute-sealed-once",
            "pins verified": f"{len(PINS)} files (v1 code + v1 reference outputs + PRESPEC_v2/PRESPEC + tables + raw 2016-2023)",
            "pinned v1 code sha256": {k.split("/")[-1]: v[:16] for k, v in PINS.items() if k.endswith(".py")},
            "python / numpy / pandas": f"{platform.python_version()} / {np.__version__} / {pd.__version__}",
            "seed / permutation draws": f"{SEED} / {B_OFFICIAL} (one RNG per sample, v1 permutation order)",
            "run attempts (run_attempts.log)": open(ATTEMPTS).read().strip().replace("\n", " | "),
            "stage timings (s)": {k: round(v) for k, v in timings.items()},
            "samples": {nm: f"{len(SPLIT_GAMES[nm])} games (2013-2023 split.csv; play-level 2016-2023)" for nm in ("DEV", "SEALED")},
        }
        text = assemble_output(meta, gates, results,
                               deviations=[DEVIATION_1 + " Rows removed in this run: " + "; ".join(devcounts) + "."])
        write_outputs(text, results, OUTPUT, OUTD)
        with open(ATTEMPTS, "a") as f:
            f.write(f"{finished.isoformat(timespec='seconds')}  done   OUTPUT sha256 {sha256_file(OUTPUT)}\n")
    except BaseException as e:
        crash = os.path.join(root, f"CRASH_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.txt")
        with open(crash, "w") as f:
            f.write(f"stage: {STATE['stage']}\n{traceback.format_exc()}\n")
        with open(ATTEMPTS, "a") as f:
            f.write(f"{datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')}  CRASH  stage "
                    f"'{STATE['stage']}' {type(e).__name__}\n")
        print(f"\nCRASHED in stage '{STATE['stage']}' ({type(e).__name__}). No official output was written. Details "
              f"(may contain partial numbers — do not read before deciding how to proceed): {crash}", file=sys.stderr)
        sys.exit(2)
    print(text)
    progress(f"official record written: {OUTPUT}")


# ======================================================================================================
def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--execute-sealed-once", action="store_true")
    g.add_argument("--selftest-v1", action="store_true")
    g.add_argument("--synthetic", action="store_true")
    g.add_argument("--counts", action="store_true")
    a = ap.parse_args()
    if a.execute_sealed_once:
        return real_run()
    bad = check_pins()
    if bad:
        sys.exit(f"pinned files differ: {bad}")
    load_v1()
    dev, sea = AC.load_split()
    SPLIT_GAMES.update(DEV=dev, SEALED=sea)
    os.makedirs(SELF, exist_ok=True)
    ok = selftest_v1() if a.selftest_v1 else synthetic() if a.synthetic else counts_mode()
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
