from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import pandas as pd
import yfinance as yf

from src.models.assets import ASSET_CATALOG, SYMBOL_MAP, get_asset_spec, normalize_symbol


def calc_adx(high: pd.Series, low: pd.Series, close: pd.Series, window: int = 14) -> float:
    """Compute Wilder's 14-period Average Directional Index (ADX)."""
    try:
        if len(close) < window * 2:
            return 0.0
        plus_dm = high.diff()
        minus_dm = -low.diff()

        plus_dm_clean = plus_dm.where((plus_dm > minus_dm) & (plus_dm > 0), 0.0)
        minus_dm_clean = minus_dm.where((minus_dm > plus_dm) & (minus_dm > 0), 0.0)

        tr1 = high - low
        tr2 = (high - close.shift(1)).abs()
        tr3 = (low - close.shift(1)).abs()
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

        atr = tr.ewm(alpha=1.0 / window, adjust=False).mean().replace(0.0, float("nan"))
        plus_di = 100.0 * (plus_dm_clean.ewm(alpha=1.0 / window, adjust=False).mean() / atr)
        minus_di = 100.0 * (minus_dm_clean.ewm(alpha=1.0 / window, adjust=False).mean() / atr)

        di_sum = (plus_di + minus_di).replace(0.0, float("nan"))
        dx = 100.0 * ((plus_di - minus_di).abs() / di_sum)
        adx = dx.ewm(alpha=1.0 / window, adjust=False).mean()
        val = adx.iloc[-1]
        return float(val) if pd.notna(val) else 0.0
    except Exception:
        return 0.0


def calc_rsi(close: pd.Series, window: int = 14) -> float:
    """Compute Wilder's Relative Strength Index (RSI)."""
    try:
        if len(close) < window + 1:
            return 50.0
        delta = close.diff()
        gain = delta.clip(lower=0.0)
        loss = (-delta).clip(lower=0.0)

        avg_gain = gain.ewm(alpha=1.0 / window, adjust=False).mean()
        avg_loss = loss.ewm(alpha=1.0 / window, adjust=False).mean()
        rs = avg_gain / avg_loss.replace(0.0, float("nan"))
        rsi = 100.0 - (100.0 / (1.0 + rs))
        val = rsi.iloc[-1]
        if pd.isna(val):
            return 100.0 if avg_loss.iloc[-1] == 0 and avg_gain.iloc[-1] > 0 else 50.0
        return float(val)
    except Exception:
        return 50.0


def calc_atr_series(df: pd.DataFrame, window: int = 14) -> pd.Series:
    high = df["High"]
    low = df["Low"]
    prev_close = df["Close"].shift(1)
    tr1 = high - low
    tr2 = (high - prev_close).abs()
    tr3 = (low - prev_close).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    return tr.ewm(alpha=1.0 / window, adjust=False).mean()


def _drop_incomplete_bar(df: pd.DataFrame, bar_hours: int, now_utc: datetime) -> pd.DataFrame:
    """Drop the trailing bar if its time window is still open at `now_utc`."""
    if df.empty or not isinstance(df.index, pd.DatetimeIndex):
        return df

    last_ts = df.index[-1]
    if last_ts.tzinfo is None:
        last_ts = last_ts.tz_localize(timezone.utc)
    else:
        last_ts = last_ts.tz_convert(timezone.utc)

    elapsed = now_utc - last_ts
    if timedelta(0) <= elapsed < timedelta(hours=bar_hours) and len(df) > 1:
        return df.iloc[:-1]
    return df


def _resample_to_h4(h1_df: pd.DataFrame, now_utc: datetime) -> pd.DataFrame:
    if h1_df.empty:
        return h1_df
    clean = _drop_incomplete_bar(h1_df, bar_hours=1, now_utc=now_utc)
    if not isinstance(clean.index, pd.DatetimeIndex):
        return clean

    agg_dict: Dict[str, str] = {
        "Open": "first",
        "High": "max",
        "Low": "min",
        "Close": "last",
    }
    if "Volume" in clean.columns:
        agg_dict["Volume"] = "sum"

    h4 = clean.resample("4h").agg(agg_dict).dropna(subset=["Open", "High", "Low", "Close"])
    return _drop_incomplete_bar(h4, bar_hours=4, now_utc=now_utc)


