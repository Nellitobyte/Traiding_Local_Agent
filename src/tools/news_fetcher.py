import os
import sys
import time
import random
import json
import logging
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone, timedelta
import requests
import yfinance as yf
import dateutil.parser

# Resolve paths relative to the project root
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(os.path.dirname(SCRIPT_DIR))
if PROJECT_ROOT not in sys.path:
    sys.path.append(PROJECT_ROOT)

CACHE_PATH = os.path.join(PROJECT_ROOT, "data", "market_cache.json")
TMP_CACHE_PATH = os.path.join(PROJECT_ROOT, "data", "market_cache.tmp.json")
BOT_CONTROL_PATH = os.path.join(PROJECT_ROOT, "data", "bot_control.json")
LOG_PATH = os.path.join(PROJECT_ROOT, "data", "news_fetcher.log")

# Setup logging
def setup_logging():
    os.makedirs(os.path.join(PROJECT_ROOT, "data"), exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(LOG_PATH, encoding="utf-8")
        ]
    )


logger = logging.getLogger("news_fetcher")

try:
    from src.config import load_project_env
    load_project_env()
except Exception:
    pass

FINNHUB_API_KEY = os.getenv("FINNHUB_API_KEY", "")
KEYWORDS = [
    "CPI", "NFP", "FOMC", "FED RATE", "INTEREST RATE", "NON-FARM PAYROLL",
    "UNEMPLOYMENT RATE", "INFLATION", "GDP", "ECB RATE"
]


def parse_utc_datetime(val):
    """
    Safely parses various timestamp formats and standardizes to UTC.
    """
    if not val:
        return None
    if isinstance(val, (int, float)):
        try:
            return datetime.fromtimestamp(val, tz=timezone.utc)
        except Exception as e:
            logger.warning(f"Error parsing timestamp float/int {val}: {e}")
            return None
    if isinstance(val, str):
        # Try if it is a string representing a float/int
        try:
            return datetime.fromtimestamp(float(val), tz=timezone.utc)
        except ValueError:
            pass

        # Try parsing via dateutil
        try:
            dt = dateutil.parser.parse(val)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            else:
                dt = dt.astimezone(timezone.utc)
            return dt
        except Exception as e:
            logger.warning(
                f"Error parsing date string {val} via dateutil: {e}"
            )

        # Try a few common formats manually as fallback
        for fmt in (
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d %H:%M:%SZ",
            "%Y-%m-%dT%H:%M:%SZ",
            "%Y-%m-%dT%H:%M:%S.%fZ"
        ):
            try:
                dt = datetime.strptime(val, fmt)
                return dt.replace(tzinfo=timezone.utc)
            except ValueError:
                continue
    return None


def fetch_vix() -> float:
    """
    Fetches the ^VIX index daily closing price using yfinance.
    Requests a 5-day window to handle weekends and non-trading days,
    returning the last non-null closing price.
    """
    ticker = yf.Ticker("^VIX")
    hist = ticker.history(period="5d")
    if hist.empty or "Close" not in hist.columns:
        raise ValueError("Empty or invalid history for ^VIX from yfinance.")

    close_prices = hist["Close"].dropna()
    if close_prices.empty:
        raise ValueError(
            "No non-null closing prices found for ^VIX in the 5d period."
        )

    return float(close_prices.iloc[-1])


def fetch_atr(yf_ticker: str, period=14) -> float:
    """Calcola l'Average True Range usando yfinance."""
    try:
        ticker = yf.Ticker(yf_ticker)
        hist = ticker.history(period=f"{period+5}d") # +5 per weekend
        if len(hist) < period:
            return 0.0
        
        high = hist['High']
        low = hist['Low']
        close = hist['Close'].shift(1)
        
        import pandas as pd
        tr1 = high - low
        tr2 = (high - close).abs()
        tr3 = (low - close).abs()
        
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = tr.rolling(window=period).mean().iloc[-1]
        return float(atr)
    except Exception as e:
        logger.warning(f"Errore ATR {yf_ticker}: {e}")
        return 0.0


