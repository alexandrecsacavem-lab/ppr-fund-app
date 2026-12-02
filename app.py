"""
PPR Quality Small & Mid-Cap Fund: an interactive version of the group notebook's backtest.

All calculations come from strategy.py, which copies the notebook's functions; the data are the notebook's own,
exported after a full run. Run locally with:  streamlit run app.py
"""
import html
import json
import pathlib

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

import importlib

import hero
import hero_code
import hero_line
import strategy as S

importlib.reload(hero)          # Streamlit Cloud can keep an old copy of hero.py after an update
importlib.reload(hero_code)
importlib.reload(hero_line)

HERO = 'line'       # opening animation: 'line' (the fund's line), 'code' (coin stacks), 'video' (AI video) or None
REPO_URL = 'https://github.com/diogoalves-jpg/ppr-fund-app'
NOTEBOOK_NAME = 'FM_Group_AC_v3.ipynb'

st.set_page_config(page_title='PPR Quality Small & Mid-Cap Fund · backtest', layout='wide',
                   initial_sidebar_state='auto')

# --- Look and feel ----------------------------------------------------------------------------------------
# Tokens: see DESIGN.md. The accent is the fund and nothing else; green and red only mark better and worse.
# Two looks, switched at the top of the page: dark (gold on black) and light (deep gold on white).
st.session_state.setdefault('light', False)
LIGHT = st.session_state['light']
if not LIGHT:
    BG, S1, S2, S3 = '#000000', '#1C1C1E', '#2C2C2E', '#3A3A3C'
    T1, T2, T3, T4 = '#F5F5F7', '#D1D1D6', '#8E8E93', '#636366'
    ACCENT, POS, NEG = '#FFC93C', '#30D158', '#FF453A'
    HAIR, GRID, RULE_HOVER, ZERO = 'rgba(255,255,255,0.08)', 'rgba(255,255,255,0.06)', 'rgba(255,255,255,0.18)', 'rgba(255,255,255,0.3)'
    BENCH1, BENCH2, BEHIND, ACC_RGB = '#8E8E93', 'rgba(235,235,245,0.62)', '#48484A', '255,201,60'
else:
    BG, S1, S2, S3 = '#F5F5F7', '#FFFFFF', '#F2F2F7', '#E5E5EA'
    T1, T2, T3, T4 = '#1D1D1F', '#3A3A3C', '#6E6E73', '#AEAEB2'
    ACCENT, POS, NEG = '#D99A00', '#1B7F3B', '#C9302C'
    HAIR, GRID, RULE_HOVER, ZERO = 'rgba(0,0,0,0.08)', 'rgba(0,0,0,0.06)', 'rgba(0,0,0,0.18)', 'rgba(0,0,0,0.3)'
    BENCH1, BENCH2, BEHIND, ACC_RGB = '#AEAEB2', '#636366', '#D1D1D6', '217,154,0'
INK, MUTED, RULE, PAPER = T1, T3, HAIR, BG                          # older names, still used by the charts
YELLOW = ACCENT
BODY_FONT = 'Inter'                                                 # charts (replaced in the chart restyle)
FONT = '-apple-system, BlinkMacSystemFont, "SF Pro Text", "Inter", system-ui, sans-serif'
DISPLAY = '-apple-system, BlinkMacSystemFont, "SF Pro Display", "Inter Tight", "Inter", system-ui, sans-serif'
COLORS = {'Your version': ACCENT, 'Opportunity set': BENCH1, 'Market (IJH+IJR)': BENCH2, 'Base case': ACCENT}
INDUSTRY = {'BusEq': 'Business equipment & software', 'Chems': 'Chemicals', 'Durbl': 'Consumer durables',
            'Enrgy': 'Energy', 'Hlth': 'Healthcare', 'Manuf': 'Manufacturing', 'NoDur': 'Consumer staples',
            'Other': 'Other', 'Shops': 'Retail & wholesale', 'Telcm': 'Telecoms', 'Utils': 'Utilities'}

