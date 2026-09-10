import yfinance as yf
import pandas as pd

SYMBOL_MAP = {
    "S&P 500": "^GSPC",
    "NASDAQ 100": "^NDX",
    "DOW JONES": "^DJI",
    "GERMANY 40": "^GDAXI",
    "GOLD": "GC=F",
    "US CRUDE": "CL=F",
    "SILVER": "SI=F",
    "BRENT CRUDE": "BZ=F",
    "FRANCE 40": "^FCHI",
    "UK 100": "^FTSE",
    "JAPAN 225": "^N225",
    "EU STOCKS 50": "^STOXX50E"
}

def calc_adx(high: pd.Series, low: pd.Series, close: pd.Series, window: int = 14) -> float:
    try:
        plus_dm = high.diff()
        minus_dm = low.diff()
        plus_dm[plus_dm < 0] = 0
        minus_dm = -minus_dm
        minus_dm[minus_dm < 0] = 0

        plus_dm_val = plus_dm.copy()
        minus_dm_val = minus_dm.copy()
        plus_dm_val[plus_dm < minus_dm] = 0
        minus_dm_val[minus_dm < plus_dm] = 0

        tr1 = high - low
        tr2 = (high - close.shift(1)).abs()
        tr3 = (low - close.shift(1)).abs()
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

        atr = tr.ewm(alpha=1/window, adjust=False).mean()
        plus_di = 100 * (plus_dm_val.ewm(alpha=1/window, adjust=False).mean() / atr)
        minus_di = 100 * (minus_dm_val.ewm(alpha=1/window, adjust=False).mean() / atr)

        dx = 100 * ((plus_di - minus_di).abs() / (plus_di + minus_di))
        adx = dx.ewm(alpha=1/window, adjust=False).mean()
        return float(adx.iloc[-1])
    except Exception:
        return 0.0

def analyze_market(symbol: str) -> dict:
    """
    Scarica i dati storici e calcola EMA 50 D1 e la struttura H4/H1
    (Pinbar o Trend Forte).
    """
    ticker = SYMBOL_MAP.get(symbol)
    if not ticker:
        return {"d1_ema50": 0.0, "h4_structure": "NONE"}
    
    try:
        # 1. Calcolo EMA 50 sul timeframe Daily (D1)
        d1_data = yf.download(ticker, period="100d", interval="1d", progress=False)
        if d1_data.empty:
            return {"d1_ema50": 0.0, "h4_structure": "NONE"}
            
        if isinstance(d1_data.columns, pd.MultiIndex):
            close_col = d1_data["Close"][ticker]
        else:
            close_col = d1_data["Close"]
            
        ema50 = close_col.ewm(span=50, adjust=False).mean().iloc[-1]
        
        # 2. Rilevamento Struttura su timeframe orario (H1) proxy per H4
        h1_data = yf.download(ticker, period="5d", interval="1h", progress=False)
        if h1_data.empty:
            return {"d1_ema50": float(ema50), "h4_structure": "NONE"}
            
        if isinstance(h1_data.columns, pd.MultiIndex):
            c_close = h1_data["Close"][ticker]
            c_open = h1_data["Open"][ticker]
            c_high = h1_data["High"][ticker]
            c_low = h1_data["Low"][ticker]
            c_vol = h1_data["Volume"][ticker]
        else:
            c_close = h1_data["Close"]
            c_open = h1_data["Open"]
            c_high = h1_data["High"]
            c_low = h1_data["Low"]
            c_vol = h1_data["Volume"]
            
        latest_close = c_close.iloc[-1]
        latest_open = c_open.iloc[-1]
        latest_high = c_high.iloc[-1]
        latest_low = c_low.iloc[-1]
        
        # Media Mobile di breve (EMA 20) per identificare la forza del micro-trend
        ema20_series = c_close.ewm(span=20, adjust=False).mean()
        ema20_1h = ema20_series.iloc[-1]
        ema20_1h_prev = ema20_series.iloc[-2]
        
        body_size = abs(latest_close - latest_open)
        candle_size = latest_high - latest_low
        lower_shadow = min(latest_open, latest_close) - latest_low
        upper_shadow = latest_high - max(latest_open, latest_close)
        
        structure = "NONE"
        
        # Controllo Pinbar (Coda lunga in basso per BULL, in alto per BEAR)
        if candle_size > 0:
            if lower_shadow > 2 * body_size and upper_shadow < body_size:
                structure = "PULLBACK_PINBAR_BULL"
            elif upper_shadow > 2 * body_size and lower_shadow < body_size:
                structure = "PULLBACK_PINBAR_BEAR"
                
        # Se non c'è una Pinbar, controlliamo se il trend standard è molto forte e "valido"
        if structure == "NONE":
            adx_val = calc_adx(c_high, c_low, c_close, 14)
            sma20_vol = c_vol.rolling(20).mean().iloc[-1]
            latest_vol = c_vol.iloc[-1]
            
            # Se yfinance non fornisce volumi (es. indici), valid_vol = True di default
            valid_vol = True
            if not pd.isna(sma20_vol) and sma20_vol > 0:
                valid_vol = latest_vol > sma20_vol

            # Prezzo sopra EMA20 (almeno 2 candele), EMA20 > EMA50, ADX >= 25, Volumi validi
            if (latest_close > ema20_1h and c_close.iloc[-2] > ema20_1h_prev 
                and ema20_1h > ema50 and adx_val >= 25.0 and valid_vol):
                structure = "STRONG_TREND_BULL"
            elif (latest_close < ema20_1h and c_close.iloc[-2] < ema20_1h_prev 
                  and ema20_1h < ema50 and adx_val >= 25.0 and valid_vol):
                structure = "STRONG_TREND_BEAR"
                
        return {
            "d1_ema50": float(ema50),
            "h4_structure": structure
        }
        
    except Exception as e:
        print(f"[TechnicalAnalysis] Errore per {symbol}: {e}")
        return {"d1_ema50": 0.0, "h4_structure": "NONE"}
