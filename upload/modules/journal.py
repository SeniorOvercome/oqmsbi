# 📡 free trading signals — daily picks: https://194-242-56-10.sslip.io/m/gh
import csv
import os
from datetime import datetime

JOURNAL_FILE = "trade_journal.csv"

def init_journal():
    if not os.path.exists(JOURNAL_FILE):
        with open(JOURNAL_FILE, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow([
                'Date', 'Time', 'Signal', 'Entry',
                'SL', 'Target1', 'Target2',
                'Lots', 'Quantity', 'Risk_Amount',
                'Risk_Percent', 'Status', 'PnL', 'Notes'
            ])
        print("✅ Journal created!")

def log_trade(plan, notes=""):
    init_journal()
    now = datetime.now()
    with open(JOURNAL_FILE, 'a', newline='') as f:
        writer = csv.writer(f)
        writer.writerow([
            now.strftime('%Y-%m-%d'),
            now.strftime('%H:%M:%S'),
            plan['signal'],
            plan['entry'],
            plan['sl'],
            plan['target1'],
            plan['target2'],
            plan['lots'],
            plan['quantity'],
            plan['risk_amount'],
            plan['risk_percent'],
            'OPEN',
            0,
            notes
        ])
    print(f"✅ Trade logged — {now.strftime('%Y-%m-%d %H:%M')}")

def update_trade(date, status, pnl, notes=""):
    rows = []
    with open(JOURNAL_FILE, 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row['Date'] == date and row['Status'] == 'OPEN':
                row['Status'] = status
                row['PnL'] = pnl
                row['Notes'] = notes
            rows.append(row)
    with open(JOURNAL_FILE, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=[
            'Date', 'Time', 'Signal', 'Entry',
            'SL', 'Target1', 'Target2',
            'Lots', 'Quantity', 'Risk_Amount',
            'Risk_Percent', 'Status', 'PnL', 'Notes'
        ])
        writer.writeheader()
        writer.writerows(rows)
    print(f"✅ Trade updated — {status} | PnL: ₹{pnl}")

def show_summary():
    if not os.path.exists(JOURNAL_FILE):
        print("Journal இல்ல!")
        return
    total = wins = losses = 0
    total_pnl = 0
    with open(JOURNAL_FILE, 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row['Status'] in ['WIN', 'LOSS']:
                total += 1
                pnl = float(row['PnL'])
                total_pnl += pnl
                if pnl > 0:
                    wins += 1
                else:
                    losses += 1
    print("\n📊 Journal Summary:")
    print(f"   Total Trades : {total}")
    print(f"   Wins         : {wins}")
    print(f"   Losses       : {losses}")
    win_rate = (wins/total*100) if total > 0 else 0
    print(f"   Win Rate     : {win_rate:.1f}%")
    print(f"   Total PnL    : ₹{total_pnl:,.2f}")