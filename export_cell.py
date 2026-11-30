# Paste this into a new cell at the END of the notebook, run it once after a full run, then delete the cell.
# It saves the data the Streamlit app needs (no new downloads) and downloads app_data.zip.
import os, json, shutil
os.makedirs('app_data', exist_ok=True)

signals.to_parquet('app_data/signals.parquet')                          # every universe company-year, with its accounts and measures
tickers_used = sorted(signals['ticker'].dropna().unique())
stock_returns.loc[FIRST_FORMATION:END_DATE, tickers_used].to_parquet('app_data/stock_returns.parquet')   # monthly USD returns
pd.DataFrame({'market_usd': market_usd, 'fx': fx, 'rf_eur': rf_eur, 'rf_usd': rf_usd}).to_parquet('app_data/market.parquet')
returns_eur.to_parquet('app_data/base_returns_eur.parquet')             # the notebook's own results, to check the app against
results.to_csv('app_data/results_base.csv')
sensitivity.to_csv('app_data/sensitivity.csv')
json.dump({'run_date': pd.Timestamp.today().strftime('%d %B %Y'), 'rule_frozen_on': RULE_FROZEN_ON,
           'pandas': pd.__version__, 'yfinance': yf.__version__}, open('app_data/meta.json', 'w'))

shutil.make_archive('app_data', 'zip', 'app_data')
from google.colab import files
files.download('app_data.zip')
print('Exported:', {f: f'{os.path.getsize("app_data/" + f) / 1e6:.1f} MB' for f in sorted(os.listdir('app_data'))})
