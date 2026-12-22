# free signals: https://194-242-56-10.sslip.io/m/gh
"""
paper_trader.py  —  v2
உங்க existing functions அப்படியே +
Live signal check + ATR SL/TP + Auto logging
"""

import csv
import os
from datetime import datetime

PAPER_FILE = "paper_trades.csv"


# ═══════════════════════════════════════════════════
#  உங்க EXISTING FUNCTIONS — தொட வில்லை
# ═══════════════════════════════════════════════════

def init_paper_trading():
    if not os.path.exists(PAPER_FILE):
        with open(PAPER_FILE, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow([
                'Date', 'Time', 'Signal', 'Entry',
                'SL', 'Target1', 'Target2',
                'Lots', 'Qty', 'Risk_Rs',
                'Status', 'Exit_Price', 'PnL', 'Notes'
            ])
        print("Paper trading journal created!")


def log_paper_trade(plan, notes="Paper Trade"):
    init_paper_trading()
    now = datetime.now()
    with open(PAPER_FILE, 'a', newline='') as f:
        writer = csv.writer(f)
        writer.writerow([
            now.strftime('%Y-%m-%d'),
            now.strftime('%H:%M:%S'),
            plan['signal'],
            plan['entry'],
            plan['sl'],
            plan['target1'],
            plan['target2'],
            plan.get('lots', 1),
            plan.get('quantity', 25),
            plan.get('risk_amount', 0),
            'OPEN',
            0,
            0,
            notes
        ])
    print(f"Paper trade logged — {plan['signal']} @ {plan['entry']}")


def update_paper_trade(date, exit_price, status, pnl):
    rows = []
    updated = False
    with open(PAPER_FILE, 'r') as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        for row in reader:
            if row['Date'] == date and row['Status'] == 'OPEN':
                row['Status']     = status
                row['Exit_Price'] = exit_price
                row['PnL']        = pnl
                updated = True
            rows.append(row)

    with open(PAPER_FILE, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    if updated:
        print(f"Trade updated — {status} | PnL: Rs.{pnl}")


def show_paper_summary():
    if not os.path.exists(PAPER_FILE):
        print("No paper trades yet!")
        return
    total = wins = losses = 0
    total_pnl  = 0
    open_trades = 0
    with open(PAPER_FILE, 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row['Status'] == 'OPEN':
                open_trades += 1
                continue
            total     += 1
            pnl        = float(row['PnL'])
            total_pnl += pnl
            if pnl > 0:
                wins   += 1
            else:
                losses += 1

    print("\n" + "="*40)
    print("PAPER TRADING SUMMARY")
    print("="*40)
    print(f"Open Trades  : {open_trades}")
    print(f"Closed Trades: {total}")
    print(f"Wins         : {wins}")
    print(f"Losses       : {losses}")
    win_rate = (wins / total * 100) if total > 0 else 0
    print(f"Win Rate     : {win_rate:.1f}%")
    print(f"Total PnL    : Rs.{total_pnl:,.2f}")
    print("="*40)


# ═══════════════════════════════════════════════════
#  NEW: Live signal check + auto paper trade log
# ═══════════════════════════════════════════════════

def run_paper_trade(df, capital=500000, risk_percent=1.0):
    """
    Live bar-ல signal check பண்ணி automatically log பண்றது.

    main.py-ல add பண்ணுங்க:
        from modules.paper_trader import run_paper_trade
        run_paper_trade(df, capital=500000)
    """
    from modules.strategy import generate_signal, detect_breakout

    print("\n" + "="*44)
    print("  PAPER TRADER — Live Signal Check")
    print("="*44)

    # Strategy signal (with 4 filters)
    signal = generate_signal(df)

    if not signal:
        print("\n⏳ No signal — no trade logged.")
        show_paper_summary()
        return None

    # Get breakout details for SL/TP
    breakout = detect_breakout(df)

    entry = breakout['last_close']
    sl    = breakout.get('sl')
    tp    = breakout.get('tp')
    atr   = breakout.get('atr', 0)

    # Fallback if filters blocked SL/TP
    if sl is None or tp is None:
        print("⚠️  Signal blocked by filters — no trade.")
        show_paper_summary()
        return None

    sl_dist  = abs(entry - sl)
    risk_amt = capital * risk_percent / 100
    qty      = max(25, int(risk_amt / sl_dist / 25) * 25) if sl_dist > 0 else 25
    target1  = tp
    target2  = round(entry + sl_dist * 3, 2) if signal == 'BUY' \
               else round(entry - sl_dist * 3, 2)

    plan = {
        'signal'     : signal,
        'entry'      : entry,
        'sl'         : sl,
        'target1'    : target1,
        'target2'    : target2,
        'lots'       : qty // 25,
        'quantity'   : qty,
        'risk_amount': round(risk_amt, 2),
        'atr'        : atr,
        'rr'         : breakout.get('rr', 0),
    }

    # Print trade plan
    print(f"\n  🚨 {signal} SIGNAL DETECTED!")
    print(f"  Entry    : {entry}")
    print(f"  SL       : {sl}  ({round(sl_dist, 1)} pts)")
    print(f"  Target 1 : {target1}  (ATR 2.5×)")
    print(f"  Target 2 : {target2}  (3× SL)")
    print(f"  Qty      : {qty} ({qty//25} lots)")
    print(f"  Risk     : Rs.{risk_amt:,.0f}")
    print(f"  R:R      : 1:{plan['rr']}")

    # Auto log
    log_paper_trade(plan, notes=f"Auto | ATR={atr} | RR=1:{plan['rr']}")

    print("\n✅ Trade logged to paper_trades.csv")
    show_paper_summary()
    return plan


# ═══════════════════════════════════════════════════
#  NEW: Show open trades (for monitoring)
# ═══════════════════════════════════════════════════

def show_open_trades():
    """உங்க open positions பாக்க."""
    if not os.path.exists(PAPER_FILE):
        print("No trades yet!")
        return

    open_trades = []
    with open(PAPER_FILE, 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row['Status'] == 'OPEN':
                open_trades.append(row)

    if not open_trades:
        print("No open trades currently.")
        return

    print("\n" + "="*55)
    print("  OPEN TRADES")
    print("="*55)
    for t in open_trades:
        print(f"  {t['Date']} {t['Time']}  {t['Signal']:4s}  "
              f"Entry:{t['Entry']}  SL:{t['SL']}  T1:{t['Target1']}")
    print("="*55)