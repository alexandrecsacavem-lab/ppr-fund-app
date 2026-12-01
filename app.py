"""
PPR Quality Small & Mid-Cap Fund: an interactive version of the group notebook's backtest.

All calculations come from strategy.py, which copies the notebook's functions; the data are the notebook's own,
exported after a full run. Run locally with:  streamlit run app.py
"""
import html

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

import importlib

import hero
import hero_code
import strategy as S

importlib.reload(hero)          # Streamlit Cloud can keep an old copy of hero.py after an update
importlib.reload(hero_code)

HERO = 'code'       # opening animation: 'code' (coins drawn from the data), 'video' (the AI-generated video) or None
REPO_URL = 'https://github.com/diogoalves-jpg/ppr-fund-app'
NOTEBOOK_NAME = 'FM_Group_AC_v3.ipynb'

st.set_page_config(page_title='PPR Quality Small & Mid-Cap Fund · backtest', layout='wide',
                   initial_sidebar_state='auto')

# --- Look and feel ----------------------------------------------------------------------------------------
# Palette: charcoal #2B2D31, silver #D9DADC, yellow #FFC93C
INK, MUTED, RULE, PAPER = '#F2F2F3', '#9A9CA1', '#3E4147', '#2B2D31'
YELLOW, SILVER, CHARCOAL = '#FFC93C', '#D9DADC', '#2B2D31'
HEAD_FONT, BODY_FONT = 'Inter Tight', 'Inter'
COLORS = {'Your version': YELLOW, 'Opportunity set': '#8B8E94', 'Market (IJH+IJR)': SILVER,
          'Base case': '#C9A13A'}
INDUSTRY = {'BusEq': 'Business equipment & software', 'Chems': 'Chemicals', 'Durbl': 'Consumer durables',
            'Enrgy': 'Energy', 'Hlth': 'Healthcare', 'Manuf': 'Manufacturing', 'NoDur': 'Consumer staples',
            'Other': 'Other', 'Shops': 'Retail & wholesale', 'Telcm': 'Telecoms', 'Utils': 'Utilities'}

st.markdown(f"""
<style>
  .block-container {{ padding-top: 4.5rem; max-width: 1180px; }}
  h1.headline {{ font-family: '{HEAD_FONT}', sans-serif; font-weight: 700; font-size: clamp(2.2rem, 4.2vw, 3.6rem);
                 line-height: 1.05; letter-spacing: -0.03em; color: #FFFFFF; max-width: 52rem; margin: 0.4rem 0 1rem 0; }}
  h1.headline mark {{ background: {YELLOW}; color: {CHARCOAL}; padding: 0 0.12em; border-radius: 0.18em; }}
  h1, h2, h3, h4 {{ font-family: '{HEAD_FONT}', sans-serif !important; letter-spacing: -0.01em; }}
  .chip {{ display: inline-block; font-size: 0.68rem; font-weight: 600; letter-spacing: 0.06em; color: {CHARCOAL};
           background: {SILVER}; border-radius: 99px; padding: 0.1rem 0.55rem; margin-right: 0.6rem; }}
  .side-title {{ font-family: '{HEAD_FONT}', sans-serif; font-weight: 700; font-size: 1.15rem; color: #FFFFFF;
                 letter-spacing: -0.01em; }}
  .side-sub {{ font-size: 0.8rem; color: {MUTED}; margin: 0.15rem 0 0.4rem 0; }}
  .side-label {{ font-size: 0.68rem; font-weight: 600; letter-spacing: 0.1em; text-transform: uppercase; color: {MUTED};
                 border-top: 1px solid {RULE}; padding-top: 1rem; margin-top: 0.6rem; }}
  /* cards: each section sits on a slightly lighter panel */
  [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .sec-title) {{
      background: #313338; border: 1px solid #3E4147 !important; border-radius: 14px; padding: 1.5rem 1.7rem 1.3rem 1.7rem;
      margin-bottom: 1.1rem; box-shadow: 0 1px 0 rgba(255,255,255,0.03) inset, 0 8px 24px rgba(0,0,0,0.18); }}
  [data-testid="stTabs"] [role="tabpanel"] {{ padding-top: 1.1rem; }}
  .eyebrow {{ font-size: 0.68rem; font-weight: 600; letter-spacing: 0.12em; text-transform: uppercase; color: {YELLOW}; }}
  .sec-title {{ font-family: '{HEAD_FONT}', sans-serif; font-weight: 700; font-size: 1.45rem; color: #FFFFFF;
                letter-spacing: -0.015em; margin: 0.15rem 0 0.6rem 0; }}
  .kicker {{ font-size: 0.8rem; letter-spacing: 0.08em; text-transform: uppercase; color: {MUTED}; margin-bottom: 0.2rem; }}
  .dek {{ font-size: 1.08rem; color: {SILVER}; max-width: 46rem; line-height: 1.55; }}
  .note {{ color: {MUTED}; font-size: 0.92rem; max-width: 46rem; }}
  .state {{ border-left: 3px solid {COLORS['Your version']}; padding: 0.35rem 0 0.35rem 0.8rem; margin: 0.8rem 0 1.2rem 0; max-width: 46rem; }}
  .ledger-fig {{ border-top: 1px solid {INK}; padding-top: 0.5rem; }}
  .ledger-fig .who {{ font-size: 0.85rem; color: {MUTED}; }}
  .ledger-fig .big {{ font-family: '{HEAD_FONT}', sans-serif; font-weight: 700; letter-spacing: -0.02em; color: #FFFFFF; font-size: 2.3rem; line-height: 1.15; font-variant-numeric: tabular-nums; }}
  .ledger-fig {{ margin-bottom: 1.4rem; }}
  .ledger-fig .small {{ font-size: 0.9rem; color: {MUTED}; font-variant-numeric: tabular-nums; }}
  .swatch {{ display: inline-block; width: 14px; height: 3px; vertical-align: middle; margin-right: 6px; }}
  table.ledger, table.ledger tr, table.ledger th, table.ledger td {{ border-left: none !important; border-right: none !important; border-top: none; background: transparent !important; }}
  table.ledger {{ border: none !important; border-collapse: collapse; width: 100%; font-variant-numeric: tabular-nums; font-size: 0.95rem; }}
  table.ledger th {{ text-align: right; font-weight: 600; border-bottom: 1px solid {INK}; padding: 6px 10px; }}
  table.ledger th:first-child, table.ledger td:first-child {{ text-align: left; }}
  table.ledger td {{ text-align: right; border-bottom: 1px solid {RULE}; padding: 6px 10px; }}
  table.ledger tr.sub td {{ color: {MUTED}; }}
  .prose p {{ max-width: 46rem; line-height: 1.6; }}
</style>
""", unsafe_allow_html=True)