def compute_indicators_from_ohlcv(
    d1_df: pd.DataFrame,
    intraday_df: pd.DataFrame,
    symbol: str,
    *,
    already_h4: bool = False,
    now_utc: Optional[datetime] = None,
) -> Dict[str, Any]:
    """
    Pure, deterministic indicator computation on closed H4 & D1 OHLCV bars.
    Returns prices, D1 EMA50, ATR in native price units, H4 EMA20, ADX, RSI,
    recent candle summaries, and mechanical H4 setup classification.
    """
    canonical = normalize_symbol(symbol)
    spec = get_asset_spec(canonical)
    ref_now = now_utc or datetime.now(timezone.utc)

    default_res = {
        "symbol": canonical,
        "bid": 0.0,
        "ask": 0.0,
        "last_close": 0.0,
        "d1_ema50": 0.0,
        "ema50_distance_pct": 0.0,
        "atr_price": 0.0,
        "atr_pips": 0.0,
        "h4_ema20": 0.0,
        "adx_14": 0.0,
        "rsi_14": 50.0,
        "h4_structure": "NONE",
        "recent_candles": [],
    }

    if d1_df is None or d1_df.empty or "Close" not in d1_df.columns:
        return default_res

    d1_clean = d1_df.dropna(subset=["Open", "High", "Low", "Close"])
    if d1_clean.empty:
        return default_res

    ema50 = float(d1_clean["Close"].ewm(span=50, adjust=False).mean().iloc[-1])
    atr_series = calc_atr_series(d1_clean, window=14)
    atr_price = float(atr_series.iloc[-1]) if pd.notna(atr_series.iloc[-1]) else 0.0
    atr_pips = round(spec.price_to_pips(atr_price), 2) if spec else round(atr_price, 4)

    if intraday_df is None or intraday_df.empty:
        last_close = float(d1_clean["Close"].iloc[-1])
        half_spread = (spec.default_spread / 2.0) if spec else 0.0
        dist_pct = ((last_close - ema50) / ema50 * 100.0) if ema50 > 0 else 0.0
        return {
            **default_res,
            "bid": spec.round_price(last_close - half_spread) if spec else last_close,
            "ask": spec.round_price(last_close + half_spread) if spec else last_close,
            "last_close": last_close,
            "d1_ema50": spec.round_price(ema50) if spec else round(ema50, 5),
            "ema50_distance_pct": round(dist_pct, 3),
            "atr_price": round(atr_price, spec.price_decimals + 1 if spec else 5),
            "atr_pips": atr_pips,
        }

    h4_df = (
        intraday_df.dropna(subset=["Open", "High", "Low", "Close"])
        if already_h4
        else _resample_to_h4(intraday_df.dropna(subset=["Open", "High", "Low", "Close"]), ref_now)
    )
    if len(h4_df) < 3:
        h4_df = intraday_df.dropna(subset=["Open", "High", "Low", "Close"])

    c_close = h4_df["Close"]
    c_open = h4_df["Open"]
    c_high = h4_df["High"]
    c_low = h4_df["Low"]

    last_close = float(c_close.iloc[-1])
    half_spread = (spec.default_spread / 2.0) if spec else 0.0
    bid = spec.round_price(last_close - half_spread) if spec else last_close
    ask = spec.round_price(last_close + half_spread) if spec else last_close

    ema20_series = c_close.ewm(span=20, adjust=False).mean()
    ema20_h4 = float(ema20_series.iloc[-1])
    ema20_prev = float(ema20_series.iloc[-2]) if len(ema20_series) >= 2 else ema20_h4

    adx_val = calc_adx(c_high, c_low, c_close, window=14)
    rsi_val = calc_rsi(c_close, window=14)

    latest_open = float(c_open.iloc[-1])
    latest_high = float(c_high.iloc[-1])
    latest_low = float(c_low.iloc[-1])

    body_size = abs(last_close - latest_open)
    candle_range = latest_high - latest_low
    lower_shadow = min(latest_open, last_close) - latest_low
    upper_shadow = latest_high - max(latest_open, last_close)

    structure = "NONE"
    # 1. Pinbar check on closed H4 candle
    if candle_range > 0:
        eff_body = max(body_size, candle_range * 0.05)
        if lower_shadow > 2.0 * eff_body and upper_shadow < body_size + (candle_range * 0.15):
            structure = "PULLBACK_PINBAR_BULL"
        elif upper_shadow > 2.0 * eff_body and lower_shadow < body_size + (candle_range * 0.15):
            structure = "PULLBACK_PINBAR_BEAR"

    # 2. Strong trend or sideways check
    if structure == "NONE":
        prev_close = float(c_close.iloc[-2]) if len(c_close) >= 2 else last_close
        vol_ok = True
        if "Volume" in h4_df.columns:
            vol_sma = h4_df["Volume"].rolling(20).mean().iloc[-1]
            latest_vol = h4_df["Volume"].iloc[-1]
            if pd.notna(vol_sma) and vol_sma > 0:
                vol_ok = float(latest_vol) >= float(vol_sma) * 0.8

        if (
            last_close > ema20_h4
            and prev_close > ema20_prev
            and ema20_h4 > ema50
            and adx_val >= 25.0
            and 30.0 < rsi_val < 75.0
            and vol_ok
        ):
            structure = "STRONG_TREND_BULL"
        elif (
            last_close < ema20_h4
            and prev_close < ema20_prev
            and ema20_h4 < ema50
            and adx_val >= 25.0
            and 25.0 < rsi_val < 70.0
            and vol_ok
        ):
            structure = "STRONG_TREND_BEAR"
        elif 0.0 < adx_val < 18.0:
            structure = "SIDEWAYS_CHOPPY"

    # Compact summary of last 3 closed H4 candles for LLM context
    recent_candles: List[Dict[str, Any]] = []
    tail_df = h4_df.tail(3)
    for ts, row in tail_df.iterrows():
        o_v = float(row["Open"])
        c_v = float(row["Close"])
        h_v = float(row["High"])
        l_v = float(row["Low"])
        recent_candles.append(
            {
                "ts": str(ts)[:16],
                "dir": "BULL" if c_v >= o_v else "BEAR",
                "open": spec.round_price(o_v) if spec else round(o_v, 5),
                "high": spec.round_price(h_v) if spec else round(h_v, 5),
                "low": spec.round_price(l_v) if spec else round(l_v, 5),
                "close": spec.round_price(c_v) if spec else round(c_v, 5),
            }
        )

    dist_pct = ((last_close - ema50) / ema50 * 100.0) if ema50 > 0 else 0.0

    return {
        "symbol": canonical,
        "bid": bid,
        "ask": ask,
        "last_close": spec.round_price(last_close) if spec else round(last_close, 5),
        "d1_ema50": spec.round_price(ema50) if spec else round(ema50, 5),
        "ema50_distance_pct": round(dist_pct, 3),
        "atr_price": round(atr_price, (spec.price_decimals + 1) if spec else 5),
        "atr_pips": atr_pips,
        "h4_ema20": spec.round_price(ema20_h4) if spec else round(ema20_h4, 5),
        "adx_14": round(adx_val, 2),
        "rsi_14": round(rsi_val, 2),
        "h4_structure": structure,
        "recent_candles": recent_candles,
    }


