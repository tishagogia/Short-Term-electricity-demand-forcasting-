"""Shared contract for all models (XGBoost, LSTM, Transformer)."""
from pathlib import Path
import numpy as np, pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

DATA = Path("data/processed/india_demand_weather_15min_clean.csv")
RESULTS_DIR = Path("results")
DEMAND = "NLDC_DEMAND"
STEP_MIN, HORIZON, SEASON = 15, 48, 96
VAL_START, TEST_START = "2022-07-01", "2022-08-01"
MIN_VALID_DEMAND = 100_000            # below this = sensor dropout


def load_clean():
    """Clean file on a complete 15-min grid (May 2022 stays NaN)."""
    df = pd.read_csv(DATA, parse_dates=["timestamp"]).set_index("timestamp").sort_index()
    return df.reindex(pd.date_range(df.index.min(), df.index.max(), freq=f"{STEP_MIN}min"))


def compute_mase_scale(y):
    tr = y[y.index < VAL_START]
    return float(np.nanmean(np.abs(tr - tr.shift(SEASON))))


def metrics(y, p, mase_scale):
    y, p = np.asarray(y), np.asarray(p)
    return {"MAE": mean_absolute_error(y, p),
            "RMSE": float(np.sqrt(mean_squared_error(y, p))),
            "MAPE_%": float(np.mean(np.abs((y - p) / y)) * 100),
            "R2": r2_score(y, p),
            "MASE": float(np.mean(np.abs(y - p)) / mase_scale)}


def save_predictions(df, model_name):
    out = df[["origin_time", "target_time", "horizon", "actual", "predicted"]].copy()
    out["model"] = model_name
    step = pd.Timedelta(minutes=STEP_MIN)
    assert (out.target_time == out.origin_time + out.horizon * step).all(), "target_time != origin_time + horizon*15min"
    assert out.horizon.between(1, HORIZON).all()
    RESULTS_DIR.mkdir(exist_ok=True)
    out.to_csv(RESULTS_DIR / f"predictions_{model_name}_test.csv", index=False)
    print(f"saved {len(out):,} rows -> predictions_{model_name}_test.csv")