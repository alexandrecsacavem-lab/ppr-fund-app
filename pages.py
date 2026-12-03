"""
The app's other screens, next to the fund dashboard in app.py:

    plan      My PPR: a saver's own simulation (tax refunds, projection, the 2014 illustration, suitability)
    compare   How the fund compares with Portugal's PPRs on return, risk class and alpha
    insights  Fund letters written from the backtest data, and a newsletter sign-up
    contact   A demo contact form (nothing is sent or stored), ways to reach us and an FAQ
    trust     The "why trust us" strip and quick actions shown on the fund dashboard

Each function takes `g`, the app's globals, so it reuses the same data, colours and helpers (card, ledger, style...).
All projections are illustrations built from the backtest; every screen says so.
"""
import base64
import html
import math
import pathlib
import re

import altair as alt
import numpy as np
import pandas as pd
import streamlit as st

import strategy as S

AGE_CAP = lambda age: 400 if age < 35 else (350 if age <= 50 else 300)       # PPR deduction cap by age (EUR a year)

# Published by Oxy Capital (Instagram, November 2026), from Bloomberg data: the ten Portuguese PPRs with the highest
# annualised return from 2 March 2023 (launch of its PPR Liquid Opportunities) to 31 October 2026, with the
# cumulative return and the risk indicator (SRI, 1 to 7). Universe: 60 PPRs sold in Portugal with a Bloomberg price.
PEERS = [
    ('PPR Liquid Opportunities', 'Oxy Capital', 17, 79, 4),
    ('Tendências Globais', 'Invest', 13, 56, 5),
    ('SGF Doutor Finanças', 'SGF', 12, 53, 5),
    ('Agressivo', 'Optimize', 12, 53, 5),
    ('M3 Investimento', 'BBVA', 12, 51, 4),
    ('Save & Grow', 'Casa de Investimentos', 12, 50, 6),
    ('Mega TT', 'Bankinter', 11, 46, 6),
    ('Poupança Dinâmica', 'Golden SGF', 11, 45, 5),
    ('Smart Dinâmico', 'Invest', 11, 45, 4),
    ('Top Gestores', 'Golden SGF', 11, 44, 5),
]
PPR_MEDIAN, PPR_MEAN, PPR_COUNT = 5.3, 6.1, 60
PEER_SOURCE = ('Peers: Oxy Capital, from Bloomberg data, published on Instagram in November 2026; annualised returns '
               'from 2 March 2023 to 31 October 2026 for the 60 PPRs sold in Portugal with a Bloomberg price. Our fund: '
               'the backtest, monthly returns from March 2023 to October 2026, after costs and fees. A backtest is '
               'simulated and the peers are real, so treat the comparison as indicative. We are not affiliated with any '
               'fund shown.')


def header(title, lead, kicker=None):
    k = f'<p class="kicker">{kicker}</p>' if kicker else ''
    st.markdown(f'{k}<h1 class="headline page">{title}</h1><p class="lead">{lead}</p>', unsafe_allow_html=True)


def go(page):
    st.session_state['page'] = page


def demo_note(text):
    st.markdown(f'<div class="demo-note"><span class="dn-dot"></span>{text}</div>', unsafe_allow_html=True)


# =====================================================================================================================
# Trust strip and quick actions (fund dashboard)
# =====================================================================================================================
def trust(g):
    ours, data = g['ours'], g['data']
    vol = ours['stats']['Annualised volatility']
    n_univ = data['signals'].groupby('formation').size()
    pillars = [
        ('lock', 'Rules before results', 'The rule was frozen on 28 November 2026, before the final backtest. No tweaking after the fact.'),
        ('visibility', 'Nothing hidden', f'All 40 companies are named every June, chosen from {n_univ.min():,}–{n_univ.max():,} candidates by a rule anyone can read.'),
        ('account_balance', 'Your money ring-fenced', 'As a UCITS fund, its assets would sit with an independent depositary bank, apart from the manager’s own.'),
        ('verified', 'Every number checkable', 'Open code and notebook. This app recomputes the base case on every load and checks it against the notebook.'),
    ]
    with st.container(key='sec_trust'):
        st.markdown('<h2 class="sec-title">Why savers can trust it</h2>'
                    '<p class="note sec-lead">A retirement plan is a promise kept over decades. These are the ones we can '
                    'keep from day one.</p>', unsafe_allow_html=True)
        st.markdown('<div class="trust">' + ''.join(
            f'<div class="tp"><span class="tp-ic material-symbols-rounded">{ic}</span><div class="tp-t">{t}</div>'
            f'<div class="tp-b">{b}</div></div>' for ic, t, b in pillars) + '</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="riskbar"><span class="rb-l">Risk class</span>' + ''.join(
            f'<span class="rb{" on" if i == S.risk_class(vol) else ""}">{i}</span>' for i in range(1, 8))
            + f'<span class="rb-r">Higher risk, higher potential return. Volatility {vol:.1%} a year in the backtest.</span></div>',
            unsafe_allow_html=True)

    with st.container(key='sec_actions'):
        st.markdown('<h2 class="sec-title">What would you like to do?</h2>', unsafe_allow_html=True)
        cols = st.columns(3, gap='small')
        actions = [('plan', ':material/savings:', 'Simulate my PPR', 'See your tax refunds and what your savings could become.'),
                   ('compare', ':material/leaderboard:', 'Compare with other PPRs', 'Return, risk class and alpha against Portugal’s best.'),
                   ('contact', ':material/forum:', 'Talk to us', 'Open a plan or move an existing PPR here.')]
        for col, (page, icon, title, sub) in zip(cols, actions):
            with col.container(key=f'act_{page}'):
                st.button(f'**{title}**  \n{sub}', icon=icon, on_click=go, args=(page,), key=f'go_{page}', width='stretch')


# =====================================================================================================================
# My PPR: the saver's simulation
# =====================================================================================================================
@st.cache_data(show_spinner=False, max_entries=64)
def project(r_monthly: tuple, monthly: float, lump: float, age: int, retire: int, irs: bool, haircut: float,
            n_paths: int = 2000, seed: int = 7):
    # Future paths built by drawing whole years of the backtest's monthly returns at random (12-month blocks keep the
    # within-year pattern), less an optional haircut. Contributions monthly; the IRS refund on last year's
    # contributions arrives each July and is reinvested; at the end, gains are taxed at 8% in the PPR and 28% outside.
    r = np.asarray(r_monthly) - haircut / 12
    years = retire - age
    months = 12 * years
    rng = np.random.default_rng(seed)
    starts = rng.integers(0, len(r) - 11, size=(n_paths, years))
    paths = r[starts[:, :, None] + np.arange(12)[None, None, :]].reshape(n_paths, months)
    ppr = np.full(n_paths, float(lump)); plain = np.full(n_paths, float(lump))
    basis_ppr = basis_plain = float(lump)
    refunds = []
    yearly_ppr = np.empty((n_paths, years))
    for m in range(months):
        y = m // 12
        if m % 12 == 6 and y >= 1 and irs:                     # July of each year after the first
            ref = min(0.20 * monthly * 12, AGE_CAP(age + y - 1))
            refunds.append(ref); ppr += ref; basis_ppr += ref
        ppr += monthly; plain += monthly; basis_ppr += monthly; basis_plain += monthly
        ppr *= 1 + paths[:, m]; plain *= 1 + paths[:, m]
        if m % 12 == 11:
            yearly_ppr[:, y] = ppr
    pending = min(0.20 * monthly * 12, AGE_CAP(retire - 1)) if irs else 0.0
    ppr_after = ppr - S.TAX_PPR_EXIT * np.maximum(ppr - basis_ppr, 0) + pending
    plain_after = plain - S.TAX_STANDARD * np.maximum(plain - basis_plain, 0)
    q = lambda a: {p: float(np.percentile(a, p)) for p in (10, 25, 50, 75, 90)}
    fan = pd.DataFrame({p: np.percentile(yearly_ppr, p, axis=0) for p in (10, 25, 50, 75, 90)},
                       index=pd.Index(range(age + 1, retire + 1), name='age'))
    return dict(ppr=q(ppr_after), plain=q(plain_after), paid=monthly * months + lump,
                refunds=float(sum(refunds) + pending), first_refund=min(0.20 * monthly * 12, AGE_CAP(age)) if irs else 0.0,
                fan=fan, years=years)