HERE = pathlib.Path(__file__).parent
CSS = (HERE / 'style.css').read_text().replace('/*FONT*/', FONT).replace('/*DISPLAY*/', DISPLAY)
st.markdown(f'<style>{CSS}</style>', unsafe_allow_html=True)
if LIGHT:
    st.markdown(f"""<style>:root {{
  --bg: {BG}; --side: #FFFFFF; --s1: {S1}; --s2: {S2}; --s3: {S3}; --hair: {HAIR};
  --t1: {T1}; --t2: {T2}; --t3: {T3}; --t4: {T4};
  --acc: {ACCENT}; --acc-soft: rgba({ACC_RGB},0.16); --acc-text: #A87300;
  --pos: {POS}; --pos-soft: rgba(52,199,89,0.14); --neg: {NEG}; --neg-soft: rgba(255,59,48,0.10);
  --seg-on: #FFFFFF; --hover: rgba(0,0,0,0.03); --glass: rgba(255,255,255,0.72); --lift: rgba(255,255,255,0);
}}
[data-testid="stApp"], [data-testid="stHeader"] {{ color: {T1}; }}
[data-testid="stSidebar"] {{ border-right: 1px solid rgba(0,0,0,0.08); }}
[data-testid="stHeader"] button, [data-testid="stSidebarCollapseButton"] button {{ color: {T3}; }}
:is(.st-key-lookback, .st-key-band) [data-testid="stButtonGroup"] button[aria-checked="true"] {{ box-shadow: 0 1px 3px rgba(0,0,0,0.12); }}
[data-testid="stTooltipContent"], [data-testid="stTooltipContent"] * {{ color: {T2} !important; }}
</style>""", unsafe_allow_html=True)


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
CHANGED = [k for k in BASE if st.session_state[k] != BASE[k]]


def row(label, key=None, value='', hint=None):
    # One settings row: the label on the left, the current value on the right (yellow once it differs from the base).
    tip = (f'<span class="hint" tabindex="0" role="img" aria-label="{html.escape(hint)}" '
           f'data-tip="{html.escape(hint)}">?</span>') if hint else ''
    cls = 'val num changed' if key in CHANGED else 'val num'
    st.markdown(f'<div class="srow"><span class="slabel">{label}{tip}</span><span class="{cls}">{value}</span></div>',
                unsafe_allow_html=True)


def setting(kind, label, key, shown, hint=None, **kw):
    # A labelled control whose own label is hidden: the row above carries the label and the value.
    row(label, key, shown, hint)
    return kind(label, key=key, label_visibility='collapsed', **kw)


with st.sidebar:
    with st.container(key='side_head', horizontal=True, vertical_alignment='center', gap='small'):
        n = len(CHANGED)
        status = ('<span class="status">Base case</span>' if not n else
                  f'<span class="status changed">{n} change{"s" if n > 1 else ""}</span>')
        st.markdown(f'<div class="side-head"><span class="side-title">Strategy</span>{status}</div>',
                    unsafe_allow_html=True)
        st.button('Reset', on_click=reset, type='tertiary', disabled=at_base, key='reset')

    st.markdown('<div class="group-title">Scoring weights</div>', unsafe_allow_html=True)
    with st.container(key='grp_weights'):
        ss = st.session_state
        setting(st.slider, 'FCF yield', 'w_fcf', f"{ss['w_fcf']}%", min_value=0, max_value=100, step=5)
        setting(st.slider, 'Organic revenue growth', 'w_growth', f"{ss['w_growth']}%", min_value=0, max_value=100, step=5)
        setting(st.slider, 'Return on invested capital', 'w_roic', f"{ss['w_roic']}%", min_value=0, max_value=100, step=5)
        setting(st.slider, 'Low leverage (net debt / EBITDA)', 'w_debt', f"{ss['w_debt']}%", min_value=0, max_value=100,
                step=5, hint='Not scored in the base case; leverage is a gate (net debt / EBITDA of 3x or less).')
        st.markdown('<p class="side-note">Percentile ranks within each industry. Weights are normalised to 100%.</p>',
                    unsafe_allow_html=True)

    def group(title, key, keys):
        return st.expander(title, expanded=any(k in CHANGED for k in keys), key=key)

    with group('Eligibility', 'grp_elig', ['lookback', 'fcf_years', 'sbc', 'ai']):
        row('Measurement window', 'lookback')
        st.segmented_control('Measurement window', [3, 1], key='lookback', required=True, label_visibility='collapsed',
                             width='stretch',
                             format_func=lambda v: '3-year average' if v == 3 else 'Latest year')
        setting(st.slider, 'Years of positive FCF required', 'fcf_years', str(ss['fcf_years']),
                hint='With a latest-year window, FCF must be positive in that year.',
                min_value=1, max_value=3, disabled=ss['lookback'] == 1)
        st.toggle('Deduct stock-based compensation from FCF', key='sbc')
        st.toggle('Exclude AI-exposed sectors (from June 2023)', key='ai',
                  help='IT services, staffing, advertising, consulting, publishing and education.')

    with group('Portfolio construction', 'grp_port', ['n_stocks', 'max_ind']):
        setting(st.slider, 'Holdings', 'n_stocks', str(ss['n_stocks']), min_value=20, max_value=60, step=5)
        setting(st.slider, 'Maximum holdings per industry', 'max_ind', str(ss['max_ind']), min_value=3, max_value=20)
        st.markdown(f"<p class='side-note'>Industry cap: {ss['max_ind'] / ss['n_stocks']:.0%} of the portfolio "
                    f"at each rebalance.</p>", unsafe_allow_html=True)

    with group('Costs and currency', 'grp_costs', ['cost_bp', 'fee_bp', 'hedged']):
        setting(st.select_slider, 'Transaction cost (per side)', 'cost_bp', pct(ss['cost_bp']),
                options=list(range(0, 105, 5)), format_func=pct)
        setting(st.select_slider, 'Management fee (p.a.)', 'fee_bp', pct(ss['fee_bp']),
                options=list(range(0, 255, 5)), format_func=pct)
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
with st.container(key='masthead', horizontal=True, vertical_alignment='center'):
    st.markdown('<p class="kicker">Nova SBE, Financial Modeling 2270, Group AC</p>', unsafe_allow_html=True)
    st.toggle('Light mode', key='light')
