#!/usr/bin/env python3
"""03: leave-one-season-out cross-fitted baselines, reference models, selection (PRESPEC.md section 3), and the
validity checks V2-V5. DEV 2009-2023 ONLY. NO group (DIAG / LOWER / STAY) contrast is computed here: the only
group-related operation is the exclusion of the 293 diagnosed-or-LOWER game_ids from training and scoring.

Writes out/preds.parquet (game_id, play_id, season + one column of out-of-fold predictions per model),
out/03_model_fit.csv (every model and grid configuration), out/03_selection.json.
Usage: /usr/local/bin/python3 -B -W ignore explore_mlbaseline/03_models.py > explore_mlbaseline/out/03_models.log
"""
import sys

sys.dont_write_bytecode = True
import os  # noqa: E402
import time  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mlcommon as mc  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.ensemble import HistGradientBoostingRegressor  # noqa: E402
from sklearn.impute import SimpleImputer  # noqa: E402
from sklearn.linear_model import LinearRegression, Ridge  # noqa: E402
from sklearn.pipeline import make_pipeline  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402

T0 = time.time()
db, fr, S, low, excl = mc.load_cached()
feat = pd.read_parquet(os.path.join(mc.OUT, "features.parquet"))
mc.assert_dev(feat)
assert (feat.game_id.values == db.game_id.values).all() and (feat.play_id.values == db.play_id.values).all()

CTX = ["down", "ydstogo", "yardline_100", "goal_to_go", "ep", "qtr", "half_seconds_remaining",
       "game_seconds_remaining", "score_differential", "posteam_timeouts_remaining", "defteam_timeouts_remaining"]
GAME = ["home", "spread_pos", "total_line", "implied_pts", "indoor", "temp", "wind", "grass", "post", "week", "div_game"]
FORM = ["qb_epa8", "qb_epa32", "qb_sack32", "qb_logn32", "qb_log_career", "qb_share", "qb_log_days", "off_epa8",
        "off_sack8", "def_epa8", "def_epa24", "def_sack8", "league_epa"]
ALL = CTX + GAME + FORM
SIMPLE = ["qb_epa8", "qb_epa32", "qb_sack32", "qb_logn32", "qb_log_career", "qb_share", "def_epa8", "def_epa24",
          "def_sack8", "league_epa"]

y = db.qb_epa.values.astype(float)
season = db.season.values.astype(int)
excluded = db.game_id.isin(excl).values
elig = ~excluded & ~np.isnan(y)
SEASONS = list(range(2009, 2024))
assert set(np.unique(season)) == set(SEASONS)

# ---------------- V2 (iv): FORM constant within QB-game
nun = feat.assign(qb=db.passer_player_id.values).groupby(["game_id", "qb"])[FORM].nunique()
assert (nun.max() == 1).all(), nun.max()
print("V2(iv) FORM features constant within every QB-game: OK")

# ---------------- frame dropbacks (eligible frame games used for the frame-level fit metrics; no group labels)
fp = fr[fr.in_primary][["game_id", "qb", "anchor_idx"]].rename(columns={"qb": "passer_player_id"})
m = db[["game_id", "passer_player_id", "qb_db_idx"]].merge(fp, on=["game_id", "passer_player_id"], how="left")
assert len(m) == len(db)
post_frame = (m.anchor_idx.notna() & (m.qb_db_idx > m.anchor_idx)).values
qbgame = (db.game_id + "|" + db.passer_player_id).values


