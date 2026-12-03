"""
The strategy's calculations, copied from the group notebook (FM_Group_AC_v5.ipynb).

Each function below is the notebook function of the same name. The formulas are unchanged; the only
difference is that the data the notebook keeps in global variables (exchange rate, interest rates) are
passed in as arguments here. test_consistency.py checks that this file reproduces the notebook's results.
"""
import numpy as np
import pandas as pd

# --- Parameters of the frozen rule (notebook Section 0.2) -------------------------------------------------
FIRST_FORMATION   = '2014-06-30'
END_DATE          = '2026-10-31'
N_STOCKS          = 40
MAX_PER_INDUSTRY  = 10
MIN_INDUSTRY_SIZE = 5
LOOKBACK_YEARS    = 3
FCF_POSITIVE_YEARS = 3
FCF_SUBTRACT_SBC  = True
ND_EBITDA_MAX     = 3.0
ACQ_MAX_SHARE     = 0.10
REPORT_LAG_DAYS   = 90
SCORE_WEIGHTS     = {'fcf_yield': 0.40, 'growth': 0.30, 'roic': 0.30}
USE_AI_LIST       = True
AI_LIST_START     = '2023-06-30'
AI_RED_SIC        = {7371, 7373, 7374, 7361, 7363, 7311, 8741, 8742, 2711, 2721, 2731, 2741, 8200}
COST_ONE_WAY      = 0.0020
MGMT_FEE          = 0.0125
HEDGED            = False
PPR_CONTRIBUTION, PPR_DEDUCTION = 2000, 0.20
TAX_PPR_EXIT, TAX_STANDARD      = 0.08, 0.28
PERIODS           = 12


# --- Notebook 5.1: measures and quality filters --------------------------------------------------------
def quality_filters(s, lookback=LOOKBACK_YEARS, fcf_positive_years=FCF_POSITIVE_YEARS,
                    subtract_sbc=FCF_SUBTRACT_SBC, use_ai_list=USE_AI_LIST):
    # The measures and quality filters of Section 2.2 with the rule's settings as inputs; returns a new table.
    s = s.copy()
    L, years = lookback, range(1, lookback + 1)                     # 1 = last fiscal year, 2 = the year before, ...
    cols = lambda item: [f'{item}_{k}' for k in years]

    # The three scored measures over the chosen window
    for k in years:
        s[f'fcf_{k}'] = s[f'cfo_{k}'] - s[f'capex_{k}'] - (s[f'sbc_{k}'] if subtract_sbc else 0)
    s['fcf_yield'] = s[cols('fcf')].mean(axis=1) / s['ev']
    s['growth']    = (s['revenue_1'] / s[f'revenue_{L+1}']) ** (1 / L) - 1
    s['roic']      = s[cols('roic')].mean(axis=1)

    # The quality filters over the chosen window (the leverage gate uses the last year only, as in 2.2)
    revenues = [f'revenue_{k}' for k in range(1, L + 2)]
    required = revenues + cols('cfo') + cols('ebit') + cols('equity_start') + cols('cash_start') + ['da', 'cash']
    required += cols('capex')                                       # v5: capex must be reported in every year of the window
    s['data_ok']    = (s[required].notna().all(axis=1) & (s[revenues] > 0).all(axis=1)
                       & (s['fy_end'] <= s['formation'] - pd.Timedelta(days=REPORT_LAG_DAYS)) & ~s['debt_unknown'])
    s['ai_ok']      = ~(use_ai_list & (s['formation'] >= AI_LIST_START) & s['sic'].isin(AI_RED_SIC))
    s['cash_ok']    = ((s[cols('fcf')] > 0).sum(axis=1) >= fcf_positive_years) & (s['ev'] > 0)
    s['organic_ok'] = pd.concat([s[f'acq_{k}'] <= ACQ_MAX_SHARE * s[f'revenue_{k+1}'] for k in years], axis=1).all(axis=1)
    s['roic_ok']    = (s[cols('ic_start')] > 0).all(axis=1)
    s['eligible']   = s[['data_ok', 'ai_ok', 'cash_ok', 'leverage_ok', 'organic_ok', 'roic_ok']].all(axis=1)
    return s


# --- Notebook 2.4: score within industries and select the stocks ---------------------------------------
def select_portfolio(signals, score_weights=SCORE_WEIGHTS, n_stocks=N_STOCKS, max_per_industry=MAX_PER_INDUSTRY):
    # Score eligible companies within their industry and pick the top n_stocks, at most max_per_industry per industry.
    e = signals[signals['eligible']].copy()

    # Ranking group: the company's own industry, or 'Other' if that industry is too small this June
    industry_size = e.groupby(['formation', 'industry'])['cik'].transform('size')
    e['rank_group'] = e['industry'].where(industry_size >= MIN_INDUSTRY_SIZE, 'Other')

    # Percentile rank of each measure within (June, ranking group); 1 = best
    e['low_leverage'] = -e['nd_ebitda']                               # lower debt is better
    groups = e.groupby(['formation', 'rank_group'])
    e['score'] = sum(weight * groups[measure].rank(pct=True) for measure, weight in score_weights.items())

    # Best first (ties broken by FCF yield); then count holdings per industry as we go down the list
    e = e.sort_values(['formation', 'score', 'fcf_yield'], ascending=[True, False, False])
    e['place_in_industry'] = e.groupby(['formation', 'industry']).cumcount()   # 0 = best of its industry
    picks = e[e['place_in_industry'] < max_per_industry].groupby('formation').head(n_stocks).copy()

    picks['weight'] = 1 / picks.groupby('formation')['cik'].transform('size')  # equal weights
    return e, picks