def fetch_news_and_calendar() -> bool:
    """
    Fetches macroeconomic news and economic calendar events from Finnhub,
    then checks if there is high impact news soon.
    """
    calendar_url = (
        "https://finnhub.io/api/v1/calendar/economic"
        f"?token={FINNHUB_API_KEY}"
    )
    news_url = (
        "https://finnhub.io/api/v1/news"
        f"?category=general&token={FINNHUB_API_KEY}"
    )

    high_impact_news_soon = False
    now_utc = datetime.now(timezone.utc)

    # 1. Fetch economic calendar events
    cal_failed = False
    try:
        r_cal = requests.get(calendar_url, timeout=10)
        r_cal.raise_for_status()
        cal_data = r_cal.json()

        if isinstance(cal_data, dict):
            events = cal_data.get("economicCalendar", [])
        elif isinstance(cal_data, list):
            events = cal_data
        else:
            events = []

        for ev in events:
            impact = ev.get("impact", "")
            if impact.lower() == "high":
                ev_time_str = ev.get("time")
                ev_time = parse_utc_datetime(ev_time_str)
                if ev_time:
                    diff_seconds = (ev_time - now_utc).total_seconds()
                    # Event is within the next 30 minutes (0 to 1800 seconds)
                    if 0 <= diff_seconds <= 1800:
                        logger.info(
                            f"High impact calendar event: '{ev.get('event')}' "
                            f"at {ev_time_str} (in {diff_seconds:.1f}s)"
                        )
                        high_impact_news_soon = True
                        break
    except Exception as e:
        logger.error(f"Error fetching/parsing economic calendar: {e}")
        cal_failed = True

    if cal_failed:
        logger.info("Attempting ForexFactory fallback for calendar...")
        try:
            r_ff = requests.get('https://nfs.faireconomy.media/ff_calendar_thisweek.xml', timeout=10)
            r_ff.raise_for_status()
            root = ET.fromstring(r_ff.text)
            
            for event in root.findall('event'):
                impact = event.find('impact').text
                if impact and impact.lower() == 'high':
                    date_str = event.find('date').text
                    time_str = event.find('time').text
                    try:
                        if time_str and time_str.lower() != 'all day':
                            dt_str = f"{date_str} {time_str}"
                            ev_dt = datetime.strptime(dt_str, "%m-%d-%Y %I:%M%p")
                            ev_utc = ev_dt.replace(tzinfo=timezone.utc) + timedelta(hours=4)
                            diff_seconds = (ev_utc - now_utc).total_seconds()
                            if -3600 <= diff_seconds <= 3600:
                                logger.warning(f"Fallback FF: High impact event '{event.find('title').text}' at {dt_str}")
                                high_impact_news_soon = True
                                break
                    except Exception as ex:
                        pass
        except Exception as e2:
            logger.error(f"ForexFactory fallback failed: {e2}. Ultimate fail-safe triggered.")
            high_impact_news_soon = True

    # 2. Fetch general news
    news_failed = False
    try:
        r_news = requests.get(news_url, timeout=10)
        r_news.raise_for_status()
        news_data = r_news.json()

        if not isinstance(news_data, list):
            news_data = []

        for item in news_data:
            pub_time_val = item.get("datetime")
            pub_time = parse_utc_datetime(pub_time_val)
            if pub_time:
                diff_seconds = (now_utc - pub_time).total_seconds()
                # Published within last 30 mins (with minor clock drift buffer)
                if -60 <= diff_seconds <= 1800:
                    headline = (item.get("headline") or "").upper()
                    summary = (item.get("summary") or "").upper()
                    if any(kw in headline or kw in summary for kw in KEYWORDS):
                        logger.info(
                            f"High impact news: '{item.get('headline')}' "
                            f"published at {pub_time} "
                            f"({diff_seconds:.1f}s ago)"
                        )
                        high_impact_news_soon = True
                        break
    except Exception as e:
        logger.error(f"Error fetching/parsing general news: {e}")
        news_failed = True

    if news_failed and not high_impact_news_soon:
        logger.info("Attempting Investing.com fallback for news...")
        try:
            r_inv = requests.get('https://www.investing.com/rss/news_25.rss', headers={'User-Agent': 'Mozilla/5.0'}, timeout=10)
            r_inv.raise_for_status()
            root = ET.fromstring(r_inv.text)
            for item in root.findall('./channel/item'):
                title = (item.find('title').text or "").upper()
                pub_date_str = item.find('pubDate').text
                try:
                    pub_dt = parsedate_to_datetime(pub_date_str)
                    if pub_dt:
                        diff_seconds = (now_utc - pub_dt).total_seconds()
                        if -60 <= diff_seconds <= 3600:
                            if any(kw in title for kw in KEYWORDS):
                                logger.warning(f"Fallback Investing.com: High impact news '{title}'")
                                high_impact_news_soon = True
                                break
                except Exception:
                    pass
        except Exception as e3:
            logger.error(f"Investing.com fallback failed: {e3}. Ultimate fail-safe triggered.")
            high_impact_news_soon = True

    return high_impact_news_soon


