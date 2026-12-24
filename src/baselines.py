"""Naive reference forecasts, built only from demand observed at or before the forecast origin.

Every function takes the cleaned 15-min demand series `s` (complete grid, dropouts = NaN, from
common.load_clean) and arrays of origin/target timestamps, and returns one forecast per pair.

  same_time_yesterday   demand at target - 24 h                                   (no parameters)
  persistence           demand at the origin                                      (no parameters)
  yesterday_plus_offset demand at target - 24 h + (demand now - demand 24 h ago)  (no parameters)
  blend                 a_h * persistence + (1 - a_h) * same_time_yesterday       (a_h fitted on VALIDATION only)

All inputs are known at the origin: target - 24 h <= origin because the horizon is at most 12 h.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from common import HORIZON, STEP_MIN, VAL_START, TEST_START

DAY = pd.Timedelta(hours=24)
STEP = pd.Timedelta(minutes=STEP_MIN)
BLEND_GRID = np.round(np.linspace(0, 1, 101), 2)


def _at(s, t):
    return s.reindex(pd.DatetimeIndex(t)).to_numpy(dtype=float)


def same_time_yesterday(s, origin, target):
    return _at(s, pd.DatetimeIndex(target) - DAY)


def persistence(s, origin, target):
    return _at(s, origin)


def yesterday_plus_offset(s, origin, target):
    origin = pd.DatetimeIndex(origin)
    return same_time_yesterday(s, origin, target) + (_at(s, origin) - _at(s, origin - DAY))


def fit_blend_weights(s, horizon=HORIZON):
    """Per-horizon weight a_h on persistence, chosen by MAE over pairs whose TARGET is in validation.

    Only validation targets (VAL_START <= target < TEST_START) are scored; the inputs of those pairs
    (origin and target - 24 h) are earlier still, so no test-period value is ever read.
    """
    val_targets = s.index[(s.index >= VAL_START) & (s.index < TEST_START)]
    weights, val_mae = {}, {}
    for h in range(1, horizon + 1):
        target = val_targets
        origin = target - h * STEP
        y, p, yd = _at(s, target), persistence(s, origin, target), same_time_yesterday(s, origin, target)
        ok = ~np.isnan(y + p + yd)
        assert (origin[ok] < pd.Timestamp(TEST_START)).all()
        maes = [np.mean(np.abs(y[ok] - (a * p[ok] + (1 - a) * yd[ok]))) for a in BLEND_GRID]
        best = int(np.argmin(maes))
        weights[h], val_mae[h] = float(BLEND_GRID[best]), float(maes[best])
    return weights, val_mae


def blend(s, origin, target, horizon, weights):
    a = pd.Series(np.asarray(horizon)).map(weights).to_numpy(dtype=float)
    return a * persistence(s, origin, target) + (1 - a) * same_time_yesterday(s, origin, target)


def save_blend_weights(weights, val_mae, path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    json.dump({"fitted_on": f"pairs with target in [{VAL_START}, {TEST_START}) (validation only)",
               "grid": "0.00..1.00 step 0.01, minimising validation MAE",
               "weight_on_persistence": {str(h): w for h, w in weights.items()},
               "validation_MAE": {str(h): round(m, 1) for h, m in val_mae.items()}},
              open(path, "w"), indent=2)
