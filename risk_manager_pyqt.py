# streamlit_app.py
"""
Streamlit version of Risk Manager (1% fixed risk) converted from PyQt.
- Uses mplfinance for candlestick chart (simulated data).
- Persists trades to local trades.json (NOTE: Streamlit Cloud filesystem is ephemeral).
"""

import streamlit as st
import pandas as pd
import numpy as np
import json
import os
from datetime import datetime, date
from math import ceil
import mplfinance as mpf
import matplotlib.pyplot as plt

# ---------- Config ----------
DATA_FILE = "trades.json"
DAILY_MAX_TRADES = 4
DAILY_MAX_PER_SYMBOL = 2
RISK_PERCENT = 1.0

st.set_page_config(page_title="Risk Manager (1% Risk)", layout="wide")

# ---------- Helpers ----------
def load_data():
    if not os.path.exists(DATA_FILE):
        return {"trades": [], "stats": {}}
    try:
        with open(DATA_FILE, "r") as f:
            return json.load(f)
    except Exception:
        # corrupted file fallback
        return {"trades": [], "stats": {}}

def save_data(data):
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=2, default=str)

@st.cache_data
def generate_simulated_data():
    # Generate synthetic OHLCV time series for demonstration
    periods = 80
    dates = pd.date_range(start=pd.Timestamp.now() - pd.Timedelta(hours=periods), periods=periods, freq='H')
    base_price = 27000.0
    noise = np.random.randn(periods).cumsum() * 0.1
    prices = base_price + noise * 50
    df = pd.DataFrame(index=dates)
    df["Close"] = prices
    df["Open"] = df["Close"].shift(1).fillna(base_price)
    df["High"] = df[["Open", "Close"]].max(axis=1) + np.random.uniform(5, 20, periods)
    df["Low"] = df[["Open", "Close"]].min(axis=1) - np.random.uniform(5, 20, periods)
    df["Volume"] = np.random.randint(5000, 15000, periods)
    return df[["Open", "High", "Low", "Close", "Volume"]]

def plot_mpf(df):
    mc = mpf.make_marketcolors(up='g', down='r', wick='w', edge='w', volume={'up':'g','down':'r'})
    s = mpf.make_mpf_style(base_mpf_style='binance', marketcolors=mc, rc={'figure.facecolor':'#1e1e1e'})
    df['MA20'] = df['Close'].rolling(20).mean()
    fig, axlist = mpf.plot(df, type='candle', style=s, volume=True, mav=(20,),
                          addplot=[mpf.make_addplot(df['MA20'], color='#f2a365')], returnfig=True, figratio=(12,6))
    # style tweaks
    for ax in axlist:
        ax.set_facecolor('#1e1e1e')
        ax.tick_params(colors='#cccccc')
        for spine in ax.spines.values():
            spine.set_color('#555555')
    return fig

def today_iso():
    return date.today().isoformat()

# ---------- Load or init data ----------
data = load_data()
if "stats" not in data:
    data["stats"] = {}
today = today_iso()
if today not in data["stats"]:
    data["stats"][today] = {"total": 0, "by_symbol": {}}

# ---------- UI ----------
st.title("🔒 Risk Manager — 1% Fixed Risk")
col_left, col_right = st.columns([1, 1.6])

