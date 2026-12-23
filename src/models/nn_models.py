r"""
LSTM and Transformer under the shared contract (docs/input_contract.md, src/features.py).  v7

Run from the repo root:
    python src\models\nn_models.py --arch transformer --window 192 --seeds 3   # predictions_transformer_v7_48h_test.csv
    python src\models\nn_models.py --arch lstm --window 192 --seeds 3          # predictions_lstm_v7_48h_test.csv
    add --quick for a 2-epoch smoke test.  --window 96 = 24 h, 192 = 48 h (XGBoost's best on validation).

v7 changes vs v6:
  A. --window N (history length). "Yesterday" is now taken from the right place in a longer window.
  B. First-hour fix: the last 8 steps (raw level-free values) plus short rolling means (4, 16, 96 steps) go
     straight into the output head, so the latest 2 h are not only seen through the encoder.
  C. Smaller encoders and more dropout (Transformer d=32, ff=64, dropout 0.2; LSTM 48/24, dropout 0.3).

Same inputs/samples/split as XGBoost (24 h demand window, weather at origin, calendar of every target time).
Changes vs v3/v4 (all aimed at the weak first hours and the Jan-Jun -> Aug-Sep shift):
  1. Learned per-horizon blend baseline:  base_h = a_h * (demand now) + (1 - a_h) * (same time yesterday),
     a_h = sigmoid(w_h), initialised to favour "now" at short horizons. The network predicts a correction to it.
  2. Rescaled inputs: demand relative to the window mean, demand relative to the last value, first difference
     (so 15-minute changes are visible numbers, not tiny fractions of the global spread).
  3. Seasonal shift: every window is normalised by ITS OWN mean (level removed), targets likewise; the level is added back.
  4. Seed averaging: --seeds N trains N models and averages their test forecasts (reduces run-to-run variance).
Loss/early stopping use only (origin, horizon) pairs whose TARGET is in train / val; test is used once.
"""
import argparse, json, sys, time
from pathlib import Path
sys.path.append("src")
import numpy as np, pandas as pd
import keras
from keras import layers, ops
from common import save_predictions, metrics, compute_mase_scale, load_clean, DEMAND, HORIZON
from features import build_dataset, prediction_frame, TRAIN, VAL, TEST

SEED, BATCH, MAX_EPOCHS, PATIENCE = 42, 128, 60, 8
N_CH = 5          # rel-to-window-mean, rel-to-last, first diff, hour sin, hour cos


# ------------------------------------------------------------------ layers
class AddPositions(layers.Layer):                  # learned position embedding added to a (batch, L, d) tensor
    def build(self, shape):
        self.p = self.add_weight(shape=(shape[1], shape[2]), initializer="glorot_uniform", name="pos")
    def call(self, x): return x + self.p
    def compute_output_shape(self, shape): return shape


class HorizonEmbed(layers.Layer):                  # learned embedding per forecast step, concatenated to (batch, 48, c)
    def __init__(self, dim=8, **kw): super().__init__(**kw); self.dim = dim
    def build(self, shape): self.w = self.add_weight(shape=(shape[1], self.dim), initializer="glorot_uniform", name="hemb")
    def call(self, x): return ops.concatenate([x, ops.broadcast_to(self.w[None], (ops.shape(x)[0],) + tuple(self.w.shape))], axis=-1)
    def compute_output_shape(self, shape): return (shape[0], shape[1], shape[2] + self.dim)


def _blend_init(shape, dtype=None):                # sigmoid(+2)=0.88 weight on "now" at h=1 ... sigmoid(-2)=0.12 at h=48
    return ops.convert_to_tensor(np.linspace(2.0, -2.0, shape[0]), dtype=dtype or "float32")


class BlendBase(layers.Layer):                     # learned per-horizon mix of "now" and "same time yesterday"
    def build(self, shapes): self.w = self.add_weight(shape=(HORIZON,), initializer=_blend_init, name="blend")
    def call(self, inputs):
        last, yday = inputs                        # (batch, 1), (batch, 48)
        a = ops.sigmoid(self.w)[None, :]
        return a * last + (1.0 - a) * yday
    def compute_output_shape(self, shapes): return shapes[1]


# ------------------------------------------------------------------ model
def encoder_lstm(x):
    x = layers.LSTM(48, return_sequences=True)(x); x = layers.Dropout(0.3)(x)
    x = layers.LSTM(24)(x); return layers.Dropout(0.3)(x)


