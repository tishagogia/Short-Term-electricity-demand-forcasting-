"""
Shared feature contract for XGBoost, LSTM and Transformer (follows docs/input_contract.md).

All models see the same information:
  * demand history: last WINDOW steps (96 = 24 h) up to and including the forecast origin t
  * observed weather at t (not the history, not the future)
  * calendar of each history step (hour) and of each of the 48 TARGET times (hour, weekday, weekend, month)
  * the same samples: only origins whose full history AND all 48 targets exist (May 2022 gap drops out)
  * the same split, per (origin, horizon) PAIR by TARGET time: train < 1 Jul <= val < 1 Aug <= test
Scaling is NOT done here; fit scalers on train pairs only, in each model's code.

    from features import build_dataset, prediction_frame
"""
import numpy as np
import pandas as pd
from common import (load_clean, DEMAND, STEP_MIN, HORIZON, VAL_START, TEST_START)

WINDOW = 96
CITIES = {"delhi", "mumbai", "bengaluru", "kolkata", "guwahati"}
TRAIN, VAL, TEST = 0, 1, 2


def weather_cols(df):
    return [c for c in df.columns if c.split("_")[0] in CITIES]


def valid_origin_mask(df, window=WINDOW, horizon=HORIZON):
    """True where the last `window` demand values (incl. t), the next `horizon` values and weather at t all exist."""
    ok = df[DEMAND].notna().astype(int)
    hist = ok.rolling(window).sum() == window
    fut = ok[::-1].rolling(horizon).sum()[::-1].shift(-1) == horizon
    wx = df[weather_cols(df)].notna().all(axis=1)
    return (hist & fut & wx).fillna(False)


def calendar(t):
    t = pd.DatetimeIndex(t); hr = (t.hour + t.minute / 60) / 24
    return np.stack([np.sin(2 * np.pi * hr), np.cos(2 * np.pi * hr), (t.dayofweek >= 5).astype(float),
                     t.dayofweek / 6.0], axis=-1)       # no month: train covers Jan-Jun only, so month is unseen at val/test


def build_dataset(window=WINDOW, horizon=HORIZON):
    df = load_clean(); W = weather_cols(df); d = df[DEMAND].values
    origins = np.where(valid_origin_mask(df, window, horizon).values)[0]
    idx, n = df.index, len(origins)
    offs = np.arange(-window + 1, 1)
    hist_pos = (origins[:, None] + offs)
    X_demand = d[hist_pos]                                                          # (N, window)
    hr = calendar(idx[hist_pos.ravel()])[:, :2].reshape(n, window, 2)               # hour sin/cos per history step
    X_seq = np.concatenate([X_demand[..., None], hr], axis=-1).astype(np.float32)   # demand, hour_sin, hour_cos
    X_wx = df[W].values[origins].astype(np.float32)                                 # weather at origin
    step = pd.Timedelta(minutes=STEP_MIN)
    tgt_time = idx.values[origins][:, None] + (step * np.arange(1, horizon + 1))    # (N, horizon) datetime64
    X_fut = calendar(pd.DatetimeIndex(tgt_time.ravel())).reshape(n, horizon, -1).astype(np.float32)
    y = d[origins[:, None] + np.arange(1, horizon + 1)].astype(np.float32)
    tgt_split = np.where(tgt_time < np.datetime64(VAL_START), TRAIN,
                 np.where(tgt_time < np.datetime64(TEST_START), VAL, TEST)).astype(np.int8)
    return dict(X_seq=X_seq, X_weather=X_wx, X_future_cal=X_fut, y=y, origin_time=idx.values[origins],
                tgt_time=tgt_time, tgt_split=tgt_split, weather_cols=W)


def prediction_frame(ds, y_pred, mask):
    """Long-format frame (origin_time, target_time, horizon, actual, predicted) for the pairs selected by `mask` (N,48)."""
    i, h = np.where(mask)
    return pd.DataFrame({"origin_time": pd.to_datetime(ds["origin_time"][i]), "target_time": pd.to_datetime(ds["tgt_time"][i, h]),
                         "horizon": h + 1, "actual": ds["y"][i, h], "predicted": y_pred[i, h]})


if __name__ == "__main__":
    ds = build_dataset()
    for k in ["X_seq", "X_weather", "X_future_cal", "y", "tgt_split"]: print(f"{k:13s}{ds[k].shape}")
    print("pairs  train/val/test:", [int((ds["tgt_split"] == s).sum()) for s in (TRAIN, VAL, TEST)])
    assert not np.isnan(ds["X_seq"]).any() and not np.isnan(ds["y"]).any() and not np.isnan(ds["X_weather"]).any()