st.markdown('<h1 class="headline">A <span class="hl">quality</span> <span class="hl">small &amp; mid-cap</span> fund for '
            'Portuguese retirement savers.</h1>',
            unsafe_allow_html=True)
st.markdown(
    '<p class="lead"><span class="first">Every June the fund ranks US companies worth $0.5–10bn against their industry '
    'peers on free-cash-flow yield, organic growth and return on capital, keeps only those that pass its quality '
    'gates, and buys the best 40 at equal weights.</span> It is held through a PPR, so savers get the tax deduction on '
    'the way in and pay 8% on the way out. This page reruns the backtest from July 2014 to October 2026: change the '
    'rule on the left and see what would have happened.</p>', unsafe_allow_html=True)

# --- Opening animation, right after the introduction -------------------------------------------------
_last_beat = (f'€1 <em>→</em> €{_g.iloc[-1]:.2f}', f'{_cagr:.1%} a year after all costs, {_g.index[0]:%Y}–{_g.index[-1]:%Y}.')
_picked = (f'40 companies worth $0.5–10bn, chosen from <span style="white-space:nowrap">'
           f'{_sizes.min():,}–{_sizes.max():,}</span> each year.')
with st.container(key='sec_hero'):
    if HERO == 'line':
        hero_line.render(
            beats=[('Built for the long run.', 'A PPR fund for Portuguese retirement savers.'),
                   ('US small and mid caps.', _picked),
                   ('Chosen on quality, every June.', 'Ranked on free cash flow, organic growth and return on capital.')],
            final_caption=_last_beat[1], growth=_g, market=(1 + ours['market_eur']).cumprod(),
            theme=dict(bg=BG, t1=T1, t2=T2, t3=T3, t4=('#AEAEB2' if LIGHT else '#636366'),
                       hair=HAIR, acc=ACCENT, acc_rgb=ACC_RGB, mkt=BENCH2))
    elif HERO == 'code':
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


# --- Where the reader stands, and the headline figures ------------------------------------------------------
growth = (1 + returns).cumprod()
start = returns.index[0] - pd.offsets.MonthEnd(1)
growth = pd.concat([pd.DataFrame(1.0, index=[start], columns=returns.columns), growth])
cagr_of = lambda name: (1 + returns[name]).prod() ** (12 / len(returns[name])) - 1