# ---------------- linear design (imputation fitted on the training rows only)
def lin_design(F, train_mask):
    X = pd.DataFrame(index=F.index)
    for d in (1, 2, 3, 4):
        X[f"down{d}"] = (F.down == d).astype(float)
    X["down_na"] = F.down.isna().astype(float)
    X["ydstogo"] = F.ydstogo
    X["log_ydstogo"] = np.log1p(F.ydstogo)
    X["yardline"] = F.yardline_100
    X["yardline2"] = F.yardline_100 ** 2 / 100
    X["goal_to_go"] = F.goal_to_go
    ep = F.ep.fillna(F.ep[train_mask].median())   # 1 dropback (qb_epa also missing) has no ep
    X["ep"] = ep
    X["ep2"] = ep ** 2
    for q in (1, 2, 3, 4, 5):
        X[f"qtr{q}"] = (F.qtr == q).astype(float)
    X["half_sec"] = F.half_seconds_remaining / 1800
    X["game_sec"] = F.game_seconds_remaining / 3600
    sd = F.score_differential.clip(-28, 28)
    late = (F.game_seconds_remaining < 900).astype(float)
    X["sd"] = sd
    X["sd_late"] = sd * late
    X["abs_sd"] = sd.abs()
    X["late"] = late
    X["to_off"] = F.posteam_timeouts_remaining
    X["to_def"] = F.defteam_timeouts_remaining
    for c in ["home", "spread_pos", "total_line", "implied_pts", "indoor", "grass", "post", "week", "div_game"]:
        X[c] = F[c]
    out_na_t = (F.indoor == 0) & F.temp.isna()
    out_na_w = (F.indoor == 0) & F.wind.isna()
    med_t = F.temp[train_mask & (F.indoor == 0).values].median()
    med_w = F.wind[train_mask & (F.indoor == 0).values].median()
    X["temp"] = np.where(F.indoor == 1, 70.0, F.temp.fillna(med_t))
    X["wind"] = np.where(F.indoor == 1, 0.0, F.wind.fillna(med_w))
    X["temp_na"] = out_na_t.astype(float)
    X["wind_na"] = out_na_w.astype(float)
    for c in FORM:
        X[c] = F[c]
    assert not X.isna().any().any()
    return X.values


# ---------------- cross-fitting engine
def crossfit(make_model, cols=None, linear=False, label=""):
    pred = np.full(len(y), np.nan)
    for s in SEASONS:
        tr = elig & (season != s)
        te = season == s
        # V2 (ii): no excluded game and no held-out-season row in training
        assert not excluded[tr].any() and not (season[tr] == s).any()
        assert not set(db.game_id.values[tr]) & excl
        if linear:
            Xall = lin_design(feat, tr)
            Xtr, Xte = Xall[tr], Xall[te]
        else:
            Xtr, Xte = feat.loc[tr, cols].values, feat.loc[te, cols].values
        mdl = make_model().fit(Xtr, y[tr])
        assert np.isnan(pred[te]).all()            # V2 (iii): one prediction per row, from its own season's model
        pred[te] = mdl.predict(Xte)
    assert not np.isnan(pred).any()
    return pred


def metrics(pred, name, **kw):
    e = elig
    ybar = y[e].mean()
    sse = np.sum((y[e] - pred[e]) ** 2)
    sst = np.sum((y[e] - ybar) ** 2)
    pf = e & post_frame
    ybf = y[pf].mean()
    # game level: eligible frame QB-games, post-window means
    g = pd.DataFrame({"g": qbgame[pf], "y": y[pf], "p": pred[pf]}).groupby("g").mean()
    gr2 = 1 - np.sum((g.y - g.p) ** 2) / np.sum((g.y - g.y.mean()) ** 2)
    slope = np.polyfit(pred[e], y[e], 1)[0]
    slope_pf = np.polyfit(pred[pf], y[pf], 1)[0]
    r = dict(model=name, mse=sse / e.sum(), rmse=np.sqrt(sse / e.sum()), r2=1 - sse / sst,
             r2_frame_post=1 - np.sum((y[pf] - pred[pf]) ** 2) / np.sum((y[pf] - ybf) ** 2),
             rmse_frame_post=np.sqrt(np.mean((y[pf] - pred[pf]) ** 2)), r2_game_post=gr2,
             sd_game_post_raw=g.y.std(), sd_game_post_resid=(g.y - g.p).std(),
             calib_slope=slope, calib_slope_frame_post=slope_pf, n=int(e.sum()), n_frame_post=int(pf.sum()),
             n_games_frame=len(g))
    r.update(kw)
    print(f"  {name:38s} OOF MSE {r['mse']:.5f}  RMSE {r['rmse']:.4f}  R2 {r['r2']:+.5f} | frame post-window R2 "
          f"{r['r2_frame_post']:+.5f} | game-level R2 {gr2:+.4f} | calib slope {slope:.3f} / {slope_pf:.3f}", flush=True)
    return r


