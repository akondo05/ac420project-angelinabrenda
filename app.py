import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from mscore import COEF, THRESHOLD, mscore_for_ticker

st.set_page_config(page_title="M-Score Explorer", layout="wide")
st.title("📊 Beneish M-Score Explorer")
st.caption("Live M-score from Yahoo Finance, benchmarked against pre-computed peers "
           "by industry, size and age.")


@st.cache_data
def load_peers():
    # sep=None lets pandas detect commas or tabs
    return pd.read_csv("peers.csv", sep=None, engine="python")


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

idx_names = ["DSRI", "GMI", "AQI", "SGI", "DEPI", "SGAI", "LVGI", "TATA"]

tab_intro, tab_dash, tab_peers, tab_all = st.tabs(
    ["Introduction", "Company dashboard", "Peer comparison", "All peers"])

# --- tab 1: introduction --------------------------------------------------
with tab_intro:
    st.header("What this app does")
    st.markdown(f"""
The **Beneish M-Score** (Beneish, 1999) combines eight financial ratios into a single score that
estimates the likelihood a company has manipulated its earnings. Scores above **{THRESHOLD}**
flag a company as a possible manipulator. It's widely used as a first screen by auditors,
analysts and investors, but on its own it has some well-known weaknesses.
""")
    st.subheader("Where the M-Score falls short")
    st.markdown("""
**False positives.** Fraud is rare, so even a fairly accurate model flags far more honest
companies than actual manipulators. A flag is a reason to look closer, not evidence of fraud.

**Bias against growth.** Sales growth (SGI) carries one of the largest weights in the formula, so
fast-growing companies are pushed toward the threshold simply for growing. Mergers and
restructurings can create the same ratio patterns without any manipulation.

**Industry differences.** Receivables, margins, accruals and asset mix differ widely across
industries, so a score that is normal for one industry can look suspicious in another.

**One fixed cutoff.** The −1.78 threshold was estimated from a 1982–1992 sample and is applied the
same way to every company, regardless of its industry, size or stage of life.
""")
    st.subheader("How this app addresses it")
    st.markdown(f"""
Instead of judging a score only against one cutoff, the app shows how it compares with similar
companies. It calculates the M-Score live for any ticker from its latest two annual statements on
Yahoo Finance, then benchmarks it against {len(peers)} pre-computed S&P 1500 companies (large, mid
and small caps from the S&P 500, MidCap 400 and SmallCap 600, excluding financials) grouped by
**industry**, **size** and **age**.

For each peer group you see the median score, the company's percentile, and the share of peers
above the threshold. A flagged company whose peers are also often flagged (such as a young,
fast-growing firm) is likely a false positive driven by its profile. A company that scores well
above its own peers is a stronger signal worth investigating.

**How to use it:** enter a ticker in the *Company dashboard* tab, compare it with similar companies
in *Peer comparison*, and see where flags cluster across every company in *All peers*.
""")
    st.subheader("The eight indices")
    st.dataframe(pd.DataFrame({
        "Index": idx_names,
        "Measures": ["Days' sales in receivables", "Gross margin change", "Asset quality",
                     "Sales growth", "Depreciation rate change", "SG&A expense change",
                     "Leverage change", "Total accruals to total assets"],
        "Coefficient": [COEF[k] for k in idx_names]}), hide_index=True)
    with st.expander("Methodology & sources"):
        st.markdown("""
- **Model:** Beneish (1999) 8-variable M-score; coefficients in `mscore.py`.
- **Data:** Yahoo Finance via `yfinance` (latest two annual statements). Peer scores were
  pre-computed with `precompute.py` and stored in `peers.csv`.
- **Age** = years since first trade date (proxy for company age). **Size** = market cap.
- Not investment advice. Yahoo data can have gaps or reclassifications.
""")

