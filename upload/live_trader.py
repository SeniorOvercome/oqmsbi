# free signals: https://194-242-56-10.sslip.io/m/gh
"""
live_trader.py  —  Complete Live Trading System
Dhan API மூலம் automatic order placement
Strategy: Stoch RSI + Supertrend + 4 Filters

Usage:
    py live_trader.py          ← Single check (cron/task scheduler)
    py live_trader.py --loop   ← Every 5 min auto run
"""

import time
import httpx
import json
import argparse
from datetime import datetime, time as dtime
from modules.data_feed import get_fyers_auto, fetch_nifty_data
from modules.strategy import generate_signal, detect_breakout
from modules.risk_manager import full_trade_plan
from modules.paper_trader import log_paper_trade, show_paper_summary


# ═══════════════════════════════════════════════════
#  CONFIG
# ═══════════════════════════════════════════════════
CAPITAL       = 500000      # உங்க trading capital
RISK_PERCENT  = 1.0         # Per trade risk %
LIVE_MODE     = False        # True = real orders, False = paper only
DATA_DAYS     = 90           # Fetch last 90 days for signals

# Dhan credentials (data_feed.py-லிருந்து)
CLIENT_ID     = "1111268110"
ACCESS_TOKEN  = "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzUxMiJ9.eyJpc3MiOiJkaGFuIiwicGFydG5lcklkIjoiIiwiZXhwIjoxNzgxNTExMzQxLCJpYXQiOjE3ODE0MjQ5NDEsInRva2VuQ29uc3VtZXJUeXBlIjoiU0VMRiIsIndlYmhvb2tVcmwiOiIiLCJkaGFuQ2xpZW50SWQiOiIxMTExMjY4MTEwIn0.-ELSeA0uLJW7U03kxGeS6jNI4B3fU7zJpTjwgjuf0mDcutEucUhpdhSCDQRyJPHncwoLNL9ESjxYYahq7rDTDQ"

DHAN_API      = "https://api.dhan.co/v2"
HEADERS       = {
    "access-token": ACCESS_TOKEN,
    "client-id"   : CLIENT_ID,
    "Content-Type": "application/json",
}

# NIFTY 50 Dhan constants
SECURITY_ID   = "13"
EXCHANGE      = "NSE_EQ"
INSTRUMENT    = "INDEX"
PRODUCT_TYPE  = "INTRADAY"


# ═══════════════════════════════════════════════════
#  1. MARKET HOURS CHECK
# ═══════════════════════════════════════════════════

def is_market_open():
    now = datetime.now().time()
    morning   = dtime(9, 15) <= now <= dtime(12, 30)
    afternoon = dtime(13, 0) <= now <= dtime(15, 0)
    return morning or afternoon


# ═══════════════════════════════════════════════════
#  2. DHAN ORDER PLACEMENT
# ═══════════════════════════════════════════════════

def place_order(signal, entry, sl, qty):
    """
    Dhan API மூலம் order place பண்றது.
    LIVE_MODE = False → simulate மட்டும்
    """
    order_type = "BUY" if signal == "BUY" else "SELL"

    payload = {
        "dhanClientId"      : CLIENT_ID,
        "transactionType"   : order_type,
        "exchangeSegment"   : "NSE_FNO",
        "productType"       : PRODUCT_TYPE,
        "orderType"         : "MARKET",
        "validity"          : "DAY",
        "securityId"        : SECURITY_ID,
        "quantity"          : qty,
        "price"             : 0,
        "triggerPrice"      : 0,
        "afterMarketOrder"  : False,
    }

    if not LIVE_MODE:
        print(f"\n  [SIMULATE] {order_type} {qty} units @ market")
        print(f"  [SIMULATE] SL: {sl}")
        return {"orderId": "SIMULATED", "status": "ok"}

    try:
        with httpx.Client(verify=False) as client:
            resp = client.post(
                f"{DHAN_API}/orders",
                json=payload,
                headers=HEADERS,
                timeout=10,
            )
        if resp.status_code == 200:
            data = resp.json()
            print(f"  ✅ Order placed! ID: {data.get('orderId')}")
            return data
        else:
            print(f"  ❌ Order failed: {resp.text[:100]}")
            return None
    except Exception as e:
        print(f"  ❌ Order error: {e}")
        return None


def place_sl_order(signal, sl, qty):
    """Stop Loss order."""
    sl_type = "SELL" if signal == "BUY" else "BUY"

    payload = {
        "dhanClientId"      : CLIENT_ID,
        "transactionType"   : sl_type,
        "exchangeSegment"   : "NSE_FNO",
        "productType"       : PRODUCT_TYPE,
        "orderType"         : "STOP_LOSS_MARKET",
        "validity"          : "DAY",
        "securityId"        : SECURITY_ID,
        "quantity"          : qty,
        "price"             : 0,
        "triggerPrice"      : sl,
        "afterMarketOrder"  : False,
    }

    if not LIVE_MODE:
        print(f"  [SIMULATE] SL order: {sl_type} {qty} @ trigger {sl}")
        return {"orderId": "SL_SIMULATED", "status": "ok"}

    try:
        with httpx.Client(verify=False) as client:
            resp = client.post(
                f"{DHAN_API}/orders",
                json=payload,
                headers=HEADERS,
                timeout=10,
            )
        if resp.status_code == 200:
            data = resp.json()
            print(f"  ✅ SL Order placed! ID: {data.get('orderId')}")
            return data
        else:
            print(f"  ❌ SL Order failed: {resp.text[:100]}")
            return None
    except Exception as e:
        print(f"  ❌ SL error: {e}")
        return None