print(f"eligible dropbacks: {int(elig.sum())} of {len(y)} (excluded game_ids: {len(excl)}; "
      f"{int(excluded.sum())} dropbacks); eligible frame post-window dropbacks: {int((elig & post_frame).sum())}")
print("Leave-one-season-out (15 folds). All metrics are out-of-fold, on eligible dropbacks only.\n")
FIT, P = [], {}

print("Reference models")
pc =np.full(len(y), np.nan)
for s in SEASONS:
    tr = elig & (season != s)
    assert not excluded[tr].any()
    pc[season == s] = y[tr].mean()
P["const"] = pc
FIT.append(metrics(pc, "R0 constant (training-fold mean)"))
P["ep_only"] = crossfit(lambda: make_pipeline(SimpleImputer(), LinearRegression()), cols=["ep"])
FIT.append(metrics(P["ep_only"], "R1 OLS on nflverse ep"))
P["lin_simple"] = crossfit(lambda: make_pipeline(SimpleImputer(), LinearRegression()), cols=SIMPLE)
FIT.append(metrics(P["lin_simple"], "R3 OLS QB prior form + opponent"))

print("\nRidge grid (all features)")
ridge = {}
for a in (1.0, 100.0, 10000.0):
    pr = crossfit(lambda a=a: make_pipeline(StandardScaler(), Ridge(alpha=a)), linear=True)
    ridge[a] = pr
    FIT.append(metrics(pr, f"Ridge alpha={a:g}", family="ridge", alpha=a))
print(f"  [{time.time() - T0:.0f}s]")

print("\nGBM grid (all features)")
gbm = {}
for leaf in (7, 31):
    for msl in (200, 2000):
        for it in (100, 300, 600):
            cfg = dict(max_leaf_nodes=leaf, min_samples_leaf=msl, max_iter=it)
            pr = crossfit(lambda cfg=cfg: HistGradientBoostingRegressor(
                learning_rate=0.05, l2_regularization=1.0, early_stopping=False, random_state=0, **cfg), cols=ALL)
            gbm[(leaf, msl, it)] = pr
            FIT.append(metrics(pr, f"GBM leaf={leaf} msl={msl} iter={it}", family="gbm", **cfg))
    print(f"  [{time.time() - T0:.0f}s]")

fit = pd.DataFrame(FIT)
rg = fit[fit.family == "ridge"].sort_values("mse").iloc[0]
gb = fit[fit.family == "gbm"].sort_values("mse").iloc[0]
a_star = float(rg.alpha)
g_star = (int(gb.max_leaf_nodes), int(gb.min_samples_leaf), int(gb.max_iter))
P["ridge_star"], P["gbm_star"] = ridge[a_star], gbm[g_star]
primary = "gbm_star" if gb.mse < rg.mse else "ridge_star"
P["primary"] = P[primary]
P["secondary_S3"] = P["ridge_star" if primary == "gbm_star" else "gbm_star"]
print(f"\nSELECTION (pooled OOF MSE, eligible dropbacks): Ridge* alpha={a_star:g} MSE {rg.mse:.6f}; "
      f"GBM* leaf={g_star[0]} msl={g_star[1]} iter={g_star[2]} MSE {gb.mse:.6f}")
