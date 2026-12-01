# PPR Quality Small & Mid-Cap Fund: interactive backtest

An interactive version of the backtest in our group notebook for **2270 Financial Modeling** (Nova SBE), Group AC:
Alexandre Sacavém, Carolina Monteiro, Catarina Canha, Diogo Alves, Gustavo Moutinho and José Lopes.

The fund is a PPR for Portuguese retirement savers. Every June it ranks US companies worth $0.5–10bn within their
industry on free-cash-flow yield, organic revenue growth and return on invested capital, keeps only those that pass
its quality gates, and buys the best 40 at equal weights, at most 10 per industry. The app lets you change the rule
(score weights, number of stocks, industry limit, quality gates, AI exclusion list, costs, fee, currency hedge) and
see the effect on performance against two benchmarks: the S&P 400 + 600 ETFs and the equal-weighted universe.

**Live app:** https://ppr-quality-fund.streamlit.app

## How it stays consistent with the notebook

- `strategy.py` contains the notebook's functions (`quality_filters`, `select_portfolio`, `backtest`, `to_eur`,
  `performance`, `saver`) with the formulas unchanged. Only the data the notebook keeps in global variables are
  passed in as arguments.
- `data/` holds the notebook's own data, exported at the end of a full run: every company-year in the universe with
  its accounting inputs (`signals.parquet`), monthly stock returns (`stock_returns.parquet`), the benchmark,
  exchange rate and interest rates (`market.parquet`), and the notebook's own results (`base_returns_eur.parquet`,
  `results_base.csv`, `sensitivity.csv`). `meta.json` records the date of that run.
- `test_consistency.py` recomputes the base case and all eleven sensitivity variants of the notebook from these data
  and stops with an error if any number differs. The app also repeats the base-case check every time it opens
  and says so under the headline figures.

The app does not download data itself: the notebook's downloads from the SEC and Yahoo Finance take about 35 minutes.
For the same reason, the size band, liquidity floor, reporting lag and sample period cannot be changed in the app.

## Opening animation

The page opens with a short scroll-controlled animation: the frames of an AI-generated video (`static/hero/`) follow
the reader's scrolling, text with the base-case numbers appears above the coins, and each stack is labelled with a year and the fund's value
(`hero.py`). The video's grey background was replaced frame by frame with the page colour, so it blends in. The stacks are an illustration, not to scale. Static file serving is switched on in `.streamlit/config.toml`.

## Run it locally

```bash
pip install -r requirements.txt
python test_consistency.py      # optional: check the app against the notebook
streamlit run app.py
```

## Update the data after a new notebook run

1. Run the notebook in Colab (Runtime → Run all), then run the export cell (`export_cell.py`) in the same session.
2. Unzip `app_data.zip` into `data/`, replacing the old files.
3. Run `python test_consistency.py`, then commit. Streamlit Community Cloud redeploys automatically.

## Use of AI

The app was written with the help of Claude (Anthropic). The group checked it by comparing every number with the
notebook (`test_consistency.py`) and by testing each control.

_A backtest, not a promise: past results, simulated with free data, do not predict future returns, and nothing here
is investment advice._
