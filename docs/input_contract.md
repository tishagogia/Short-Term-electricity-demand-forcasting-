# Input / output contract (all models)

**Task:** predict NLDC_DEMAND for steps 1..48 (15 min each) from an origin time t.

**Data:** data/processed/india_demand_weather_15min_clean.csv (made by `python src/clean_demand.py`).
Demand < 100,000 = sensor dropout -> NaN, flagged in `demand_is_dropout`. May 2022 is missing (known issue).

**Split (by TARGET timestamp):** train < 2022-07-01 <= val < 2022-08-01 <= test.
Val is for tuning / early stopping only; final fit is train-only (no refit on val). Scalers fit on train only.

**Allowed inputs at origin t:** demand and observed weather up to and including t; calendar features of any time.
**Not allowed:** future demand or future weather.

**Predictions:** results/predictions_<model>_test.csv with columns
origin_time, target_time, horizon, actual, predicted, model; target_time = origin_time + horizon*15 min.
Always write them with `common.save_predictions`.

**Evaluation:** `python src/evaluate_models.py` uses the same (origin_time, horizon) pairs for every model and one MASE scale
(seasonal-naive lag 96, train only).