# --- Data and cached runs ---------------------------------------------------------------------------------
@st.cache_data(show_spinner='Loading the notebook data…')
def load():
    return S.load_data('data')


data = load()
m = data['market']
rf_eur = m['rf_eur']

BASE = dict(w_fcf=40, w_growth=30, w_roic=30, w_debt=0, lookback=3, fcf_years=3, sbc=True, ai=True,
            n_stocks=40, max_ind=10, cost_bp=20, fee_bp=125, hedged=False)


def to_args(c):
    # Turn the controls into the arguments of strategy.run_variant (exactly the notebook's settings for the base case).
    raw = {'fcf_yield': c['w_fcf'], 'growth': c['w_growth'], 'roic': c['w_roic'], 'low_leverage': c['w_debt']}
    total = sum(raw.values())
    if total == 0:                                                   # all sliders at zero: fall back to our weights
        raw, total = {'fcf_yield': 40, 'growth': 30, 'roic': 30}, 100
    weights = {k: v / total for k, v in raw.items() if v > 0}
    return dict(filters=dict(lookback=c['lookback'], fcf_positive_years=min(c['fcf_years'], c['lookback']),
                             subtract_sbc=c['sbc'], use_ai_list=c['ai']),
                score_weights=weights, n_stocks=c['n_stocks'], max_per_industry=c['max_ind'],
                cost=c['cost_bp'] / 10000, fee=c['fee_bp'] / 10000, hedged=c['hedged'])


@st.cache_data(show_spinner='Rerunning the backtest…', max_entries=64)
def run(settings: tuple):
    out = S.run_variant(data, **to_args(dict(settings)))
    return {k: out[k] for k in ['stats', 'fund_eur', 'market_eur', 'picks', 'turnover']}


@st.cache_data(show_spinner=False, max_entries=16)
def run_opportunity(cost, fee, hedged):
    return S.opportunity_set(data, cost=cost, fee=fee, hedged=hedged)


# --- Controls ---------------------------------------------------------------------------------------------
for key, value in BASE.items():
    st.session_state.setdefault(key, value)


def reset():
    for key, value in BASE.items():
        st.session_state[key] = value


pct = lambda bp: f'{bp / 100:.2f}%'
at_base = {k: st.session_state[k] for k in BASE} == BASE
with st.sidebar:
    st.markdown('<div class="side-title">Strategy settings</div>'
                '<div class="side-sub">Base case · frozen 28 Nov 2026</div>', unsafe_allow_html=True)
    st.button('Reset to base case', on_click=reset, width='stretch', disabled=at_base)

    st.markdown('<div class="side-label">Scoring weights</div>', unsafe_allow_html=True)
    st.slider('FCF yield', 0, 100, step=5, key='w_fcf', format='%d%%')
    st.slider('Organic revenue growth', 0, 100, step=5, key='w_growth', format='%d%%')
    st.slider('Return on invested capital', 0, 100, step=5, key='w_roic', format='%d%%')
    st.slider('Low leverage (net debt / EBITDA)', 0, 100, step=5, key='w_debt', format='%d%%',
              help='Not scored in the base case; leverage is a gate (net debt / EBITDA of 3x or less).')
    st.caption('Percentile ranks within each industry. Weights are normalised to 100%.')

    st.markdown('<div class="side-label">Eligibility</div>', unsafe_allow_html=True)
    st.radio('Measurement window', [3, 1], key='lookback', horizontal=True,
             format_func=lambda v: '3-year average' if v == 3 else 'Latest year')
    st.slider('Years of positive FCF required', 1, 3, key='fcf_years',
              disabled=st.session_state['lookback'] == 1,
              help='With a latest-year window, FCF must be positive in that year.')
    st.checkbox('Deduct stock-based compensation from FCF', key='sbc')
    st.checkbox('Exclude AI-exposed sectors (from June 2023)', key='ai',
                help='IT services, staffing, advertising, consulting, publishing and education.')

    st.markdown('<div class="side-label">Portfolio construction</div>', unsafe_allow_html=True)
    st.slider('Holdings', 20, 60, step=5, key='n_stocks')
    st.slider('Maximum holdings per industry', 3, 20, key='max_ind')
    st.caption(f"Industry cap: {st.session_state['max_ind'] / st.session_state['n_stocks']:.0%} of the portfolio "
               f"at each rebalance.")

    st.markdown('<div class="side-label">Costs and currency</div>', unsafe_allow_html=True)
    st.select_slider('Transaction cost (per side)', options=list(range(0, 105, 5)), key='cost_bp', format_func=pct)
    st.select_slider('Management fee (p.a.)', options=list(range(0, 255, 5)), key='fee_bp', format_func=pct)
    st.toggle('Hedge USD exposure to EUR', key='hedged')