def _extract_ticker_df(batch_df: pd.DataFrame, ticker: str, single_ticker: bool) -> pd.DataFrame:
    if batch_df is None or batch_df.empty:
        return pd.DataFrame()
    if single_ticker and not isinstance(batch_df.columns, pd.MultiIndex):
        return batch_df
    if isinstance(batch_df.columns, pd.MultiIndex):
        if ticker in batch_df.columns.get_level_values(0):
            return batch_df[ticker].dropna(how="all")
        if ticker in batch_df.columns.get_level_values(1):
            return batch_df.xs(ticker, level=1, axis=1).dropna(how="all")
    return pd.DataFrame()


def analyze_all_markets(symbols: Optional[List[str]] = None) -> Dict[str, Dict[str, Any]]:
    """
    Download D1 and H1 OHLCV data in 2 vectorized batch calls for all configured
    assets and compute closed-bar H4/D1 indicators.
    """
    target_symbols = [normalize_symbol(s) for s in (symbols or list(ASSET_CATALOG.keys()))]
    tickers = [SYMBOL_MAP[s] for s in target_symbols if s in SYMBOL_MAP]
    if not tickers:
        return {}

    single = len(tickers) == 1
    d1_batch = yf.download(
        tickers=tickers if not single else tickers[0],
        period="120d",
        interval="1d",
        group_by="ticker",
        progress=False,
        threads=True,
        auto_adjust=False,
    )
    h1_batch = yf.download(
        tickers=tickers if not single else tickers[0],
        period="20d",
        interval="1h",
        group_by="ticker",
        progress=False,
        threads=True,
        auto_adjust=False,
    )

    results: Dict[str, Dict[str, Any]] = {}
    now_utc = datetime.now(timezone.utc)
    for sym in target_symbols:
        ticker = SYMBOL_MAP.get(sym)
        if not ticker:
            continue
        d1_df = _extract_ticker_df(d1_batch, ticker, single)
        h1_df = _extract_ticker_df(h1_batch, ticker, single)
        results[sym] = compute_indicators_from_ohlcv(
            d1_df, h1_df, sym, already_h4=False, now_utc=now_utc
        )
    return results


def analyze_market(symbol: str) -> Dict[str, Any]:
    """Single-symbol wrapper around analyze_all_markets."""
    canonical = normalize_symbol(symbol)
    batch = analyze_all_markets([canonical])
    return batch.get(
        canonical,
        {
            "symbol": canonical,
            "d1_ema50": 0.0,
            "h4_structure": "NONE",
            "atr_price": 0.0,
            "adx_14": 0.0,
            "rsi_14": 50.0,
        },
    )
