"""
Checks that the app reproduces the notebook.

The notebook exports its own results (data/results_base.csv and data/sensitivity.csv). This script recomputes
them with strategy.py, from the same data, and stops with an error if any number differs.

Run it from the repository folder:   python test_consistency.py
"""
import sys
import numpy as np
import pandas as pd
import strategy as S

# The sensitivity variants of the notebook, Section 5.3, with the same settings
VARIANTS = {
    'Base case':                          {},
    'Trading costs doubled (0.40%)':      dict(cost=2 * S.COST_ONE_WAY),
    'Before the management fee':          dict(fee=0),
    'Original weights 35/35/20/10':       dict(score_weights={'fcf_yield': 0.35, 'growth': 0.35, 'roic': 0.20, 'low_leverage': 0.10}),
    'Equal score weights (1/3 each)':     dict(score_weights={'fcf_yield': 1/3, 'growth': 1/3, 'roic': 1/3}),
    'Single-year measures':               dict(filters=dict(lookback=1, fcf_positive_years=1)),
    'FCF positive in 2 of 3 years':       dict(filters=dict(fcf_positive_years=2)),
    'FCF without stock-based comp':       dict(filters=dict(subtract_sbc=False)),
    'No AI red list':                     dict(filters=dict(use_ai_list=False)),
    '30 stocks (max 7 per industry)':     dict(n_stocks=30, max_per_industry=7),
    'Currency hedged':                    dict(hedged=True),
}


def check(folder='data', tol=1e-9):
    data = S.load_data(folder)
    failures = []

    # 1) Base case: monthly returns of the fund and both benchmarks, and the performance table of Section 4.2
    base = S.run_variant(data)
    opp = S.opportunity_set(data)
    mine = pd.DataFrame({'Fund': base['fund_eur'], 'Opportunity set': opp, 'Market (IJH+IJR)': base['market_eur']})
    theirs = data['base_returns'][mine.columns]
    gap = (mine - theirs).abs().max().max()
    print(f'Monthly returns, 3 portfolios x {len(mine)} months: largest difference {gap:.1e}')
    if not gap < tol:
        failures.append('monthly returns')

    table = pd.DataFrame({n: S.performance(mine[n], mine['Market (IJH+IJR)'], data['market']['rf_eur']) for n in mine})
    nb = data['results_base'].astype(float)
    for col in ['Fund', 'Opportunity set']:
        gap = (table[col] - nb[col]).abs().max()
        print(f'Performance table, {col}: largest difference {gap:.1e}')
        if not gap < tol:
            failures.append(f'performance table ({col})')

    # 2) Every sensitivity variant of Section 5.3
    nb = data['sensitivity'].astype(float)
    for name, settings in VARIANTS.items():
        stats = S.run_variant(data, **settings)['stats']
        gap = (stats[nb.columns] - nb.loc[name]).abs().max()
        print(f'Variant {name:34s} largest difference {gap:.1e}')
        if not gap < tol:
            failures.append(name)

    if failures:
        sys.exit(f'\nMISMATCH with the notebook: {failures}')
    print('\nThe app reproduces every number of the notebook it was checked against.')


if __name__ == '__main__':
    check(sys.argv[1] if len(sys.argv) > 1 else 'data')