controls = {k: st.session_state[k] for k in BASE}
is_base = controls == BASE

mine = run(tuple(controls.items()))
ours = run(tuple(BASE.items()))
args = to_args(controls)
opp = run_opportunity(args['cost'], args['fee'], args['hedged'])
returns = pd.DataFrame({'Your version': mine['fund_eur'], 'Base case': ours['fund_eur'],
                        'Opportunity set': opp, 'Market (IJH+IJR)': mine['market_eur']})
shown = ['Your version', 'Opportunity set', 'Market (IJH+IJR)'] + ([] if is_base else ['Base case'])
label = 'our fund' if is_base else 'your version'
FUND_NAME = 'Our fund' if is_base else 'Your version'               # how the user's line is called on screen
COLORS['Our fund'] = COLORS['Your version']


def describe_changes(c):
    # Plain-language list of what differs from the base case.
    out = []
    w = (c['w_fcf'], c['w_growth'], c['w_roic'], c['w_debt'])
    if w != (40, 30, 30, 0) and sum(w) == 0:
        out.append('all score weights at zero (our weights are used instead)')
    elif w != (40, 30, 30, 0):
        total = sum(w)
        parts = [f'{v / total:.0%} {n}' for v, n in zip(w, ['cash-flow yield', 'growth', 'return on capital', 'low debt']) if v]
        out.append('score weights of ' + ', '.join(parts))
    if c['lookback'] == 1:
        out.append('last-year figures instead of three-year averages')
    elif c['fcf_years'] != 3:
        out.append(f"positive free cash flow in {c['fcf_years']} of 3 years")
    if not c['sbc']:
        out.append('stock-based pay not counted as a cost')
    if not c['ai']:
        out.append('no AI exclusion list')
    if (c['n_stocks'], c['max_ind']) != (40, 10):
        out.append(f"{c['n_stocks']} stocks, at most {c['max_ind']} per industry")
    if c['cost_bp'] != 20:
        out.append(f"trading costs of {pct(c['cost_bp'])}")
    if c['fee_bp'] != 125:
        out.append(f"a {pct(c['fee_bp'])} fee")
    if c['hedged']:
        out.append('the dollar hedged')
    return out


# --- Opening animation: scroll-controlled, with the base-case numbers --------------------------------------
_g = (1 + ours['fund_eur']).cumprod()
_dd = _g / _g.cummax().clip(lower=1) - 1
_sizes = data['signals'].groupby('formation').size()
_, _saver = S.saver(ours['fund_eur'], deduction=S.PPR_DEDUCTION, cap=400, exit_tax=S.TAX_PPR_EXIT)
_cagr = _g.iloc[-1] ** (12 / len(_g)) - 1


# --- Masthead ---------------------------------------------------------------------------------------------
st.markdown('<div class="kicker"><span class="chip">PPR</span>Group AC · 2270 Financial Modeling · Nova SBE</div>', unsafe_allow_html=True)
st.markdown('<h1 class="headline">A <mark>quality</mark> small &amp; mid-cap fund for Portuguese retirement savers.</h1>',
            unsafe_allow_html=True)
st.markdown(
    '<p class="dek">Every June the fund ranks US companies worth $0.5–10bn against their industry peers on '
    'free-cash-flow yield, organic growth and return on capital, keeps only those that pass its quality gates, '
    'and buys the best 40 at equal weights. It is held through a PPR, so savers get the tax deduction on the way '
    'in and pay 8% on the way out. This page reruns the backtest from July 2014 to October 2026: change the rule '
    'on the left and see what would have happened.</p>', unsafe_allow_html=True)

# --- Opening animation, right after the introduction -------------------------------------------------
_last_beat = (f'€1 <em>→</em> €{_g.iloc[-1]:.2f}', f'{_cagr:.1%} a year after all costs, {_g.index[0]:%Y}–{_g.index[-1]:%Y}.')
_picked = (f'40 companies worth $0.5–10bn, chosen from {_sizes.min():,}–{_sizes.max():,} each year.')
if HERO == 'code':
    hero_code.render(
        beats=[
            (-1.0, 1.15, 'Built for <em>the long run</em>.', 'A PPR fund for Portuguese retirement savers.'),
            (1.25, 2.4, 'US <em>small and mid</em> caps.', _picked),
            (2.5, 3.6, 'Chosen on quality, <em>every June</em>.',
             'Ranked on free cash flow, organic growth and return on capital.'),
            (3.7, 99, *_last_beat),
        ],
        growth=_g)
