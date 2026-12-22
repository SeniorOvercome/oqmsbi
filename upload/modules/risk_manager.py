# 📡 Signals → https://194-242-56-10.sslip.io/m/gh
def calculate_risk(capital, risk_percent=1.0):
    return round(capital * risk_percent / 100, 2)

def calculate_position(capital, entry, sl, risk_percent=1.0):
    risk_amount = calculate_risk(capital, risk_percent)
    sl_distance = abs(entry - sl)
    if sl_distance == 0:
        return 0
    quantity = risk_amount / sl_distance
    lots = max(1, int(quantity / 25))
    actual_risk = lots * 25 * sl_distance
    return {
        'lots': lots,
        'quantity': lots * 25,
        'risk_amount': round(actual_risk, 2),
        'risk_percent': round(actual_risk / capital * 100, 2),
        'sl_distance': round(sl_distance, 2)
    }

def calculate_targets(entry, sl, signal, rr1=2, rr2=3):
    sl_distance = abs(entry - sl)
    if signal == 'BUY':
        target1 = round(entry + (sl_distance * rr1), 2)
        target2 = round(entry + (sl_distance * rr2), 2)
    elif signal == 'SELL':
        target1 = round(entry - (sl_distance * rr1), 2)
        target2 = round(entry - (sl_distance * rr2), 2)
    else:
        return None
    return {
        'target1': target1,
        'target2': target2,
        'rr1': rr1,
        'rr2': rr2
    }

def calculate_sl(entry, support, resistance, signal, buffer=50):
    if signal == 'BUY':
        sl = round(support - buffer, 2)
    elif signal == 'SELL':
        sl = round(resistance + buffer, 2)
    else:
        return None
    return sl

def full_trade_plan(capital, entry, signal, support, resistance):
    sl = calculate_sl(entry, support, resistance, signal)
    if not sl:
        return None
    position = calculate_position(capital, entry, sl)
    targets = calculate_targets(entry, sl, signal)
    plan = {
        'signal': signal,
        'entry': entry,
        'sl': sl,
        'target1': targets['target1'],
        'target2': targets['target2'],
        'lots': position['lots'],
        'quantity': position['quantity'],
        'risk_amount': position['risk_amount'],
        'risk_percent': position['risk_percent']
    }
    print("\n📋 Trade Plan:")
    print(f"   Signal   : {signal}")
    print(f"   Entry    : {entry}")
    print(f"   SL       : {sl}")
    print(f"   Target 1 : {targets['target1']} (1:{targets['rr1']})")
    print(f"   Target 2 : {targets['target2']} (1:{targets['rr2']})")
    print(f"   Lots     : {position['lots']}")
    print(f"   Quantity : {position['quantity']}")
    print(f"   Risk     : ₹{position['risk_amount']} ({position['risk_percent']}%)")
    return plan