# --- Notebook 3.3: the backtest -------------------------------------------------------------------------
def backtest(target_weights, stock_returns, cost=COST_ONE_WAY, fee=MGMT_FEE):
    # Monthly USD returns of a portfolio rebuilt to `target_weights` at each formation date and held in between.
    tickers   = target_weights.columns
    rets      = stock_returns.reindex(columns=tickers)                   # returns of the stocks this portfolio can hold
    rebalance = {F + pd.offsets.MonthEnd(0): F for F in target_weights.index}   # month-end of each formation date
    months    = rets.loc[min(rebalance):END_DATE].index                  # from the first formation to the end of the sample

    w = pd.Series(0.0, index=tickers)                                    # start in cash: no stocks held
    cost_due = 0.0
    port_returns, turnover, weights = {}, {}, {}
    for t in months:
        if t > months[0]:                                                # 1) earn this month's return with last month's weights
            r = rets.loc[t].fillna(0)                                    #    no price this month: held as cash at 0%
            gross = (w * r).sum()
            port_returns[t] = gross - cost_due - fee / 12                #    net of trading costs and the monthly fee
            w = w * (1 + r) / (1 + gross)                                #    weights drift with prices
            cost_due = 0.0
        if t in rebalance:                                               # 2) end of June: rebuild the portfolio
            target = target_weights.loc[rebalance[t]]
            turnover[t] = (target - w).abs().sum()                       #    share of the fund bought and sold
            cost_due = cost * turnover[t]                                #    charged with next month's return
            w = target.copy()
        weights[t] = w
    return pd.Series(port_returns), pd.Series(turnover), pd.DataFrame(weights).T


# --- Notebook 3.4: conversion to euros (fx, rf_eur, rf_usd passed in instead of global) ----------------
def to_eur(r_usd, hedged, fx, rf_eur, rf_usd):
    # Convert monthly USD returns into EUR returns, unhedged (or hedged if hedged = True).
    if hedged:
        return r_usd + (rf_eur - rf_usd).reindex(r_usd.index)
    return (1 + r_usd) * (fx.shift(1) / fx).reindex(r_usd.index) - 1


# --- Notebook 4.1: performance measures -----------------------------------------------------------------
def performance(r, bench, rf):
    # All performance measures of monthly returns `r` against monthly benchmark returns `bench` (both in EUR);
    # rf = monthly risk-free rate. Returns a Series with one value per measure.
    rf = rf.reindex(r.index)
    excess, bench_excess = r - rf, bench - rf                       # returns above the risk-free rate

    # Regression of excess returns on the benchmark's excess returns
    beta  = excess.cov(bench_excess) / bench_excess.var()           # sensitivity to the benchmark (not annualised)
    alpha = excess.mean() - beta * bench_excess.mean()              # monthly return not explained by the benchmark
    resid = excess - alpha - beta * bench_excess                    # the part the regression leaves unexplained
    spread = ((bench_excess - bench_excess.mean()) ** 2).sum()
    se_alpha = resid.std(ddof=2) * np.sqrt(1 / len(r) + bench_excess.mean() ** 2 / spread)   # standard error of alpha
    resid_vol = resid.std(ddof=2) * np.sqrt(PERIODS)                # annualised volatility of the residual (stock-specific risk)

    active = r - bench                                              # monthly return above the benchmark
    tracking_error = active.std() * np.sqrt(PERIODS)

    growth = (1 + r).cumprod()                                      # value of €1 over time
    drawdown = growth / growth.cummax().clip(lower=1) - 1           # fall from the highest value so far (start = 1)

    return pd.Series({
        'Annualised average return':        PERIODS * r.mean(),
        'Annualised compound return (CAGR)': growth.iloc[-1] ** (PERIODS / len(r)) - 1,
        'Annualised volatility':            r.std() * np.sqrt(PERIODS),
        'Sharpe ratio':                     PERIODS * excess.mean() / (np.sqrt(PERIODS) * excess.std()),
        'Maximum drawdown':                 drawdown.min(),
        'Beta':                             beta,
        'Alpha (annualised)':               PERIODS * alpha,
        'Alpha t-statistic':                alpha / se_alpha if se_alpha > 0 else np.nan,
        'Tracking error':                   tracking_error,
        'Information ratio':                PERIODS * active.mean() / tracking_error if tracking_error > 0 else np.nan,
        'Information ratio (regression)':   PERIODS * alpha / resid_vol if resid_vol > 1e-12 else np.nan,   # alpha / residual vol
    })


