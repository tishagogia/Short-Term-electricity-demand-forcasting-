"""Presentation-ready evaluation: XGBoost vs LSTM vs Transformer (+ naive baselines).

Run from repo root:  python src/evaluate_presentation.py
Reads  results/predictions_<model>_test.csv   (shared format from common.save_predictions)
Writes results/presentation/*.png and *.csv

All models AND baselines are scored on the exact same (origin_time, horizon) pairs.
"""
import sys
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.append("src")
RES = Path("results"); OUT = RES / "presentation"; OUT.mkdir(parents=True, exist_ok=True)
MIN_VALID = 100_000
STEP = pd.Timedelta(minutes=15)

# file/model-column name -> label shown on slides
MODELS = {"xgboost_24h": "XGBoost", "lstm_v6": "LSTM", "transformer_v6": "Transformer"}
FALLBACK = {}      # no silent fallback to older (pre-fix) prediction files: a missing model is skipped, not substituted
COLORS = {"XGBoost": "#1f5fbf", "LSTM": "#e07b00", "Transformer": "#2a9d5c",
          "Naive: same time yesterday": "#8a8a8a", "Naive: last value (persistence)": "#bdbdbd"}
YDAY, PERS = "Naive: same time yesterday", "Naive: last value (persistence)"

# ---- MASE scale (seasonal-naive, train only) -------------------------------------------
try:
    from common import load_clean, compute_mase_scale, DEMAND
    SCALE = compute_mase_scale(load_clean()[DEMAND])
except Exception:
    pooled_old = RES / "model_comparison_pooled.csv"
    if pooled_old.exists():                                   # recover scale = MAE / MASE
        p = pd.read_csv(pooled_old, index_col=0).iloc[0]
        SCALE = float(p["MAE"] / p["MASE"])
    else:
        raise SystemExit("Need common.py + data, or results/model_comparison_pooled.csv, for the MASE scale")
print(f"MASE scale = {SCALE:,.1f}")


def metrics(y, p):
    y, p = np.asarray(y, float), np.asarray(p, float)
    mae = np.mean(np.abs(y - p))
    return {"MAE (MW)": mae, "RMSE (MW)": np.sqrt(np.mean((y - p) ** 2)),
            "MAPE (%)": np.mean(np.abs((y - p) / y)) * 100,
            "R2": 1 - np.sum((y - p) ** 2) / np.sum((y - y.mean()) ** 2),
            "MASE": mae / SCALE}


# ---- load + align ------------------------------------------------------------------------
raw = {}
for key, label in MODELS.items():
    f = RES / f"predictions_{key}_test.csv"
    if not f.exists() and key in FALLBACK:
        f = RES / f"predictions_{FALLBACK[key]}_test.csv"
    if f.exists():
        raw[label] = pd.read_csv(f, parse_dates=["origin_time", "target_time"])
    else:
        print(f"[skip] {f} not found")
assert raw, "no prediction files found"

ref = next(iter(raw.values()))
act = ref[ref.horizon == 1].set_index("target_time").actual          # demand by timestamp
base = ref[["origin_time", "target_time", "horizon", "actual"]].copy()
base[YDAY] = base.target_time.sub(pd.Timedelta(hours=24)).map(act)
base[PERS] = base.origin_time.map(act)
base = base[(base.actual >= MIN_VALID)].dropna(subset=[YDAY, PERS])

keys = ["origin_time", "horizon"]
common = base[keys]
for d in raw.values():
    common = common.merge(d[keys], on=keys)
print(f"common (origin, horizon) pairs: {len(common):,}")

frames = {}
for label, d in raw.items():
    frames[label] = common.merge(d, on=keys).sort_values(["horizon", "origin_time"]).reset_index(drop=True)
b = common.merge(base, on=keys).sort_values(["horizon", "origin_time"]).reset_index(drop=True)
for label, d in frames.items():
    assert np.allclose(d.actual, b.actual, atol=0.5), f"{label}: actuals not aligned"
frames[YDAY] = b.assign(predicted=b[YDAY]); frames[PERS] = b.assign(predicted=b[PERS])
order = [m for m in MODELS.values() if m in frames] + [YDAY, PERS]

# ---- tables ------------------------------------------------------------------------------
pooled = pd.DataFrame({m: metrics(frames[m].actual, frames[m].predicted) for m in order}).T
pooled.to_csv(OUT / "metrics_pooled.csv")
by_h = pd.concat([pd.DataFrame([{"model": m, "horizon": h, "hours": h / 4, **metrics(g.actual, g.predicted)}
                                for h, g in frames[m].groupby("horizon")]) for m in order])
by_h.to_csv(OUT / "metrics_by_horizon.csv", index=False)

bands = {"0-1 h (1-4 steps)": (1, 4), "1-4 h (5-16)": (5, 16), "4-12 h (17-48)": (17, 48)}
rows = []
for name, (lo, hi) in bands.items():
    for m in order:
        g = frames[m][frames[m].horizon.between(lo, hi)]
        rows.append({"band": name, "model": m, **metrics(g.actual, g.predicted)})
by_band = pd.DataFrame(rows); by_band.to_csv(OUT / "metrics_by_horizon_band.csv", index=False)
print(pooled.round(3).to_string())

# ---- style -------------------------------------------------------------------------------
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": .25, "figure.dpi": 100})
col = lambda m: COLORS[m]