def plan(g):
    ss = st.session_state
    eur = lambda v: f'€{v:,.0f}'
    header('Your PPR, simulated.',
           '<span class="first">Pick a monthly amount and see what the tax office gives back and what your savings could '
           'grow into by retirement.</span> Nothing you enter is stored.', kicker='My PPR')

    ss.setdefault('p_monthly', 150); ss.setdefault('p_age', 30); ss.setdefault('p_retire', 66)
    ss.setdefault('p_lump', 0); ss.setdefault('p_irs', 'Yes'); ss.setdefault('p_view', 'Cautious')
    with st.container(key='sec_inputs'):
        with g['card']('inputs', 'Your plan'):
            c1, c2 = st.columns(2, gap='large')
            with c1:
                g['row']('Monthly contribution', 'p_monthly', eur(ss['p_monthly']))
                st.slider('Monthly contribution', 25, 1000, step=25, key='p_monthly', label_visibility='collapsed')
                g['row']('Your age today', 'p_age', f"{ss['p_age']}")
                st.slider('Your age today', 18, 59, key='p_age', label_visibility='collapsed')
                g['row']('Withdraw at age', 'p_retire', f"{ss['p_retire']}",
                         hint='Withdrawals from age 60 or at retirement keep the low 8% tax on gains.')
                st.slider('Withdraw at age', 60, 70, key='p_retire', label_visibility='collapsed')
            with c2:
                g['row']('Money you already have (or a PPR to transfer)', 'p_lump', eur(ss['p_lump']),
                         hint='A PPR moved from another provider keeps its tax benefits.')
                st.slider('Starting amount', 0, 100000, step=1000, key='p_lump', label_visibility='collapsed')
                g['row']('Do you pay IRS in Portugal?', None, '')
                st.segmented_control('IRS', ['Yes', 'No'], key='p_irs', required=True, width='stretch',
                                     label_visibility='collapsed')
                g['row']('Returns to assume', None, '', hint='Cautious lowers every month of the backtest so that it grows about '
                         '6% a year, roughly the average Portuguese PPR. Like the backtest: about 13% a year.')
                st.segmented_control('Returns', ['Cautious', 'Like the backtest'], key='p_view', required=True,
                                     width='stretch', label_visibility='collapsed')

    monthly, age, retire, lump = ss['p_monthly'], ss['p_age'], ss['p_retire'], ss['p_lump']
    irs = ss['p_irs'] == 'Yes'
    cagr = g['cagr_of']('Base case')
    haircut = max(cagr - 0.06, 0.0) if ss['p_view'] == 'Cautious' else 0.0       # brings the yearly growth to about 6%
    if retire - age < 5:
        st.warning('Leave at least five years between today and the withdrawal: each contribution needs five years in '
                   'the plan for the low tax at age 60 or retirement.')
        return
    base = g['ours']['fund_eur']
    res = project(tuple(base.values), monthly, lump, age, retire, irs, haircut)
    mid, lo, hi = res['ppr'][50], res['ppr'][10], res['ppr'][90]

    with st.container(key='sec_result'):
        st.markdown(
            f'<div class="hero-res"><div class="hr-l"><div class="hr-k">At {retire}, in the middle of our simulations</div>'
            f'<div class="hr-n num" data-key="mid" data-count="{mid:.0f}">{eur(mid)}</div>'
            f'<div class="hr-s">8 in 10 simulated paths end between <b>{eur(lo)}</b> and <b>{eur(hi)}</b>, after tax. '
            f'You pay in {eur(res["paid"])} over {res["years"]} years.</div></div>'
            f'<div class="hr-r"><div class="mini"><span>Back from IRS</span><b class="num">{eur(res["refunds"])}</b>'
            f'<em>{eur(res["first_refund"])} this year' + ('' if irs else ' (no IRS, no deduction)') + '</em></div>'
            f'<div class="mini"><span>PPR advantage</span><b class="num">+{eur(mid - res["plain"][50])}</b>'
            f'<em>vs the same fund in an ordinary account</em></div></div></div>', unsafe_allow_html=True)

        with g['card']('fan', 'How your savings could grow', 'Value of the plan before tax, by age; bands hold 50% and 80% of paths'):
            fan = res['fan'].reset_index()
            paid = pd.DataFrame({'age': fan['age'], 'paid': [lump + monthly * 12 * (a - age) for a in fan['age']]})
            x = alt.X('age:Q', axis=alt.Axis(tickMinStep=1, format='d'), scale=alt.Scale(nice=False))
            yax = alt.Axis(labelExpr="datum.value >= 1e6 ? '€' + format(datum.value/1e6, '.1f') + 'm' : '€' + format(datum.value/1e3, '.0f') + 'k'")
            acc = g['ACC_RGB']
            band80 = alt.Chart(fan).mark_area(color=f'rgba({acc},0.14)', interpolate='monotone').encode(x=x, y=alt.Y('10:Q', axis=yax), y2='90:Q')
            band50 = alt.Chart(fan).mark_area(color=f'rgba({acc},0.26)', interpolate='monotone').encode(x=x, y='25:Q', y2='75:Q')
            med = alt.Chart(fan).mark_line(color=g['ACCENT'], strokeWidth=2.5, interpolate='monotone').encode(
                x=x, y='50:Q', tooltip=[alt.Tooltip('age:Q', title='Age'), alt.Tooltip('50:Q', title='Middle path', format=',.0f'),
                                        alt.Tooltip('10:Q', title='Low (1 in 10)', format=',.0f'),
                                        alt.Tooltip('90:Q', title='High (1 in 10)', format=',.0f')])
            pl = alt.Chart(paid).mark_line(color=g['BENCH2'], strokeWidth=1.5, strokeDash=[5, 4]).encode(x=x, y='paid:Q')
            g['legend_items']([('Middle path', g['ACCENT'], False), ('What you paid in', g['BENCH2'], True)])
            st.altair_chart(g['style'](band80 + band50 + pl + med, height=300), width='stretch', theme=None)
            st.markdown('<p class="note">Each path strings together whole years drawn at random from the fund’s '
                        'backtest, 2014–2026' + (f', lowered by {haircut:.1%} a year so it grows about 6% a year, to stay cautious' if haircut else '')
                        + '. Values are in future euros, before inflation. This is an illustration, not a forecast: '
                        'real returns can be much lower, and you can lose money.</p>', unsafe_allow_html=True)

        c1, c2 = st.columns(2, gap='small')
        with c1:
            with g['card']('refunds', 'Your tax refund, year by year', 'IRS deduction: 20% of what you pay in, capped by age'):
                rows = []
                for a in range(age, retire):
                    rows.append((a, min(0.20 * monthly * 12, AGE_CAP(a)) if irs else 0))
                bands = [('Below 35', 400), ('35 to 50', 350), ('Above 50', 300)]
                st.markdown('<div class="caps">' + ''.join(
                    f'<div class="cap{" on" if AGE_CAP(age) == c else ""}"><span>{n}</span><b class="num">€{c}</b></div>'
                    for n, c in bands) + '</div>', unsafe_allow_html=True)
                full = math.ceil(AGE_CAP(age) / 0.20 / 12)
                st.markdown(f'<p class="note">You pay in {eur(monthly * 12)} a year, so the refund this year is '
                            f'<b>{eur(rows[0][1])}</b>. ' + (f'Paying {eur(full)} a month or more uses the full cap for your age. '
                                                             if irs else 'Without Portuguese IRS there is no deduction. ')
                            + 'The deduction only applies if your overall IRS deduction limit has room.</p>',
                            unsafe_allow_html=True)
        with c2:
            with g['card']('wrapper', 'Same fund, two wrappers', f'After tax at {retire}, middle path'):
                a, b = mid, res['plain'][50]
                top = max(a, b)
                st.markdown(
                    f'<div class="vs"><div class="vs-row"><span>In the PPR</span><b class="num">{eur(a)}</b></div>'
                    f'<div class="vs-bar"><i style="width:{a / top * 100:.1f}%;background:var(--acc)"></i></div>'
                    f'<div class="vs-row"><span>Ordinary account</span><b class="num">{eur(b)}</b></div>'
                    f'<div class="vs-bar"><i style="width:{b / top * 100:.1f}%;background:var(--t3)"></i></div></div>'
                    f'<p class="note">The PPR reinvests your refunds and taxes gains at 8% instead of 28%. It assumes every '
                    f'contribution has been in the plan five years by then; later ones would wait or pay more tax.</p>',
                    unsafe_allow_html=True)

    # The notebook's illustration: a saver who started in July 2014
    with st.container(key='sec_past'):
        st.markdown('<h2 class="sec-title">If you had started in 2014</h2>'
                    f'<p class="note sec-lead">Real backtest months, not simulations: {eur(monthly)} a month from July 2014 to '
                    f'October 2026, with the deduction cap for your age today.</p>', unsafe_allow_html=True)
        r = g['returns']
        yearly = monthly * 12
        deduct = S.PPR_DEDUCTION if irs else 0.0
        _, a = S.saver(r['Base case'], deduction=deduct, cap=AGE_CAP(age), exit_tax=S.TAX_PPR_EXIT, yearly=yearly)
        _, b = S.saver(r['Base case'], yearly=yearly)
        _, c = S.saver(r['Market (IJH+IJR)'], yearly=yearly)
        savers = pd.DataFrame({'A. Our fund through the PPR': a, 'B. Our fund, ordinary account': b,
                               'C. ETFs, ordinary account': c})
        savers.loc['Wealth per euro paid in'] = savers.loc['Wealth after tax'] / savers.loc['Paid in by the saver']
        top = savers.loc['Wealth after tax'].max()
        tint = [g['ACCENT'], g['BENCH1'], g['BENCH2']]
        st.markdown('<div class="savers">' + ''.join(
            f'<div class="saver{" a" if i == 0 else ""}"><div class="s-name">{html.escape(n)}</div>'
            f'<div class="s-num num">{eur(savers.loc["Wealth after tax", n])}</div>'
            f'<div class="s-sub num">€{savers.loc["Wealth per euro paid in", n]:.2f} per €1 paid in</div>'
            f'<div class="s-bar"><span style="width:{savers.loc["Wealth after tax", n] / top * 100:.1f}%;background:{tint[i]}">'
            f'</span></div></div>' for i, n in enumerate(savers.columns)) + '</div>', unsafe_allow_html=True)
        shown = savers.apply(lambda col: [f'{v:.2f}' if i == 'Wealth per euro paid in' else eur(v) for i, v in col.items()]
                             ).set_axis(savers.index)
        with st.expander('Full breakdown', key='plan_table'):
            st.markdown(g['ledger'](shown, swatches=False), unsafe_allow_html=True)
        st.markdown(f"<p class='note'>Everyone paid in {eur(a['Paid in by the saver'])}. The PPR saver ends "
                    f"<b>{eur(a['Wealth after tax'] - c['Wealth after tax'])}</b> ahead of the ETF saver, assuming a "
                    f"withdrawal in October 2026 under the legal conditions.</p>", unsafe_allow_html=True)

    suitability(g)

    # A shareable summary, in the intro's colours
    with st.container(key='sec_wrapped'):
        st.markdown(
            f'<div class="wrapped"><div class="w-k">Your PPR, wrapped</div>'
            f'<div class="w-h">{eur(monthly)} a month,<br>from {age} to {retire}.</div>'
            f'<div class="w-grid"><div><b class="num">{eur(res["refunds"])}</b><span>back from IRS</span></div>'
            f'<div><b class="num">{eur(mid)}</b><span>middle path, after tax</span></div>'
            f'<div><b class="num">{res["years"]}</b><span>years of compounding</span></div>'
            f'<div><b class="num">5/7</b><span>risk class</span></div></div>'
            f'<div class="w-f">PPR Quality · simulated from our backtest, not a promise</div></div>',
            unsafe_allow_html=True)
        _, mid_col, _ = st.columns([1, 2, 1])
        with mid_col.container(key='cta_contact'):
            st.button('Start this plan with us', icon=':material/arrow_forward:', on_click=go, args=('contact',),
                      key='plan_to_contact', type='primary', width='stretch')