elif HERO == 'video':
    hero.render(
        beats=[
            (-1.0, 1.2, 'Built for <em>the long run</em>.', 'A PPR fund for Portuguese retirement savers.'),
            (1.3, 2.5, 'US <em>small and mid</em> caps.', _picked),
            (2.6, 3.9, 'Chosen on quality, <em>every June</em>.',
             'Ranked on free cash flow, organic growth and return on capital.'),
            (4.0, 99, *_last_beat),
        ],
        years=[(0.3, '2014'), (0.7, '2018'), (1.1, '2022'), (1.5, f'{_g.index[-1]:%Y}')])


if is_base:
    st.markdown('<div class="state">Base case: the rule as frozen on 28 November 2026, as reported in the notebook and the prospectus.</div>', unsafe_allow_html=True)
else:
    hedge_note = (' The market and the opportunity set are hedged as well; the base case remains unhedged.' if controls['hedged'] else '')
    st.markdown(f'<div class="state">Adjusted: {"; ".join(describe_changes(controls))}. The base case is shown as a dashed line.{hedge_note}</div>',
                unsafe_allow_html=True)

fewest = int(mine['stats']['Fewest stocks held in a June'])
if fewest < controls['n_stocks']:
    st.warning(f"In some Junes, the gates and the industry limit left fewer companies than the {controls['n_stocks']} "
               f"you asked for, so the fund held as few as {fewest} stocks.")

# --- Headline figures -------------------------------------------------------------------------------------
growth = (1 + returns).cumprod()
start = returns.index[0] - pd.offsets.MonthEnd(1)
growth = pd.concat([pd.DataFrame(1.0, index=[start], columns=returns.columns), growth])

cols = st.columns(4 if not is_base else 3)
for col, name in zip(cols, shown):
    r = returns[name]
    cagr = (1 + r).prod() ** (12 / len(r)) - 1
    who = {'Your version': 'Our fund' if is_base else 'Your version', 'Base case': 'Base case',
           'Opportunity set': 'Opportunity set (whole universe)',
           'Market (IJH+IJR)': 'Market: S&P 400 + 600 ETFs'}[name]
    col.markdown(f'<div class="ledger-fig"><div class="who"><span class="swatch" style="background:{COLORS[name]}">'
                 f'</span>{who}</div><div class="big">€{growth[name].iloc[-1]:.2f}</div>'
                 f'<div class="small">from €1 · {cagr:.1%} a year</div></div>', unsafe_allow_html=True)

# Live check: the base case, rerun here, must reproduce the performance table the notebook saved
nb_fund = data['results_base']['Fund'].astype(float)
check_gap = (ours['stats'][nb_fund.index] - nb_fund).abs().max()
run_date = data['meta'].get('run_date', 'an unknown date')
if check_gap < 1e-9:
    st.markdown(f'<p class="note" style="margin-top:-0.6rem">Base case reconciled to the notebook on every load '
                f'· data from the notebook run of {run_date}</p>', unsafe_allow_html=True)
else:
    st.warning(f'The base case no longer matches the notebook (largest difference {check_gap:.1e}). The figures on this page '
               f'should not be used until this is fixed.')

# Interpretation in words, written from the numbers
st_mine = S.performance(returns['Your version'], returns['Market (IJH+IJR)'], rf_eur)
st_mkt = S.performance(returns['Market (IJH+IJR)'], returns['Market (IJH+IJR)'], rf_eur)
gap = (st_mine['Annualised compound return (CAGR)'] - st_mkt['Annualised compound return (CAGR)']) * 100
sharpe_gap = st_mine['Sharpe ratio'] - st_mkt['Sharpe ratio']
t = st_mine['Alpha t-statistic']
lines = []
lines.append(f"{label.capitalize()} {'beat' if gap > 0 else 'trailed'} the ETFs by {abs(gap):.1f} percentage points a "
             f"year after all costs, with {st_mine['Annualised volatility']:.0%} volatility against "
             f"{st_mkt['Annualised volatility']:.0%} for the market.")
if abs(sharpe_gap) < 0.05:
    lines.append(f"Per unit of risk, though, it was a draw: Sharpe ratios of {st_mine['Sharpe ratio']:.2f} and "
                 f"{st_mkt['Sharpe ratio']:.2f}. Most of the extra return came with extra risk.")
else:
    lines.append(f"Per unit of risk it did {'better' if sharpe_gap > 0 else 'worse'}: a Sharpe ratio of "
                 f"{st_mine['Sharpe ratio']:.2f} against {st_mkt['Sharpe ratio']:.2f}.")
lines.append(f"The alpha of {st_mine['Alpha (annualised)']:.1%} a year has a t-statistic of {t:.2f}"
             + (", so twelve years of data cannot tell it apart from luck." if abs(t) < 2 else
                ", large enough to be unlikely to be luck alone."))
st.markdown('<div class="prose"><p>' + ' '.join(lines) + '</p></div>', unsafe_allow_html=True)


