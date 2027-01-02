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

metrics = {"as_of": AS_OF, "ran_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "n_tickers": len(TICKERS)}

# ------------------------------------------------------------------ data
end = pd.Timestamp(AS_OF) + pd.Timedelta(days=1)
YEARS = 10   # training window; the slowest features need 3 more years of prices
parts = []
symbols = TICKERS + [t for t in ["SPY"] if t not in TICKERS]
for i in range(0, len(symbols), 100):
    chunk = symbols[i:i + 100]
    for attempt in range(3):
        try:
            d = yf.download(chunk, start=end - pd.DateOffset(years=YEARS + 3, months=2), end=end, auto_adjust=True,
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
SPY = C["SPY"]
C = C.loc[:, (C.notna().sum() > 300) & (C.columns != "SPY")]
O, H, L, V = (x[C.columns] for x in (O, H, L, V))
log(f"data: {C.shape[1]} tickers x {C.shape[0]} days, last {C.index[-1].date()}")
metrics["last_bar"] = str(C.index[-1].date())

# ------------------------------------------------------------------ LightGBM ranker
import lightgbm as lgb  # noqa: E402


def index_members():
    """S&P 500 sector, join date and SEC number (CIK) per ticker. Training on a stock before it joined would teach the
    model that future winners win, so those dates are left out."""
    import io
    import requests
    html = requests.get("https://en.wikipedia.org/wiki/List_of_S%26P_500_companies", timeout=30,
                        headers={"User-Agent": "Mozilla/5.0 (research script)"}).text
    df = next(d for d in pd.read_html(io.StringIO(html)) if {"Symbol", "GICS Sector", "Date added"} <= set(d.columns))
    df.index = df["Symbol"].str.replace(".", "-", regex=False)
    return df["GICS Sector"], pd.to_datetime(df["Date added"], errors="coerce").fillna(pd.Timestamp("1990-01-01")), df["CIK"]


member = pd.DataFrame(True, C.index, C.columns)
sector = pd.Series("NA", C.columns)
cik = pd.Series(dtype=int)
try:
    sec, added, cik = index_members()
    sector = sec.reindex(C.columns).fillna("NA")
    joined = added.reindex(C.columns).fillna(pd.Timestamp("2100-01-01"))
    member = pd.DataFrame({c: C.index >= joined[c] for c in C.columns}, index=C.index)
    metrics["n_members"] = int(member.iloc[-1].sum())
except Exception as e:
    log(f"index membership unavailable, training on every date: {e!r}")
    metrics["members_error"] = repr(e)[:200]


def vs_sector(x):
    return x - x.T.groupby(sector).transform("mean").T


def features():
    r, mr, dv = C.pct_change(), SPY.pct_change(), C * V
    overnight, intraday = O / C.shift() - 1, C / O - 1
    beta = r.rolling(252).cov(mr).div(mr.rolling(252).var(), axis=0)
    resid = r.sub(beta.shift().mul(mr, axis=0))
    m1, m12 = C / C.shift(21) - 1, C.shift(21) / C.shift(252) - 1
    m6 = C / C.shift(126) - 1
    return {
        "mom_12_1": m12, "mom_3m": C / C.shift(63) - 1, "ret_1m": m1, "ret_1w": C / C.shift(5) - 1,
        "vol_60": r.rolling(60).std(), "trend": C / C.rolling(200).mean() - 1,
        "volume_surge": V.rolling(5).mean() / V.rolling(60).mean(),
        "resid_mom_12_1": resid.shift(21).rolling(231).sum() / resid.shift(21).rolling(231).std(),
        "sector_neutral_mom": vs_sector(m12), "industry_mom_6m": m6 - vs_sector(m6),
        "sector_neutral_ret_1m": vs_sector(m1), "resid_ret_1m": resid.rolling(21).sum(),
        "max_ret_1m": r.rolling(21).max(), "beta": beta, "idio_vol": resid.rolling(63).std(),
        "high_52w": C / H.rolling(252).max(), "seasonality_1y": C.shift(231) / C.shift(252) - 1,
        "seasonality_3y": sum(C.shift(252 * k - 21) / C.shift(252 * k) - 1 for k in (1, 2, 3)),
        "longterm_ret": C.shift(252) / C.shift(756) - 1,
        "overnight_3m": overnight.rolling(63).sum(), "intraday_3m": intraday.rolling(63).sum(),
        "illiquidity": (r.abs() / dv).rolling(63).mean(),
        "turnover_shock": dv.rolling(21).mean() / dv.rolling(252).mean(), "skew_3m": r.rolling(63).skew(),
        "mom_smooth": np.sign(m12) * ((r > 0).rolling(252).mean() - (r < 0).rolling(252).mean()),
        "gap_drift": overnight.where(V > 2 * V.rolling(63).mean()).fillna(0).rolling(42).sum(),
    }


raw = features()
# Cross-sectional percentile so the model learns relative, not absolute, levels.
F = {k: v.where(member).rank(axis=1, pct=True) for k, v in raw.items()}
fwd = (C.shift(-21) / C - 1).where(member).rank(axis=1, pct=True)
dates = C.index[780::5]   # weekly samples after warm-up


def panel(ds):
    rows = []
    for d in ds:
        x = pd.DataFrame({k: v.loc[d] for k, v in F.items()})
        rows.append(x.assign(y=fwd.loc[d], date=d))
    return pd.concat(rows).dropna()


def fit(df):
    params = dict(n_estimators=400, learning_rate=0.03, num_leaves=31, min_child_samples=200,
                  subsample=0.8, subsample_freq=1, colsample_bytree=0.8, verbose=-1, random_state=0)
    return lgb.LGBMRegressor(**params).fit(df[list(F)], df["y"])


def rank_ic(model, df):
    df = df.assign(pred=model.predict(df[list(F)]))
    return pd.Series({d: g["pred"].corr(g["y"], method="spearman") for d, g in df.groupby("date")})


def t_stat(ics):   # weekly samples of 21-day returns overlap
    return round(float(ics.mean() / ics.std() * np.sqrt(len(ics) * 5 / 21)), 2)


full = panel([d for d in dates if d <= C.index[-22]])
days = np.sort(full["date"].unique())
metrics["train_from"], metrics["train_samples"] = str(pd.Timestamp(days[0]).date()), len(full)

# Last ~6 months held out. Labels look 21 days ahead, so the 5 samples before the test are dropped.
ics = rank_ic(fit(full[full["date"] < days[-31]]), full[full["date"] >= days[-26]])
metrics["lgbm_valid_ic_mean"], metrics["lgbm_valid_ic_t"] = round(float(ics.mean()), 4), t_stat(ics)
log(f"LightGBM validation rank IC {ics.mean():.4f} over {len(ics)} weeks")

# Longer view: the same, year by year over the last 5 years. Reported only.
walk = pd.concat([rank_ic(fit(full[full["date"] < days[-52 * k - 5]]),
                          full[(full["date"] >= days[-52 * k]) & (full["date"] < (days[-52 * (k - 1)] if k > 1 else C.index[-1]))])
                  for k in range(5, 0, -1) if len(days) > 52 * k + 104])
if len(walk):
    metrics["lgbm_walk_ic_mean"], metrics["lgbm_walk_ic_t"] = round(float(walk.mean()), 4), t_stat(walk)
    log(f"LightGBM walk-forward rank IC {walk.mean():.4f} over {len(walk)} weeks")

model = fit(full)
# Every ticker with a year of prices gets a score; features a young stock lacks count as average.
today = pd.DataFrame({k: v.iloc[-1].rank(pct=True) for k, v in raw.items()})
today = today[today["mom_12_1"].notna()].fillna(0.5)
scores = pd.DataFrame({"lgbm_score": model.predict(today[list(F)])}, index=today.index)
scores["lgbm_score"] = scores["lgbm_score"].rank(pct=True)
metrics["lgbm_importance"] = dict(sorted(zip(F, model.feature_importances_.tolist()), key=lambda kv: -kv[1]))

# ------------------------------------------------------------------ quality (recorded, never used)
def quality(day):
    """Rank sum of gross profit, operating cash flow and low accruals, each over assets, from SEC filings.
    A figure counts from 90 days after its period ends, when the filing is surely public."""
    import requests
    http = requests.Session()
    http.headers["User-Agent"] = "research-script/1.0"
    known = day - pd.Timedelta(days=90)

    def latest(tag, periods):
        found = {}
        for p in periods:
            r = http.get(f"https://data.sec.gov/api/xbrl/frames/us-gaap/{tag}/USD/{p}.json", timeout=30)
            time.sleep(0.2)
            if r.status_code == 404:   # nobody has reported this period yet
                continue
            r.raise_for_status()
            for x in r.json()["data"]:
                end = pd.Timestamp(x["end"])
                if known - pd.Timedelta(days=460) < end <= known and end >= found.get(x["cik"], (end,))[0]:
                    found[x["cik"]] = (end, x["val"])
        return cik.map({k: v for k, (_, v) in found.items()}).astype(float)

    years = [f"CY{y}" for y in range(day.year - 3, day.year + 1)]
    quarters = [f"CY{y}Q{q}I" for y in range(day.year - 2, day.year + 1) for q in range(1, 5)]
    revenue = latest("RevenueFromContractWithCustomerExcludingAssessedTax", years).fillna(latest("Revenues", years))
    cost = latest("CostOfRevenue", years).fillna(latest("CostOfGoodsAndServicesSold", years))
    gross = latest("GrossProfit", years).fillna(revenue - cost)
    cash, income = latest("NetCashProvidedByUsedInOperatingActivities", years), latest("NetIncomeLoss", years)
    assets = latest("Assets", quarters)
    return sum((x / assets).rank(pct=True) for x in (gross, cash, cash - income)).dropna()


try:
    # Scored 21 sessions ago, compared with what happened since.
    q = quality(C.index[-22])
    q = q[q.index.isin(C.columns[member.iloc[-22]])]
    metrics["quality_coverage"] = len(q)
    if len(q) < 100:
        raise ValueError(f"only {len(q)} stocks have the figures")
    metrics["quality_ic_21d"] = round(float(q.corr((C.iloc[-1] / C.iloc[-22] - 1).reindex(q.index), method="spearman")), 4)
    log(f"quality 21-day rank IC {metrics['quality_ic_21d']} over {len(q)} stocks")
except Exception as e:
    log(f"quality failed: {e!r}")
    metrics["quality_error"] = repr(e)[:200]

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
