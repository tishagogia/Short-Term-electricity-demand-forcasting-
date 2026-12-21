import numpy as np, pandas as pd
import sys; sys.path.append("src")
from common import save_predictions
STEP = pd.Timedelta(minutes=15)
w = pd.read_csv("models/lstm/test_predictions_full.csv", parse_dates=["forecast_start"])
d = pd.read_csv("data/processed/india_demand_weather_15min.csv",
                parse_dates=["timestamp"]).set_index("timestamp")["NLDC_DEMAND"]

# check: actual_t+1 must equal demand AT forecast_start
assert np.allclose(w["actual_t+1"].values[:50], d.reindex(w.forecast_start[:50]).values, atol=0.05), "offset assumption wrong"

rows = [pd.DataFrame({"origin_time": w.forecast_start - STEP,
                      "target_time": w.forecast_start + STEP * (h - 1),
                      "horizon": h,
                      "actual": w[f"actual_t+{h}"],
                      "predicted": w[f"predicted_t+{h}"],
                      "model": "lstm"}) for h in range(1, 49)]
save_predictions(pd.concat(rows, ignore_index=True), "lstm")
print("saved", sum(len(r) for r in rows), "rows")