# --- Charts -----------------------------------------------------------------------------------------------
def style(chart, height=360):
    return (chart.properties(height=height, background='transparent', padding={'left': 5, 'top': 5, 'right': 60, 'bottom': 5})
            .configure_view(stroke=None)
            .configure_axis(labelColor=MUTED, titleColor=MUTED, gridColor=RULE, domainColor=RULE, tickColor=RULE,
                            labelFont=BODY_FONT, titleFont=BODY_FONT, labelFontSize=12, titleFontWeight='normal')
            .configure_legend(labelColor=INK, labelFont=BODY_FONT, labelFontSize=12, orient='top', title=None,
                              symbolType='stroke', symbolStrokeWidth=3)
            .configure_text(font=BODY_FONT))


def line_chart(wide, fmt, y_title, label_fmt, end_labels=True):
    # Lines with direct labels at the end and one hover readout listing every series at the hovered month.
    wide = wide[[c for c in wide.columns if c in shown]].rename(columns={'Your version': FUND_NAME})
    names = list(wide.columns)
    keys = {n: f's{i}' for i, n in enumerate(names)}
    flat = wide[names].rename(columns=keys).rename_axis('date').reset_index()
    for n, k in keys.items():
        flat[f'{k}_txt'] = wide[n].map(label_fmt).values
    long = wide[names].rename_axis('date').reset_index().melt('date', var_name='series', value_name='value')

    domain = names
    color = alt.Color('series:N', scale=alt.Scale(domain=domain, range=[COLORS[n] for n in domain]),
                      legend=alt.Legend(title=None))
    dash = alt.StrokeDash('series:N', scale=alt.Scale(domain=domain, range=[[6, 4] if n == 'Base case' else [1, 0] for n in domain]),
                          legend=None)
    x = alt.X('date:T', title=None, axis=alt.Axis(format='%Y', tickCount=12))
    y = alt.Y('value:Q', title=y_title, axis=alt.Axis(format=fmt), scale=alt.Scale(zero=False))
    hover = alt.selection_point(nearest=True, on='pointerover', fields=['date'], empty=False, clear='pointerout')

    lines = alt.Chart(long).mark_line(strokeWidth=2).encode(x=x, y=y, color=color, strokeDash=dash)
    dots = alt.Chart(long).mark_point(filled=True, size=60, stroke=PAPER, strokeWidth=2).encode(
        x=x, y=y, color=color, opacity=alt.condition(hover, alt.value(1), alt.value(0)))
    rule = alt.Chart(flat).mark_rule(color=MUTED, strokeWidth=1).encode(
        x='date:T', opacity=alt.condition(hover, alt.value(0.5), alt.value(0)),
        tooltip=[alt.Tooltip('date:T', title='Month', format='%B %Y')] +
                [alt.Tooltip(f'{k}_txt:N', title=n) for n, k in keys.items()]).add_params(hover)
    last = long[long['date'] == long['date'].max()].sort_values('value').copy()
    last['txt'] = last['value'].map(label_fmt)
    gap = 0.045 * (long['value'].max() - long['value'].min())          # keep end labels at least this far apart
    ly = list(last['value'])
    for i in range(1, len(ly)):
        ly[i] = max(ly[i], ly[i - 1] + gap)
    last['label_y'] = ly
    ends = alt.Chart(last).mark_text(align='left', dx=6, fontSize=12, color=INK).encode(
        x=x, y=alt.Y('label_y:Q'), text='txt:N')
    return lines + dots + rule + ends if end_labels else lines + dots + rule


def section(eyebrow, title):
    # Heading of a card: a small yellow label above a white title.
    st.markdown(f'<div class="eyebrow">{eyebrow}</div><div class="sec-title">{title}</div>', unsafe_allow_html=True)


tab_growth, tab_numbers, tab_years, tab_holdings, tab_saver = st.tabs(
    ['Growth of €1', 'The numbers', 'Year by year', 'What it bought', 'For a saver'])

with tab_growth:
    with st.container(border=True):
        section('Performance', 'Growth of €1')
        st.altair_chart(style(line_chart(growth, '.1f', 'value of €1 (EUR)', lambda v: f'€{v:.2f}')),
                        width='stretch', theme=None)
        st.markdown('<p class="note">All lines start at €1 on 30 June 2014 and are in euros, after trading costs and the '
                    'management fee. The ETFs pay only their own small fees, already in their prices, so the comparison '
                    'is the one a saver actually faces.</p>', unsafe_allow_html=True)

    with st.container(border=True):
        section('Risk', 'Drawdowns from previous peak')
        dd = growth / growth.cummax().clip(lower=1) - 1
        st.altair_chart(style(line_chart(dd, '.0%', 'below previous peak', lambda v: f'{v:.0%}', end_labels=False), height=240),
                        width='stretch', theme=None)
        worst = dd['Your version'].idxmin()
        st.markdown(f'<p class="note">The deepest fall for {label} was {dd["Your version"].min():.0%}, in '
                    f'{worst:%B %Y}. A saver who had invested at the previous peak would have seen that loss before '
                    f'recovering. The PPR exit penalty is what keeps savers from selling at moments like this.</p>',
                    unsafe_allow_html=True)

