import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from mscore import COEF, THRESHOLD, mscore_for_ticker

st.set_page_config(page_title="M-Score Explorer", layout="wide")
st.title("📊 Beneish M-Score Explorer")
st.caption("Live M-score from Yahoo Finance, benchmarked against pre-computed peers "
           "by industry, size and age.")


@st.cache_data
def load_peers():
    return pd.read_csv("peers.csv")


@st.cache_data(ttl=3600, show_spinner=False)
def run(ticker):
    return mscore_for_ticker(ticker)


def size_bucket(mc):
    if pd.isna(mc): return None
    return "Small (<$2B)" if mc < 2e9 else "Mid ($2B–$10B)" if mc < 1e10 else "Large (>$10B)"


def age_bucket(a):
    if pd.isna(a): return None
    return "Young (<10 yrs)" if a < 10 else "Established (10–25 yrs)" if a < 25 else "Mature (25+ yrs)"


peers = load_peers()
peers["size"] = peers["market_cap"].apply(size_bucket)
peers["age_group"] = peers["age_years"].apply(age_bucket)

ticker = st.sidebar.text_input("Ticker", "AAPL").strip().upper()
go = st.sidebar.button("Calculate", type="primary") or True
st.sidebar.markdown(f"**Flag threshold:** {THRESHOLD}  \nScores above it suggest possible earnings manipulation.")

try:
    with st.spinner(f"Fetching {ticker}..."):
        r = run(ticker)
except Exception as e:
    st.error(f"Couldn't calculate {ticker}: {e}")
    st.stop()

r["size"], r["age_group"] = size_bucket(r["market_cap"]), age_bucket(r["age_years"])

c1, c2, c3, c4 = st.columns(4)
c1.metric(f"{r['name']} M-Score (FY{r['fiscal_year']})", f"{r['mscore']:.2f}")
c2.metric("Signal", "⚠️ Possible manipulator" if r["flag"] else "✅ Not flagged")
c3.metric("Market cap", f"${r['market_cap']/1e9:,.1f}B" if r["market_cap"] else "n/a")
c4.metric("Years trading", r["age_years"] if r["age_years"] else "n/a")
st.write(f"**Sector:** {r['sector']} · **Industry:** {r['industry']} · "
         f"**Size:** {r['size']} · **Age group:** {r['age_group']}")

# --- contribution of each index -------------------------------------------
idx_names = ["DSRI", "GMI", "AQI", "SGI", "DEPI", "SGAI", "LVGI", "TATA"]
contrib = pd.DataFrame({"Index": idx_names,
                        "Value": [r[k] for k in idx_names],
                        "Contribution": [COEF[k] * r[k] for k in idx_names]})
with st.expander("What drives this score?", expanded=True):
    st.plotly_chart(px.bar(contrib, x="Index", y="Contribution",
                           title="Contribution to M-score (coefficient × index)"),
                    use_container_width=True)
    st.dataframe(contrib.style.format({"Value": "{:.3f}", "Contribution": "{:.3f}"}),
                 hide_index=True)

# --- peer comparison ------------------------------------------------------
st.header("Peer comparison")
basis = st.radio("Compare against peers in the same…",
                 ["Industry", "Size", "Age"], horizontal=True)
col, val = {"Industry": ("industry", r["industry"]),
            "Size": ("size", r["size"]),
            "Age": ("age_group", r["age_group"])}[basis]
group = peers[(peers[col] == val) & (peers["ticker"] != r["ticker"])]

if len(group) < 5:
    st.warning(f"Only {len(group)} peers found for '{val}'. Try another basis.")
else:
    pct = (group["mscore"] < r["mscore"]).mean() * 100
    flag_rate = (group["mscore"] > THRESHOLD).mean() * 100
    a, b, c = st.columns(3)
    a.metric("Peers", len(group))
    b.metric("Peer median M-score", f"{group['mscore'].median():.2f}")
    c.metric("Percentile in group", f"{pct:.0f}th",
             help="Share of peers with a lower M-score than this company")
    st.caption(f"{flag_rate:.0f}% of peers in this group exceed the {THRESHOLD} threshold "
               "— a high rate suggests the threshold is less reliable for this group.")
           fig = px.histogram(group, x="mscore", nbins=30, range_x=[-6, 3], title=f"M-scores of peers ({basis}: {val})")
    fig.add_vline(x=r["mscore"], line_color="red", annotation_text=r["ticker"])
    fig.add_vline(x=THRESHOLD, line_dash="dash", annotation_text="threshold")
    st.plotly_chart(fig, use_container_width=True)

    sc = px.scatter(group, x="market_cap", y="mscore", color="sector",
                    hover_data=["ticker", "name"], log_x=True,
                    title="M-score vs. market cap")
    st.plotly_chart(sc, use_container_width=True)
    st.dataframe(group[["ticker", "name", "industry", "market_cap", "age_years", "mscore"]]
                 .sort_values("mscore", ascending=False), hide_index=True)

with st.expander("Methodology & sources"):
    st.markdown("""
- **Model:** Beneish (1999) 8-variable M-score; coefficients in `mscore.py`.
- **Data:** Yahoo Finance via `yfinance` (latest two annual statements). Peer scores were
  pre-computed with `precompute.py` and stored in `peers.csv`.
- **Age** = years since first trade date (proxy for company age). **Size** = market cap.
- Not investment advice. Yahoo data can have gaps or reclassifications.
""")