with col_left:
    st.subheader("Position Sizing")
    balance = st.number_input("Account Balance (USD)", min_value=1.0, value=10000.0, step=100.0, format="%.2f")
    symbol = st.text_input("Symbol", value="BTCUSD").upper()
    side = st.selectbox("Side", options=["LONG", "SHORT"])
    entry = st.number_input("Entry Price", min_value=0.0000001, value=27050.0, format="%.8f")
    sl = st.number_input("Stop Loss (SL)", min_value=0.0000001, value=26950.0, format="%.8f")
    st.markdown("---")
    units_override = st.number_input("Override Units (0 = use suggested)", min_value=0.0, value=0.0, format="%.8f")
    leverage_override = st.number_input("Override Leverage (0 = use suggested)", min_value=0.0, value=0.0, format="%.1f")

    # Calculate
    risk_amount = balance * (RISK_PERCENT / 100.0)
    if side == "LONG":
        sl_distance = entry - sl
    else:
        sl_distance = sl - entry

    if sl_distance <= 0:
        st.error("Stop Loss must be placed correctly relative to Entry for the chosen side.")
        suggested_units_val = None
        rounded_leverage = None
    else:
        suggested_units_val = risk_amount / sl_distance
        position_notional = suggested_units_val * entry
        suggested_leverage_val = position_notional / balance if balance > 0 else 0
        rounded_leverage = ceil(suggested_leverage_val * 2) / 2.0
        st.success(f"Suggested Units (1% risk): {suggested_units_val:,.4f}")
        st.info(f"Suggested Leverage: {rounded_leverage:.1f}x (rounded) — Max risk ${risk_amount:,.2f}")

    # Apply overrides and checks
    execute_allowed = False
    if suggested_units_val is not None:
        units_to_use = units_override if units_override > 0 else suggested_units_val
        leverage_to_use = leverage_override if leverage_override > 0 else rounded_leverage

        # daily limit checks
        today_stats = data['stats'].get(today, {"total":0,"by_symbol":{}})
        current_trades = today_stats["total"]
        symbol_trades = today_stats["by_symbol"].get(symbol, 0)

        limit_msg = None
        if current_trades >= DAILY_MAX_TRADES:
            limit_msg = f"Daily limit reached: {DAILY_MAX_TRADES} trades."
        elif symbol_trades >= DAILY_MAX_PER_SYMBOL:
            limit_msg = f"Symbol limit reached for {symbol}: {DAILY_MAX_PER_SYMBOL} trades."
        elif units_to_use <= 0 or leverage_to_use <= 0:
            limit_msg = "Units and leverage must be positive."
        elif units_to_use > suggested_units_val * 1.0001:
            limit_msg = "Override units exceed suggested units."
        elif leverage_to_use > rounded_leverage * 1.0001:
            limit_msg = "Override leverage exceeds suggested leverage."

        if limit_msg:
            st.warning(limit_msg)
            execute_allowed = False
        else:
            st.success(f"Ready to Execute — Units: {units_to_use:,.4f}, Leverage: {leverage_to_use:.1f}x")
            execute_allowed = True

    st.markdown("---")
    if st.button("Execute Trade (1% Risk)"):
        if not execute_allowed or suggested_units_val is None:
            st.error("Trade blocked due to validation/daily limits.")
        else:
            # log trade
            units_final = units_override if units_override > 0 else suggested_units_val
            lev_final = leverage_override if leverage_override > 0 else rounded_leverage
            trade = {
                "timestamp": datetime.now().isoformat(),
                "symbol": symbol,
                "side": side,
                "entry_price": float(entry),
                "stop_loss": float(sl),
                "units": float(units_final),
                "leverage": float(lev_final),
                "risk_usd": float(risk_amount)
            }
            data["trades"].append(trade)
            # update stats
            today_stats = data["stats"].get(today, {"total": 0, "by_symbol": {}})
            today_stats["total"] = today_stats.get("total", 0) + 1
            today_stats["by_symbol"][symbol] = today_stats["by_symbol"].get(symbol, 0) + 1
            data["stats"][today] = today_stats
            save_data(data)
            st.success(f"Trade executed: {units_final:,.4f} {symbol} @ {entry} with {lev_final:.1f}x. Risk ${risk_amount:,.2f}")

    if st.button("Reset Today's Stats"):
        data["stats"][today] = {"total": 0, "by_symbol": {}}
        save_data(data)
        st.info("Today's stats reset.")
        st.experimental_rerun()

with col_right:
    st.subheader("Candlestick Chart (Simulated)")
    df = generate_simulated_data()
    fig = plot_mpf(df)
    st.pyplot(fig)

    st.subheader("Recent Trade History (most recent 20)")
    trades = list(reversed(data.get("trades", [])[-20:]))
    if trades:
        df_trades = pd.DataFrame(trades)
        df_trades["timestamp"] = pd.to_datetime(df_trades["timestamp"])
        # reorder columns nicely
        cols = ["timestamp", "symbol", "side", "entry_price", "stop_loss", "units", "leverage", "risk_usd"]
        df_trades = df_trades[cols]
        df_trades = df_trades.rename(columns={
            "timestamp": "Time",
            "entry_price": "Entry",
            "stop_loss": "SL",
            "units": "Units",
            "leverage": "Leverage",
            "risk_usd": "Risk ($)",
            "symbol": "Symbol",
            "side": "Side"
        })
        st.dataframe(df_trades.style.format({
            "Entry": "{:,.4f}",
            "SL": "{:,.4f}",
            "Units": "{:,.4f}",
            "Leverage": "{:.1f}",
            "Risk ($)": "${:,.2f}"
        }), use_container_width=True)
    else:
        st.info("No trades yet.")

st.markdown("---")
st.caption("Note: trades.json is stored in the app folder. On Streamlit Cloud filesystem is ephemeral — for persistent storage use a DB or GitHub commit automation.")