# Live check: the base case, rerun here, must reproduce the performance table the notebook saved
nb_fund = data['results_base']['Fund'].astype(float)
check_gap = (ours['stats'][nb_fund.index] - nb_fund).abs().max()
run_date = data['meta'].get('run_date', 'an unknown date')


def pill(diff, unit, against):
    # A delta badge: ▲ and green when ahead, ▼ and red when behind; the sign is always written out too.
    up = diff >= 0
    txt = f'{diff:+.1f} pp' if unit == 'pp' else (f'+€{diff:.2f}' if up else f'−€{abs(diff):.2f}')
    return f'<span class="delta {"up" if up else "down"} num">{"▲" if up else "▼"} {txt} vs {against}</span>'


with st.container(key='sec_kpis'):
    if is_base:
        st.markdown('<div class="state">Base case: the rule as frozen on 28 November 2026, as reported in the notebook and the prospectus.</div>', unsafe_allow_html=True)
    else:
        hedge_note = (' The market and the opportunity set are hedged as well; the base case remains unhedged.' if controls['hedged'] else '')
        st.markdown(f'<div class="state adjusted">Adjusted: {"; ".join(describe_changes(controls))}. The base case is shown as a dashed line.{hedge_note}</div>',
                    unsafe_allow_html=True)

    fewest = int(mine['stats']['Fewest stocks held in a June'])
    if fewest < controls['n_stocks']:
        st.warning(f"In some Junes, the gates and the industry limit left fewer companies than the {controls['n_stocks']} "
                   f"you asked for, so the fund held as few as {fewest} stocks.")
    if check_gap >= 1e-9:
        st.warning(f'The base case no longer matches the notebook (largest difference {check_gap:.1e}). The figures on this page '
                   f'should not be used until this is fixed.')

    order = ['Your version'] + ([] if is_base else ['Base case']) + ['Opportunity set', 'Market (IJH+IJR)']
    names = {'Your version': FUND_NAME, 'Base case': 'Base case', 'Opportunity set': 'Opportunity set (whole universe)',
             'Market (IJH+IJR)': 'Market: S&P 400 + 600 ETFs'}
    mkt_cagr = cagr_of('Market (IJH+IJR)')
    prev_kpi = st.session_state.get('_kpi', {})                      # values shown on the previous run
    now_kpi = {}
    cards = []
    for name in order:
        cagr, end = cagr_of(name), growth[name].iloc[-1]
        badges = '' if name == 'Market (IJH+IJR)' else pill((cagr - mkt_cagr) * 100, 'pp', 'market')
        if name == 'Your version' and not is_base:
            badges += pill(end - growth['Base case'].iloc[-1], 'eur', 'base')
        cls = {'Your version': '' if is_base else ' mine', 'Base case': ' base'}.get(name, '')
        dot = {'Your version': ACCENT, 'Base case': T4, 'Opportunity set': BENCH1, 'Market (IJH+IJR)': BENCH2}[name]
        now_kpi[name] = round(float(end), 4)
        moved = name in prev_kpi and abs(prev_kpi[name] - now_kpi[name]) >= 0.005
        frm = f' data-from="{prev_kpi[name]:.4f}"' if moved else ''
        cards.append(f'<div class="kpi{cls}"><div class="kpi-label"><span class="dot" style="background:{dot}"></span>'
                     f'{names[name]}</div><div class="kpi-num num" data-kpi="{name}" data-v="{end:.4f}"{frm}>€{end:.2f}</div>'
                     f'<div class="kpi-sub num">{cagr:.1%} a year</div><div class="badges">{badges}</div></div>')
    st.markdown(f'<div class="kpis n{len(cards)}">' + ''.join(cards) + '</div>', unsafe_allow_html=True)
    st.session_state['_kpi'] = now_kpi
    bar_text = (f'{FUND_NAME} <b>€{growth["Your version"].iloc[-1]:.2f}</b> '
                + pill((cagr_of('Your version') - mkt_cagr) * 100, 'pp', 'market'))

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
with st.container(key='sec_story'):
    st.markdown('<div class="prose"><p><span class="verdict">' + lines[0] + '</span> ' + ' '.join(lines[1:]) + '</p></div>',
                unsafe_allow_html=True)