def encoder_transformer(x, d=32, heads=4, ff=64, blocks=2, drop=0.2):
    x = AddPositions()(layers.Dense(d)(x))
    for _ in range(blocks):
        a = layers.MultiHeadAttention(heads, d // heads, dropout=drop)(x, x)
        x = layers.LayerNormalization()(x + layers.Dropout(drop)(a))
        f = layers.Dense(d)(layers.Dense(ff, activation="gelu")(x))
        x = layers.LayerNormalization()(x + layers.Dropout(drop)(f))
    return layers.Concatenate()([layers.GlobalAveragePooling1D()(x), x[:, -1, :]])


def build_model(arch, window, n_wx, n_cal):
    seq = keras.Input((window, N_CH), name="seq")
    wx = keras.Input((n_wx,), name="weather")                # weather at origin
    cal = keras.Input((HORIZON, n_cal), name="future_cal")   # calendar of each target time
    enc = encoder_lstm(seq) if arch == "lstm" else encoder_transformer(seq)
    # v7: direct path for the most recent steps (first-hour accuracy) + short rolling means
    recent = layers.Flatten()(layers.Lambda(lambda t: t[:, -8:, :3], output_shape=(8, 3))(seq))
    roll = layers.Lambda(lambda t: ops.stack([ops.mean(t[:, -4:, 0], 1), ops.mean(t[:, -16:, 0], 1),
                                              ops.mean(t[:, -96:, 0], 1)], -1), output_shape=(3,))(seq)
    near = layers.Dense(32, activation="relu")(layers.Concatenate()([recent, roll]))
    ctx = layers.Dense(64, activation="relu")(layers.Concatenate()([enc, near, layers.Dense(16, activation="relu")(wx)]))
    ctx = layers.RepeatVector(HORIZON)(ctx)
    off = window - 96                              # target t+h minus 96 steps sits at index (window-96)+h-1
    yday = layers.Lambda(lambda t: t[:, off:off + HORIZON, 0], output_shape=(HORIZON,))(seq)  # demand 24 h before each target
    last = layers.Lambda(lambda t: t[:, -1:, 0], output_shape=(1,))(seq)                 # demand NOW, (batch, 1)
    base = BlendBase()([last, yday])                                                     # (batch, 48)
    gap = layers.Lambda(lambda t: ops.expand_dims(t[0] - t[1], -1), output_shape=(HORIZON, 1))([last, yday])
    yday3 = layers.Lambda(lambda t: ops.expand_dims(t, -1), output_shape=(HORIZON, 1))(yday)
    z = HorizonEmbed()(layers.Concatenate()([ctx, cal, gap, yday3]))
    z = layers.Dense(64, activation="relu")(z)
    z = layers.Dense(32, activation="relu")(z)
    delta = layers.Dense(1)(z)[..., 0]                                                   # (batch, 48) correction
    return keras.Model([seq, wx, cal], base + delta)


def masked_mae(y_true, y_pred):                    # y_true[...,0] = target, y_true[...,1] = 1 for pairs of this split
    m = y_true[..., 1]
    return ops.sum(ops.abs(y_true[..., 0] - y_pred) * m) / (ops.sum(m) + 1e-6)


# ------------------------------------------------------------------ main
def main(arch, quick, n_seeds, window_len):
    t0 = time.time(); name = f"{arch}_v7_{window_len * 15 // 60}h"
    out_dir = Path("models") / name; out_dir.mkdir(parents=True, exist_ok=True)
    ds = build_dataset(window=window_len); sp = ds["tgt_split"]
    N, window = ds["X_seq"].shape[:2]
    raw = ds["X_seq"][..., 0].astype(np.float64)                          # (N, window) demand in MW
    wm = raw.mean(1)                                                      # per-window mean (level)
    tr_win = (sp == TRAIN).any(1)
    sd = float(ds["y"][sp == TRAIN].std())                                # global spread, TRAIN targets only
    diff = np.diff(raw, axis=1, prepend=raw[:, :1])
    dsd = float(diff[tr_win].std()) + 1e-6
    hr = ds["X_seq"][..., 1:3]
    Xs = np.concatenate([((raw - wm[:, None]) / sd)[..., None],           # 1. relative to window mean
                         ((raw - raw[:, -1:]) / sd)[..., None],           # 2. relative to last value
                         (diff / dsd)[..., None], hr], -1).astype(np.float32)   # 3. first difference, hour sin/cos
    wmu, wsd = ds["X_weather"][tr_win].mean(0), ds["X_weather"][tr_win].std(0) + 1e-6
    Xw = (ds["X_weather"] - wmu) / wsd
    Y = ((ds["y"] - wm[:, None]) / sd).astype(np.float32)                 # targets relative to window mean
    def pack(s):                                    # windows that contain at least one pair of split s
        w = (sp == s).any(1)
        if quick and s == TRAIN: w = w & (np.arange(N) % 8 == 0)
        yy = np.stack([Y[w], (sp[w] == s).astype(np.float32)], -1)
        return w, [Xs[w], Xw[w], ds["X_future_cal"][w]], yy
    w_tr, X_tr, y_tr = pack(TRAIN); w_va, X_va, y_va = pack(VAL); w_te, X_te, _ = pack(TEST)
    print(f"{arch}: train windows {w_tr.sum():,} | val {w_va.sum():,} | test {w_te.sum():,} | seeds {n_seeds}")

    scale = compute_mase_scale(load_clean()[DEMAND])
    sub = {k: (v[w_te] if hasattr(v, "__len__") and len(v) == N else v) for k, v in ds.items()}
    wm_te = wm[w_te][:, None]
    preds, rows = [], []
    for i in range(n_seeds):
        keras.utils.set_random_seed(SEED + i)
        model = build_model(arch, window, Xw.shape[1], ds["X_future_cal"].shape[2])
        model.compile(optimizer=keras.optimizers.Adam(1e-3), loss=masked_mae)
        cb = [keras.callbacks.EarlyStopping(patience=PATIENCE, restore_best_weights=True),
              keras.callbacks.ReduceLROnPlateau(factor=0.5, patience=3, min_lr=1e-5)]
        hist = model.fit(X_tr, y_tr, validation_data=(X_va, y_va), epochs=2 if quick else MAX_EPOCHS,
                         batch_size=BATCH, shuffle=True, callbacks=cb, verbose=2)
        pd.DataFrame(hist.history).to_csv(out_dir / f"history_seed{i}.csv", index=False)
        try: model.save(out_dir / f"model_seed{i}.keras")
        except Exception as e: print("model.save skipped:", e)
        p = model.predict(X_te, batch_size=512, verbose=0) * sd + wm_te
        preds.append(p)
        fr = prediction_frame(sub, p, sub["tgt_split"] == TEST)
        m = metrics(fr.actual, fr.predicted, scale)
        rows.append({"seed": i, "epochs": len(hist.history["loss"]), "best_val_loss": float(min(hist.history["val_loss"])),
                     **{k: round(v, 3) for k, v in m.items()}})
        print(f"seed {i}: test MAE {m['MAE']:.0f} MASE {m['MASE']:.3f} (epochs {rows[-1]['epochs']})")
        if i == 0:
            import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
            fig, ax = plt.subplots(figsize=(6, 3.5)); ax.plot(hist.history["loss"], label="train"); ax.plot(hist.history["val_loss"], label="validation")
            ax.set(xlabel="epoch", ylabel="masked MAE (scaled)", title=f"{name} training curve (seed 0)"); ax.legend()
            Path("results/plots").mkdir(parents=True, exist_ok=True); fig.tight_layout(); fig.savefig(f"results/plots/{name}_loss.png", dpi=150)

    ens = np.mean(preds, axis=0)                                           # seed average (same architecture, same data)
    frame = prediction_frame(sub, ens, sub["tgt_split"] == TEST)
    save_predictions(frame, name)
    m = metrics(frame.actual, frame.predicted, scale)
    print(f"TEST pooled, {n_seeds}-seed average:", {k: round(v, 3) for k, v in m.items()})
    pd.DataFrame(rows).to_csv(out_dir / "per_seed_test_metrics.csv", index=False)
    json.dump({"arch": arch, "seeds": n_seeds, "window": window_len, "sd": sd, "dsd": dsd, "ensemble_test": m}, open(out_dir / "config.json", "w"), indent=2)
    print(f"Done in {time.time()-t0:.0f}s")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--arch", choices=["lstm", "transformer"], required=True)
    ap.add_argument("--quick", action="store_true"); ap.add_argument("--seeds", type=int, default=1)
    ap.add_argument("--window", type=int, default=192)
    a = ap.parse_args(); main(a.arch, a.quick, a.seeds, a.window)