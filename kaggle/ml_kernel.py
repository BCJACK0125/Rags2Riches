# Rags2Riches weekly ML kernel (runs on Kaggle, GPU T4; on CPU when the GPU queue does not move).
# Generated from kaggle/ml_kernel.py by `python -m rags2riches ml-push`; the
# placeholders __TICKERS__ and __AS_OF__ are filled in at push time.
#
# Outputs in /kaggle/working:
#   ml_scores.csv  ticker, lgbm_score (predicted 21d forward-return percentile),
#                  kronos_ret_5d (Kronos-small 5-day return forecast)
#   metrics.json   as_of, validation rank IC of each model, coverage, runtime

import json
import os
import subprocess
import sys
import time

T0 = time.time()
TICKERS = json.loads(r"""__TICKERS__""")
AS_OF = "__AS_OF__"
OUT = "/kaggle/working"


def sh(cmd):
    print("+", cmd, flush=True)
    subprocess.run(cmd, shell=True, check=True)


def log(msg):
    print(f"[{time.time() - T0:7.0f}s] {msg}", flush=True)


sh("pip install -q yfinance einops==0.8.1 safetensors 'huggingface_hub>=0.33'")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import yfinance as yf  # noqa: E402

metrics = {"as_of": AS_OF, "n_tickers": len(TICKERS)}

# ------------------------------------------------------------------ data
end = pd.Timestamp(AS_OF) + pd.Timedelta(days=1)
parts = []
for i in range(0, len(TICKERS), 100):
    chunk = TICKERS[i:i + 100]
    for attempt in range(3):
        try:
            d = yf.download(chunk, start=end - pd.Timedelta(days=1250), end=end, auto_adjust=True,
                            group_by="column", threads=True, progress=False)
            if not d.empty:
                parts.append(d[["Open", "High", "Low", "Close", "Volume"]])
                break
        except Exception as e:
            log(f"download retry {attempt}: {e}")
        time.sleep(10 * (attempt + 1))
wide = pd.concat(parts, axis=1)
wide.index = pd.to_datetime(wide.index).tz_localize(None)
O, H, L, C, V = (wide[f] for f in ["Open", "High", "Low", "Close", "Volume"])
C = C.loc[:, C.notna().sum() > 300]
O, H, L, V = (x[C.columns] for x in (O, H, L, V))
log(f"data: {C.shape[1]} tickers x {C.shape[0]} days, last {C.index[-1].date()}")
metrics["last_bar"] = str(C.index[-1].date())

# ------------------------------------------------------------------ LightGBM ranker
import lightgbm as lgb  # noqa: E402


def features():
    r = C.pct_change()
    delta = C.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    f = {
        "ret_5": C / C.shift(5) - 1, "ret_21": C / C.shift(21) - 1, "ret_63": C / C.shift(63) - 1,
        "ret_126": C / C.shift(126) - 1, "ret_252_21": C.shift(21) / C.shift(252) - 1,
        "vol_20": r.rolling(20).std(), "vol_60": r.rolling(60).std(),
        "sma50_gap": C / C.rolling(50).mean() - 1, "sma200_gap": C / C.rolling(200).mean() - 1,
        "rsi14": 100 - 100 / (1 + gain / loss.replace(0, np.nan)),
        "vol_ratio": V.rolling(5).mean() / V.rolling(60).mean(),
        "high_252_gap": C / C.rolling(252).max() - 1,
        "range_20": ((H - L) / C).rolling(20).mean(),
        "gap_overnight_20": (O / C.shift() - 1).rolling(20).mean(),
    }
    # Cross-sectional percentile so the model learns relative, not absolute, levels.
    return {k: v.rank(axis=1, pct=True) for k, v in f.items()}


F = features()
fwd = (C.shift(-21) / C - 1).rank(axis=1, pct=True)
dates = C.index[260::5]   # weekly samples after warm-up


def panel(ds, with_label=True):
    rows = []
    for d in ds:
        x = pd.DataFrame({k: v.loc[d] for k, v in F.items()})
        if with_label:
            x["y"] = fwd.loc[d]
        x["date"] = d
        rows.append(x)
    return pd.concat(rows).dropna(subset=list(F))


labelled = [d for d in dates if d <= C.index[-22]]
split = len(labelled) - 26   # last ~6 months held out for validation
params = dict(n_estimators=400, learning_rate=0.03, num_leaves=31, min_child_samples=200,
              subsample=0.8, subsample_freq=1, colsample_bytree=0.8, verbose=-1)