# --- Charts -----------------------------------------------------------------------------------------------
LINE = {'Your version': (ACCENT, 2.5, 1.0, [1, 0]), 'Our fund': (ACCENT, 2.5, 1.0, [1, 0]),
        'Opportunity set': (BENCH1, 1.5, 1.0, [1, 0]), 'Market (IJH+IJR)': (BENCH2, 1.5, 1.0, [1, 0]),
        'Base case': (ACCENT, 1.5, 0.5, [5, 4])}                    # colour, width, opacity, dash


def style(chart, height=320):
    # One look for every chart: no axis titles (units go in the card's subtitle), quiet y grid, no ticks or domain.
    return (chart.properties(height=height, background='transparent',
                             padding={'left': 0, 'top': 8, 'right': 64, 'bottom': 8})
            .configure_view(stroke=None)
            .configure_axis(labelColor=T3, labelFont=FONT, labelFontSize=12, labelFontWeight=500, title=None,
                            domain=False, ticks=False, labelPadding=8, labelAngle=0)
            .configure_axisX(grid=False)
            .configure_axisY(grid=True, gridColor=GRID, tickCount=5)
            .configure_legend(disable=True)
            .configure_text(font=FONT))


def legend(names):
    # The chart's key, in HTML above it: a dot and a name per line (dashed lines get a dashed swatch).
    items = ''.join(f'<span class="lg"><span class="lg-dot{" dash" if n == "Base case" else ""}" '
                    f'style="background:{LINE[n][0]}"></span>{html.escape(n)}</span>' for n in names)
    st.markdown(f'<div class="legend">{items}</div>', unsafe_allow_html=True)


def line_chart(wide, label_fmt, y_axis, end_labels=True, height=320, area=None, mark_worst=False):
    # Lines with direct labels at the end and one hover readout listing every series at the hovered month.
    # area='below' fills under the fund's line to the bottom of the chart; area='zero' fills from 0 down to it.
    wide = wide[[c for c in wide.columns if c in shown]].rename(columns={'Your version': FUND_NAME})
    names = list(wide.columns)
    keys = {n: f's{i}' for i, n in enumerate(names)}
    flat = wide[names].rename(columns=keys).rename_axis('date').reset_index()
    for n, k in keys.items():
        flat[f'{k}_txt'] = wide[n].map(label_fmt).values
    long = wide[names].rename_axis('date').reset_index().melt('date', var_name='series', value_name='value')
    sc = lambda i: alt.Scale(domain=names, range=[LINE[n][i] for n in names])

    x = alt.X('date:T', axis=alt.Axis(format='%Y', tickCount=7, grid=False))
    y = alt.Y('value:Q', axis=y_axis, scale=alt.Scale(zero=False), stack=None)
    hover = alt.selection_point(nearest=True, on='pointerover', fields=['date'], empty=False, clear='pointerout')
    layers = []
    fund = long[long['series'] == FUND_NAME]
    if area == 'below':
        layers.append(alt.Chart(fund).mark_area(clip=True, interpolate='monotone', color=alt.Gradient(
            gradient='linear', x1=1, x2=1, y1=1, y2=0,
            stops=[alt.GradientStop(color=f'rgba({ACC_RGB},0)', offset=0),
                   alt.GradientStop(color=f'rgba({ACC_RGB},0.22)', offset=1)])).encode(x=x, y=y, y2=alt.value(height)))
    elif area == 'zero':
        layers.append(alt.Chart(fund).mark_area(color=ACCENT, opacity=0.10, interpolate='monotone').encode(
            x=x, y=y, y2=alt.datum(0)))
    lines = alt.Chart(long).mark_line(strokeCap='round', strokeJoin='round', interpolate='monotone').encode(
        x=x, y=y, color=alt.Color('series:N', scale=sc(0), legend=None),
        strokeWidth=alt.StrokeWidth('series:N', scale=sc(1), legend=None),
        opacity=alt.Opacity('series:N', scale=sc(2), legend=None),
        strokeDash=alt.StrokeDash('series:N', scale=sc(3), legend=None),
        order=alt.Order('rank:Q'))
    layers.append(lines.transform_calculate(rank=f'datum.series == "{FUND_NAME}" ? 9 : 0'))
    rule = alt.Chart(flat).mark_rule(color=RULE_HOVER, strokeWidth=1).encode(
        x='date:T', opacity=alt.condition(hover, alt.value(1), alt.value(0)),
        tooltip=[alt.Tooltip('date:T', title='Month', format='%B %Y')] +
                [alt.Tooltip(f'{k}_txt:N', title=n) for n, k in keys.items()]).add_params(hover)
    dots = alt.Chart(long).mark_point(filled=True, size=49, stroke=BG, strokeWidth=2, opacity=1).encode(
        x=x, y=y, color=alt.Color('series:N', scale=sc(0), legend=None),
        opacity=alt.condition(hover, alt.value(1), alt.value(0)))
    layers += [rule, dots]
    if end_labels:
        last = long[long['date'] == long['date'].max()].sort_values('value').copy()
        last['txt'] = last['value'].map(label_fmt)
        gap = 0.05 * (long['value'].max() - long['value'].min())          # keep end labels at least this far apart
        ly = list(last['value'])
        for i in range(1, len(ly)):
            ly[i] = max(ly[i], ly[i - 1] + gap)
        last['label_y'] = ly
        layers.append(alt.Chart(last).mark_text(align='left', dx=8, fontSize=12, fontWeight=600).encode(
            x=x, y=alt.Y('label_y:Q'), text='txt:N', color=alt.Color('series:N', scale=sc(0), legend=None)))
    if mark_worst:
        w = fund.loc[[fund['value'].idxmin()]].copy()
        w['txt'] = f"{w['value'].iloc[0]:.0%}, {w['date'].iloc[0]:%B %Y}"
        layers.append(alt.Chart(w).mark_point(filled=True, size=49, color=ACCENT, stroke=BG, strokeWidth=2, opacity=1)
                      .encode(x=x, y=y))
        layers.append(alt.Chart(w).mark_text(align='left', baseline='middle', dx=10, fontSize=12, fontWeight=500, color=T2)
                      .encode(x=x, y=y, text='txt:N'))
    return alt.layer(*layers), names


