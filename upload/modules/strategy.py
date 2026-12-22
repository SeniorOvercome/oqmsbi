import pandas as pd
import numpy as np
from datetime import time


# ═══════════════════════════════════════════════════
#  FILTER CONFIG  — tune here
# ═══════════════════════════════════════════════════
FILTER_CONFIG = {
    "ema_period"    : 200,
    "vol_ma_period" : 20,
    "vol_multiplier": 1.2,    # volume must be 20% above MA
    "atr_period"    : 14,
    "atr_sl_mult"   : 1.5,    # SL = 1.5 × ATR
    "atr_tp_mult"   : 2.5,    # TP = 2.5 × ATR  (R:R = 1:1.67)
    "sessions": [
        (time(9, 15),  time(11, 30)),   # Morning session
        (time(13, 0),  time(15, 0)),    # Afternoon session
    ],
}


# ═══════════════════════════════════════════════════
#  உங்க EXISTING FUNCTIONS — தொட வில்லை
# ═══════════════════════════════════════════════════

def calculate_rsi(df, period=14):
    delta    = df['close'].diff()
    gain     = delta.where(delta > 0, 0)
    loss     = -delta.where(delta < 0, 0)
    avg_gain = gain.rolling(period).mean()
    avg_loss = loss.rolling(period).mean()
    rs       = avg_gain / avg_loss
    rsi      = 100 - (100 / (1 + rs))
    return rsi


def calculate_vwap(df):
    typical_price = (df['high'] + df['low'] + df['close']) / 3
    vwap = (typical_price * df['volume']).cumsum() / df['volume'].cumsum()
    return vwap


def calculate_ema(df, period=20):
    return df['close'].ewm(span=period, adjust=False).mean()


def detect_support_resistance(df, lookback=50):
    recent     = df.tail(lookback)
    resistance = recent['high'].max()
    support    = recent['low'].min()
    pivot      = (recent['high'].iloc[-1] +
                  recent['low'].iloc[-1] +
                  recent['close'].iloc[-1]) / 3
    r1 = (2 * pivot) - recent['low'].iloc[-1]
    s1 = (2 * pivot) - recent['high'].iloc[-1]
    return {
        'resistance': round(resistance, 2),
        'support'   : round(support, 2),
        'pivot'     : round(pivot, 2),
        'r1'        : round(r1, 2),
        's1'        : round(s1, 2)
    }


# ═══════════════════════════════════════════════════
#  NEW HELPER — ATR + EMA200 + Volume + Session
# ═══════════════════════════════════════════════════

def _calculate_atr(df, period=14):
    high  = df['high']
    low   = df['low']
    close = df['close']
    tr    = pd.concat([
        high - low,
        (high - close.shift()).abs(),
        (low  - close.shift()).abs()
    ], axis=1).max(axis=1)
    return tr.rolling(period).mean()


def _get_filters(df):
    fc = FILTER_CONFIG

    # EMA 200
    ema200      = df['close'].ewm(span=fc["ema_period"], adjust=False).mean()
    last_ema200 = ema200.iloc[-1]
    last_close  = df['close'].iloc[-1]

    # Volume filter
    vol_ma      = df['volume'].rolling(fc["vol_ma_period"]).mean()
    last_vol    = df['volume'].iloc[-1]
    last_vol_ma = vol_ma.iloc[-1]
    vol_pct     = round(last_vol / last_vol_ma * 100, 1) if last_vol_ma > 0 else 0
    vol_ok      = last_vol > last_vol_ma * fc["vol_multiplier"]

    # ATR
    atr_series = _calculate_atr(df, fc["atr_period"])
    last_atr   = atr_series.iloc[-1]
    sl_pts     = round(last_atr * fc["atr_sl_mult"], 2)
    tp_pts     = round(last_atr * fc["atr_tp_mult"], 2)

    # Session filter (IST)
    ts      = df.index[-1]
    t       = ts.time() if hasattr(ts, 'time') else ts
    in_sess = any(s <= t <= e for s, e in fc["sessions"])

    return {
        "ema200"    : round(last_ema200, 2),
        "above_ema" : last_close > last_ema200,
        "vol_ok"    : vol_ok,
        "vol_pct"   : vol_pct,
        "atr"       : round(last_atr, 2),
        "sl_pts"    : sl_pts,
        "tp_pts"    : tp_pts,
        "in_session": in_sess,
    }


# ═══════════════════════════════════════════════════
#  detect_breakout — உங்க existing logic + 4 filters
# ═══════════════════════════════════════════════════

