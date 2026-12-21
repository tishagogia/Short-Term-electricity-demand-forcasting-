import numpy as np, pandas as pd
from common import MIN_VALID_DEMAND, DEMAND, DATA

df = pd.read_csv("data/processed/india_demand_weather_15min.csv", parse_dates=["timestamp"])
bad = df[DEMAND] < MIN_VALID_DEMAND
print(f"{bad.sum()} dropout rows -> NaN")
print(df.loc[bad, ["timestamp", DEMAND]].to_string(index=False))
df.loc[bad, DEMAND] = np.nan
df["demand_is_dropout"] = bad.astype(int)
df.to_csv(DATA, index=False)