def suitability(g):
    growth = g['growth']
    with st.container(key='sec_suit'):
        with g['card']('suitability', 'Is this fund for you?', 'Three questions. The answers only change what this page says.'):
            horizon = st.pills('When might you need this money?', ['within 5 years', 'in 5 to 10 years', 'in more than 10 years'],
                               key='q_horizon')
            loss = st.pills('What is the largest temporary fall you could sit through without selling?',
                            ['about 10%', 'about 20%', 'about 35%', '50% or more'], key='q_loss')
            irs = st.pills('Do you pay income tax (IRS) in Portugal?', ['yes', 'no'], key='q_irs')
            dd = growth['Base case'] / growth['Base case'].cummax().clip(lower=1) - 1
            worst_fall, worst_month = dd.min(), dd.idxmin()
            if None in (horizon, loss, irs):
                st.markdown('<p class="note">Answer all three to see whether the fund fits you.</p>', unsafe_allow_html=True)
                return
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
                               f'from its peak (to {worst_month:%B %Y}), and it is rated {g["SRI"]} of 7 on the EU risk scale: '
                               f'falls of 35% to 50% are possible in a severe bear market.')
            if reasons:
                st.markdown('<div class="verdict-card no"><div class="v-title">This fund is probably not for you.</div>'
                            '<div class="v-body">' + ' '.join(reasons)
                            + ' A defensive or balanced PPR, with less in shares, suits you better. We would rather tell you '
                              'now than lose your trust later.</div></div>', unsafe_allow_html=True)
            else:
                text = f'a long horizon, and the nerve to hold through falls like the {abs(worst_fall):.0%} drop of {worst_month:%B %Y}.'
                if loss == 'about 35%':
                    text += ' Your limit is close to that worst fall, so be honest with yourself about how it would feel.'
                if irs == 'no':
                    text += (' Without Portuguese income tax you cannot use the 20% deduction: the PPR still lowers the tax '
                             'on gains to 8%, but its main advantage is gone.')
                st.markdown('<div class="verdict-card yes"><div class="v-title">On these answers, the fund fits the saver it was '
                            f'designed for:</div><div class="v-body">{text}</div></div>', unsafe_allow_html=True)


# =====================================================================================================================
# Fund at a glance (fund dashboard): what a fund factsheet shows
# =====================================================================================================================
def glance(g):
    r, mkt = g['returns']['Base case'], g['returns']['Market (IJH+IJR)']
    ours, data = g['ours'], g['data']
    end = r.index[-1]
    def period(months=None, ytd=False):
        rr, mm = (r.loc[f'{end.year}'], mkt.loc[f'{end.year}']) if ytd else (r.iloc[-months:], mkt.iloc[-months:]) if months else (r, mkt)
        n = len(rr)
        f, m = (1 + rr).prod(), (1 + mm).prod()
        if n > 12:
            return f ** (12 / n) - 1, m ** (12 / n) - 1, True
        return f - 1, m - 1, False
    rows = [('This year', period(ytd=True)), ('1 year', period(12)), ('3 years', period(36)), ('5 years', period(60)),
            ('10 years', period(120)), (f'Since {r.index[0]:%b %Y}', period())]
    perf = ''.join(
        f'<tr><td class="l">{n}{"<em> a year</em>" if a else ""}</td><td class="fund">{f:+.1%}</td><td>{m:+.1%}</td>'
        f'<td><span class="gap {"up" if f >= m else "down"}">{(f - m) * 100:+.1f}</span></td></tr>' for n, (f, m, a) in rows)

    picks = ours['picks']
    june = picks['formation'].max()
    held = picks[picks['formation'] == june]
    sr = data['stock_returns']
    since = sr.loc[sr.index > june, held['ticker']].fillna(0)
    w = (1 + since).prod()
    w = w / w.sum()
    names = held.set_index('ticker')['name'].str.replace(r'\s*/[A-Za-z]{2,3}/?\s*$', '', regex=True).str.title()
    top = w.sort_values(ascending=False).head(8)
    ind = w.groupby(held.set_index('ticker')['industry'].map(g['INDUSTRY'])).sum().sort_values(ascending=False)
    top_html = ''.join(f'<div class="hold"><span class="chip">{t}</span><span class="hn">{names[t]}</span>'
                       f'<span class="hw num">{v:.1%}</span></div>' for t, v in top.items())
    mx = ind.max()
    ind_html = ''.join(f'<div class="ib"><div class="ib-t"><span>{k}</span><b class="num">{v:.0%}</b></div>'
                       f'<div class="ib-bar"><i style="width:{v / mx * 100:.1f}%"></i></div></div>' for k, v in ind.items())
    facts = [('Fund type', 'PPR in UCITS form, Portuguese law'), ('Invests in', '40 US small and mid-cap companies'),
             ('Benchmark', '50% S&P MidCap 400 + 50% S&P SmallCap 600, in euros'), ('Risk class', f'{g["SRI"]} of 7'),
             ('Recommended horizon', '10 years or more'), ('Rebalancing', 'Every June, equal weights'),
             ('Management fee', '1.25% a year'), ('Trading costs', '0.20% of each euro traded'),
             ('Currency', 'Euro; dollar exposure not hedged'), ('Dealing', 'Daily, at net asset value'),
             ('Track record', f'Backtest from {r.index[0]:%B %Y}'), ('Tax wrapper', '20% IRS deduction; 8% tax on gains')]
    facts_html = ''.join(f'<div class="fact"><span>{a}</span><b>{b}</b></div>' for a, b in facts)
    with st.container(key='sec_glance'):
        st.markdown('<h2 class="sec-title">The fund at a glance</h2>'
                    f'<p class="note sec-lead">What a factsheet would show, from the base case. Returns to {end:%d %B %Y}, '
                    'after all costs and fees.</p>', unsafe_allow_html=True)
        st.markdown(
            '<div class="glance">'
            f'<div class="gl"><div class="gl-t">Key facts</div><div class="facts">{facts_html}</div></div>'
            f'<div class="gl"><div class="gl-t">Returns over time</div><table class="perf"><thead><tr><th></th>'
            f'<th class="fund">Our fund</th><th>Market</th><th>Gap (pts)</th></tr></thead><tbody>{perf}</tbody></table>'
            f'<p class="gl-n">Periods over a year are annualised. Market: the S&P 400 and 600 ETFs in euros.</p></div>'
            f'<div class="gl"><div class="gl-t">Largest holdings today</div><div class="holds">{top_html}</div>'
            f'<p class="gl-n">Bought at 2.5% each on {pd.Timestamp(june):%d %B %Y}; weights have drifted with prices since.</p></div>'
            f'<div class="gl"><div class="gl-t">Industry mix today</div><div class="ibs">{ind_html}</div></div>'
            '</div>', unsafe_allow_html=True)