def card(key, title, sub=None):
    # A page card: title, optional one-line subtitle (where the unit goes), then whatever is put inside it.
    c = st.container(key=f'card_{key}')
    c.markdown(f'<div class="card-head"><div class="card-title">{title}</div>'
               + (f'<div class="card-sub">{sub}</div>' if sub else '') + '</div>', unsafe_allow_html=True)
    return c


with st.container(key='sec_tabs'):
    tab_growth, tab_numbers, tab_years, tab_holdings, tab_saver = st.tabs(
        ['Growth of €1', 'The numbers', 'Year by year', 'What it bought', 'For a saver'])

with tab_growth:
    with card('growth', 'Growth of €1', 'Value of €1, in euros'):
        chart, names = line_chart(growth, lambda v: f'€{v:.2f}', alt.Axis(labelExpr="'€' + datum.label"), area='below')
        legend(names)
        st.altair_chart(style(chart), width='stretch', theme=None)
        st.markdown('<p class="note">All lines start at €1 on 30 June 2014 and are in euros, after trading costs and the '
                    'management fee. The ETFs pay only their own small fees, already in their prices, so the comparison '
                    'is the one a saver actually faces.</p>', unsafe_allow_html=True)

    with card('drawdown', 'Drawdowns from previous peak', 'Fall below the previous peak'):
        dd = growth / growth.cummax().clip(lower=1) - 1
        chart, names = line_chart(dd, lambda v: f'{v:.0%}', alt.Axis(format='.0%'), end_labels=False, area='zero',
                                  mark_worst=True)
        legend(names)
        st.altair_chart(style(chart, height=240), width='stretch', theme=None)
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


FUND_COLS = ('Your version', 'Our fund')


