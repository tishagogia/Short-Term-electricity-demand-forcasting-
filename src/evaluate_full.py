"""Full test-set evaluation: models + naive baselines on identical pairs, with day-block bootstrap intervals.

Run from the repo root:   python src/evaluate_full.py
Optional:                 python src/evaluate_full.py --models xgboost_48h transformer_v7_48h lstm_v7_48h

Reads  results/predictions_<model>_test.csv  (never modified)
Writes results/evaluation/   (new folder; the older results/model_comparison_*.csv are left untouched)

Rules enforced here
  * Every model and baseline is scored on the SAME (origin_time, horizon) pairs, with identical target
    timestamps and identical actuals (asserted).
  * Only test-period targets are scored (asserted). The only fitted baseline (blend) is fitted on
    validation targets in baselines.fit_blend_weights; nothing here is tuned on test.
  * Uncertainty: errors of nearby forecasts are strongly correlated, so intervals resample whole target
    DAYS (block bootstrap), not individual pairs.
"""
import argparse, json, sys
from itertools import combinations
from pathlib import Path

sys.path.append("src")
import numpy as np
import pandas as pd

import baselines as bl
from common import DEMAND, MIN_VALID_DEMAND, STEP_MIN, TEST_START, compute_mase_scale, load_clean

RES = Path("results"); OUT = RES / "evaluation"
HOLIDAYS = Path("data/calendar/india_holidays_2022.csv")
DEFAULT_MODELS = ["xgboost_48h", "transformer_v7_48h", "lstm_v7_48h"]
LABELS = {"xgboost_48h": "XGBoost (48 h)", "transformer_v7_48h": "Transformer v7", "lstm_v7_48h": "LSTM v7",
          "yesterday_plus_offset": "Naive: yesterday + current offset",
          "blend": "Naive: blend (weights fitted on val)",
          "same_time_yesterday": "Naive: same time yesterday",
          "persistence": "Naive: last value"}
BASELINES = ["yesterday_plus_offset", "blend", "same_time_yesterday", "persistence"]
BANDS = {"0-1 h (h1-4)": (1, 4), "1-4 h (h5-16)": (5, 16), "4-12 h (h17-48)": (17, 48)}
N_BOOT, SEED = 5000, 0
KEYS = ["origin_time", "horizon"]


def metrics(y, p, scale):
    e = y - p
    mae = float(np.mean(np.abs(e)))
    return {"n_pairs": int(len(y)), "MAE": mae, "RMSE": float(np.sqrt(np.mean(e ** 2))),
            "MAPE_%": float(np.mean(np.abs(e / y)) * 100), "MASE": mae / scale}


def load_aligned(models, s):
    frames = {}
    for m in models:
        f = RES / f"predictions_{m}_test.csv"
        x = pd.read_csv(f, parse_dates=["origin_time", "target_time"])
        assert x.model.nunique() == 1, f"{f}: more than one model name inside"
        frames[m] = x
        print(f"  {f.name:42s} {len(x):>8,} rows")
    common = None
    for m, x in frames.items():
        k = x[KEYS + ["target_time", "actual"]].rename(columns={"target_time": f"tt_{m}", "actual": f"y_{m}"})
        common = k if common is None else common.merge(k, on=KEYS, how="inner")
    tt = [f"tt_{m}" for m in models]; ys = [f"y_{m}" for m in models]
    for c in tt[1:]: assert (common[c] == common[tt[0]]).all(), "target timestamps differ between models"
    for c in ys[1:]: assert np.allclose(common[c], common[ys[0]], atol=0.5), "actuals differ between models"
    out = common[KEYS].copy(); out["target_time"] = common[tt[0]]; out["actual"] = common[ys[0]]
    assert (out.target_time == out.origin_time + out.horizon * pd.Timedelta(minutes=STEP_MIN)).all()
    assert (out.target_time >= pd.Timestamp(TEST_START)).all(), "non-test targets found in prediction files"
    obs = s.reindex(out.target_time).to_numpy()
    ok = ~np.isnan(obs)
    assert np.allclose(out.actual.to_numpy()[ok], obs[ok], atol=0.5), "file actuals != cleaned demand series"
    for m, x in frames.items():
        out[m] = out[KEYS].merge(x[KEYS + ["predicted"]], on=KEYS, how="left")["predicted"].to_numpy()
    return out


def day_type(target_time):
    hol = set(pd.to_datetime(pd.read_csv(HOLIDAYS).date).dt.date)
    d = target_time.dt.date
    prev = (target_time - pd.Timedelta(days=1)).dt.date
    return np.where(d.isin(hol), "holiday", np.where(prev.isin(hol), "day after holiday", "normal"))