# =====================================================================================================================
# Compare: where the fund sits among Portugal's PPRs, the long run, and alpha
# =====================================================================================================================
LOGO_DIR = pathlib.Path(__file__).parent / 'static' / 'logos'


def _monogram(house):
    # The fund house's logo if the team has added one to static/logos/ (file named after the house, e.g.
    # oxy-capital.png or bbva.svg); otherwise a badge with its initials.
    slug = re.sub(r'[^a-z0-9]+', '-', house.lower()).strip('-')
    for ext, mime in (('svg', 'image/svg+xml'), ('png', 'image/png'), ('jpg', 'image/jpeg'), ('webp', 'image/webp')):
        f = LOGO_DIR / f'{slug}.{ext}'
        if f.exists():
            return (f'<span class="mono logo"><img alt="{html.escape(house)}" '
                    f'src="data:{mime};base64,{base64.b64encode(f.read_bytes()).decode()}"></span>')
    words = [w for w in house.replace('&', ' ').split() if w.lower() not in ('de', 'da', 'do')]
    ini = ''.join(w[0] for w in words[:2]).upper() if len(words) > 1 else house[:2].upper()
    hue = sum(map(ord, house)) * 47 % 360                                  # a stable colour per house
    return f'<span class="mono" style="--hue:{hue}">{html.escape(ini)}</span>'