# --- Notebook 7: PPR saver illustration -----------------------------------------------------------------
def saver(r, deduction=0.0, cap=0.0, exit_tax=TAX_STANDARD, yearly=PPR_CONTRIBUTION):
    # Wealth of a saver who pays `yearly` euros a year in monthly instalments into an investment with monthly returns r.
    # deduction: share of each year's contributions refunded by the tax authority (up to `cap`), reinvested in July.
    monthly = yearly / 12
    paid_in = r.groupby(r.index.year).size() * monthly                 # contributions per calendar year
    value, invested, path = 0.0, 0.0, {}
    for t, ret in r.items():
        value += monthly; invested += monthly                           # this month's contribution
        if deduction and t.month == 7 and t.year - 1 in paid_in.index:  # last year's tax refund arrives in July
            refund = min(deduction * paid_in[t.year - 1], cap)
            value += refund; invested += refund                         # reinvested in the PPR
        value *= 1 + ret                                                # this month's return
        path[t] = value
    pending = min(deduction * paid_in.iloc[-1], cap) if deduction else 0.0   # refund for the last year, still to come
    tax = exit_tax * max(value - invested, 0)                          # tax on gains at redemption
    return pd.Series(path), pd.Series({
        'Paid in by the saver':     paid_in.sum(),
        'Value before tax':         value,
        'Tax on redemption':        tax,
        'Refund still to come':     pending,
        'Wealth after tax':         value - tax + pending,
    })


# --- Notebook 4.4: risk class from volatility -----------------------------------------------------------
def risk_class(vol):
    bands  = [0, 0.005, 0.05, 0.12, 0.20, 0.30, 0.80, np.inf]               # PRIIPs volatility bands for classes 1 to 7
    labels = [1, 2, 3, 4, 5, 6, 7]
    return int(pd.cut([vol], bands, labels=labels, right=False)[0])


# --- Notebook 5.2: one full run, extended to return everything the app shows ---------------------------
def run_variant(data, filters={}, score_weights=SCORE_WEIGHTS, n_stocks=N_STOCKS, max_per_industry=MAX_PER_INDUSTRY,
                cost=COST_ONE_WAY, fee=MGMT_FEE, hedged=HEDGED):
    # The whole strategy with some assumptions changed: selection -> backtest -> euros -> performance vs market.
    m = data['market']
    sig = quality_filters(data['signals'], **filters)
    ranked, picks = select_portfolio(sig, score_weights, n_stocks, max_per_industry)
    weights = picks.pivot(index='formation', columns='ticker', values='weight').fillna(0)
    fund, turnover, held = backtest(weights, data['stock_returns'], cost=cost, fee=fee)

    market = to_eur(data['market_usd'], hedged, m['fx'], m['rf_eur'], m['rf_usd'])   # market under the same currency treatment
    fund_eur = to_eur(fund, hedged, m['fx'], m['rf_eur'], m['rf_usd'])
    stats = performance(fund_eur, market, m['rf_eur'])
    stats['Market CAGR'] = (1 + market).prod() ** (PERIODS / len(market)) - 1
    stats['Average turnover per June'] = turnover.iloc[1:].mean()              # excluding the first purchase
    stats['Fewest stocks held in a June'] = picks.groupby('formation').size().min()
    return {'stats': stats, 'fund_eur': fund_eur, 'market_eur': market, 'picks': picks, 'ranked': ranked,
            'signals': sig, 'turnover': turnover, 'weights_held': held}


def opportunity_set(data, cost=COST_ONE_WAY, fee=MGMT_FEE, hedged=HEDGED):
    # Notebook 2.6/3.4: every universe company at equal weight, rebalanced each June, same costs and fee.
    m = data['market']
    universe = data['signals']
    universe_size = universe.groupby('formation')['cik'].transform('size')
    w = (universe.assign(weight=1 / universe_size)
         .pivot(index='formation', columns='ticker', values='weight').fillna(0))
    opp_usd, _, _ = backtest(w, data['stock_returns'], cost=cost, fee=fee)
    return to_eur(opp_usd, hedged, m['fx'], m['rf_eur'], m['rf_usd'])


def load_data(folder='data'):
    # The files exported from the notebook run (see README).
    import json, os
    market = pd.read_parquet(os.path.join(folder, 'market.parquet'))
    stock_returns = pd.read_parquet(os.path.join(folder, 'stock_returns.parquet'))
    meta_path = os.path.join(folder, 'meta.json')
    return {
        'signals':       pd.read_parquet(os.path.join(folder, 'signals.parquet')),
        'stock_returns': stock_returns,
        'market':        market,
        'market_usd':    market['market_usd'].dropna(),
        'base_returns':  pd.read_parquet(os.path.join(folder, 'base_returns_eur.parquet')),
        'results_base':  pd.read_csv(os.path.join(folder, 'results_base.csv'), index_col=0),
        'sensitivity':   pd.read_csv(os.path.join(folder, 'sensitivity.csv'), index_col=0),
        'meta':          json.load(open(meta_path)) if os.path.exists(meta_path) else {},
    }
