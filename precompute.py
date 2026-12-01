"""Run once (e.g. in Google Colab) to build peers.csv, then commit it to GitHub.
    !pip install yfinance lxml
    %run precompute.py
"""
import time
import pandas as pd
from mscore import mscore_for_ticker

# Universe: S&P 500 (swap in your own tickers.csv if you like)
try:
    sp = pd.read_html("https://en.wikipedia.org/wiki/List_of_S%26P_500_companies")[0]
    tickers = sp["Symbol"].str.replace(".", "-", regex=False).tolist()
except Exception:
    tickers = pd.read_csv("tickers.csv")["ticker"].tolist()

rows, failed = [], []
for i, t in enumerate(tickers):
    try:
        r = mscore_for_ticker(t)
        if r["sector"] in ("Financial Services",):  # M-score not meaningful for financials
            continue
        rows.append(r)
    except Exception as e:
        failed.append((t, str(e)[:80]))
    time.sleep(0.5)  # be polite to Yahoo
    if i % 25 == 0:
        print(i, len(rows), "ok", len(failed), "failed")
        pd.DataFrame(rows).to_csv("peers.csv", index=False)  # checkpoint

pd.DataFrame(rows).to_csv("peers.csv", index=False)
print("Saved", len(rows), "companies. Failed:", len(failed))