def ledger(df, swatches=True, left=(), cells=None, rank=False, tall=False):
    # An Apple-style list table: hairlines between rows only, numbers right-aligned in tabular figures, the fund's
    # column in the primary colour. `cells` maps a column to a function returning the cell's HTML.
    cells = cells or {}
    def th(c):
        dot = (f'<span class="lg-dot" style="background:{LINE[c][0]}"></span>' if swatches and c in LINE else '')
        return f'<th class="{"l" if c in left else ""}">{dot}{html.escape(str(c))}</th>'
    def td(c, v):
        cls = ('l ' if c in left else '') + ('fund' if str(c) in FUND_COLS or str(c).startswith('A. ') else '')
        body = cells[c](v) if c in cells else html.escape(str(v))
        return f'<td class="{cls}">{body}</td>'
    head = ''.join(th(c) for c in df.columns)
    body = ''.join(f'<tr><td class="{"rank" if rank else "l name"}">{html.escape(str(i))}</td>'
                   + ''.join(td(c, v) for c, v in row.items()) + '</tr>' for i, row in df.iterrows())
    return (f'<div class="tbl{" tall" if tall else ""}"><table class="ledger"><thead><tr><th></th>{head}</tr></thead>'
            f'<tbody>{body}</tbody></table></div>')


with tab_numbers:
    with card('risk', 'Risk and return'):
        mkt = returns['Market (IJH+IJR)']
        table = pd.DataFrame({n: S.performance(returns[n], mkt, rf_eur) for n in shown})
        table.loc[['Alpha (annualised)', 'Alpha t-statistic', 'Tracking error', 'Information ratio'], 'Market (IJH+IJR)'] = np.nan
        shown_table = table.apply(lambda col: [fmt(i, v) for i, v in col.items()]).set_axis(table.index)
        shown_table = shown_table.rename(columns={'Your version': FUND_NAME})
        st.markdown('Measured against the market benchmark, from monthly euro returns after costs and fees, July 2014 to October 2026.')
        st.markdown(ledger(shown_table), unsafe_allow_html=True)

    with card('selection', 'Against the opportunity set'):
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
    with card('years', 'Year-by-year returns', 'Ahead of the market, in percentage points'):
        yearly = (1 + returns[shown]).groupby(returns.index.year).prod() - 1
        diff = (yearly['Your version'] - yearly['Market (IJH+IJR)']).rename('gap').rename_axis('year').reset_index()
        diff['sign'] = np.where(diff['gap'] >= 0, 'ahead', 'behind')
        diff['txt'] = diff['gap'].map(lambda v: f'{100 * v:+.1f} pts')
        bars = alt.Chart(diff).mark_bar(cornerRadius=6).encode(
            x=alt.X('year:O', scale=alt.Scale(paddingInner=0.4, paddingOuter=0.2), axis=alt.Axis(labelOverlap='parity')),
            y=alt.Y('gap:Q', axis=alt.Axis(format='+.0%')),
            color=alt.Color('sign:N', scale=alt.Scale(domain=['ahead', 'behind'], range=[ACCENT, BEHIND]), legend=None),
            tooltip=[alt.Tooltip('year:O', title='Year'), alt.Tooltip('txt:N', title='Ahead of the market')])
        zero = alt.Chart(pd.DataFrame({'y': [0]})).mark_rule(color=ZERO, strokeWidth=1).encode(y='y:Q')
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
    with card('holdings', 'Holdings at each rebalance'):
        picks = mine['picks']
        junes = sorted(picks['formation'].unique())
        if st.session_state.get('june') not in junes:
            st.session_state['june'] = junes[-1]
        june = setting(st.select_slider, 'June', 'june', f"{pd.Timestamp(st.session_state['june']):%Y}", options=junes,
                       format_func=lambda d: pd.Timestamp(d).strftime('%Y'))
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
        chip = lambda t: f'<span class="chip">{html.escape(t)}</span>'
        bar = lambda v: (f'<span class="score"><span class="bar"><span style="width:{max(0.0, min(1.0, float(v))) * 100:.0f}%">'
                         f'</span></span>{v}</span>')
        st.markdown(ledger(view, swatches=False, left=('Company', 'Ticker', 'Industry', 'Versus base case'),
                           cells={'Ticker': chip, 'Score': bar}, rank=True, tall=True), unsafe_allow_html=True)
        st.markdown('<p class="note">Measures are those known on the formation date: three-year averages of the last '
                    'fiscal years, published at least 90 days earlier. A very high ROIC means the company runs on '
                    'almost no invested capital.</p>', unsafe_allow_html=True)

