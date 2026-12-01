import numpy as np
import pandas as pd
import yfinance as yf

COEF = {
    "const": -4.84, "DSRI": 0.920, "GMI": 0.528, "AQI": 0.404,
    "SGI": 0.892, "DEPI": 0.115, "SGAI": -0.172, "TATA": 4.679, "LVGI": -0.327,
}
THRESHOLD = -1.78

ROWS = {
    "sales": ["Total Revenue", "Operating Revenue"],
    "cogs": ["Cost Of Revenue", "Reconciled Cost Of Revenue"],
    "sga": ["Selling General And Administration"],
    "ni": ["Net Income From Continuing Operations", "Net Income"],
    "dep": ["Reconciled Depreciation", "Depreciation And Amortization",
            "Depreciation Amortization Depletion"],
    "ar": ["Accounts Receivable", "Receivables", "Gross Accounts Receivable"],
    "ca": ["Current Assets", "Total Current Assets"],
    "ppe": ["Net PPE", "Net Property Plant And Equipment"],
    "ta": ["Total Assets"],
    "cl": ["Current Liabilities", "Total Current Liabilities"],
    "ltd": ["Long Term Debt", "Long Term Debt And Capital Lease Obligation"],
    "cfo": ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"],
}


def _get(df, names, col):
    for n in names:
        if n in df.index and pd.notna(df.loc[n, col]):
            return float(df.loc[n, col])
    return np.nan


def _items(fin, bs, cf, col):
    out = {}
    for k, names in ROWS.items():
        src = fin if k in ("sales", "cogs", "sga", "ni", "dep") else (
            cf if k == "cfo" else bs)
        out[k] = _get(src, names, col)
        if k == "dep" and np.isnan(out[k]):
            out[k] = _get(cf, ROWS["dep"], col)
    if np.isnan(out["ltd"]):
        out["ltd"] = 0.0
    return out


def compute_indices(t, p):
    gm = lambda x: (x["sales"] - x["cogs"]) / x["sales"]
    aq = lambda x: 1 - (x["ca"] + x["ppe"]) / x["ta"]
    dp = lambda x: x["dep"] / (x["dep"] + x["ppe"])
    lv = lambda x: (x["cl"] + x["ltd"]) / x["ta"]
    return {
        "DSRI": (t["ar"] / t["sales"]) / (p["ar"] / p["sales"]),
        "GMI": gm(p) / gm(t),
        "AQI": aq(t) / aq(p),
        "SGI": t["sales"] / p["sales"],
        "DEPI": dp(p) / dp(t),
        "SGAI": (t["sga"] / t["sales"]) / (p["sga"] / p["sales"]),
        "LVGI": lv(t) / lv(p),
        "TATA": (t["ni"] - t["cfo"]) / t["ta"],
    }


def score(idx):
    return COEF["const"] + sum(COEF[k] * v for k, v in idx.items())


def mscore_for_ticker(ticker):
    tk = yf.Ticker(ticker)
    fin, bs, cf = tk.financials, tk.balance_sheet, tk.cashflow
    if fin is None or fin.empty or bs is None or bs.empty:
        raise ValueError("No annual financial statements found for this ticker.")
    cols = sorted(set(fin.columns) & set(bs.columns) & set(cf.columns), reverse=True)
    if len(cols) < 2:
        raise ValueError("Need at least two years of annual data.")
    t = _items(fin, bs, cf, cols[0])
    p = _items(fin, bs, cf, cols[1])
    missing = [k for k, v in {**{f"{k}_t": v for k, v in t.items()},
                              **{f"{k}_p": v for k, v in p.items()}}.items()
               if np.isnan(v)]
    if missing:
        raise ValueError("Missing line items: " + ", ".join(missing))
    idx = compute_indices(t, p)
    info = tk.info or {}
    age = None
    try:
        first = info.get("firstTradeDateEpochUtc") or tk.history_metadata.get("firstTradeDate")
        if first:
            age = round((pd.Timestamp.now() - pd.to_datetime(first, unit="s")).days / 365.25, 1)
    except Exception:
        pass
    if age is None:
        try:
            h = tk.history(period="max", interval="1mo")
            age = round((pd.Timestamp.now() - h.index[0].tz_localize(None)).days / 365.25, 1)
        except Exception:
            pass
    s = score(idx)
    return {
        "ticker": ticker.upper(),
        "name": info.get("longName", ticker.upper()),
        "sector": info.get("sector"),
        "industry": info.get("industry"),
        "market_cap": info.get("marketCap"),
        "age_years": age,
        "fiscal_year": pd.Timestamp(cols[0]).year,
        "mscore": s,
        "flag": s > THRESHOLD,
        **idx,
    }