def write_market_cache(vix: float, high_impact_news_soon: bool, atrs: dict = None, tech_analysis: dict = None):
    """
    Writes results to data/market_cache.json atomically.
    """
    now = datetime.now(timezone.utc)
    cache_data = {
        "vix": vix,
        "high_impact_news_soon": high_impact_news_soon,
        "atrs": atrs or {},
        "tech_analysis": tech_analysis or {},
        "timestamp": now.timestamp(),
        "last_updated": now.isoformat()
    }

    # Ensure directory exists
    os.makedirs(os.path.dirname(CACHE_PATH), exist_ok=True)

    # Write atomically
    with open(TMP_CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(cache_data, f, indent=2)

    max_retries = 5
    base_delay = 0.05
    for attempt in range(max_retries + 1):
        try:
            os.replace(TMP_CACHE_PATH, CACHE_PATH)
            break
        except PermissionError as e:
            if attempt == max_retries:
                logger.error(f"Failed to replace cache file after {max_retries} attempts: {e}")
                raise e
            jitter = random.uniform(0.0, 0.05)
            sleep_time = min(0.25, base_delay * (2 ** attempt) + jitter)
            logger.warning(
                f"PermissionError on replacing cache file. "
                f"Retrying in {sleep_time:.3f}s... (Attempt {attempt+1}/{max_retries})"
            )
            time.sleep(sleep_time)

    logger.info(
        f"Atomic cache write: vix={vix}, "
        f"high_impact_news_soon={high_impact_news_soon}"
    )


def check_bot_status() -> str:
    """
    Reads data/bot_control.json to check bot status. Defaults to RUNNING.
    """
    if not os.path.exists(BOT_CONTROL_PATH):
        return "RUNNING"
    try:
        with open(BOT_CONTROL_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data.get("status", "RUNNING")
    except Exception as e:
        logger.warning(f"Error reading bot control status: {e}")
        return "RUNNING"


def main():
    setup_logging()
    logger.info("Starting News Fetcher Daemon...")

    vix = 15.0
    high_impact_news_soon = False
    atrs = {}
    tech_analysis = {}

    # Attempt to load existing cache values on startup
    if os.path.exists(CACHE_PATH):
        try:
            with open(CACHE_PATH, "r", encoding="utf-8") as f:
                cached = json.load(f)
                vix = cached.get("vix", 15.0)
                high_impact_news_soon = cached.get(
                    "high_impact_news_soon", False
                )
                atrs = cached.get("atrs", {})
                tech_analysis = cached.get("tech_analysis", {})
                logger.info(
                    f"Loaded cache on startup: vix={vix}, "
                    f"high_impact_news_soon={high_impact_news_soon}, atrs={atrs}"
                )
        except Exception as e:
            logger.warning(f"Could not load existing cache on startup: {e}")

    VIX_INTERVAL = 300      # 5 minutes
    NEWS_INTERVAL = 1800    # 30 minutes

    last_vix_time = 0.0
    last_news_time = 0.0

    while True:
        # Check bot control file for shutdown
        status = check_bot_status()
        if status == "STOPPED":
            logger.info("Bot status is STOPPED. Shutting down gracefully.")
            break

        # Leggi orari da bot_control.json
        try:
            with open(BOT_CONTROL_PATH, "r", encoding="utf-8") as f:
                ctrl = json.load(f)
                start_t_str = ctrl.get("start_time", "09:00")
                end_t_str = ctrl.get("end_time", "22:00")
                
                start_t = datetime.strptime(start_t_str, "%H:%M").time()
                end_t = datetime.strptime(end_t_str, "%H:%M").time()
        except Exception as e:
            logger.warning(f"Errore lettura orari da bot_control: {e}")
            start_t = datetime.strptime("09:00", "%H:%M").time()
            end_t = datetime.strptime("22:00", "%H:%M").time()

        now_time = datetime.now().time()
        is_outside_hours = now_time < start_t or now_time > end_t

        now = time.time()
        vix_needed = (now - last_vix_time >= VIX_INTERVAL)
        news_needed = (now - last_news_time >= NEWS_INTERVAL)

        updated = False

        if is_outside_hours:
            # Se siamo fuori orario, resettiamo i timer ma non facciamo fetch
            # per non consumare GPU con l'analisi tecnica
            last_vix_time = now
            last_news_time = now
            time.sleep(60)
            continue

        if vix_needed:
            logger.info("Fetching ^VIX closing price e ATR...")
            # 1. Fetch VIX
            try:
                vix = fetch_vix()
            except Exception as e:
                logger.error(f"Failed to fetch ^VIX: {e}. Reusing value: {vix}")
                
            # 2. Fetch ATR and Technical Analysis for each symbol
            from src.tools.technical_analysis import SYMBOL_MAP, analyze_market
            for sym, ticker in SYMBOL_MAP.items():
                try:
                    atrs[sym] = fetch_atr(ticker)
                except Exception as e:
                    logger.error(f"Failed to fetch ATR for {sym} ({ticker}): {e}")
                
                try:
                    tech_analysis[sym] = analyze_market(sym)
                except Exception as e:
                    logger.error(f"Failed to analyze market {sym}: {e}")

            last_vix_time = now
            updated = True

        if news_needed:
            try:
                logger.info("Fetching Finnhub news and calendar events...")
                high_impact_news_soon = fetch_news_and_calendar()
                last_news_time = now
                updated = True
            except Exception as e:
                logger.error(
                    f"Failed to fetch news: {e}. "
                    f"Reusing value: {high_impact_news_soon}"
                )
                last_news_time = now

        if updated or not os.path.exists(CACHE_PATH):
            try:
                write_market_cache(vix, high_impact_news_soon, atrs, tech_analysis)
            except Exception as e:
                logger.error(f"Failed to write market cache: {e}")

        # Sleep for a short duration to poll bot_control.json responsiveness
        time.sleep(5)


if __name__ == "__main__":
    main()