with tab_saver:
    with card('suitability', 'Is this fund for you?'):
        st.markdown('<p class="note">Three questions. Nothing you enter is stored; the answers only decide what this page '
                    'says.</p>', unsafe_allow_html=True)
        horizon = st.pills('When might you need this money?', ['within 5 years', 'in 5 to 10 years', 'in more than 10 years'],
                           key='q_horizon')
        loss = st.pills('What is the largest temporary fall you could sit through without selling?',
                        ['about 10%', 'about 20%', 'about 35%', '50% or more'], key='q_loss')
        irs = st.pills('Do you pay income tax (IRS) in Portugal?', ['yes', 'no'], key='q_irs')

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
                st.markdown('<div class="verdict-card no"><div class="v-title">This fund is probably not for you.</div>'
                            '<div class="v-body">' + ' '.join(reasons)
                            + ' A defensive or balanced PPR, with less in shares, suits you better.</div></div>',
                            unsafe_allow_html=True)
            else:
                text = ('a long horizon, and the nerve to '
                        f'hold through falls like the {abs(worst_fall):.0%} drop of {worst_month:%B %Y}.')
                if loss == 'about 35%':
                    text += ' Your limit is close to that worst fall, so be honest with yourself about how it would feel.'
                if irs == 'no':
                    text += (' Without Portuguese income tax you cannot use the 20% deduction, so saver A below gets no refunds: '
                             'the PPR still lowers the tax on gains to 8%, but its main advantage is gone.')
                st.markdown('<div class="verdict-card yes"><div class="v-title">On these answers, the fund fits the saver it was '
                            f'designed for:</div><div class="v-body">{text}</div></div>', unsafe_allow_html=True)

    with card('outcome', 'What a saver ends up with'):
        st.session_state.setdefault('yearly', S.PPR_CONTRIBUTION)
        st.session_state.setdefault('band', 400)
        s1, s2 = st.columns(2, gap='large')
        with s1:
            yearly = setting(st.slider, 'Paid in each year', 'yearly', f"€{st.session_state['yearly']:,}",
                             hint='Paid in twelve monthly instalments.', min_value=500, max_value=5000, step=100)
        with s2:
            row('Age of the saver', None, '', 'The 20% IRS deduction is capped at €400, €350 or €300 a year depending on age.')
            band = st.segmented_control('Age of the saver', [400, 350, 300], key='band', required=True, width='stretch',
                                        format_func=lambda c: {400: 'below 35', 350: '35 to 50', 300: 'above 50'}[c],
                                        label_visibility='collapsed')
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
        top = savers.loc['Wealth after tax'].max()
        tint = [ACCENT, BENCH1, BENCH2]
        boxes = ''.join(
            f'<div class="saver{" a" if i == 0 else ""}"><div class="s-name">{html.escape(n)}</div>'
            f'<div class="s-num num">€{savers.loc["Wealth after tax", n]:,.0f}</div>'
            f'<div class="s-sub num">€{savers.loc["Wealth per euro paid in", n]:.2f} per €1 paid in</div>'
            f'<div class="s-bar"><span style="width:{savers.loc["Wealth after tax", n] / top * 100:.1f}%;background:{tint[i]}">'
            f'</span></div></div>' for i, n in enumerate(savers.columns))
        st.markdown(f'<div class="savers">{boxes}</div>', unsafe_allow_html=True)
        with st.expander('Full breakdown', key='saver_table'):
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

reconciled = (f'Base case reconciled to the notebook on every load, with data from the notebook run of {run_date}.'
              if check_gap < 1e-9 else '')
with st.container(key='sec_footer'):
    st.markdown(f'<footer class="foot"><p>A backtest, not a promise: past results, simulated with free data, do not predict '
                f'future returns, and nothing here is investment advice. Built by Group AC for 2270 Financial Modeling '
                f'at Nova SBE, with help from Claude (Anthropic) for the code.'
                + (f' Source code: <a href="{REPO_URL}">{REPO_URL}</a>.' if REPO_URL else '') + f'</p><p>{reconciled}</p></footer>',
                unsafe_allow_html=True)


# --- Small behaviours in the page: number transitions when settings change, and the sticky summary bar ------------
with st.container(key='behaviour'):
    components.html((HERE / 'behaviour.html').read_text()
                    .replace('__KPI__', json.dumps(now_kpi)).replace('__BAR__', json.dumps(bar_text)), height=0)
