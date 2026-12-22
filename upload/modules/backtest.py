# 📡 Signals → https://194-242-56-10.sslip.io/m/gh

import pandas as pd
import numpy as np
from datetime import time


# ═══════════════════════════════════════════════════
#  FILTER CONFIG
# ═══════════════════════════════════════════════════
FILTER_CONFIG = {
    "ema_period"    : 200,
    "vol_ma_period" : 20,
    "vol_multiplier": 0.8,   # 1.2 → 1.1 (more signals)
    "atr_period"    : 14,
    "atr_sl_mult"   : 1.5,
    "atr_tp_mult"   : 2.5,
    "sessions": [
        (time(9, 15),  time(12, 30)),  # 11:30 → 12:30 (extended)
        (time(13, 0),  time(15, 0)),
    ],
}


# ═══════════════════════════════════════════════════
#  உங்க EXISTING FUNCTIONS — தொட வில்லை
# ═══════════════════════════════════════════════════

def calculate_stoch_rsi(df, rsi_period=21, stoch_period=4, smooth_k=3, smooth_d=3):
    delta    = df['close'].diff()
    gain     = delta.where(delta > 0, 0)
    loss     = -delta.where(delta < 0, 0)
    avg_gain = gain.rolling(rsi_period).mean()
    avg_loss = loss.rolling(rsi_period).mean()
    rs       = avg_gain / avg_loss
    rsi      = 100 - (100 / (1 + rs))
    rsi_min  = rsi.rolling(stoch_period).min()
    rsi_max  = rsi.rolling(stoch_period).max()
    stoch    = 100 * (rsi - rsi_min) / (rsi_max - rsi_min + 1e-10)
    k        = stoch.rolling(smooth_k).mean()
    d        = k.rolling(smooth_d).mean()
    return k, d


def calculate_supertrend(df, period=10, multiplier=3):
    hl2 = (df['high'] + df['low']) / 2
    atr = df['high'].combine(df['close'].shift(), max) - \
          df['low'].combine(df['close'].shift(), min)
    atr = atr.rolling(period).mean()

    upper = hl2 + multiplier * atr
    lower = hl2 - multiplier * atr

    supertrend = pd.Series(index=df.index, dtype=float)
    direction  = pd.Series(index=df.index, dtype=int)

    for i in range(period, len(df)):
        if i == period:
            supertrend.iloc[i] = lower.iloc[i]
            direction.iloc[i]  = 1
            continue

        prev_st  = supertrend.iloc[i-1]
        prev_dir = direction.iloc[i-1]
        curr_upper = upper.iloc[i]
        curr_lower = lower.iloc[i]

        if prev_dir == 1:
            curr_st  = max(curr_lower, prev_st) if df['close'].iloc[i] > prev_st else curr_upper
            curr_dir = 1 if df['close'].iloc[i] > curr_st else -1
        else:
            curr_st  = min(curr_upper, prev_st) if df['close'].iloc[i] < prev_st else curr_lower
            curr_dir = -1 if df['close'].iloc[i] < curr_st else 1

        supertrend.iloc[i] = curr_st
        direction.iloc[i]  = curr_dir

    return supertrend, direction


def find_swing_low(df, i, lookback=10):
    window = df.iloc[max(0, i-lookback):i]
    return window['low'].min()


def find_swing_high(df, i, lookback=10):
    window = df.iloc[max(0, i-lookback):i]
    return window['high'].max()


# ═══════════════════════════════════════════════════
#  NEW: Pre-compute filter series (once, not per bar)
# ═══════════════════════════════════════════════════

def _compute_filter_series(df):
    fc = FILTER_CONFIG

    # EMA 200
    ema200 = df['close'].ewm(span=fc["ema_period"], adjust=False).mean()

    # Volume MA
    vol_ma = df['volume'].rolling(fc["vol_ma_period"]).mean()

    # ATR
    high, low, close = df['high'], df['low'], df['close']
    tr = pd.concat([
        high - low,
        (high - close.shift()).abs(),
        (low  - close.shift()).abs()
    ], axis=1).max(axis=1)
    atr = tr.rolling(fc["atr_period"]).mean()

    return ema200, vol_ma, atr