def compare(g):
    base, mkt = g['ours']['fund_eur'], g['ours']['market_eur']
    win = base.loc['2023-03-31':]                                         # March 2023 to the end: the peers' window
    n_months, span = len(win), f'{win.index[0]:%B %Y} – {win.index[-1]:%B %Y}'
    ann = ((1 + win).prod() ** (12 / n_months) - 1) * 100
    cum = ((1 + win).prod() - 1) * 100
    vol = base.std() * np.sqrt(12)
    sri = S.risk_class(vol)
    ahead = [p for p in PEERS if p[2] > ann]                               # top-10 PPRs with a higher annualised return
    rank = len(ahead) + 1
    in_top10 = ann >= PEERS[-1][2]
    r = g['returns']
    since = g['cagr_of']('Base case') * 100                               # since inception, July 2014
    mkt_since = g['cagr_of']('Market (IJH+IJR)') * 100
    value = 10000 * (1 + r['Base case']).prod()
    start, stop = r.index[0], r.index[-1]

    if in_top10:
        lead = (f'{since:.1f}% a year since {start:%Y}, and a place among Portugal’s ten best PPRs over the last '
                f'{n_months} months.')
    elif ann > PPR_MEDIAN:
        lead = f'{since:.1f}% a year since {start:%Y}, and ahead of the typical Portuguese PPR in recent years.'
    else:
        lead = f'{since:.1f}% a year since {start:%Y}; behind the typical Portuguese PPR in recent years.'
    header('How we compare.', f'<span class="first">{lead}</span> The evidence, with every window stated.',
           kicker='Compare')

    # --- Hero: since inception, and the same window as the peers ---------------------------------------------
    with st.container(key='sec_cmp_hero'):
        rank_txt = (f'Around <b>#{rank} of {PPR_COUNT + 1}</b> PPRs' if in_top10 else
                    f'<b>{ann - PPR_MEDIAN:+.1f} pts</b> a year vs the median PPR')
        st.markdown(
            f'<div class="cmp-hero">'
            f'<div class="ch-main"><div class="ch-k">Since inception · {start:%b %Y} – {stop:%b %Y}</div>'
            f'<div class="ch-big num">{since:.1f}%<small> a year</small></div>'
            f'<div class="ch-sub">€10,000 became <b class="num">€{value:,.0f}</b> after every cost and fee. '
            f'US small and mid caps: {mkt_since:.1f}% a year.</div></div>'
            f'<div class="ch-side"><div class="ch-k">Same window as Portugal’s PPRs · {win.index[0]:%b %Y} – {stop:%b %Y}</div>'
            f'<div class="ch-mid num">{ann:.1f}%<small> a year</small></div>'
            f'<div class="ch-pills"><span class="pill gold">{rank_txt}</span>'
            f'<span class="pill">{cum:+.1f}% in {n_months} months</span>'
            f'<span class="pill">{ann - PPR_MEDIAN:+.1f} pts vs median</span>'
            f'<span class="pill">Risk class {sri} of 7</span></div></div>'
            f'<p class="ch-note">Our fund is a backtest; the other PPRs are real funds. Each figure is compared only over '
            f'the same months: the peers’ published returns start in {win.index[0]:%B %Y}, so they sit next to our '
            f'{ann:.1f}%, not our {since:.1f}%.</p>'
            f'</div>', unsafe_allow_html=True)

    # --- League: the ten best PPRs and us, with fund-house badges ---------------------------------------------
    rows = [dict(name=n, house=h, ann=a, cum=c, sri=s_, ours=False) for n, h, a, c, s_ in PEERS]
    rows.append(dict(name='PPR Quality', house='Our fund (backtest)', ann=round(ann, 1), cum=round(cum), sri=sri, ours=True))
    rows.sort(key=lambda x: (-x['ann'], not x['ours']))
    top = max(x['ann'] for x in rows)
    with st.container(key='sec_league'):
        with g['card']('league', 'Portugal’s ten best PPRs, and us',
                       f'Annualised return, {span}. {PPR_COUNT} PPRs sold in Portugal'):
            bars = ''
            for i, x in enumerate(rows):
                h = max(x['ann'], 0) / top * 100
                logo = '<span class="mono ours-logo"></span>' if x['ours'] else _monogram(x['house'])
                badge = f'<span class="lt-rank">#{rank}</span>' if x['ours'] else ''
                bars += (f'<div class="lt-col{" ours" if x["ours"] else ""}" style="--h:{h:.1f}%;--d:{i * 60}ms">'
                         f'<div class="lt-v num">{badge}{x["ann"]:.{1 if x["ours"] else 0}f}%</div>'
                         f'<div class="lt-track"><div class="lt-bar"></div></div>'
                         f'<div class="lt-logo">{logo}</div>'
                         f'<div class="lt-n">{html.escape(x["name"])}</div><div class="lt-h">{html.escape(x["house"])}</div>'
                         f'<div class="lt-c num">{x["cum"]:.0f}%</div>'
                         f'<div class="lt-s"><span class="sri s{x["sri"]}">{x["sri"]}</span></div></div>')
            lines = ''.join(f'<div class="lt-line {p_}" style="bottom:calc(var(--track) * {v / top:.4f})">'
                            f'<span>{lbl}<b class="num">{v:.1f}%</b></span></div>'
                            for v, lbl, p_ in [(PPR_MEAN, 'Average', 'up'), (PPR_MEDIAN, 'Median', 'down')])
            st.markdown(f'<div class="league"><div class="lt-axis"><div>Annualised</div><div class="lt-gap"></div>'
                        f'<div>Cumulative</div><div>Risk (1–7)</div></div><div class="lt-cols">{bars}'
                        f'<div class="lt-lines">{lines}</div></div></div>', unsafe_allow_html=True)
            lower_risk = sum(1 for p_ in ahead if p_[4] < sri)
            verdict = (f'Over these {n_months} months our backtest earned {ann:.1f}% a year: '
                       + (f'{ann - PPR_MEDIAN:.1f} points a year above the median PPR and inside the top ten.'
                          if in_top10 else f'{ann - PPR_MEDIAN:+.1f} points a year against the median PPR.'))
            st.markdown(f'<div class="prose"><p><span class="verdict">{verdict}</span> '
                        + (f'{"All ten" if len(ahead) == 10 else len(ahead)} of the leaders earned more'
                           + (f', {lower_risk} of them at a lower risk class' if lower_risk else '') + '. ' if ahead else '')
                        + '</p></div>', unsafe_allow_html=True)
            st.markdown(f'<p class="note">{PEER_SOURCE}</p>', unsafe_allow_html=True)

    # --- Return against risk ------------------------------------------------------------------------------
    with st.container(key='sec_map'):
        with g['card']('map', 'Return against risk', f'Annualised return, {span}, by risk class (SRI)'):
            df = pd.DataFrame(rows)
            df['who'] = np.where(df['ours'], 'Our fund (backtest)', 'Top 10 PPRs')
            peers = ~df['ours']
            jitter = df[peers].groupby('sri').cumcount()
            df['x'] = df['sri'].astype(float)
            df.loc[peers, 'x'] = df.loc[peers, 'sri'] + (jitter - df[peers].groupby('sri')['sri'].transform('count').sub(1) / 2) * 0.12
            df.loc[peers & (df['sri'] == sri), 'x'] += 0.35
            x_ = alt.X('x:Q', scale=alt.Scale(domain=[3.4, 6.7]), axis=alt.Axis(values=list(range(4, 7)), labelExpr="'Class ' + datum.value"))
            y_ = alt.Y('ann:Q', scale=alt.Scale(domain=[0, 18]), axis=alt.Axis(labelExpr="datum.value + '%'"))
            band = alt.Chart(pd.DataFrame({'y': [PPR_MEDIAN], 't': [f'Median PPR {PPR_MEDIAN}%']}))
            med = band.mark_rule(color=g['T3'], strokeDash=[4, 4]).encode(y='y:Q')
            medt = band.mark_text(align='left', dx=4, dy=-8, color=g['T3'], fontSize=12).encode(y='y:Q', x=alt.value(0), text='t:N')
            pts = alt.Chart(df).mark_circle(opacity=1, stroke=g['BG'], strokeWidth=2).encode(
                x=x_, y=y_, size=alt.condition('datum.ours', alt.value(320), alt.value(110)),
                color=alt.Color('who:N', scale=alt.Scale(domain=['Our fund (backtest)', 'Top 10 PPRs'],
                                                         range=[g['ACCENT'], g['BENCH1']]), legend=None),
                tooltip=[alt.Tooltip('name:N', title='Fund'), alt.Tooltip('house:N', title='Manager'),
                         alt.Tooltip('ann:Q', title='A year (%)'), alt.Tooltip('sri:Q', title='Risk class')])
            lab = alt.Chart(df[df['ours']]).mark_text(align='right', dx=-16, fontSize=13, fontWeight=700, color=g['ACCENT']).encode(
                x=x_, y=y_, text=alt.value(f'PPR Quality {ann:.1f}%'))
            g['legend_items']([('Our fund (backtest)', g['ACCENT'], False), ('Top 10 PPRs', g['BENCH1'], False)])
            st.altair_chart(g['style'](med + medt + pts + lab, height=320), width='stretch', theme=None)
            same = [p_ for p_ in PEERS if p_[4] == sri]
            better_same = sum(1 for p_ in same if p_[2] > ann)
            st.markdown(f'<p class="note">Class {sri} means a volatility of {g["SRI_BAND"][sri]} a year; ours was {vol:.1%} '
                        f'over {start:%Y}–{stop:%Y}. Among the {len(same)} leaders in the same class, '
                        f'{better_same} earned more than us over this window.</p>', unsafe_allow_html=True)

    # --- The long run, against the market and the universe ----------------------------------------------------
    with st.container(key='sec_long'):
        cols = [('PPR Quality (backtest)', 'Base case', g['ACCENT']), ('Every eligible stock, equal weights', 'Opportunity set', g['BENCH1']),
                ('US small and mid-cap ETFs', 'Market (IJH+IJR)', g['BENCH2'])]
        vals = [(n, 10000 * (1 + r[c]).prod(), g['cagr_of'](c), col) for n, c, col in cols]
        top_v = max(v for _, v, _, _ in vals)
        with g['card']('long', 'The long run, where the rule shows its edge',
                       f'€10,000 invested in {start - pd.offsets.MonthEnd(1):%B %Y}, value in {stop:%B %Y}, after all costs'):
            st.markdown('<div class="vs long">' + ''.join(
                f'<div class="vs-row"><span>{html.escape(n)}</span><b class="num">€{v:,.0f}<em>{c:.1%} a year</em></b></div>'
                f'<div class="vs-bar"><i style="width:{v / top_v * 100:.1f}%;background:{col}"></i></div>'
                for n, v, c, col in vals) + '</div>', unsafe_allow_html=True)
            short = ['the universe it picks from', 'the market']
            beat = [short[i] for i, (_, v, _, _) in enumerate(vals[1:]) if vals[0][1] > v]
            verdict = ('the rule beat both the market and the universe it picks from' if len(beat) == 2 else
                       f'the rule beat {beat[0]}, but not {[x for x in short if x not in beat][0]}' if beat else
                       'the rule did not beat either benchmark')
            extra = vals[0][1] - vals[2][1]
            st.markdown(f'<p class="note">Twelve years cover a full cycle: the 2020 crash, the 2022 rate shock and the 2025 '
                        f'fall. Over that span {verdict}, ending €{extra:,.0f} ahead of the ETFs on €10,000.</p>',
                        unsafe_allow_html=True)

    # --- Alpha ---------------------------------------------------------------------------------------------
    with st.container(key='sec_alpha'):
        vs_mkt = S.performance(r['Base case'], r['Market (IJH+IJR)'], g['rf_eur'])
        vs_opp = S.performance(r['Base case'], r['Opportunity set'], g['rf_eur'])
        with g['card']('alpha', 'What our stock picking adds', f'Alpha: yearly return left after the market’s own move, {start:%Y}–{stop:%Y}'):
            tiles = [(f'{vs_mkt["Alpha (annualised)"]:+.1%}', 'Alpha vs the market', f't-statistic {vs_mkt["Alpha t-statistic"]:.2f}'),
                     (f'{vs_opp["Alpha (annualised)"]:+.1%}', 'Alpha vs every eligible stock', f't-statistic {vs_opp["Alpha t-statistic"]:.2f}'),
                     (f'{vs_mkt["Beta"]:.2f}', 'Beta', 'Moves about one-for-one with the market'),
                     (f'{vs_mkt["Information ratio"]:.2f}', 'Information ratio', 'Extra return per unit of straying')]
            st.markdown('<div class="tiles">' + ''.join(
                f'<div class="tile"><b class="num">{a}</b><span>{b}</span><em>{c}</em></div>' for a, b, c in tiles)
                + '</div>', unsafe_allow_html=True)
            a, t = vs_mkt['Alpha (annualised)'], vs_mkt['Alpha t-statistic']
            if a > 0 and t < 2:
                head = (f'{a:.1%} a year above what the market explains</span>, though twelve years are not enough to '
                        f'prove it is skill rather than luck (a t-statistic of {t:.2f}, below the usual threshold of 2).')
            elif a > 0:
                head = (f'{a:.1%} a year above what the market explains, and statistically significant</span> '
                        f'(a t-statistic of {t:.2f}), though a backtest on one sample can still flatter a rule.')
            else:
                head = f'Against the market, the alpha is not positive</span> (a t-statistic of {t:.2f}).'
            st.markdown(f'<div class="prose"><p><span class="verdict">{head} That is why we do not sell '
                        'you a number. We sell a process: a written rule, applied the same way every June, inside a tax '
                        'wrapper that pays you to stay invested.</p></div>', unsafe_allow_html=True)


