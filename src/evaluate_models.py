"""Shared evaluation: every model on the SAME (origin_time, horizon) pairs, one MASE scale."""
import glob
from functools import reduce
import numpy as np, pandas as pd
from common import MIN_VALID_DEMAND, DEMAND, load_clean, compute_mase_scale, metrics

SCALE = compute_mase_scale(load_clean()[DEMAND])
KEYS = ["origin_time", "horizon"]

# one shared MASE scale: seasonal-naive (lag 96) MAE on train, dropouts masked


dfs = {}
for f in sorted(glob.glob("results/predictions_*_test.csv")):
    x = pd.read_csv(f, parse_dates=["origin_time", "target_time"])
    x = x[x.actual >= MIN_VALID_DEMAND]
    dfs[x.model.iloc[0]] = x

common = reduce(lambda a, b: a.merge(b, on=KEYS), [x[KEYS] for x in dfs.values()])
aligned = {m: x.merge(common, on=KEYS).sort_values(["horizon", "origin_time"]).reset_index(drop=True)
           for m, x in dfs.items()}
ref = next(iter(aligned.values()))
for m, x in aligned.items():
    assert np.allclose(x.actual, ref.actual, atol=0.5), f"{m}: actuals differ from reference"
print(f"models: {list(aligned)} | common pairs: {len(common):,} | MASE scale: {SCALE:,.1f}")

from common import MIN_VALID_DEMAND, DEMAND, load_clean, compute_mase_scale, metrics
SCALE = compute_mase_scale(load_clean()[DEMAND])

pooled = pd.DataFrame({m: metrics(x.actual, x.predicted, SCALE) for m, x in aligned.items()}).T
by_h = pd.concat([pd.DataFrame([{"model": m, "horizon": h, **metrics(g.actual, g.predicted, SCALE)}
                                for h, g in x.groupby("horizon")]) for m, x in aligned.items()])
pooled.to_csv("results/model_comparison_pooled.csv")
by_h.to_csv("results/model_comparison_by_horizon.csv", index=False)
print(pooled.round(3))

import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
fig, ax = plt.subplots(figsize=(8, 4))
for m, g in by_h.groupby("model"):
    ax.plot(g.horizon * 0.25, g["MAPE_%"], label=m)
ax.set(xlabel="Forecast horizon (hours)", ylabel="MAPE (%)", title="Model comparison (common test pairs)")
ax.legend(); fig.tight_layout(); fig.savefig("results/plots/model_comparison_mape.png", dpi=150)