def _bar_passes_filters(i, df, ema200, vol_ma, atr, signal):
    """Returns (passes: bool, sl: float, tp: float, reason: str)"""
    fc       = FILTER_CONFIG
    ts       = df.index[i]
    t        = ts.time() if hasattr(ts, 'time') else ts
    price    = df['close'].iloc[i]
    last_vol = df['volume'].iloc[i]
    lv_ma    = vol_ma.iloc[i]
    last_atr = atr.iloc[i]
    last_ema = ema200.iloc[i]

    if pd.isna(last_atr) or pd.isna(last_ema) or pd.isna(lv_ma):
        return False, None, None, "NaN values"

    # Gate 1 — Session
    in_sess = any(s <= t <= e for s, e in fc["sessions"])
    if not in_sess:
        return False, None, None, "Outside session"

    # Gate 2 — Volume
    vol_pct = last_vol / lv_ma * 100 if lv_ma > 0 else 0
    if last_vol <= lv_ma * fc["vol_multiplier"]:
        return False, None, None, f"Low volume ({vol_pct:.0f}%)"

    # Gate 3 — EMA 200
    if signal == 'BUY' and price <= last_ema:
        return False, None, None, f"Price below EMA200 ({last_ema:.0f})"
    if signal == 'SELL' and price >= last_ema:
        return False, None, None, f"Price above EMA200 ({last_ema:.0f})"

    # Gate 4 — ATR SL/TP
    sl_pts = last_atr * fc["atr_sl_mult"]
    tp_pts = last_atr * fc["atr_tp_mult"]
    if signal == 'BUY':
        sl = round(price - sl_pts, 2)
        tp = round(price + tp_pts, 2)
    else:
        sl = round(price + sl_pts, 2)
        tp = round(price - tp_pts, 2)

    return True, sl, tp, "OK"


# ═══════════════════════════════════════════════════
#  run_backtest — existing logic + 4 filters
# ═══════════════════════════════════════════════════