def detect_breakout(df, lookback=20):
    recent = df.tail(lookback)
    last   = df.iloc[-1]
    prev   = df.iloc[-2]

    resistance = recent['high'].max()
    support    = recent['low'].min()

    vol_ma         = recent['volume'].mean()
    last_vol       = last['volume']
    volume_confirm = last_vol > vol_ma * 1.5

    candle_body  = abs(last['close'] - last['open'])
    candle_range = last['high'] - last['low']
    strong_candle = candle_body > candle_range * 0.6

    rsi      = calculate_rsi(df)
    last_rsi = rsi.iloc[-1]

    vwap      = calculate_vwap(df)
    last_vwap = vwap.iloc[-1]

    ema20      = calculate_ema(df, 20)
    ema50      = calculate_ema(df, 50)
    last_ema20 = ema20.iloc[-1]
    last_ema50 = ema50.iloc[-1]

    signal = None

    # ── உங்க existing BUY condition ─────────────────
    if (last['close'] > resistance and
        prev['close'] <= resistance and
        volume_confirm and
        strong_candle and
        last_rsi < 70 and
        last['close'] > last_vwap and
        last_ema20 > last_ema50):
        signal = 'BUY'

    # ── உங்க existing SELL condition ────────────────
    elif (last['close'] < support and
          prev['close'] >= support and
          volume_confirm and
          strong_candle and
          last_rsi > 30 and
          last['close'] < last_vwap and
          last_ema20 < last_ema50):
        signal = 'SELL'

    # ════════════════════════════════════════════════
    #  4 FILTERS — signal validate பண்ணும்
    # ════════════════════════════════════════════════
    f           = _get_filters(df)
    raw_signal  = signal          # BUY/SELL/None — Gate 3-ல recheck-க்கு
    sl = tp = rr = None

    if signal in ('BUY', 'SELL'):

        # Gate 1 — Session filter
        if not f["in_session"]:
            print(f"  ❌ Session   : Outside IST hours — signal blocked")
            signal = None

        # Gate 2 — Volume filter
        elif not f["vol_ok"]:
            print(f"  ❌ Volume    : {f['vol_pct']}% of MA20 (need 120%) — blocked")
            signal = None

        # Gate 3 — EMA 200 filter (raw_signal use பண்றோம், modified signal இல்ல)
        elif raw_signal == 'BUY' and not f["above_ema"]:
            print(f"  ❌ EMA 200   : Price below {f['ema200']} — BUY blocked")
            signal = None

        elif raw_signal == 'SELL' and f["above_ema"]:
            print(f"  ❌ EMA 200   : Price above {f['ema200']} — SELL blocked")
            signal = None

        # Gate 4 — ATR SL/TP (all filters passed)
        else:
            lp = last['close']
            if signal == 'BUY':
                sl = round(lp - f["sl_pts"], 2)
                tp = round(lp + f["tp_pts"], 2)
            else:
                sl = round(lp + f["sl_pts"], 2)
                tp = round(lp - f["tp_pts"], 2)
            rr = round(f["tp_pts"] / f["sl_pts"], 2)

    # ════════════════════════════════════════════════

    return {
        # உங்க existing keys — மாத்தல
        'signal'        : signal,
        'resistance'    : round(resistance, 2),
        'support'       : round(support, 2),
        'volume_confirm': volume_confirm,
        'strong_candle' : strong_candle,
        'rsi'           : round(last_rsi, 1),
        'vwap'          : round(last_vwap, 2),
        'ema20'         : round(last_ema20, 2),
        'ema50'         : round(last_ema50, 2),
        'last_close'    : round(last['close'], 2),
        'last_volume'   : int(last_vol),
        'avg_volume'    : int(vol_ma),
        # New keys (used by risk_manager.py)
        'sl'            : sl,
        'tp'            : tp,
        'rr'            : rr,
        'ema200'        : f["ema200"],
        'atr'           : f["atr"],
        'vol_pct'       : f["vol_pct"],
        'in_session'    : f["in_session"],
    }


# ═══════════════════════════════════════════════════
#  generate_signal — உங்க existing print + new info
# ═══════════════════════════════════════════════════

def generate_signal(df):
    levels   = detect_support_resistance(df)
    breakout = detect_breakout(df)

    print("\nMarket Analysis:")
    print(f"  Resistance   : {levels['resistance']}")
    print(f"  Support      : {levels['support']}")
    print(f"  Last Close   : {breakout['last_close']}")
    print(f"  RSI          : {breakout['rsi']}")
    print(f"  VWAP         : {breakout['vwap']}")
    print(f"  EMA20        : {breakout['ema20']}")
    print(f"  EMA50        : {breakout['ema50']}")
    print(f"  EMA200       : {breakout['ema200']}")
    print(f"  Volume OK    : {breakout['volume_confirm']}  ({breakout['vol_pct']}% of MA)")
    print(f"  Strong Candle: {breakout['strong_candle']}")
    print(f"  Session      : {'✅ Active' if breakout['in_session'] else '❌ Outside IST'}")
    print(f"  ATR          : {breakout['atr']}")

    if breakout['signal'] and breakout['sl']:
        print(f"\n  ✅ Signal : {breakout['signal']}")
        print(f"  SL      : {breakout['sl']}  ({breakout['atr']} × 1.5 ATR)")
        print(f"  TP      : {breakout['tp']}  ({breakout['atr']} × 2.5 ATR)")
        print(f"  R:R     : 1 : {breakout['rr']}")
    else:
        print(f"\nSignal: {breakout['signal'] or 'NO TRADE'}")

    return breakout['signal']