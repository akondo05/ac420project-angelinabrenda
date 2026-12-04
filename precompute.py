import os
import sys
import time
from io import StringIO

import pandas as pd
import requests

from mscore import mscore_for_ticker

INDEXES = {
    "S&P 500": "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies",
    "S&P 400": "https://en.wikipedia.org/wiki/List_of_S%26P_400_companies",
    "S&P 600": "https://en.wikipedia.org/wiki/List_of_S%26P_600_companies",
}
PROGRESS = "peers_progress.csv"
FAILED = "peers_failed.csv"
OUT = "peers.csv"
PAUSE = 0.6  # seconds between tickers; raise it if Yahoo starts refusing requests
LIMIT = int(sys.argv[1]) if len(sys.argv) > 1 else None  # test with a small number first
FALLBACK = ["AAPL", "MSFT", "KO", "PEP", "XOM", "CVX", "WMT", "TGT", "HD", "LOW",
            "NKE", "MCD", "SBUX", "INTC", "AMD", "NVDA", "PFE", "MRK", "JNJ", "CAT"]

COLS = ["ticker", "name", "sector", "industry", "market_cap", "age_years", "fiscal_year",
        "mscore", "flag", "DSRI", "GMI", "AQI", "SGI", "DEPI", "SGAI", "LVGI", "TATA"]


def constituents(name, url):
    html = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=30).text
    for t in pd.read_html(StringIO(html)):
        sym = next((c for c in t.columns if str(c).lower() in ("symbol", "ticker symbol", "ticker")), None)
        sec = next((c for c in t.columns if "sector" in str(c).lower()), None)
        if sym and sec and len(t) > 100:
            out = t[[sym, sec]].copy()
            out.columns = ["ticker", "gics_sector"]
            out["index"] = name
            return out
    raise ValueError(f"No constituents table found for {name}")


def universe():
    parts = []
    for n, u in INDEXES.items():
        try:
            parts.append(constituents(n, u))
        except Exception as e:
            print(f"Couldn't fetch {n} list: {e}")
    if not parts:
        print("Using fallback ticker list")
        return FALLBACK
    df = pd.concat(parts, ignore_index=True)
    df["ticker"] = df["ticker"].astype(str).str.strip().str.replace(".", "-", regex=False)
    df = df[df["gics_sector"] != "Financials"].drop_duplicates("ticker")
    print(df.groupby("index").size().to_string(), f"\nTotal non-financial tickers: {len(df)}")
    return df["ticker"].tolist()


def main():
    tickers = universe()
    if LIMIT:
        tickers = tickers[:LIMIT]
    done = set(pd.read_csv(PROGRESS)["ticker"]) if os.path.exists(PROGRESS) else set()
    failed = set(pd.read_csv(FAILED)["ticker"]) if os.path.exists(FAILED) else set()
    todo = [t for t in tickers if t not in done and t not in failed]
    print(f"Already done: {len(done)}, failed earlier: {len(failed)}, to do: {len(todo)}")

    for i, tk in enumerate(todo, 1):
        for attempt in range(3):
            try:
                r = mscore_for_ticker(tk)
                if r.get("sector") == "Financial Services":  # Yahoo's label for financials
                    break
                pd.DataFrame([{c: r.get(c) for c in COLS}]).to_csv(
                    PROGRESS, mode="a", header=not os.path.exists(PROGRESS), index=False)
                break
            except Exception as e:
                msg = str(e)
                if "Too Many Requests" in msg or "Rate" in msg:
                    time.sleep(30 * (attempt + 1))  # back off and retry
                    continue
                pd.DataFrame([{"ticker": tk, "error": msg[:200]}]).to_csv(
                    FAILED, mode="a", header=not os.path.exists(FAILED), index=False)
                break
        if i % 50 == 0:
            print(f"{i}/{len(todo)} processed")
        time.sleep(PAUSE)

    peers = pd.read_csv(PROGRESS).drop_duplicates("ticker")
    peers = peers[peers["mscore"].notna()]
    peers.to_csv(OUT, index=False)
    print(f"\nSaved {len(peers)} companies to {OUT}")
    print("Industries with fewer than 5 companies:",
          (peers["industry"].value_counts() < 5).sum(), "of", peers["industry"].nunique())


if __name__ == "__main__":
    main()