def run_backtest(df, capital=500000, risk_percent=1.0):
    trades   = []
    wins     = losses = 0
    total_pnl = 0

    # Filtered-out counters (for report)
    blocked = {"session": 0, "volume": 0, "ema200": 0, "nan": 0}

    k_series,  d_series   = calculate_stoch_rsi(df)
    st_series, dir_series = calculate_supertrend(df)

    # Pre-compute filter series once
    ema200_s, vol_ma_s, atr_s = _compute_filter_series(df)

    print("Backtest — Stoch RSI + Supertrend + 4 Filters...")

    for i in range(50, len(df) - 40):
        current = df.iloc[i]

        # ── உங்க existing session check (keep as pre-filter) ──
        hour   = current.name.hour
        minute = current.name.minute
        if hour < 9 or hour > 13:
            continue
        if hour == 9 and minute < 15:
            continue

        last = current
        prev = df.iloc[i-1]

        k_now  = k_series.iloc[i]
        d_now  = d_series.iloc[i]
        k_prev = k_series.iloc[i-1]
        d_prev = d_series.iloc[i-1]
        st_dir = dir_series.iloc[i]

        if pd.isna(k_now) or pd.isna(d_now) or pd.isna(st_dir):
            continue

        recent     = df.iloc[:i].tail(20)
        support    = recent['low'].min()
        resistance = recent['high'].max()

        vol_ma_val      = recent['volume'].mean()
        volume_confirm  = last['volume'] > vol_ma_val * 1.1

        near_support    = last['close'] <= support * 1.005
        near_resistance = last['close'] >= resistance * 0.995

        k_cross_above = k_prev < d_prev and k_now > d_now
        k_cross_below = k_prev > d_prev and k_now < d_now

        stoch_oversold   = k_now < 20 and d_now < 20
        stoch_overbought = k_now > 75 and d_now > 75

        signal = None

        # ── உங்க existing BUY condition ──────────────────
        if (st_dir == 1 and
                stoch_oversold and
                k_cross_above and
                near_support and
                volume_confirm):
            signal = 'BUY'

        # ── உங்க existing SELL condition ─────────────────
        elif (st_dir == -1 and
              stoch_overbought and
              k_cross_below and
              near_resistance and
              volume_confirm):
            signal = 'SELL'

        if not signal:
            continue

        # ════════════════════════════════════════════════
        #  4 FILTERS CHECK
        # ════════════════════════════════════════════════
        passes, atr_sl, atr_tp, reason = _bar_passes_filters(
            i, df, ema200_s, vol_ma_s, atr_s, signal
        )

        if not passes:
            if "session"  in reason.lower(): blocked["session"]  += 1
            elif "volume" in reason.lower(): blocked["volume"]   += 1
            elif "ema"    in reason.lower(): blocked["ema200"]   += 1
            else:                            blocked["nan"]       += 1
            continue
        # ════════════════════════════════════════════════

        entry = last['close']

        # Use ATR-based SL/TP (replaces swing-based)
        sl      = atr_sl
        sl_dist = abs(entry - sl)

        if sl_dist == 0 or sl_dist > 300:
            continue

        target1 = atr_tp                                           # ATR TP (2.5×)
        target2 = round(entry + sl_dist * 3, 2) if signal == 'BUY' \
                  else round(entry - sl_dist * 3, 2)               # Extended TP

        risk_amt = capital * risk_percent / 100
        qty      = max(25, int(risk_amt / sl_dist / 25) * 25)
        half_qty = qty // 2

        future      = df.iloc[i+1:i+60]
        trade_result = None
        pnl          = 0
        t1_hit       = False
        trailing_sl  = sl

        for j, (_, candle) in enumerate(future.iterrows()):
            k_future = k_series.iloc[i+1+j] if i+1+j < len(k_series) else 50

            if not t1_hit:
                if signal == 'BUY':
                    if candle['low'] <= sl:
                        trade_result = 'LOSS'
                        pnl = -(sl_dist * qty)
                        losses += 1
                        break
                    elif candle['high'] >= target1 or k_future > 75:
                        t1_hit      = True
                        pnl        += sl_dist * 2 * half_qty
                        trailing_sl = entry
                else:
                    if candle['high'] >= sl:
                        trade_result = 'LOSS'
                        pnl = -(sl_dist * qty)
                        losses += 1
                        break
                    elif candle['low'] <= target1 or k_future < 20:
                        t1_hit      = True
                        pnl        += sl_dist * 2 * half_qty
                        trailing_sl = entry
            else:
                if signal == 'BUY':
                    if candle['low'] <= trailing_sl:
                        trade_result = 'WIN_PARTIAL'
                        wins += 1
                        break
                    elif candle['high'] >= target2:
                        trade_result = 'WIN_FULL'
                        pnl += sl_dist * 3 * half_qty
                        wins += 1
                        break
                    else:
                        if candle['close'] > trailing_sl:
                            trailing_sl = round(
                                max(trailing_sl, candle['close'] - sl_dist * 0.5), 2)
                else:
                    if candle['high'] >= trailing_sl:
                        trade_result = 'WIN_PARTIAL'
                        wins += 1
                        break
                    elif candle['low'] <= target2:
                        trade_result = 'WIN_FULL'
                        pnl += sl_dist * 3 * half_qty
                        wins += 1
                        break
                    else:
                        if candle['close'] < trailing_sl:
                            trailing_sl = round(
                                min(trailing_sl, candle['close'] + sl_dist * 0.5), 2)

        if not trade_result:
            if t1_hit:
                trade_result = 'WIN_PARTIAL'
                wins += 1
            else:
                continue

        total_pnl += pnl
        trades.append({
            'date'   : current.name,
            'signal' : signal,
            'entry'  : round(entry, 2),
            'sl'     : sl,
            'target1': target1,
            'target2': target2,
            'k'      : round(k_now, 1),
            'd'      : round(d_now, 1),
            'st_dir' : int(st_dir),
            'result' : trade_result,
            'pnl'    : round(pnl, 2)
        })

    total    = wins + losses
    win_rate = (wins / total * 100) if total > 0 else 0

    total_blocked = sum(blocked.values())

    print("\n" + "="*45)
    print("BACKTEST — Stoch RSI + Supertrend + Filters")
    print("="*45)
    print(f"Total Trades   : {total}")
    print(f"Wins           : {wins}")
    print(f"Losses         : {losses}")
    print(f"Win Rate       : {win_rate:.1f}%  {'✅' if win_rate >= 60 else '⚠️'}")
    print(f"Total PnL      : Rs.{total_pnl:,.2f}")
    print(f"Avg PnL/Trade  : Rs.{(total_pnl/total if total>0 else 0):,.2f}")
    print("─"*45)
    print(f"Signals blocked: {total_blocked}")
    print(f"  Session filter : {blocked['session']}")
    print(f"  Volume filter  : {blocked['volume']}")
    print(f"  EMA 200 filter : {blocked['ema200']}")
    print("="*45)

    trades_df = pd.DataFrame(trades)
    if len(trades_df) > 0:
        trades_df.to_csv("backtest_results.csv", index=False)
        print("Results saved!")

    return trades_df