PCT = ['Annualised average return', 'Annualised compound return (CAGR)', 'Annualised volatility', 'Maximum drawdown',
       'Alpha (annualised)', 'Tracking error']


def fmt(measure, v):
    if pd.isna(v):
        return '–'
    return f'{v:.1%}' if measure in PCT else f'{v:.2f}'


def ledger(df, swatches=True, left=()):
    # A plain ruled table; columns listed in `left` hold text and are left-aligned.
    align = lambda c: ' style="text-align:left"' if c in left else ''
    head = ''.join(f'<th{align(c)}>{("<span class=swatch style=background:" + COLORS[c] + "></span>") if swatches and c in COLORS else ""}{html.escape(str(c))}</th>'
                   for c in df.columns)
    body = ''.join(f'<tr><td>{html.escape(str(i))}</td>' + ''.join(f'<td{align(c)}>{html.escape(str(v))}</td>' for c, v in row.items()) + '</tr>'
                   for i, row in df.iterrows())
    return f'<table class="ledger"><tr><th></th>{head}</tr>{body}</table>'


with tab_numbers:
    with st.container(border=True):
        section('Performance', 'Risk and return')
        mkt = returns['Market (IJH+IJR)']
        table = pd.DataFrame({n: S.performance(returns[n], mkt, rf_eur) for n in shown})
        table.loc[['Alpha (annualised)', 'Alpha t-statistic', 'Tracking error', 'Information ratio'], 'Market (IJH+IJR)'] = np.nan
        shown_table = table.apply(lambda col: [fmt(i, v) for i, v in col.items()]).set_axis(table.index)
        shown_table = shown_table.rename(columns={'Your version': FUND_NAME})
        st.markdown('Measured against the market benchmark, from monthly euro returns after costs and fees, July 2014 to October 2026.')
        st.markdown(ledger(shown_table), unsafe_allow_html=True)

    with st.container(border=True):
        section('Selection', 'Against the opportunity set')
        sel = S.performance(returns['Your version'], returns['Opportunity set'], rf_eur)
        sel = sel[['Beta', 'Alpha (annualised)', 'Alpha t-statistic', 'Tracking error', 'Information ratio']]
        st.markdown(f'Against the opportunity set, which holds every company in the universe with the same costs and fee, '
                    f'{label} has an alpha of **{sel["Alpha (annualised)"]:.1%}** a year (t-statistic '
                    f'{sel["Alpha t-statistic"]:.2f}) and an information ratio of **{sel["Information ratio"]:.2f}**. '
                    f'This comparison isolates the selection itself, and it is fairer than the ETF comparison, because '
                    f'both portfolios suffer the same survivorship bias.')

        vol = table.loc['Annualised volatility', 'Your version']
        sri = S.risk_class(vol)
        st.markdown(f'**Risk class.** A volatility of {vol:.1%} maps to class **{sri} of 7** on the PRIIPs scale'
                    + (' (class 5 starts at 20%, so this is close to the line).' if sri == 5 and vol < 0.21 else '.'))

    with st.expander('What these measures mean'):
        st.markdown("""
- **Annualised average return**: the mean monthly return × 12. **CAGR**: the yearly growth rate actually achieved.
- **Volatility**: how much monthly returns swing, × √12. Class 5 of 7 on the EU risk scale means 20–30%.
- **Sharpe ratio**: return above 3-month Euribor per unit of volatility.
- **Maximum drawdown**: the largest fall from a previous peak.
- **Beta**: how much the portfolio moves when the market moves 1%. Monthly, not annualised.
- **Alpha**: yearly return left over once market exposure is accounted for. A t-statistic above about 2 suggests it is not luck.
- **Tracking error** and **information ratio**: how far the portfolio strays from the benchmark, and how much extra return it earns per unit of straying.
""")

with tab_years:
    with st.container(border=True):
        section('Calendar years', 'Year-by-year returns')
        yearly = (1 + returns[shown]).groupby(returns.index.year).prod() - 1
        diff = (yearly['Your version'] - yearly['Market (IJH+IJR)']).rename('gap').rename_axis('year').reset_index()
        diff['sign'] = np.where(diff['gap'] >= 0, 'ahead', 'behind')
        diff['txt'] = diff['gap'].map(lambda v: f'{100 * v:+.1f} pts')
        bars = alt.Chart(diff).mark_bar(cornerRadiusEnd=3, size=28).encode(
            x=alt.X('year:O', title=None, axis=alt.Axis(labelAngle=0)),
            y=alt.Y('gap:Q', title='ahead of the market (percentage points)', axis=alt.Axis(format='+.0%')),
            color=alt.Color('sign:N', scale=alt.Scale(domain=['ahead', 'behind'], range=[YELLOW, '#6E7178']), legend=None),
            tooltip=[alt.Tooltip('year:O', title='Year'), alt.Tooltip('txt:N', title='Ahead of the market')])
        zero = alt.Chart(pd.DataFrame({'y': [0]})).mark_rule(color=INK, strokeWidth=1).encode(y='y:Q')
        ahead = int((diff['gap'] > 0).sum())
        st.markdown(f'{label.capitalize()} was ahead of the market in **{ahead} of {len(diff)}** calendar years. '
                    f'2014 covers July to December and 2026 January to October.')
        st.altair_chart(style(bars + zero, height=260), width='stretch', theme=None)
        table = yearly.map(lambda v: f'{v:.1%}')
        table['Ahead of the market (points)'] = diff.set_index('year')['txt'].str.replace(' pts', '')
        if is_base:
            table = table.rename(columns={'Your version': 'Our fund'})
        st.markdown(ledger(table), unsafe_allow_html=True)