# --- tab 2: company dashboard ---------------------------------------------
with tab_dash:
    left, right = st.columns([1, 3])
    ticker = left.text_input("Ticker", "AAPL").strip().upper()
    right.markdown(f"<br>**Flag threshold:** {THRESHOLD}. Scores above it suggest possible "
                   "earnings manipulation.", unsafe_allow_html=True)

    r = None
    if ticker:
        try:
            with st.spinner(f"Fetching {ticker}..."):
                r = run(ticker)
            r["size"], r["age_group"] = size_bucket(r["market_cap"]), age_bucket(r["age_years"])
        except Exception as e:
            st.error(f"Couldn't calculate {ticker}: {e}")

    if r:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric(f"{r['name']} M-Score (FY{r['fiscal_year']})", f"{r['mscore']:.2f}")
        c2.metric("Signal", "⚠️ Possible manipulator" if r["flag"] else "✅ Not flagged")
        c3.metric("Market cap", f"${r['market_cap']/1e9:,.1f}B" if r["market_cap"] else "n/a")
        c4.metric("Years trading", r["age_years"] if r["age_years"] else "n/a")
        st.write(f"**Sector:** {r['sector']} · **Industry:** {r['industry']} · "
                 f"**Size:** {r['size']} · **Age group:** {r['age_group']}")

        contrib = pd.DataFrame({"Index": idx_names,
                                "Value": [r[k] for k in idx_names],
                                "Contribution": [COEF[k] * r[k] for k in idx_names]})
        st.subheader("What drives this score?")
        st.plotly_chart(px.bar(contrib, x="Index", y="Contribution",
                               title="Contribution to M-score (coefficient × index)"),
                        use_container_width=True)
        st.dataframe(contrib.style.format({"Value": "{:.3f}", "Contribution": "{:.3f}"}),
                     hide_index=True)

# --- tab 3: peer comparison -----------------------------------------------
with tab_peers:
    if not r:
        st.info("Enter a valid ticker in the Company dashboard tab to compare it with peers.")
    else:
        st.header(f"{r['ticker']} vs. peers")
        basis = st.radio("Compare against peers in the same…",
                         ["Industry", "Size", "Age"], horizontal=True)
        col, val = {"Industry": ("industry", r["industry"]),
                    "Size": ("size", r["size"]),
                    "Age": ("age_group", r["age_group"])}[basis]
        group = peers[(peers[col] == val) & (peers["ticker"] != r["ticker"])]
        if basis == "Industry" and len(group) < 5 and r["sector"]:
            st.info(f"Only {len(group)} peers in '{val}', so comparing against the wider "
                    f"'{r['sector']}' sector instead.")
            val = r["sector"]
            group = peers[(peers["sector"] == val) & (peers["ticker"] != r["ticker"])]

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

            fig = px.histogram(group, x="mscore", nbins=30, range_x=[-6, 3],
                               title=f"M-scores of peers ({basis}: {val})")
            fig.add_vline(x=r["mscore"], line_color="red", annotation_text=r["ticker"])
            fig.add_vline(x=THRESHOLD, line_dash="dash", annotation_text="threshold")
            st.plotly_chart(fig, use_container_width=True)

            sc = px.scatter(group, x="market_cap", y="mscore", color="sector",
                            hover_data=["ticker", "name"], log_x=True,
                            title="M-score vs. market cap")
            st.plotly_chart(sc, use_container_width=True)
            st.dataframe(group[["ticker", "name", "industry", "market_cap", "age_years", "mscore"]]
                         .sort_values("mscore", ascending=False), hide_index=True)

# --- tab 4: all peers -----------------------------------------------------
with tab_all:
    st.header(f"All {len(peers)} peer companies")
    color_by = st.selectbox("Color by", ["Sector", "Size", "Age group"])
    color_col = {"Sector": "sector", "Size": "size", "Age group": "age_group"}[color_by]
    trim = st.checkbox("Zoom to typical range (−6 to 3)", value=True,
                       help="A few extreme scores can squash the chart; uncheck to see them all.")

    fig = px.scatter(peers, x="market_cap", y="mscore", color=color_col, log_x=True,
                     hover_data=["ticker", "name", "industry", "age_years"],
                     labels={"market_cap": "Market cap (log scale)", "mscore": "M-score"},
                     title=f"M-score vs. market cap, colored by {color_by.lower()}")
    fig.add_hline(y=THRESHOLD, line_dash="dash", annotation_text="threshold")
    if r and r["market_cap"]:
        fig.add_trace(go.Scatter(x=[r["market_cap"]], y=[r["mscore"]], mode="markers+text",
                                 marker=dict(symbol="star", size=18, color="red"),
                                 text=[r["ticker"]], textposition="top center",
                                 name=r["ticker"]))
    if trim:
        fig.update_yaxes(range=[-6, 3])
    st.plotly_chart(fig, use_container_width=True)

    summary = (peers.groupby(color_col)["mscore"]
               .agg(Companies="count", Median="median",
                    Flagged=lambda s: (s > THRESHOLD).mean() * 100)
               .rename(columns={"Flagged": "% flagged"}).round(2))
    st.dataframe(summary, use_container_width=True)
