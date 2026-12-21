"""Comparison graphs for the slides. Run from the repo root:
    python make_comparison_plots.py                         # XGBoost vs LSTM (default)
    python make_comparison_plots.py xgboost_24h lstm_v3 transformer   # choose models
Uses only (origin_time, horizon) pairs that ALL chosen models share, and the shared MASE scale.
Outputs: results/plots/compare_*.png"""
import sys
sys.path.append("src")
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from common import load_clean, compute_mase_scale, DEMAND, metrics

MODELS = sys.argv[1:] or ["xgboost_24h", "lstm_v3"]
NAMES = {"xgboost_24h": "XGBoost", "lstm_v3": "LSTM", "transformer": "Transformer"}
COL = {"xgboost_24h": "#1B3A34", "lstm_v3": "#D9763F", "transformer": "#4F6FB5"}
SCALE = compute_mase_scale(load_clean()[DEMAND]); OUT = "results/plots/"
KEYS = ["origin_time", "horizon"]

dfs = {m: pd.read_csv(f"results/predictions_{m}_test.csv", parse_dates=["origin_time", "target_time"]) for m in MODELS}
common = dfs[MODELS[0]][KEYS]
for m in MODELS[1:]: common = common.merge(dfs[m][KEYS], on=KEYS)
dfs = {m: d.merge(common, on=KEYS).sort_values(KEYS).reset_index(drop=True) for m, d in dfs.items()}
print("models:", MODELS, "| common pairs:", f"{len(common):,}")
lab = lambda m: NAMES.get(m, m)
clean = lambda ax: [ax.spines[s].set_visible(False) for s in ("top", "right")]

# 1. MAE and MAPE vs horizon
fig, axs = plt.subplots(1, 2, figsize=(10, 3.8))
for m, d in dfs.items():
    e = (d.actual - d.predicted).abs()
    axs[0].plot(e.groupby(d.horizon).mean().index * 0.25, e.groupby(d.horizon).mean().values / 1000, color=COL[m], lw=2, label=lab(m))
    ape = e / d.actual * 100
    axs[1].plot(ape.groupby(d.horizon).mean().index * 0.25, ape.groupby(d.horizon).mean().values, color=COL[m], lw=2, label=lab(m))
axs[0].set(xlabel="Forecast horizon (hours)", ylabel="MAE (GW)", title="Error vs horizon (MAE)")
axs[1].set(xlabel="Forecast horizon (hours)", ylabel="MAPE (%)", title="Error vs horizon (MAPE)"); axs[0].legend(frameon=False)
for a in axs: clean(a)
fig.tight_layout(); fig.savefig(OUT + "compare_error_vs_horizon.png", dpi=200); plt.close(fig)

# 2. actual vs predicted, one week of the test period, 3 h and 12 h ahead
for h in (12, 48):
    fig, ax = plt.subplots(figsize=(11, 4)); first = True
    for m, d in dfs.items():
        s = d[d.horizon == h].set_index("target_time").sort_index().loc["2022-09-15":"2022-09-21"]
        if first: ax.plot(s.index, s.actual / 1000, color="black", lw=2, label="actual"); first = False
        ax.plot(s.index, s.predicted / 1000, color=COL[m], lw=1.4, label=lab(m))
    ax.set(ylabel="Demand (GW)", title=f"Actual vs predicted, {h*15//60} h ahead (15-21 Sep 2022)"); ax.legend(frameon=False, ncol=4); clean(ax)
    fig.tight_layout(); fig.savefig(OUT + f"compare_actual_vs_pred_{h*15//60}h.png", dpi=200); plt.close(fig)

# 3. overall metrics bars (MAE, MAPE, MASE)
t = pd.DataFrame({m: metrics(d.actual, d.predicted, SCALE) for m, d in dfs.items()}).T; print(t.round(3))
fig, axs = plt.subplots(1, 3, figsize=(10, 3.4))
for ax, col, ttl in zip(axs, ["MAE", "MAPE_%", "MASE"], ["MAE (MW)", "MAPE (%)", "MASE"]):
    ax.bar([lab(m) for m in t.index], t[col], color=[COL[m] for m in t.index]); ax.set_title(ttl); clean(ax)
    for i, v in enumerate(t[col]): ax.text(i, v, f"{v:,.2f}" if col != "MAE" else f"{v:,.0f}", ha="center", va="bottom", fontsize=9)
axs[2].axhline(1, color="red", ls="--", lw=1); axs[2].text(-0.45, 1.02, "same time yesterday = 1", fontsize=7, color="red")
fig.tight_layout(); fig.savefig(OUT + "compare_overall_metrics.png", dpi=200); plt.close(fig)

# 4. error by hour of day (shows WHEN each model is wrong)
fig, ax = plt.subplots(figsize=(8, 3.6))
for m, d in dfs.items():
    e = (d.actual - d.predicted).abs().groupby(d.target_time.dt.hour).mean() / 1000
    ax.plot(e.index, e.values, color=COL[m], lw=2, label=lab(m))
ax.set(xlabel="Hour of day (target time)", ylabel="MAE (GW)", title="Error by time of day"); ax.legend(frameon=False); clean(ax)
fig.tight_layout(); fig.savefig(OUT + "compare_error_by_hour.png", dpi=200); plt.close(fig)
