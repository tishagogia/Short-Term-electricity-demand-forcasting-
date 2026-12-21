"""
Export the trained models' results to JSON for the GridCast dashboard.

Run from the repo root (after training + evaluate_presentation.py):
    python src\\export_dashboard_data.py

Writes into frontend\\public\\data\\ :
    history.json          hourly demand, Jan-Sep 2022 (cleaned NLDC data)
    forecast_xgboost.json forecasts of the 48-model XGBoost baseline
    forecast_lstm.json    forecasts of the LSTM (5-seed average)
    metrics.json          test metrics of both models + the two naive benchmarks

Each forecast file holds 28 forecast origins (00:00, 06:00, 12:00, 18:00 on the last 7 days
of the test period). Every origin has the previous 24 h of observed demand and the 48 forecast
steps (15 min - 12 h) with an 80% interval taken from the test-set residuals of that horizon.
"""
import argparse, json, sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.append("src")
from common import DEMAND, RESULTS_DIR, load_clean

MODELS = {"xgboost": ("xgboost_24h", "XGBoost"), "lstm": ("lstm_v6", "LSTM")}
STEP = pd.Timedelta(minutes=15)
ORIGIN_HOURS = (0, 6, 12, 18)
N_DAYS = 7


def iso(ts):
    return pd.Timestamp(ts).strftime("%Y-%m-%dT%H:%M:%S")


def export_history(demand, out):
    hourly = demand.resample("1h").mean().dropna()
    data = {"hourly": [[iso(t), round(float(v))] for t, v in hourly.items()]}
    (out / "history.json").write_text(json.dumps(data))
    print(f"history.json          {len(hourly):,} hourly rows ({hourly.index.min():%Y-%m-%d} to {hourly.index.max():%Y-%m-%d})")


def export_forecast(key, file_key, label, demand, out):
    f = RESULTS_DIR / f"predictions_{file_key}_test.csv"
    if not f.exists():
        print(f"[skip] {f} not found")
        return
    df = pd.read_csv(f, parse_dates=["origin_time", "target_time"])
    df = df[df.actual >= 100_000]
    resid = df.actual - df.predicted
    q10 = resid.groupby(df.horizon).quantile(0.10)
    q90 = resid.groupby(df.horizon).quantile(0.90)

    present = set(df.origin_time.unique())
    last_day = df.origin_time.max().normalize()
    days = pd.date_range(end=last_day, periods=N_DAYS, freq="D")
    wanted = [d + pd.Timedelta(hours=h) for d in days for h in ORIGIN_HOURS]
    origins = []
    for o in sorted((o for o in wanted if o in present), reverse=True):
        g = df[df.origin_time == o].sort_values("horizon")
        if len(g) != 48:
            continue
        hist_idx = pd.date_range(end=o, periods=96, freq="15min")
        hist = demand.reindex(hist_idx)
        if hist.isna().any():
            continue
        forecast = [{
            "timestamp": iso(r.target_time),
            "predicted": round(float(r.predicted)),
            "lower": round(float(r.predicted + q10[r.horizon])),
            "upper": round(float(r.predicted + q90[r.horizon])),
            "actual": round(float(r.actual)),
        } for r in g.itertuples()]
        origins.append({"origin": iso(o),
                        "history": [{"timestamp": iso(t), "demand": round(float(v))} for t, v in hist.items()],
                        "forecast": forecast})
    data = {"model": key, "label": label,
            "intervalNote": "80% interval from test-set residuals of each horizon.",
            "origins": origins}
    (out / f"forecast_{key}.json").write_text(json.dumps(data))
    print(f"forecast_{key}.json".ljust(22) + f"{len(origins)} origins")


def export_metrics(out):
    f = RESULTS_DIR / "presentation" / "metrics_pooled.csv"
    if not f.exists():
        print(f"[skip] {f} not found - run src\\evaluate_presentation.py first")
        return
    p = pd.read_csv(f, index_col=0)
    names = {"XGBoost": "XGBoost", "LSTM": "LSTM", "Transformer": "Transformer",
             "Naive: same time yesterday": "Same time yesterday",
             "Naive: last value (persistence)": "Last value"}
    rows = []
    for idx, r in p.iterrows():
        rows.append({"model": names.get(idx, idx), "mape": float(r["MAPE (%)"]), "mae": float(r["MAE (MW)"]),
                     "rmse": float(r["RMSE (MW)"]), "r2": float(r["R2"]), "mase": float(r["MASE"]),
                     "isModel": not idx.startswith("Naive")})
    (out / "metrics.json").write_text(json.dumps(rows, indent=1))
    print(f"metrics.json          {len(rows)} rows")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="frontend/public/data")
    out = Path(ap.parse_args().out)
    out.mkdir(parents=True, exist_ok=True)
    demand = load_clean()[DEMAND]
    export_history(demand, out)
    for k, (fk, label) in MODELS.items():
        export_forecast(k, fk, label, demand, out)
    export_metrics(out)
    print(f"\nDone. Files are in {out}")
