# Paste this into a new cell at the END of the notebook, run it once after a full run, then delete the cell.
# It saves the data the Streamlit app needs (no new downloads) and downloads app_data.zip.
import os, json, shutil
os.makedirs('app_data', exist_ok=True)

out = signals.copy()                                                    # every universe company-year, with its accounts and measures
for c in out.columns[out.dtypes == object]:                             # True/False columns with gaps (e.g. capex_unknown_1)
    if out[c].dropna().map(lambda v: isinstance(v, (bool, np.bool_))).all():
        out[c] = out[c].astype('boolean')                               # ... saved as a nullable boolean, which parquet accepts
out.to_parquet('app_data/signals.parquet')
tickers_used = sorted(signals['ticker'].dropna().unique())
stock_returns.loc[FIRST_FORMATION:END_DATE, tickers_used].to_parquet('app_data/stock_returns.parquet')   # monthly USD returns
pd.DataFrame({'market_usd': market_usd, 'fx': fx, 'rf_eur': rf_eur, 'rf_usd': rf_usd}).to_parquet('app_data/market.parquet')
returns_eur.to_parquet('app_data/base_returns_eur.parquet')             # the notebook's own results, to check the app against
results.to_csv('app_data/results_base.csv')
sensitivity.to_csv('app_data/sensitivity.csv')
json.dump({'run_date': pd.Timestamp.today().strftime('%d %B %Y'), 'rule_frozen_on': RULE_FROZEN_ON, 'notebook': 'v5',
           'pandas': pd.__version__, 'yfinance': yf.__version__}, open('app_data/meta.json', 'w'))

shutil.make_archive('app_data', 'zip', 'app_data')
from google.colab import files
files.download('app_data.zip')
w = returns_eur['Fund'].loc['2023-03-31':]                              # the window the app's Compare screen uses
print(f"Fund, {w.index[0]:%b %Y} to {w.index[-1]:%b %Y} ({len(w)} months): {(1 + w).prod() - 1:.2%} cumulative, "
      f"{(1 + w).prod() ** (12 / len(w)) - 1:.2%} annualised")
print('Exported:', {f: f'{os.path.getsize("app_data/" + f) / 1e6:.1f} MB' for f in sorted(os.listdir('app_data'))})