with tab_holdings:
    with st.container(border=True):
        section('Portfolio', 'Holdings at each rebalance')
        picks = mine['picks']
        junes = sorted(picks['formation'].unique())
        june = st.select_slider('June', options=junes, value=junes[-1], format_func=lambda d: pd.Timestamp(d).strftime('%Y'))
        held = picks[picks['formation'] == june].sort_values('score', ascending=False)
        turnover = mine['turnover']
        t_june = turnover.get(pd.Timestamp(june) + pd.offsets.MonthEnd(0), np.nan)
        st.markdown(f"{len(held)} companies bought on {pd.Timestamp(june):%d %B %Y}, each at {1 / len(held):.1%} of the fund. "
                    + (f"Rebuilding the portfolio that June meant trading {t_june:.0%} of its value."
                       if pd.Timestamp(june) != pd.Timestamp(junes[0]) else 'This was the first purchase, from cash.'))
        view = pd.DataFrame({
            'Company': held['name'].str.replace(r'\s*/[A-Za-z]{2,3}/?\s*$', '', regex=True).str.title(), 'Ticker': held['ticker'],
            'Industry': held['industry'].map(INDUSTRY),
            'Score': held['score'].map(lambda v: f'{v:.2f}'),
            'FCF yield': held['fcf_yield'].map(lambda v: f'{v:.1%}'),
            'Organic growth': held['growth'].map(lambda v: f'{v:.1%}'),
            'ROIC': held['roic'].map(lambda v: f'{v:.0%}' if v < 5 else 'above 500%'),
            'Net debt / EBITDA': held['nd_ebitda'].map(lambda v: f'{v:.1f}x' if abs(v) >= 0.05 else '0.0x'),
        }).reset_index(drop=True)
        view.index = view.index + 1
        if not is_base:
            base_held = ours['picks'][ours['picks']['formation'] == june]
            new = set(held['ticker']) - set(base_held['ticker'])
            gone = base_held[~base_held['ticker'].isin(held['ticker'])]
            view['Versus base case'] = held['ticker'].map(lambda t: 'new' if t in new else '').values
            st.markdown(f'{len(new)} of these are not held in the base case that June'
                        + (f"; it held instead: {', '.join(gone['ticker'])}." if len(gone) else '.'))
        st.markdown(ledger(view, swatches=False, left=('Company', 'Ticker', 'Industry', 'Versus base case')), unsafe_allow_html=True)
        st.markdown('<p class="note">Measures are those known on the formation date: three-year averages of the last '
                    'fiscal years, published at least 90 days earlier. A very high ROIC means the company runs on '
                    'almost no invested capital.</p>', unsafe_allow_html=True)

