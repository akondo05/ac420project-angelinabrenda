# M-Score Explorer: Earnings Manipulation Screening with Peer Benchmarks

A Streamlit web app that calculates the Beneish M-Score for any public company using live Yahoo Finance data, then benchmarks it against pre-computed S&P 500 peers grouped by industry, size and age. The goal is to show whether the M-Score is relevant and reliable across different types of companies.

## How it works
- **Live calculation:** the app pulls the latest two annual financial statements from Yahoo Finance and computes the eight Beneish indices and the M-Score.
- **Peer database:** M-Scores for about 370 S&P 500 companies (excluding financials) were pre-computed with `precompute.py` and stored in `peers.csv`, so the user only waits for one calculation.
- **Peer groups:** industry (Yahoo classification), size (market cap) and age (years since first trade).

## Files
- `app.py`: Streamlit dashboard
- `mscore.py`: M-Score calculation
- `precompute.py`: builds `peers.csv`
- `peers.csv`: stored peer M-Scores
- `requirements.txt`: dependencies

## Sources and attribution
- Beneish, M. D. (1999). The Detection of Earnings Manipulation. *Financial Analysts Journal*, 55(5), 24-36.
- Financial data: Yahoo Finance via the [yfinance](https://github.com/ranaroussi/yfinance) library.
- Company list: S&P 500 constituents from Wikipedia.

## Limitations
Yahoo Finance data can have gaps or reclassifications. The M-Score is a screening tool, not proof of manipulation, and is not investment advice.