print(f"  -> PRIMARY baseline = {primary} (GBM* MSE lower than Ridge* by {rg.mse - gb.mse:.6f}, "
      f"{100 * (rg.mse - gb.mse) / rg.mse:.3f}% of Ridge* MSE)")

gcfg = dict(learning_rate=0.05, l2_regularization=1.0, early_stopping=False, random_state=0,
            max_leaf_nodes=g_star[0], min_samples_leaf=g_star[1], max_iter=g_star[2])
print("\nReference models using the GBM* settings")
P["ctx_only"] = crossfit(lambda: HistGradientBoostingRegressor(**gcfg), cols=CTX)
FIT.append(metrics(P["ctx_only"], "R2 GBM* settings, CTX only (EP context)"))
P["pregame"] = crossfit(lambda: HistGradientBoostingRegressor(**gcfg), cols=GAME + FORM)
FIT.append(metrics(P["pregame"], "R6 GBM* settings, GAME+FORM (pre-game)"))
FIT.append(metrics(P["ridge_star"], "R4 Ridge* (all features)", family="selected"))
FIT.append(metrics(P["gbm_star"], "R5 GBM* (all features)", family="selected"))
fit = pd.DataFrame(FIT)
fit.to_csv(os.path.join(mc.OUT, "03_model_fit.csv"), index=False)

# ---------------- V3 / V4 / V5 for the primary
fp_ = fit[fit.model == ("R5 GBM* (all features)" if primary == "gbm_star" else "R4 Ridge* (all features)")].iloc[0]
fc = fit[fit.model == "R0 constant (training-fold mean)"].iloc[0]
v3 = fp_.r2 > 0 and fp_.r2 > fc.r2
v4 = 0.8 <= fp_.calib_slope <= 1.2
v4b = 0.6 <= fp_.calib_slope_frame_post <= 1.4
print(f"\nV3 predictive value: primary OOF R2 {fp_.r2:+.5f} vs constant {fc.r2:+.5f} -> {'PASS' if v3 else 'FAIL'}")
print(f"V4 calibration slope (eligible dropbacks) {fp_.calib_slope:.3f} -> {'PASS' if v4 else 'FAIL'}; "
      f"eligible frame post-window dropbacks {fp_.calib_slope_frame_post:.3f} -> {'PASS' if v4b else 'FAIL'} (band 0.6-1.4)")
res = y - P["primary"]
bys = pd.Series(res[elig]).groupby(season[elig]).mean()
v5 = (bys.abs() <= 0.05).all()
print("V5 mean OOF residual by season (eligible dropbacks): " + ", ".join(f"{s}: {v:+.3f}" for s, v in bys.items()))
print(f"   max |season mean| = {bys.abs().max():.3f} -> {'no flag' if v5 else 'FLAG'} (threshold 0.05)")
print("V2 (i)-(iii) asserted inside every fold: PASS")

pred = pd.DataFrame({"game_id": db.game_id.values, "play_id": db.play_id.values, "season": season})
for k in ["const", "ep_only", "lin_simple", "ctx_only", "pregame", "ridge_star", "gbm_star", "primary", "secondary_S3"]:
    pred["pred_" + k] = P[k]
season_mean_resid = {int(s): float(v) for s, v in bys.items()}
pred["season_resid_mean"] = pd.Series(season).map(season_mean_resid).values
mc.assert_dev(pred)
pred.to_parquet(os.path.join(mc.OUT, "preds.parquet"), index=False)
mc.save_json(dict(primary=primary, ridge_alpha=a_star, gbm_cfg=dict(zip(["max_leaf_nodes", "min_samples_leaf",
                                                                           "max_iter"], g_star)),
                  V3=bool(v3), V4=bool(v4), V4_frame=bool(v4b), V5_noflag=bool(v5),
                  season_resid_mean=season_mean_resid), "03_selection.json")
print(f"\nwrote preds.parquet, 03_model_fit.csv, 03_selection.json [{time.time() - T0:.0f}s]")