# 1) headline table (image) ------------------------------------------------------------
fig, ax = plt.subplots(figsize=(11, 0.9 + 0.55 * len(order))); ax.axis("off")
cols = ["MAE (MW)", "RMSE (MW)", "MAPE (%)", "R2", "MASE"]
cells = [[f"{pooled.loc[m, 'MAE (MW)']:,.0f}", f"{pooled.loc[m, 'RMSE (MW)']:,.0f}",
          f"{pooled.loc[m, 'MAPE (%)']:.2f}", f"{pooled.loc[m, 'R2']:.3f}", f"{pooled.loc[m, 'MASE']:.2f}"] for m in order]
t = ax.table(cellText=cells, rowLabels=order, colLabels=cols, loc="center", cellLoc="center")
t.auto_set_font_size(False); t.set_fontsize(12); t.scale(1, 1.8)
models_only = [m for m in order if m in MODELS.values()]
for j, c in enumerate(cols):                                   # highlight best model per metric
    vals = pooled.loc[models_only, c]; best = vals.idxmax() if c == "R2" else vals.idxmin()
    cell = t[order.index(best) + 1, j]; cell.set_facecolor("#d9f0e0"); cell.set_text_props(weight="bold")
for j in range(len(cols)): t[0, j].set_facecolor("#e8eef9"); t[0, j].set_text_props(weight="bold")
for i, m in enumerate(order):
    if m.startswith("Naive"):
        for j in range(-1, len(cols)): t[i + 1, j].set_text_props(color="#666666", style="italic")
ax.set_title("Test-set performance, all horizons pooled (15 min - 12 h, Aug-Sep 2022)\n"
             "lower is better except R2 | MASE < 1 = beats seasonal-naive", fontsize=12, pad=8)
fig.tight_layout(); fig.savefig(OUT / "1_metrics_table.png", dpi=170, bbox_inches="tight"); plt.close(fig)

# 2) metric bars -----------------------------------------------------------------------
fig, axes = plt.subplots(1, 4, figsize=(15, 3.8))
for ax, (c, ttl) in zip(axes, [("MAE (MW)", "MAE (MW)  lower=better"), ("MAPE (%)", "MAPE (%)  lower=better"),
                               ("R2", "R2  higher=better"), ("MASE", "MASE  lower=better")]):
    v = pooled.loc[models_only, c]
    bars = ax.bar(models_only, v, color=[col(m) for m in models_only], width=.6)
    ax.bar_label(bars, fmt="%.0f" if c.startswith("MAE") else "%.2f", padding=2)
    if c == "MASE": ax.axhline(1, color="k", ls="--", lw=1); ax.text(len(models_only) - .5, 1.02, "naive = 1", ha="right", fontsize=9)
    ax.set_title(ttl, fontsize=11); ax.grid(axis="x", visible=False); ax.set_ylim(0, v.max() * 1.18)
fig.tight_layout(); fig.savefig(OUT / "2_metric_bars.png", dpi=170); plt.close(fig)

# 3) error vs horizon ------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(10, 4.8))
for m in order:
    g = by_h[by_h.model == m]
    ax.plot(g.hours, g["MAE (MW)"], label=m, color=col(m), lw=2.4 if m in MODELS.values() else 1.5,
            ls="-" if m in MODELS.values() else "--")
ax.set(xlabel="Forecast horizon (hours ahead)", ylabel="MAE (MW)", title="Error vs forecast horizon (same test pairs for every line)")
ax.legend(frameon=False, fontsize=10); fig.tight_layout(); fig.savefig(OUT / "3_error_vs_horizon.png", dpi=170); plt.close(fig)

# 4) actual vs predicted (one week, two horizons) --------------------------------------
fig, axes = plt.subplots(2, 1, figsize=(12, 7), sharex=True)
for ax, h in zip(axes, (4, 48)):
    sl = {m: frames[m][frames[m].horizon == h].set_index("target_time").loc["2022-09-15":"2022-09-21"] for m in models_only}
    a = next(iter(sl.values()))
    ax.plot(a.index, a.actual, color="k", lw=2, label="Actual")
    for m in models_only: ax.plot(sl[m].index, sl[m].predicted, color=col(m), lw=1.4, label=m)
    ax.set(ylabel="Demand (MW)", title=f"{h * 15 // 60} h ahead  (15-21 Sep 2022)")
axes[0].legend(ncol=4, frameon=False, loc="upper center", bbox_to_anchor=(.5, 1.28))
fig.tight_layout(); fig.savefig(OUT / "4_actual_vs_predicted.png", dpi=170); plt.close(fig)

# 5) skill vs naive: % MAE reduction vs same-time-yesterday, by horizon band -----------
fig, ax = plt.subplots(figsize=(9, 4.4))
bb = by_band.pivot(index="band", columns="model", values="MAE (MW)").loc[list(bands)]
w = .25
for i, m in enumerate(models_only):
    skill = (1 - bb[m] / bb[YDAY]) * 100
    bars = ax.bar(np.arange(len(bb)) + (i - 1) * w, skill, w, color=col(m), label=m)
    ax.bar_label(bars, fmt="%.0f%%", padding=2, fontsize=9)
ax.axhline(0, color="k", lw=.8); ax.set_xticks(range(len(bb))); ax.set_xticklabels(bb.index)
ax.set(ylabel="MAE reduction vs 'same time yesterday' (%)", title="How much better than the naive baseline? (higher = better)")
ax.legend(frameon=False); fig.tight_layout(); fig.savefig(OUT / "5_skill_vs_naive.png", dpi=170); plt.close(fig)
print("saved to", OUT)