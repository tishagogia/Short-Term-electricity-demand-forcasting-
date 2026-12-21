"""
Phase 5 - XGBoost baseline: direct multi-step forecasting, 1..48 steps (15 min each = 12 h).

Run from the repo root:   python src/models/xgboost_model.py
Quick smoke test:         python src/models/xgboost_model.py --quick

One XGBoost model per horizon h. Sample = (forecast origin t, horizon h);
target = demand at t+h. Every feature is known at time t (no leakage).
Split is assigned by TARGET timestamp: train < Jul 1 <= val < Aug 1 <= test.
Hyperparameters are tuned on validation only; test is touched once at the end.
"""
import argparse, json, time
from pathlib import Path

import sys
sys.path.append("src")
import joblib
from common import load_clean, save_predictions, compute_mase_scale
import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

# ----------------------------------------------------------------- config
DATA = Path("data/processed/india_demand_weather_15min.csv")
MODEL_DIR = Path("models/xgboost")  # overridden when --window is used
RESULTS_DIR = Path("results")
STEP_MIN, HORIZON = 15, 48                 # 48 x 15 min = 12 h
VAL_START, TEST_START = "2022-07-01", "2022-08-01"
TUNE_HORIZONS = [1, 4, 12, 24, 48]         # subset used for the random search
N_SEARCH = 12
REFIT_ON_TRAIN_VAL = False                 # input_contract.md: final fit is train-only (no refit on val)
MIN_VALID_DEMAND = 100_000                 # values below are sensor dropouts (e.g. 3 Jul 2022 = 0)
SEED = 42
OK = None          # shared valid-origin mask (set when --window is used)
WINDOW = None      # set by --window N: only use history from the last N steps (96 = 24 h)
TAG = "xgboost"

DEMAND = "NLDC_DEMAND"
LAGS = [0, 1, 2, 3, 4, 8, 12, 24, 48, 96, 192, 672]   # in steps: 0 = demand at origin, 96 = 1 day, 672 = 1 week
ROLL = [4, 16, 96]


# ----------------------------------------------------------------- data
def load():
    return load_clean()          # clean file from src/clean_demand.py, on a complete 15-min grid


def build_origin_features(df):
    """Features known at the forecast origin t."""
    d = df[DEMAND]
    X = pd.DataFrame(index=df.index)
    for k in [k for k in LAGS if WINDOW is None or k < WINDOW]:
        X[f"lag_{k}"] = d.shift(k)
    for w in [w for w in ROLL if WINDOW is None or w <= WINDOW]:
        X[f"roll_mean_{w}"] = d.shift(0).rolling(w, min_periods=w).mean()
    X["roll_std_16"] = d.rolling(16, min_periods=16).std()
    X["diff_1"] = d - d.shift(1)
    if WINDOW is None or WINDOW > 96:
        X["diff_96"] = d - d.shift(96)
    wcols = [c for c in df.columns if c.split("_")[0] in
             {"delhi", "mumbai", "bengaluru", "kolkata", "guwahati"}]
    for c in wcols:                         # observed weather at origin (no future weather used)
        X[c] = df[c]
    X["origin_hour"] = X.index.hour + X.index.minute / 60
    return X


def add_target_calendar(X, h):
    """Calendar features of the TARGET time (always known in advance)."""
    tt = X.index + pd.Timedelta(minutes=STEP_MIN * h)
    out = X.copy()
    out["tgt_hour"] = tt.hour + tt.minute / 60
    out["tgt_dow"] = tt.dayofweek
    out["tgt_weekend"] = (tt.dayofweek >= 5).astype(int)
    out["horizon"] = h
    return out, tt


def make_xy(Xo, y_all, h):
    X, tt = add_target_calendar(Xo, h)
    if WINDOW is not None and WINDOW >= 96:        # demand 24 h before the target time = lag (96-h), inside the window
        X["yday_same_time"] = y_all.shift(96 - h)
        X["yday_minus_now"] = X["lag_0"] - X["yday_same_time"]
    y = y_all.shift(-h)
    m = y.notna().values & X["lag_0"].notna().values      # need a real target and a real current value
    if OK is not None:                                     # same samples as the neural models (src/features.py)
        m &= OK.reindex(X.index).fillna(False).values
    split = np.where(tt < VAL_START, "train", np.where(tt < TEST_START, "val", "test"))
    return X[m], y[m], tt[m], split[m]