# =====================================================================================================================
# Insights: fund letters written from the data, and a newsletter
# =====================================================================================================================
def _articles(g):
    ours, data = g['ours'], g['data']
    f, m = ours['fund_eur'], ours['market_eur']
    gr = (1 + f).cumprod()
    dd = gr / gr.cummax().clip(lower=1) - 1
    last = f.index[-1]
    better = f[f > f.iloc[-1]]
    since = better.index[-1] if len(better) else None
    picks = ours['picks']
    junes = sorted(picks['formation'].unique())
    now, before = picks[picks['formation'] == junes[-1]], picks[picks['formation'] == junes[-2]]
    new = now[~now['ticker'].isin(before['ticker'])].sort_values('score', ascending=False)
    clean = lambda s: s.str.replace(r'\s*/[A-Za-z]{2,3}/?\s*$', '', regex=True).str.title()
    ind = now['industry'].map(g['INDUSTRY']).value_counts()
    trough = dd.loc['2025'].idxmin()
    peak_before = gr.loc[:trough].idxmax()
    # Rank the 2025 fall among all the falls of the backtest (a fall ends when the fund sets a new high)
    episode = (dd >= 0).cumsum()
    lows = dd.groupby(episode).min()
    lows = lows[lows < 0].sort_values()
    rank = list(lows.index).index(episode.loc[trough]) + 1
    low_month = lambda ep: dd[episode == ep].idxmin()
    if rank == 1:
        ranked_txt = 'its deepest fall in the backtest' + (f', deeper than the {abs(lows.iloc[1]):.0%} of '
                                                         f'{low_month(lows.index[1]):%B %Y}' if len(lows) > 1 else '')
    elif rank == 2:
        ranked_txt = f'its second-deepest fall, after the {abs(lows.iloc[0]):.0%} of {low_month(lows.index[0]):%B %Y}'
    else:
        ranked_txt = f'the {rank}th-deepest fall of the backtest'
    regained = dd.loc[trough:].max() >= 0                                    # set a new high since the bottom
    share_back = 1 - dd.iloc[-1] / dd.loc[trough]                            # share of the fall recovered by now
    recovery_txt = ('One who stayed is back above the old high' if regained else
                    f'One who stayed has since recovered {"most" if share_back >= 0.5 else "part"} of it: by {last:%B %Y} '
                    f'the fund was {abs(dd.iloc[-1]):.1%} below its old high')
    turn = ours['turnover'].iloc[1:].mean()
    q = f.loc[f'{last.year}-07-31':]
    qm = m.loc[f'{last.year}-07-31':]
    out = [
        dict(tag='Performance', date=f'{last:%d %b %Y}', mins=2, featured=True,
             title=f'{last:%B}: up {f.iloc[-1]:.1%}, our best month since {since:%B %Y}' if since is not None else f'{last:%B}: our best month yet',
             teaser=f'The fund rose {f.iloc[-1]:.1%} in {last:%B}, against {m.iloc[-1]:.1%} for US small and mid caps.',
             body=[f'In {last:%B %Y} the fund gained {f.iloc[-1]:.1%} after costs and fees, its best month since {since:%B %Y}. '
                   f'The US small and mid-cap ETFs we measure ourselves against gained {m.iloc[-1]:.1%}.' if since is not None else '',
                   f'Since the portfolio was rebuilt on 30 June, the fund is {(1 + q).prod() - 1:+.1%} against '
                   f'{(1 + qm).prod() - 1:+.1%} for the market. One good month changes little for a saver with a '
                   f'ten-year horizon, and we would say the same about a bad one.',
                   f'The fund now stands {abs(dd.iloc[-1]):.1%} below its previous high, which it set in {gr.idxmax():%B %Y}.'
                   if dd.iloc[-1] < 0 else 'The fund closed the month at a new high.']),
        dict(tag='Portfolio', date=f'{pd.Timestamp(junes[-1]):%d %b %Y}', mins=3,
             title=f'June rebalance: {len(new)} new companies out of {len(now)}',
             teaser=f'The rule rebuilt the portfolio on {pd.Timestamp(junes[-1]):%d %B}. Biggest industry: {ind.index[0].lower()}.',
             body=[f'Every June the fund forgets last year’s portfolio and starts again from the rule. On '
                   f'{pd.Timestamp(junes[-1]):%d %B %Y} it bought {len(now)} companies at 2.5% each; {len(new)} were not '
                   f'held the year before.',
                   'The highest-scoring newcomers: ' + ', '.join(f'{n} ({t})' for n, t in zip(clean(new['name']).head(5), new['ticker'].head(5))) + '.',
                   'By industry: ' + ', '.join(f'{k.lower()} {v}' for k, v in ind.items()) + '. No industry may hold more than 10 of the 40.',
                   'Nothing was chosen by hand. The full list, with each company’s score, is in the dashboard under '
                   '“What it bought”.']),
        dict(tag='Risk', date='22 Oct 2026', mins=3,
             title=f'The {abs(dd.loc[trough]):.0%} fall of {trough:%Y}, and why staying in paid',
             teaser=f'From {peak_before:%B %Y} to {trough:%B %Y} the fund lost {abs(dd.loc[trough]):.0%}. Here is what followed.',
             body=[f'Between {peak_before:%B %Y} and {trough:%B %Y} the fund fell {abs(dd.loc[trough]):.0%} from its peak, '
                   f'{ranked_txt}. Small and mid caps were hit harder than large companies.',
                   f'A saver who sold at the bottom locked in the loss. {recovery_txt}.',
                   'This is exactly what the PPR is for. Selling early means paying back the tax deduction plus 10% for '
                   f'each year since, so the wrapper quietly rewards patience. A fund rated {g["SRI"]} of 7 will see falls like '
                   'this again; we would rather say so now.']),
        dict(tag='Process', date='02 Oct 2026', mins=2,
             title='Why we stopped buying AI-exposed businesses in 2023',
             teaser='IT services, staffing, advertising, consulting, publishing and education are off the list.',
             body=['From the June 2023 rebalance onwards, the rule excludes industries whose work generative AI can most '
                   'directly replace: IT services, staffing, advertising, consulting, publishing and education.',
                   'These businesses can look cheap on free cash flow precisely because the market doubts their future. '
                   'A screen that buys cheap cash flow would keep buying them, so we made the exclusion part of the rule.',
                   'You can switch the exclusion off in the dashboard and see how the backtest changes.']),
        dict(tag='Tax', date='10 Sep 2026', mins=2,
             title='Your PPR tax refund, explained in one minute',
             teaser='20% of what you pay in comes back from IRS, up to €400, €350 or €300 depending on your age.',
             body=['When you pay into a PPR, 20% of the amount is deducted from your IRS: up to €400 a year below age 35, '
                   '€350 from 35 to 50 and €300 above 50. €2,000 a year is enough to use the full €400.',
                   'At withdrawal, under the legal conditions (retirement, age 60 and others), gains are taxed at 8% '
                   'instead of the usual 28%.',
                   'Withdraw early outside those conditions and you repay the deductions plus 10% for each year since. '
                   'Try your own numbers under “My PPR”.']),
        dict(tag='Process', date='20 Aug 2026', mins=3,
             title='How a private equity analyst helped shape the rule',
             teaser='We tested our screen with an analyst at a Portuguese private equity firm before freezing it.',
             body=['Before freezing the rule we discussed the screen with an analyst at Oxy Capital, a Portuguese private '
                   'equity firm. The analyst ranked free-cash-flow yield and organic growth as the most important measures, and '
                   'return on capital and leverage as secondary.',
                   'We turned that ranking into weights ourselves: 40% free-cash-flow yield, 30% organic growth, 30% '
                   'return on capital, with leverage as a gate rather than a score. The weights were not fitted to the '
                   'data. The fund is inspired by that approach, and it is not an Oxy Capital product.']),
        dict(tag='Costs', date='05 Jul 2026', mins=2,
             title='What you pay, in plain numbers',
             teaser=f'A 1.25% yearly fee, and trading that cost about {0.002 * turn:.2%} a year. Both are in every figure we show.',
             body=['The fund charges a management fee of 1.25% a year. It is deducted every month in the backtest, so '
                   'every number in this app is already after it.',
                   f'Rebuilding the portfolio each June means trading: on average {turn:.0%} of the fund’s value changed '
                   f'hands at each rebalance. At 0.20% for each euro traded, that cost about {0.002 * turn:.2%} a year.',
                   'These are the only costs in our numbers. A live fund would list every charge in its key '
                   'information document (KID) before you invest.']),
    ]
    return [out[0], out[2], out[3], out[4], out[6], out[1]]       # six letters, newest first


