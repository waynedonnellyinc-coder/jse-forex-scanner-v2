import time
import requests
import yfinance as yf
import pandas as pd
from ta.momentum import RSIIndicator
from ta.trend import SMAIndicator
from ta.volatility import AverageTrueRange

# ==========================================
# 1. YOUR NTFY PHONE TOPIC (EDIT THIS LINE)
# ==========================================
NTFY_TOPIC = "jse-alerts-pmb-7392"   # Replace with your exact ntfy topic name

# ==========================================
# 2. YOUR R5,000 CAPITAL SETTINGS
# ==========================================
ACCOUNT_CAPITAL_ZAR = 5000.0         # Change to 10000.0 when you scale up
RISK_PERCENT = 0.015                 # Max risk = 1.5% (R75 at R5k)
MAX_SHARES_PER_TRADE = 2             # Max R2,500 per JSE share trade

MY_OPEN_FNB_TRADES = [
    # Example: {"ticker": "FSR.JO", "stop_loss": 87.90, "take_profit": 93.90},
]

JSE_TOP_40 = [
    "NPN.JO", "PRX.JO", "FSR.JO", "SBK.JO", "ABG.JO", "NED.JO", "CPI.JO",
    "AGL.JO", "BHG.JO", "GLN.JO", "GFI.JO", "ANG.JO", "IMP.JO", "SSW.JO",
    "CFR.JO", "BTI.JO", "MTN.JO", "VOD.JO", "SOL.JO", "SHP.JO", "BID.JO",
    "BVT.JO", "CLS.JO", "REM.JO", "SLM.JO", "OMU.JO", "DSY.JO", "INP.JO",
    "INL.JO", "MNP.JO", "PPH.JO", "APN.JO", "AVI.JO", "GRT.JO", "NRP.JO",
    "RNI.JO", "TFG.JO", "TRU.JO", "WHL.JO", "EXX.JO"
]

FOREX_PAIRS = [
    "USDZAR=X", "EURZAR=X", "GBPZAR=X", "EURUSD=X", "GBPUSD=X", "USDJPY=X"
]

def send_phone_alert(message):
    print(message)
    if NTFY_TOPIC:
        try:
            requests.post(
                f"https://ntfy.sh/{NTFY_TOPIC}",
                data=message.replace("*", "").encode("utf-8"),
                timeout=15
            )
        except Exception as e:
            print(f"ntfy error: {e}")

def get_usdzar():
    try:
        df = yf.download("USDZAR=X", period="5d", interval="1d", progress=False)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        return float(df["Close"].iloc[-1])
    except Exception:
        return 17.50

