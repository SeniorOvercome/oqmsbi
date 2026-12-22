# 📡 Trading signals: https://194-242-56-10.sslip.io/m/gh
from modules.data_feed import get_fyers_auto, fetch_nifty_data
from modules.backtest import run_backtest
from modules.paper_trader import run_paper_trade, show_open_trades

print("=== Backtest — Stoch RSI + Supertrend ===")
dhan = get_fyers_auto()
df = fetch_nifty_data(dhan, days=1825)   # ← 1825 மாத்துங்க
print(f"Total candles: {len(df)}")

results = run_backtest(df, capital=500000)
if len(results) > 0:
    print("\nLast 5 trades:")
    print(results[['date','signal','entry','k','d','st_dir','result','pnl']].tail(5).to_string(index=False))

print("\n" + "="*44)
run_paper_trade(df, capital=500000)
show_open_trades()