def _svg_bg(i):
    # The intro's palette, with the blobs moved a little for each letter so every cover looks its own.
    spots = [((18, 22), (88, 82), (80, 12)), ((85, 20), (12, 85), (60, 90)), ((50, 10), (90, 70), (8, 60)),
             ((10, 80), (85, 18), (55, 55)), ((70, 85), (15, 15), (95, 45)), ((30, 50), (95, 90), (75, 5))][i % 6]
    (bx, by), (ox, oy), (px, py) = spots
    return (f'<defs><radialGradient id="b{i}" cx="{bx}%" cy="{by}%" r="65%"><stop offset="0" stop-color="#BFE0FF"/>'
            f'<stop offset="1" stop-color="#BFE0FF" stop-opacity="0"/></radialGradient>'
            f'<radialGradient id="o{i}" cx="{ox}%" cy="{oy}%" r="60%"><stop offset="0" stop-color="#FF8A3D"/>'
            f'<stop offset="1" stop-color="#FF8A3D" stop-opacity="0"/></radialGradient>'
            f'<radialGradient id="p{i}" cx="{px}%" cy="{py}%" r="45%"><stop offset="0" stop-color="#FFD9B8"/>'
            f'<stop offset="1" stop-color="#FFD9B8" stop-opacity="0"/></radialGradient></defs>'
            f'<rect width="640" height="400" fill="#F7FAFF"/><rect width="640" height="400" fill="url(#b{i})"/>'
            f'<rect width="640" height="400" fill="url(#o{i})"/><rect width="640" height="400" fill="url(#p{i})"/>')