# ----------------------------------------------------------------- metrics
def metrics(y, p, mase_scale):
    y, p = np.asarray(y), np.asarray(p)
    return {"MAE": mean_absolute_error(y, p),
            "RMSE": float(np.sqrt(mean_squared_error(y, p))),
            "MAPE_%": float(np.mean(np.abs((y - p) / y)) * 100),
            "R2": r2_score(y, p),
            "MASE": float(np.mean(np.abs(y - p)) / mase_scale)}


# ----------------------------------------------------------------- main
def main(quick=False):
    t0 = time.time()
    MODEL_DIR.mkdir(parents=True, exist_ok=True); (RESULTS_DIR / "plots").mkdir(parents=True, exist_ok=True)
    global OK
    df = load()
    if WINDOW:
        sys.path.append("src"); from features import valid_origin_mask
        OK = valid_origin_mask(df, WINDOW)
        print(f"Shared-sample rule: {int(OK.sum()):,} valid origins")
    Xo, y_all = build_origin_features(df), df[DEMAND]
    horizons = [1, 12, 48] if quick else list(range(1, HORIZON + 1))
    tune_h = [1, 12] if quick else TUNE_HORIZONS
    n_search = 3 if quick else N_SEARCH

    # MASE scale: seasonal-naive (same time yesterday, 96 steps) MAE on TRAIN only
    mase_scale = compute_mase_scale(y_all)
    print(f"MASE scale (seasonal-naive, train) = {mase_scale:,.1f}")

    # ---------- 1. random search on validation (subset of horizons)
    rng = np.random.RandomState(SEED)
    space = lambda: dict(max_depth=int(rng.choice([3, 4, 5, 6, 8])),
                         learning_rate=float(rng.choice([0.03, 0.05, 0.08, 0.1])),
                         subsample=float(rng.choice([0.7, 0.8, 0.9, 1.0])),
                         colsample_bytree=float(rng.choice([0.5, 0.7, 0.9, 1.0])),
                         min_child_weight=int(rng.choice([1, 5, 10, 20])),
                         reg_lambda=float(rng.choice([1, 5, 10, 30])))
    cache = {h: make_xy(Xo, y_all, h) for h in sorted(set(horizons) | set(tune_h))}
    best, best_score = None, np.inf
    print(f"\nRandom search: {n_search} configs x horizons {tune_h} (validation RMSE)")
    for i in range(n_search):
        p = space(); scores, iters = [], []
        for h in tune_h:
            X, y, _, sp = cache[h]
            m = xgb.XGBRegressor(n_estimators=2000, early_stopping_rounds=50, tree_method="hist",
                                 n_jobs=-1, random_state=SEED, **p)
            m.fit(X[sp == "train"], y[sp == "train"], eval_set=[(X[sp == "val"], y[sp == "val"])], verbose=False)
            scores.append(m.best_score); iters.append(m.best_iteration + 1)   # best_score = val RMSE
        s = float(np.mean(scores))
        print(f"  [{i+1}/{n_search}] val RMSE={s:,.0f}  {p}")
        if s < best_score:
            best, best_score, best_n = p, s, int(np.median(iters))
    print(f"\nBest params: {best} | n_estimators ~ {best_n} | val RMSE {best_score:,.0f}")

    # ---------- 2. train one model per horizon, validate, then predict test
    rows_val, rows_test, per_h = [], [], []
    for h in horizons:
        X, y, tt, sp = cache[h]
        Xtr, ytr = X[sp == "train"], y[sp == "train"]
        Xva, yva = X[sp == "val"], y[sp == "val"]
        Xte, yte = X[sp == "test"], y[sp == "test"]
        m = xgb.XGBRegressor(n_estimators=2000, early_stopping_rounds=50, tree_method="hist",
                             n_jobs=-1, random_state=SEED, **best)
        m.fit(Xtr, ytr, eval_set=[(Xva, yva)], verbose=False)
        pva = m.predict(Xva)
        n_final = max(50, int((m.best_iteration + 1) * 1.15))
        if REFIT_ON_TRAIN_VAL:      # more recent (monsoon) data helps for the Aug-Sep test period
            final = xgb.XGBRegressor(n_estimators=n_final, tree_method="hist", n_jobs=-1,
                                     random_state=SEED, **best)
            final.fit(pd.concat([Xtr, Xva]), pd.concat([ytr, yva]), verbose=False)
        else:
            final = m
        pte = final.predict(Xte)
        joblib.dump(final, MODEL_DIR / f"xgb_h{h:02d}.joblib")
        mv, mt = metrics(yva, pva, mase_scale), metrics(yte, pte, mase_scale)
        per_h.append({"horizon": h, "minutes_ahead": h * STEP_MIN,
                      **{f"val_{k}": v for k, v in mv.items()}, **{f"test_{k}": v for k, v in mt.items()}})
        rows_test.append(pd.DataFrame({"origin_time": Xte.index, "target_time": tt[sp == "test"],
                                       "horizon": h, "actual": yte.values, "predicted": pte,
                                       "model": TAG}))
        print(f"h={h:2d} ({h*STEP_MIN:3d} min) | val MAPE {mv['MAPE_%']:.2f}% | test MAPE {mt['MAPE_%']:.2f}% "
              f"MAE {mt['MAE']:,.0f} | trees {n_final}")

    # ---------- 3. save artefacts
    pred = pd.concat(rows_test, ignore_index=True)
    save_predictions(pred, TAG)                                              # team format (src/common.py)
    ph = pd.DataFrame(per_h); ph.to_csv(RESULTS_DIR / f"{TAG}_metrics_by_horizon.csv", index=False)
    overall = metrics(pred.actual, pred.predicted, mase_scale)
    json.dump({"best_params": best, "n_estimators_search": best_n, "mase_scale": mase_scale,
               "features": list(cache[horizons[0]][0].columns), "horizons": horizons,
               "test_overall_all_horizons": overall, "refit_on_train_val": REFIT_ON_TRAIN_VAL},
              open(MODEL_DIR / "config.json", "w"), indent=2)
    print("\nTEST (all horizons pooled):", {k: round(v, 3) for k, v in overall.items()})

    # ---------- 4. plots
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.plot(ph["minutes_ahead"] / 60, ph["test_MAPE_%"], marker="o", label="test")
    ax.plot(ph["minutes_ahead"] / 60, ph["val_MAPE_%"], marker="s", label="validation")
    ax.set(xlabel="Forecast horizon (hours)", ylabel="MAPE (%)", title="XGBoost error vs horizon"); ax.legend()
    fig.tight_layout(); fig.savefig(RESULTS_DIR / "plots" / f"{TAG}_error_vs_horizon.png", dpi=150); plt.close(fig)
    for h in [h for h in (1, 12, 48) if h in horizons]:
        s = pred[pred.horizon == h].set_index("target_time").loc["2022-09-15":"2022-09-21"]
        fig, ax = plt.subplots(figsize=(11, 4))
        ax.plot(s.index, s.actual, label="actual"); ax.plot(s.index, s.predicted, label="XGBoost")
        ax.set(title=f"Actual vs predicted, horizon {h*STEP_MIN} min (15-21 Sep 2022)", ylabel="MW"); ax.legend()
        fig.tight_layout(); fig.savefig(RESULTS_DIR / "plots" / f"{TAG}_actual_vs_pred_h{h:02d}.png", dpi=150); plt.close(fig)
    print(f"Done in {time.time()-t0:.0f}s. Outputs: {MODEL_DIR}/, {RESULTS_DIR}/")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--quick", action="store_true")
    ap.add_argument("--window", type=int, default=None, help="history window in steps, e.g. 96 = 24 h")
    a = ap.parse_args()
    if a.window:
        WINDOW = a.window; TAG = f"xgboost_{a.window * STEP_MIN // 60}h"; MODEL_DIR = Path(f"models/{TAG}")
    main(a.quick)