train, valid = panel(labelled[:split]).dropna(), panel(labelled[split:]).dropna()
model = lgb.LGBMRegressor(**params).fit(train[list(F)], train["y"])
valid["pred"] = model.predict(valid[list(F)])
ics = valid.groupby("date").apply(lambda g: g["pred"].corr(g["y"], method="spearman"))
metrics["lgbm_valid_ic_mean"] = round(float(ics.mean()), 4)
metrics["lgbm_valid_ic_t"] = round(float(ics.mean() / ics.std() * np.sqrt(len(ics) * 5 / 21)), 2)
log(f"LightGBM validation rank IC {ics.mean():.4f} over {len(ics)} weeks")

full = panel(labelled).dropna()
model = lgb.LGBMRegressor(**params).fit(full[list(F)], full["y"])
last = panel([C.index[-1]], with_label=False)
scores = pd.DataFrame({"lgbm_score": model.predict(last[list(F)])}, index=last.index)
scores["lgbm_score"] = scores["lgbm_score"].rank(pct=True)
metrics["lgbm_importance"] = dict(sorted(zip(F, model.feature_importances_.tolist()), key=lambda kv: -kv[1]))

# ------------------------------------------------------------------ Kronos
scores["kronos_ret_5d"] = np.nan
try:
    import torch
    if not os.path.exists("/tmp/Kronos"):
        sh("git clone -q --depth 1 https://github.com/shiyu-coder/Kronos /tmp/Kronos")
    sys.path.insert(0, "/tmp/Kronos")
    from model import Kronos, KronosPredictor, KronosTokenizer

    device = "cuda:0" if torch.cuda.is_available() else "cpu"
    metrics["kronos_device"] = device
    tok = KronosTokenizer.from_pretrained("NeoQuasar/Kronos-Tokenizer-base")
    km = Kronos.from_pretrained("NeoQuasar/Kronos-small")
    predictor = KronosPredictor(km, tok, device=device, max_context=512)
    LOOKBACK, PRED = 400, 5

    def forecast(end_pos):
        """5-day return forecast for every ticker using bars up to index end_pos (inclusive)."""
        dfs, xs, ys, names = [], [], [], []
        idx = C.index[:end_pos + 1]
        future = pd.bdate_range(idx[-1] + pd.Timedelta(days=1), periods=PRED)
        for t in C.columns:
            c = C[t].iloc[:end_pos + 1]
            if c.iloc[-LOOKBACK:].isna().any():
                continue
            sl = slice(end_pos + 1 - LOOKBACK, end_pos + 1)
            df = pd.DataFrame({"open": O[t].iloc[sl].values, "high": H[t].iloc[sl].values,
                               "low": L[t].iloc[sl].values, "close": C[t].iloc[sl].values,
                               "volume": V[t].iloc[sl].values})
            df["amount"] = df["close"] * df["volume"]
            dfs.append(df)
            xs.append(pd.Series(C.index[sl]))
            ys.append(pd.Series(future))
            names.append(t)
        out = {}
        for i in range(0, len(dfs), 64):
            if time.time() - T0 > 6 * 3600:   # a slow CPU must not cost the LightGBM scores (12 h limit)
                raise TimeoutError("Kronos is too slow on this machine")
            preds = predictor.predict_batch(df_list=dfs[i:i + 64], x_timestamp_list=xs[i:i + 64],
                                            y_timestamp_list=ys[i:i + 64], pred_len=PRED, T=1.0, top_p=0.9,
                                            sample_count=3, verbose=False)
            for t, df, p in zip(names[i:i + 64], dfs[i:i + 64], preds):
                # Kronos forecasts carry a downward level bias and a few extreme paths; only the
                # cross-sectional ordering is used, so clip the tails.
                out[t] = float(np.clip(p["close"].iloc[-1] / df["close"].iloc[-1] - 1, -0.3, 0.3))
        return pd.Series(out)

    # Sanity check on the last completed week: forecast made 5 sessions ago vs what happened.
    n = len(C.index)
    past = forecast(n - 1 - PRED)
    realized = C.iloc[-1] / C.iloc[-1 - PRED] - 1
    metrics["kronos_last_week_ic"] = round(float(past.corr(realized.reindex(past.index), method="spearman")), 4)
    log(f"Kronos last-week rank IC {metrics['kronos_last_week_ic']}")
    now = forecast(n - 1)
    scores["kronos_ret_5d"] = now.reindex(scores.index)
    metrics["kronos_coverage"] = int(now.notna().sum())
except Exception as e:   # Kronos is optional; LightGBM scores are still useful
    log(f"Kronos failed: {e!r}")
    metrics["kronos_error"] = repr(e)

scores.index.name = "ticker"
scores.round(5).to_csv(f"{OUT}/ml_scores.csv")
metrics["runtime_s"] = round(time.time() - T0)
json.dump(metrics, open(f"{OUT}/metrics.json", "w"), indent=2)
log(f"done: {len(scores)} tickers")