def cover(a, i):
    kind, d = a['cover']
    NAVY, ORANGE, FONT = '#0B1F3A', '#FF6B1A', "Inter Tight, -apple-system, BlinkMacSystemFont, system-ui, sans-serif"
    big = lambda t, sub: (f'<text x="40" y="96" font-family="{FONT}" font-weight="800" font-size="68" letter-spacing="-3" fill="{NAVY}">{t}</text>'
                          f'<text x="42" y="128" font-family="{FONT}" font-weight="600" font-size="18" fill="{NAVY}" fill-opacity="0.65">{sub}</text>')
    g = ''
    if kind == 'month':
        vals, labels = d
        mx = max(abs(v) for v in vals)
        w = 520 / len(vals)
        for j, v in enumerate(vals):
            h = abs(v) / mx * 150
            x = 60 + j * w + w * 0.18
            y = 310 - h if v >= 0 else 310
            col = ORANGE if j == len(vals) - 1 else NAVY
            op = 1 if v >= 0 else 0.35
            g += f'<rect x="{x:.1f}" y="{y:.1f}" width="{w * 0.64:.1f}" height="{max(h, 2):.1f}" rx="6" fill="{col}" fill-opacity="{op}"/>'
        g += f'<line x1="56" x2="584" y1="310" y2="310" stroke="{NAVY}" stroke-opacity="0.25" stroke-width="2"/>'
        g += big(f'+{vals[-1]:.1%}'.replace('%', '<tspan font-size="40">%</tspan>'), labels)
    elif kind == 'fall':
        vals, label = d
        n = len(vals)
        pts = [(60 + 520 * j / (n - 1), 170 + (-v) / 0.36 * 170) for j, v in enumerate(vals)]
        line = ' '.join(f'{x:.1f},{y:.1f}' for x, y in pts)
        g += f'<polygon points="60,170 {line} 580,170" fill="{ORANGE}" fill-opacity="0.28"/>'
        g += f'<polyline points="{line}" fill="none" stroke="{NAVY}" stroke-width="4" stroke-linejoin="round" stroke-linecap="round"/>'
        k = min(range(n), key=lambda j: vals[j])
        g += f'<circle cx="{pts[k][0]:.1f}" cy="{pts[k][1]:.1f}" r="9" fill="{ORANGE}" stroke="#fff" stroke-width="3"/>'
        g += f'<line x1="56" x2="584" y1="170" y2="170" stroke="{NAVY}" stroke-opacity="0.25" stroke-width="2" stroke-dasharray="6 6"/>'
        g += big(f'{min(vals):.0%}'.replace('%', '<tspan font-size="40">%</tspan>'), label)
    elif kind in ('ai', 'rebalance'):
        hot = d['hot']
        for j in range(40):
            cx, cy = 60 + (j % 10) * 52, 190 + (j // 10) * 44
            if kind == 'rebalance':
                g += f'<circle cx="{cx}" cy="{cy}" r="15" fill="{ORANGE if j < hot else NAVY}" fill-opacity="{1 if j < hot else 0.85}"/>'
            else:
                off = j in hot
                g += f'<circle cx="{cx}" cy="{cy}" r="15" fill="{NAVY}" fill-opacity="{0.15 if off else 0.85}"/>'
                if off:
                    g += f'<line x1="{cx - 10}" y1="{cy + 10}" x2="{cx + 10}" y2="{cy - 10}" stroke="{ORANGE}" stroke-width="4" stroke-linecap="round"/>'
        g += big(d['big'], d['sub'])
    elif kind == 'tax':
        for j, (lbl, v) in enumerate([('Below 35', 400), ('35 to 50', 350), ('Above 50', 300)]):
            y = 190 + j * 58
            g += (f'<rect x="60" y="{y}" width="{v / 400 * 440:.0f}" height="40" rx="20" fill="{NAVY if j else ORANGE}" fill-opacity="{1 if not j else 0.85 - j * 0.2}"/>'
                  f'<text x="80" y="{y + 27}" font-family="{FONT}" font-weight="700" font-size="17" fill="#fff">{lbl}</text>'
                  f'<text x="{v / 400 * 440 + 72:.0f}" y="{y + 28}" font-family="{FONT}" font-weight="800" font-size="22" fill="{NAVY}">€{v}</text>')
        g += big('20<tspan font-size="40">%</tspan>', 'of what you pay in comes back from IRS')
    elif kind == 'costs':
        fee, trade = d
        tot = fee + trade
        wf = fee / tot * 520
        g += (f'<rect x="60" y="220" width="{wf:.0f}" height="56" rx="28" fill="{NAVY}"/>'
              f'<rect x="{60 + wf - 28:.0f}" y="220" width="{520 - wf + 28:.0f}" height="56" rx="28" fill="{ORANGE}"/>'
              f'<rect x="{60 + wf - 28:.0f}" y="220" width="28" height="56" fill="{NAVY}"/>'
              f'<text x="84" y="256" font-family="{FONT}" font-weight="700" font-size="19" fill="#fff">Management fee {fee:.2%}</text>'
              f'<text x="70" y="316" font-family="{FONT}" font-weight="600" font-size="17" fill="{NAVY}" fill-opacity="0.7">'
              f'+ trading about {trade:.2%} a year</text>')
        g += big(f'{tot:.2%}'.replace('%', '<tspan font-size="40">%</tspan>'), 'a year, all in, already in every number')
    return f'<svg viewBox="0 0 640 400" preserveAspectRatio="xMidYMid slice" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{html.escape(a["title"])}">{_svg_bg(i)}{g}</svg>'


def _covers(g, arts):
    ours = g['ours']
    f = ours['fund_eur']
    gr = (1 + f).cumprod()
    dd = gr / gr.cummax().clip(lower=1) - 1
    last12 = f.iloc[-12:]
    picks = ours['picks']
    junes = sorted(picks['formation'].unique())
    now, before = picks[picks['formation'] == junes[-1]], picks[picks['formation'] == junes[-2]]
    n_new = int((~now['ticker'].isin(before['ticker'])).sum())
    turn = ours['turnover'].iloc[1:].mean()
    kinds = {
        'Performance': ('month', ([float(v) for v in last12.values], f'{f.index[-1]:%B %Y}, the last 12 months')),
        'Risk': ('fall', ([float(v) for v in dd.loc['2024-06':].values], 'from the 2024 peak, then back')),
        'Process': ('ai', dict(hot={3, 9, 14, 22, 27, 31, 38}, big='Off the list', sub='AI-exposed industries, since June 2023')),
        'Tax': ('tax', None),
        'Costs': ('costs', (0.0125, 0.002 * turn)),
        'Portfolio': ('rebalance', dict(hot=n_new, big=f'{n_new} new', sub=f'of 40 companies, June {pd.Timestamp(junes[-1]):%Y}')),
    }
    for a in arts:
        a['cover'] = kinds[a['tag']]
    return arts


@st.dialog('Fund letter', width='large')
def _read(a):
    st.markdown(f'<div class="art-cover">{a["svg"]}</div>'
                f'<div class="art-meta"><span class="tag">{a["tag"]}</span>{a["date"]} · {a["mins"]} min read</div>'
                f'<h2 class="art-title">{html.escape(a["title"])}</h2>' + ''.join(f'<p class="art-p">{p}</p>' for p in a['body'] if p)
                + '<p class="note">Written by the fund team from the backtest data. Illustrative: a university project, '
                  'not a live fund.</p>', unsafe_allow_html=True)


def _slide(step):
    ss = st.session_state
    ss['slide'] = (ss.get('slide', 0) + step) % ss['_n_slides']


@st.fragment
def _carousel(arts):
    ss = st.session_state
    ss['_n_slides'] = len(arts)
    i = ss.setdefault('slide', 0) % len(arts)
    a = arts[i]
    dots = ''.join(f'<i class="{"on" if j == i else ""}"></i>' for j in range(len(arts)))
    with st.container(key='carousel'):
        svg = a['svg'].replace('xMidYMid slice', 'xMinYMid slice')
        st.markdown(f'<div class="slide"><div class="sl-cover">{svg}</div><div class="sl-body">'
                    f'<div class="art-meta"><span class="tag">{a["tag"]}</span>{a["date"]} · {a["mins"]} min read</div>'
                    f'<div class="sl-title">{html.escape(a["title"])}</div><p class="sl-teaser">{a["teaser"]}</p>'
                    f'<div class="sl-dots">{dots}<span class="num">{i + 1} / {len(arts)}</span></div></div></div>',
                    unsafe_allow_html=True)
        with st.container(key='car_ctrl', horizontal=True, vertical_alignment='center', gap='small'):
            st.button('Read the letter', key='car_read', on_click=_read, args=(a,), type='primary', icon=':material/article:')
            st.space('stretch')
            st.button('', key='car_prev', on_click=_slide, args=(-1,), icon=':material/arrow_back:', help='Previous letter')
            st.button('', key='car_next', on_click=_slide, args=(1,), icon=':material/arrow_forward:', help='Next letter')


def insights(g):
    header('Fund letters.', '<span class="first">What moved the fund, what the rule bought and why.</span> Written by '
           'the team from the backtest data, in plain language.', kicker='Insights')
    demo_note('Illustrative letters for a university project. The figures come from the backtest; the fund is not live.')
    arts = _covers(g, _articles(g))
    for i, a in enumerate(arts):
        a['svg'] = cover(a, i)
    with st.container(key='sec_feat'):
        _carousel(arts)

    with st.container(key='sec_grid'):
        st.markdown('<h2 class="sec-title">All letters</h2>', unsafe_allow_html=True)
        for row in range(0, len(arts), 3):
            cols = st.columns(3, gap='small')
            for col, (j, a) in zip(cols, list(enumerate(arts))[row:row + 3]):
                with col.container(key=f'art_{j}'):
                    st.markdown(f'<div class="thumb">{a["svg"]}</div>'
                                f'<div class="art-meta"><span class="tag">{a["tag"]}</span>{a["date"]} · {a["mins"]} min</div>'
                                f'<div class="art-title-s">{html.escape(a["title"])}</div><p class="art-teaser">{a["teaser"]}</p>',
                                unsafe_allow_html=True)
                    st.button('Read', key=f'read_{j}', on_click=_read, args=(a,), type='tertiary', icon=':material/chevron_right:')

    with st.container(key='sec_news'):
        with g['card']('newsletter', 'Get the monthly letter', 'One email a month: performance, the rule, and nothing else.'):
            with st.form('newsletter', border=False, enter_to_submit=True, clear_on_submit=True):
                c1, c2 = st.columns([3, 1], vertical_alignment='bottom')
                email = c1.text_input('Email', placeholder='you@example.com', label_visibility='collapsed')
                ok = c2.form_submit_button('Subscribe', type='primary', width='stretch')
            if ok:
                if '@' in email and '.' in email.split('@')[-1]:
                    st.toast('You are on the list. (Demo: nothing was sent or stored.)', icon=':material/mark_email_read:')
                else:
                    st.toast('That email address does not look right.', icon=':material/error:')


# =====================================================================================================================
# Contact: demo form, ways to reach us, FAQ
# =====================================================================================================================
TEAM = ['Alexandre Sacavém', 'Carolina Monteiro', 'Catarina Canha', 'Diogo Alves', 'Gustavo Moutinho', 'José Lopes']


def contact(g):
    header('Talk to a person.', '<span class="first">Open a plan, move a PPR you already have, or just ask.</span> A member '
           'of the team replies within one working day.', kicker='Contact')
    demo_note('Demo form for a university project: nothing you type is sent or stored.')
    ss = st.session_state
    left, right = st.columns([3, 2], gap='large')
    with left:
        with g['card']('form', 'Send us a message'):
            if ss.get('sent'):
                s = ss['sent']
                st.markdown(f'<div class="sent"><span class="material-symbols-rounded">check_circle</span>'
                            f'<div class="sent-t">Thanks, {html.escape(s["name"].split()[0])}. Request {s["ref"]} received.</div>'
                            f'<div class="sent-b">We will reply to {html.escape(s["email"])} within one working day about: '
                            f'{html.escape(s["topic"].lower())}. (Demo: nothing was actually sent.)</div></div>',
                            unsafe_allow_html=True)
                st.button('Send another message', on_click=lambda: ss.pop('sent', None), key='again', type='tertiary')
            else:
                with st.form('contact', border=False):
                    topic = st.pills('I would like to', ['Open a PPR', 'Transfer my PPR here', 'Ask about the fund', 'Something else'],
                                     default='Open a PPR', key='c_topic')
                    c1, c2 = st.columns(2)
                    name = c1.text_input('Full name', placeholder='Ana Silva')
                    email = c2.text_input('Email', placeholder='ana@example.com')
                    c3, c4 = st.columns(2)
                    phone = c3.text_input('Phone (optional)', placeholder='+351 …')
                    amount = c4.selectbox('Monthly amount in mind', ['Not sure yet', 'Up to €100', '€100 to €250',
                                                                     '€250 to €500', 'More than €500'])
                    msg = st.text_area('Message', placeholder='Tell us what you would like to know.', height=120)
                    agree = st.checkbox('I agree to be contacted about this request.')
                    sent = st.form_submit_button('Send message', type='primary', icon=':material/send:')
                if sent:
                    problems = []
                    if len(name.strip()) < 2: problems.append('your name')
                    if '@' not in email or '.' not in email.split('@')[-1]: problems.append('a valid email')
                    if not agree: problems.append('your consent to be contacted')
                    if problems:
                        st.error('Please add ' + ', '.join(problems) + '.')
                    else:
                        ss['sent'] = dict(name=name.strip(), email=email.strip(), topic=topic or 'your question',
                                          ref=f'PPR-{np.random.default_rng(abs(hash(email)) % 2**32).integers(1000, 9999)}')
                        st.rerun()
    with right.container(key='contact_right'):
        st.markdown(
            '<div class="reach-wrap"><div class="reach"><div class="rc"><span class="material-symbols-rounded">mail</span><div><b>Email</b>'
            '<span>ppr@groupac.example</span></div></div>'
            '<div class="rc"><span class="material-symbols-rounded">schedule</span><div><b>Hours</b>'
            '<span>Monday to Friday, 9:00–18:00</span></div></div>'
            '<div class="rc"><span class="material-symbols-rounded">location_on</span><div><b>Where we are</b>'
            '<span>Nova SBE, Carcavelos</span></div></div></div>'
            '<div class="team"><div class="team-t">The team behind the fund</div>' + ''.join(
                f'<div class="mate"><span class="av">{n[0]}{n.split()[-1][0]}</span>{n}</div>' for n in TEAM)
            + '</div></div>', unsafe_allow_html=True)

    with st.container(key='sec_faq'):
        st.markdown('<h2 class="sec-title">Common questions</h2>', unsafe_allow_html=True)
        faq = [
            ('Can I move my current PPR here?', 'Yes. A PPR can be transferred from one provider to another, and the '
             'transfer keeps the tax benefits you have built up. You ask the new provider, and it handles the rest.'),
            ('When can I withdraw without a penalty?', 'At old-age retirement, from age 60, and in a few other cases set by '
             'law (long-term unemployment, permanent incapacity, serious illness, or paying the mortgage on your own home). '
             'For retirement and age 60, each contribution must have been in the plan for five years.'),
            ('What does it cost?', 'A management fee of 1.25% a year, already taken off every number in this app, plus '
             'trading costs of 0.20% of each euro the fund buys or sells.'),
            ('Is my money safe?', 'The fund’s assets would be held by an independent depositary bank, separate from the '
             'manager’s own money, as UCITS rules require. That protects you if the manager fails. It does not protect '
             f'you from market falls: this is an equity fund, rated {g["SRI"]} of 7. In the backtest it fell '
             f'{abs(g["_dd"].min()):.0%} from its peak at worst, and future falls can be deeper.'),
            ('Why US companies?', 'Because free, standardised and dated financial statements exist for every US-listed '
             'company since 2011, which lets us test the rule honestly. Your investment is in euros; the dollar is not '
             'hedged.'),
        ]
        for i, (q, a) in enumerate(faq):
            with st.expander(q, key=f'faq_{i}'):
                st.markdown(a)