def run_scanner():
    max_risk_zar = ACCOUNT_CAPITAL_ZAR * RISK_PERCENT
    max_spend_zar = ACCOUNT_CAPITAL_ZAR / MAX_SHARES_PER_TRADE
    usdzar = get_usdzar()
    alerts_sent = 0

    # Check Open FNB Trades
    for trade in MY_OPEN_FNB_TRADES:
        try:
            df = yf.download(trade["ticker"], period="5d", interval="1d", progress=False)
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            price = float((df["Close"] / 100.0).iloc[-1])
            if price <= trade["stop_loss"]:
                send_phone_alert(f"🚨 FNB STOP-LOSS HIT: {trade['ticker']}\nPrice: R{price:,.2f} (Limit: R{trade['stop_loss']:,.2f}). Sell on FNB App.")
            elif price >= trade["take_profit"]:
                send_phone_alert(f"💰 FNB TAKE-PROFIT HIT: {trade['ticker']}\nPrice: R{price:,.2f} (Target: R{trade['take_profit']:,.2f}). Sell on FNB App!")
        except Exception:
            pass

    # Scan JSE Top 40
    for ticker in JSE_TOP_40:
        try:
            df = yf.download(ticker, period="1y", interval="1d", progress=False)
            if df.empty or len(df) < 200:
                continue
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)

            close, high, low = df["Close"] / 100.0, df["High"] / 100.0, df["Low"] / 100.0
            price, prev_price = float(close.iloc[-1]), float(close.iloc[-2])

            if price > (max_spend_zar / 2):
                continue

            sma50 = float(SMAIndicator(close=close, window=50).sma_indicator().iloc[-1])
            sma200 = float(SMAIndicator(close=close, window=200).sma_indicator().iloc[-1])
            rsi = RSIIndicator(close=close, window=14).rsi()
            curr_rsi, prev_rsi = float(rsi.iloc[-1]), float(rsi.iloc[-2])
            atr = float(AverageTrueRange(high=high, low=low, close=close, window=14).average_true_range().iloc[-1])

            if (price > sma50 > sma200) and (35 <= curr_rsi <= 48) and (curr_rsi > prev_rsi) and (price > prev_price):
                stop_dist = atr * 1.5
                qty = min(int(max_risk_zar / stop_dist), int(max_spend_zar / price))
                if qty >= 1:
                    alerts_sent += 1
                    sl = price - stop_dist
                    be = price + stop_dist
                    tp = price + (stop_dist * 2.0)
                    risk_zar = qty * stop_dist
                    msg = (
                        f"🟢 JSE BUY: {ticker}\n"
                        f"• Entry: R{price:,.2f} | Qty: {qty} shares (R{qty*price:,.0f})\n"
                        f"• Stop-Loss: R{sl:,.2f} (-R{risk_zar:.0f})\n"
                        f"• 1R Breakeven: R{be:,.2f} (Move SL to entry)\n"
                        f"• Take-Profit: R{tp:,.2f} (+R{risk_zar*2:.0f})\n"
                        f"🎓 Uptrend (50/200 SMA) + RSI bounce ({curr_rsi:.1f})"
                    )
                    send_phone_alert(msg)
                    time.sleep(1)
            time.sleep(0.25)
        except Exception:
            pass

    # Scan Forex Pairs
    for ticker in FOREX_PAIRS:
        try:
            df = yf.download(ticker, period="1y", interval="1d", progress=False)
            if df.empty or len(df) < 200:
                continue
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)

            close, high, low = df["Close"], df["High"], df["Low"]
            price, prev_price = float(close.iloc[-1]), float(close.iloc[-2])
            sma50 = float(SMAIndicator(close=close, window=50).sma_indicator().iloc[-1])
            sma200 = float(SMAIndicator(close=close, window=200).sma_indicator().iloc[-1])
            rsi = RSIIndicator(close=close, window=14).rsi()
            curr_rsi, prev_rsi = float(rsi.iloc[-1]), float(rsi.iloc[-2])
            atr = float(AverageTrueRange(high=high, low=low, close=close, window=14).average_true_range().iloc[-1])

            pair = ticker.replace("=X", "")
            dec = 2 if "JPY" in pair else 4
            stop_dist = atr * 1.5

            if pair.endswith("ZAR"):
                risk_per_micro = stop_dist * 1000
            elif pair.endswith("JPY"):
                risk_per_micro = (stop_dist / price) * 1000 * usdzar
            else:
                risk_per_micro = stop_dist * 1000 * usdzar

            micro_lots = int(max_risk_zar / risk_per_micro)
            lots = round(micro_lots * 0.01, 2)

            if (price > sma50 > sma200) and (35 <= curr_rsi <= 48) and (curr_rsi > prev_rsi) and (price > prev_price) and lots >= 0.01:
                alerts_sent += 1
                sl = price - stop_dist
                be = price + stop_dist
                tp = price + (stop_dist * 2.0)
                risk_zar = micro_lots * risk_per_micro
                msg = (
                    f"🟢 FOREX BUY: {pair}\n"
                    f"• Entry: {price:.{dec}f} | Size: {lots:.2f} lots\n"
                    f"• Stop-Loss: {sl:.{dec}f} (-R{risk_zar:.0f})\n"
                    f"• 1R Breakeven: {be:.{dec}f} (Move SL to entry)\n"
                    f"• Take-Profit: {tp:.{dec}f} (+R{risk_zar*2:.0f})\n"
                    f"🎓 Uptrend (50/200 SMA) + RSI bounce ({curr_rsi:.1f})"
                )
                send_phone_alert(msg)
                time.sleep(1)
            time.sleep(0.25)
        except Exception:
            pass

    if alerts_sent == 0:
        send_phone_alert("✅ JSE & Forex Scan Complete: No safe swing setups matched today.")

    print(f"Scan finished. Alerts sent: {alerts_sent}")

if __name__ == "__main__":
    run_scanner()