def bootstrap(df, methods):
    """Per-method MAE intervals and paired MAE differences, resampling whole target days."""
    day = df.target_time.dt.floor("D")
    sums = pd.DataFrame({m: (df.actual - df[m]).abs() for m in methods}).groupby(day.values).sum()
    n = df.groupby(day.values).size().reindex(sums.index).to_numpy()
    S = sums.to_numpy(); rng = np.random.default_rng(SEED)
    idx = rng.integers(0, len(n), (N_BOOT, len(n)))
    boot_mae = S[idx].sum(1) / n[idx].sum(1)[:, None]                       # (B, methods)
    point = S.sum(0) / n.sum()
    ci = pd.DataFrame({"method": methods, "MAE": point,
                       "MAE_CI95_low": np.percentile(boot_mae, 2.5, 0),
                       "MAE_CI95_high": np.percentile(boot_mae, 97.5, 0)})
    rows = []
    for i, j in combinations(range(len(methods)), 2):
        d = boot_mae[:, i] - boot_mae[:, j]
        rows.append({"A": methods[i], "B": methods[j], "MAE_A": point[i], "MAE_B": point[j],
                     "diff_A_minus_B": point[i] - point[j],
                     "diff_CI95_low": np.percentile(d, 2.5), "diff_CI95_high": np.percentile(d, 97.5),
                     "pct_change_vs_B": (point[i] / point[j] - 1) * 100,
                     "share_resamples_A_not_better": float((d >= 0).mean()),
                     "days_A_better": int((S[:, i] / n < S[:, j] / n).sum()), "n_days": len(n)})
    return ci, pd.DataFrame(rows)


def main(models):
    OUT.mkdir(parents=True, exist_ok=True)
    s = load_clean()[DEMAND]
    scale = compute_mase_scale(s)
    print(f"MASE scale (seasonal-naive lag 96, train only): {scale:,.1f}\nLoading predictions:")
    df = load_aligned(models, s)
    n0 = len(df); df = df[df.actual >= MIN_VALID_DEMAND]
    print(f"common model pairs: {n0:,}  (after dropout filter: {len(df):,})")

    weights, val_mae = bl.fit_blend_weights(s)
    bl.save_blend_weights(weights, val_mae, OUT / "blend_weights.json")
    o, t = df.origin_time, df.target_time
    df["same_time_yesterday"] = bl.same_time_yesterday(s, o, t)
    df["persistence"] = bl.persistence(s, o, t)
    df["yesterday_plus_offset"] = bl.yesterday_plus_offset(s, o, t)
    df["blend"] = bl.blend(s, o, t, df.horizon, weights)
    n1 = len(df); df = df.dropna(subset=BASELINES + models).reset_index(drop=True)
    print(f"pairs where every baseline is defined: {len(df):,}  (dropped {n1 - len(df):,})")
    print(f"test targets: {df.target_time.min()} -> {df.target_time.max()} | origins {df.origin_time.nunique():,}")

    methods = models + BASELINES
    df["day_type"] = day_type(df.target_time)
    df["band"] = pd.cut(df.horizon, [0, 4, 16, 48], labels=list(BANDS))
    df["month"] = df.target_time.dt.strftime("%Y-%m")

    def table(by):
        rows = []
        for key, g in (df.groupby(by, observed=True) if by else [("all", df)]):
            for m in methods:
                rows.append({**({by: key} if by else {}), "method": m, "label": LABELS.get(m, m),
                             **metrics(g.actual.to_numpy(), g[m].to_numpy(), scale)})
        return pd.DataFrame(rows)

    pooled = table(None); pooled.to_csv(OUT / "metrics_pooled.csv", index=False)
    table("horizon").to_csv(OUT / "metrics_by_horizon.csv", index=False)
    bands = table("band"); bands.to_csv(OUT / "metrics_by_horizon_band.csv", index=False)
    dtype = table("day_type"); dtype.to_csv(OUT / "metrics_by_day_type.csv", index=False)
    table("month").to_csv(OUT / "metrics_by_month.csv", index=False)
    ci, paired = bootstrap(df, methods)
    pooled = pooled.merge(ci[["method", "MAE_CI95_low", "MAE_CI95_high"]], on="method")
    pooled.to_csv(OUT / "metrics_pooled.csv", index=False)
    paired.to_csv(OUT / "paired_bootstrap.csv", index=False)
    days = df.assign(d=df.target_time.dt.date).groupby(["d", "day_type"]).size().reset_index()
    json.dump({"models": models, "baselines": BASELINES, "n_pairs": len(df), "n_origins": int(df.origin_time.nunique()),
               "n_test_days": int(df.target_time.dt.floor("D").nunique()),
               "test_target_range": [str(df.target_time.min()), str(df.target_time.max())],
               "mase_scale": scale, "bootstrap": {"resamples": N_BOOT, "block": "target day", "seed": SEED},
               "day_type_days": days.day_type.value_counts().to_dict(), "holiday_file": str(HOLIDAYS)},
              open(OUT / "run_info.json", "w"), indent=2)

    pd.set_option("display.width", 160)
    show = lambda t, idx: t.pivot(index="label", columns=idx, values="MAE").reindex([LABELS.get(m, m) for m in methods]).round(0)
    print("\nPOOLED (test, identical pairs)")
    print(pooled.set_index("label")[["MAE", "MAE_CI95_low", "MAE_CI95_high", "RMSE", "MAPE_%", "MASE"]].round(3).to_string())
    print("\nMAE by horizon band"); print(show(bands, "band").to_string())
    print("\nMAE by day type"); print(show(dtype, "day_type").to_string())
    print("\nPaired day-block bootstrap (A - B MAE, 95% CI)")
    print(paired[["A", "B", "diff_A_minus_B", "diff_CI95_low", "diff_CI95_high", "pct_change_vs_B",
                  "share_resamples_A_not_better", "days_A_better", "n_days"]].round(3).to_string(index=False))
    print(f"\nWrote {OUT}/")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--models", nargs="+", default=DEFAULT_MODELS)
    main(ap.parse_args().models)