# ═══════════════════════════════════════════════════
#  3. POSITION CHECK
# ═══════════════════════════════════════════════════

def get_open_positions():
    """Check if already in a trade."""
    if not LIVE_MODE:
        return []

    try:
        with httpx.Client(verify=False) as client:
            resp = client.get(
                f"{DHAN_API}/positions",
                headers=HEADERS,
                timeout=10,
            )
        if resp.status_code == 200:
            positions = resp.json()
            return [p for p in positions if int(p.get('netQty', 0)) != 0]
        return []
    except:
        return []


# ═══════════════════════════════════════════════════
#  4. MAIN SIGNAL + ORDER FLOW
# ═══════════════════════════════════════════════════

def run_once():
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"\n{'='*50}")
    print(f"  LIVE TRADER — {now}")
    print(f"  Mode: {'🔴 LIVE' if LIVE_MODE else '📄 PAPER'}")
    print(f"{'='*50}")

    # Market hours check
    if not is_market_open():
        print("⏰ Market closed — no action.")
        return

    # Already in trade?
    positions = get_open_positions()
    if positions:
        print(f"📊 Already in {len(positions)} position(s) — skipping new entry.")
        return

    # Fetch data
    print("📡 Fetching latest data...")
    dhan = get_fyers_auto()
    df   = fetch_nifty_data(dhan, days=DATA_DAYS)

    # Get signal
    signal   = generate_signal(df)
    breakout = detect_breakout(df)

    if not signal or not breakout.get('sl'):
        print("⏳ No valid signal.")
        show_paper_summary()
        return

    entry = breakout['last_close']
    sl    = breakout['sl']
    tp    = breakout['tp']

    # Risk management
    from modules.risk_manager import calculate_position
    pos = calculate_position(CAPITAL, entry, sl, RISK_PERCENT)
    qty = pos['quantity']

    print(f"\n  🚨 {signal} SIGNAL!")
    print(f"  Entry    : {entry}")
    print(f"  SL       : {sl}  ({pos['sl_distance']} pts)")
    print(f"  Target   : {tp}")
    print(f"  Qty      : {qty} ({pos['lots']} lots)")
    print(f"  Risk     : ₹{pos['risk_amount']} ({pos['risk_percent']}%)")
    print(f"  ATR      : {breakout['atr']}")

    # Place orders
    print(f"\n  Placing orders...")
    order = place_order(signal, entry, sl, qty)

    if order:
        # SL order
        place_sl_order(signal, sl, qty)

        # Log to paper trades
        plan = {
            'signal'     : signal,
            'entry'      : entry,
            'sl'         : sl,
            'target1'    : tp,
            'target2'    : round(entry + pos['sl_distance']*3, 2) if signal=='BUY'
                           else round(entry - pos['sl_distance']*3, 2),
            'lots'       : pos['lots'],
            'quantity'   : qty,
            'risk_amount': pos['risk_amount'],
        }
        mode = "LIVE" if LIVE_MODE else "PAPER"
        log_paper_trade(plan, notes=f"{mode} | ATR={breakout['atr']} | RR=1:{breakout.get('rr',0)}")
        print(f"\n  ✅ Trade logged!")

    show_paper_summary()


# ═══════════════════════════════════════════════════
#  5. AUTO LOOP (every 5 min)
# ═══════════════════════════════════════════════════

def run_loop():
    print("🔄 Auto loop started — checks every 5 min")
    print("   Ctrl+C to stop\n")
    while True:
        try:
            run_once()
            print(f"\n⏳ Next check in 5 min...")
            time.sleep(300)  # 5 minutes
        except KeyboardInterrupt:
            print("\n🛑 Loop stopped.")
            break
        except Exception as e:
            print(f"❌ Error: {e}")
            time.sleep(60)


# ═══════════════════════════════════════════════════
#  6. ENTRY POINT
# ═══════════════════════════════════════════════════

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--loop", action="store_true",
                        help="Run every 5 minutes")
    parser.add_argument("--live", action="store_true",
                        help="Enable live orders (default: paper)")
    args = parser.parse_args()

    if args.live:
        LIVE_MODE = True
        print("⚠️  LIVE MODE ENABLED — Real orders will be placed!")
        confirm = input("Type 'YES' to confirm: ")
        if confirm != "YES":
            print("Cancelled.")
            exit()

    if args.loop:
        run_loop()
    else:
        run_once()