with tab_saver:
    with st.container(border=True):
        section('Suitability', 'Is this fund for you?')
        st.markdown('<p class="note">Three questions. Nothing you enter is stored; the answers only decide what this page '
                    'says.</p>', unsafe_allow_html=True)
        q1, q2, q3 = st.columns(3)
        horizon = q1.radio('When might you need this money?', ['within 5 years', 'in 5 to 10 years', 'in more than 10 years'],
                           index=None, key='q_horizon')
        loss = q2.radio('What is the largest temporary fall you could sit through without selling?',
                        ['about 10%', 'about 20%', 'about 35%', '50% or more'], index=None, key='q_loss')
        irs = q3.radio('Do you pay income tax (IRS) in Portugal?', ['yes', 'no'], index=None, key='q_irs')

        dd_ours = growth['Base case'] / growth['Base case'].cummax().clip(lower=1) - 1
        worst_fall, worst_month = dd_ours.min(), dd_ours.idxmin()
        if None in (horizon, loss, irs):
            st.markdown('<p class="note">Answer all three to see whether the fund fits you.</p>', unsafe_allow_html=True)
        else:
            reasons = []
            if horizon == 'within 5 years':
                reasons.append('You may need the money within five years. Taking it out of a PPR outside the legal conditions '
                               'means paying back the tax deductions, plus 10% for each year since you received them, and a '
                               'higher tax on gains.')
            elif horizon == 'in 5 to 10 years':
                reasons.append('The fund is designed for at least ten years: an equity fund can take several years to recover '
                               'from a fall, and five to ten years leaves little room for that.')
            if loss in ('about 10%', 'about 20%'):
                reasons.append(f'You would sell after a fall of {loss[6:]}. In the backtest the fund fell {abs(worst_fall):.0%} '
                               f'from its peak (to {worst_month:%B %Y}), and the fund is rated 5 of 7 on the EU risk scale: '
                               f'falls of 35% to 50% are possible in a severe bear market.')
            if reasons:
                st.markdown('<div class="state" style="border-left-color:#E8705F"><b>This fund is probably not for you.</b> '
                            + ' '.join(reasons) + ' A defensive or balanced PPR, with less in shares, suits you better.</div>',
                            unsafe_allow_html=True)
            else:
                text = ('<b>On these answers, the fund fits the saver it was designed for:</b> a long horizon, and the nerve to '
                        f'hold through falls like the {abs(worst_fall):.0%} drop of {worst_month:%B %Y}.')
                if loss == 'about 35%':
                    text += ' Your limit is close to that worst fall, so be honest with yourself about how it would feel.'
                if irs == 'no':
                    text += (' Without Portuguese income tax you cannot use the 20% deduction, so saver A below gets no refunds: '
                             'the PPR still lowers the tax on gains to 8%, but its main advantage is gone.')
                st.markdown(f'<div class="state" style="border-left-color:#FFC93C">{text}</div>', unsafe_allow_html=True)

    with st.container(border=True):
        section('Outcome', 'What a saver ends up with')
        s1, s2 = st.columns(2)
        yearly = s1.slider('Paid in each year', 500, 5000, step=100, value=S.PPR_CONTRIBUTION, format='€%d',
                           key='yearly', help='Paid in twelve monthly instalments.')
        band = s2.radio('Age of the saver', [400, 350, 300], horizontal=True,
                        format_func=lambda c: {400: 'below 35', 350: '35 to 50', 300: 'above 50'}[c],
                        help='The 20% IRS deduction is capped at €400, €350 or €300 a year depending on age.')
        deduct = 0.0 if irs == 'no' else S.PPR_DEDUCTION
        refund = min(deduct * yearly, band)
        st.markdown(f'<p class="note">Age only changes the cap on the tax deduction, so it affects saver A only. At '
                    f'€{yearly:,} a year, saver A gets <b>€{refund:,.0f}</b> back each year'
                    + (' (no IRS, so no deduction).' if irs == 'no' else
                       f' ({refund / yearly:.0%} of what they pay in{", capped for this age" if refund < deduct * yearly else ""}).')
                    + '</p>', unsafe_allow_html=True)

        st.markdown(f'Three savers each put **€{yearly:,} a year** aside, in monthly instalments, from July 2014 to October 2026. '
                    'They pay the same out of their own pocket; only the wrapper and the investment differ.')
        path_a, a = S.saver(returns['Your version'], deduction=deduct, cap=band, exit_tax=S.TAX_PPR_EXIT, yearly=yearly)
        path_b, b = S.saver(returns['Your version'], yearly=yearly)
        path_c, c = S.saver(returns['Market (IJH+IJR)'], yearly=yearly)
        who = 'Our fund' if is_base else 'Your version'
        savers = pd.DataFrame({f'A. {who} through the PPR': a, f'B. {who}, ordinary account': b, 'C. ETFs, ordinary account': c})
        savers.loc['Wealth per euro paid in'] = savers.loc['Wealth after tax'] / savers.loc['Paid in by the saver']
        shown_savers = savers.apply(lambda col: [f'{v:.2f}' if i == 'Wealth per euro paid in' else f'€{v:,.0f}'
                                                 for i, v in col.items()]).set_axis(savers.index)
        st.markdown(ledger(shown_savers, swatches=False), unsafe_allow_html=True)
        st.markdown(f"<div class='prose'><p>The PPR adds <b>€{a['Wealth after tax'] - b['Wealth after tax']:,.0f}</b> on the "
                    f"same investment: {'the tax refunds are reinvested, and ' if deduct else ''}gains are taxed at 8% instead "
                    f"of 28%. Against the ETFs in an ordinary account, saver A ends "
                    f"<b>€{a['Wealth after tax'] - c['Wealth after tax']:,.0f}</b> ahead. The illustration assumes the "
                    f"saver redeems everything in October 2026 under the legal conditions (for example retirement); a younger "
                    f"saver could not yet do so without penalty. US-listed ETFs such as IJH and IJR stand in for the UCITS "
                    f"equivalents an EU saver would actually buy.</p></div>", unsafe_allow_html=True)

with st.expander('Limits of this backtest'):
    st.markdown("""
- **What you can change.** The app changes the assumptions our group tested in its sensitivity analysis. Everything else
  (the size band, the liquidity floor, the 90-day reporting lag, the leverage and acquisition limits and the sample
  period) stays at the values of the rule we froze on 28 November 2026.
- **Survivorship bias.** The universe holds only companies still listed today, so firms that were later taken over or
  went bankrupt never enter the backtest. This flatters every version against the ETFs, but not against the
  opportunity set, which suffers from the same bias.
- **Simplifications.** Dividends are counted before US withholding tax, SEC figures may include later restatements,
  and trading costs are a flat 0.20% of each euro traded.
- **How it was built.** The calculations are our notebook's functions and its data; the code, and a test that checks
  every number against the notebook, are in the GitHub repository linked below.
""")

st.divider()
st.markdown(f'<p class="note">A backtest, not a promise: past results, simulated with free data, do not predict '
            f'future returns, and nothing here is investment advice. Built by Group AC for 2270 Financial Modeling '
            f'at Nova SBE, with help from Claude (Anthropic) for the code.'
            + (f' Source code: <a href="{REPO_URL}">{REPO_URL}</a>.' if REPO_URL else '') + '</p>',
            unsafe_allow_html=True)
