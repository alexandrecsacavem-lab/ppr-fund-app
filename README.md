# PPR Quality Small & Mid-Cap Fund: interactive backtest

An interactive version of the backtest in our group notebook for **2270 Financial Modeling** (Nova SBE), Group AC:
Alexandre Sacavém, Carolina Monteiro, Catarina Canha, Diogo Alves, Gustavo Moutinho and José Lopes.

The fund is a PPR for Portuguese retirement savers. Every June it ranks US companies worth $0.5–10bn within their
industry on free-cash-flow yield, organic revenue growth and return on invested capital, keeps only those that pass
its quality gates, and buys the best 40 at equal weights, at most 10 per industry. The app lets you change the rule
(score weights, number of stocks, industry limit, quality gates, AI exclusion list, costs, fee, currency hedge) and
see the effect on performance against two benchmarks: the S&P 400 + 600 ETFs and the equal-weighted universe.

**Live app:** https://ppr-quality-fund-oficial.streamlit.app

## The app's screens

The app opens with a short intro each time it is opened (always skippable, with a "Don't show this again" box that is
remembered in that browser; the **Intro** button next to the dark-mode switch plays it again), then works like a phone app, with a tab bar at the bottom:

| Tab | What it shows | Code |
|---|---|---|
| **Fund** (centre) | The backtest the course asks for: change the rule in the sidebar and see growth, risk measures, year-by-year returns and holdings. Also why savers can trust the fund, and quick links. | `app.py` |
| **My PPR** | A saver's own simulation: monthly amount, age, withdrawal age, IRS. Shows the yearly tax refund (20%, capped by age), a range of outcomes built from whole years of the backtest (with a cautious option at about 6% a year), PPR vs ordinary account, the notebook's 2014 illustration, the suitability questions and a shareable summary. | `pages.py` |
| **Compare** | Our fund against Portugal's ten best PPRs over March 2023 – October 2026 (published by Oxy Capital from Bloomberg data), return against risk class, and alpha with its t-statistic. | `pages.py` |
| **Insights** | Fund letters written from the backtest data, and a newsletter sign-up (demo: nothing is stored). | `pages.py` |
| **Contact** | A demo contact form (nothing is sent or stored), ways to reach the team, and common questions. | `pages.py` |

`intro.html` draws the intro (WebGL, no libraries), `shell.css` styles the tab bar and the new screens, and `nav.html`
scrolls back to the top when you change tab. Nothing needs a paid service.

## How it stays consistent with the notebook

- `strategy.py` contains the notebook's (v5) functions (`quality_filters`, `select_portfolio`, `backtest`, `to_eur`,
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

The page opens with a scroll-controlled animation drawn in code from the base case (`hero_line.py`): the fund's
monthly value draws itself from June 2014 to October 2026, a large counter follows the tip of the line, and the
market's line fades in at the end. It is pinned natively by the browser (the component's iframe is made sticky), so
it does not shake. On phones and with reduced motion it shows its final frame without pinning.

Two earlier openings are kept: `HERO = 'code'` in `app.py` draws coin stacks (`hero_code.py`), and `HERO = 'video'`
uses the frames of an AI-generated video (`hero.py`, `static/hero/`; their background is the old grey, so they would
need re-keying to black). `HERO = None` turns the opening off.

## Design

`DESIGN.md` lists the colours, type scale, spacing and motion rules; `style.css` holds the styles, injected by
`app.py`; `behaviour.html` adds the number transitions and the sticky summary bar.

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
