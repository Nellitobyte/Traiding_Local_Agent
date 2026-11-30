import logging
import os
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any, Dict, List, Tuple
from zoneinfo import ZoneInfo

import dateutil.parser
import requests
import yfinance as yf

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(os.path.dirname(SCRIPT_DIR))
if PROJECT_ROOT not in sys.path:
    sys.path.append(PROJECT_ROOT)

from src.config import load_project_env  # noqa: E402
from src.storage.db import DatabaseManager  # noqa: E402
from src.tools.technical_analysis import analyze_all_markets  # noqa: E402

LOG_PATH = os.path.join(PROJECT_ROOT, "data", "news_fetcher.log")
NY_TZ = ZoneInfo("America/New_York")

KEYWORDS = [
    "CPI",
    "NFP",
    "FOMC",
    "FED RATE",
    "INTEREST RATE",
    "NON-FARM PAYROLL",
    "UNEMPLOYMENT RATE",
    "INFLATION",
    "GDP",
    "ECB",
    "POWELL",
    "LAGARDE",
]

logger = logging.getLogger("news_fetcher")


def setup_logging() -> None:
    os.makedirs(os.path.join(PROJECT_ROOT, "data"), exist_ok=True)
    if not logger.handlers:
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            handlers=[
                logging.StreamHandler(sys.stdout),
                logging.FileHandler(LOG_PATH, encoding="utf-8"),
            ],
        )


def parse_utc_datetime(val: Any) -> datetime | None:
    """Safely parse timestamps/ISO strings and normalize to UTC."""
    if not val:
        return None
    if isinstance(val, (int, float)):
        try:
            return datetime.fromtimestamp(val, tz=timezone.utc)
        except Exception:
            return None
    if isinstance(val, str):
        try:
            return datetime.fromtimestamp(float(val), tz=timezone.utc)
        except ValueError:
            pass
        try:
            dt = dateutil.parser.parse(val)
            if dt.tzinfo is None:
                return dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
        except Exception:
            return None
    return None


def fetch_vix() -> float:
    """Fetch the latest closing/spot ^VIX value using yfinance."""
    ticker = yf.Ticker("^VIX")
    hist = ticker.history(period="5d")
    if hist.empty or "Close" not in hist.columns:
        raise ValueError("Empty history for ^VIX from yfinance.")
    close_prices = hist["Close"].dropna()
    if close_prices.empty:
        raise ValueError("No valid closing prices for ^VIX.")
    return round(float(close_prices.iloc[-1]), 2)


def fetch_news_and_calendar(finnhub_api_key: str = "") -> Tuple[bool, List[Dict[str, str]]]:
    """
    Fetch macroeconomic calendar & headlines from Finnhub (if configured),
    falling back to ForexFactory XML (with proper America/New_York DST conversion)
    and Investing.com RSS. Returns (high_impact_news_soon, headlines_list).
    """
    high_impact_news_soon = False
    headlines: List[Dict[str, str]] = []
    now_utc = datetime.now(timezone.utc)

    has_finnhub_key = bool(
        finnhub_api_key and not finnhub_api_key.startswith("YOUR_")
    )

    # 1. Economic Calendar (Finnhub -> ForexFactory XML)
    cal_fetched = False
    if has_finnhub_key:
        try:
            cal_url = f"https://finnhub.io/api/v1/calendar/economic?token={finnhub_api_key}"
            r_cal = requests.get(cal_url, timeout=10)
            r_cal.raise_for_status()
            cal_data = r_cal.json()
            events = cal_data.get("economicCalendar", []) if isinstance(cal_data, dict) else cal_data
            for ev in events or []:
                if str(ev.get("impact", "")).lower() != "high":
                    continue
                ev_time = parse_utc_datetime(ev.get("time"))
                if ev_time:
                    diff = (ev_time - now_utc).total_seconds()
                    if -1800 <= diff <= 1800:
                        high_impact_news_soon = True
                    if -14400 <= diff <= 14400:
                        headlines.append(
                            {
                                "title": f"[CALENDAR] {ev.get('country', '')} {ev.get('event', 'High Impact')}",
                                "source": "Finnhub",
                                "published_at": ev_time.strftime("%Y-%m-%d %H:%M UTC"),
                                "impact": "HIGH",
                            }
                        )
            cal_fetched = True
        except Exception as exc:
            logger.warning(f"Finnhub calendar unavailable ({exc}). Using ForexFactory XML.")

    if not cal_fetched:
        try:
            r_ff = requests.get(
                "https://nfs.faireconomy.media/ff_calendar_thisweek.xml", timeout=10
            )
            r_ff.raise_for_status()
            root = ET.fromstring(r_ff.text)
            for event in root.findall("event"):
                impact_el = event.find("impact")
                impact = (impact_el.text or "").strip() if impact_el is not None else ""
                if impact.lower() != "high":
                    continue
                date_el = event.find("date")
                time_el = event.find("time")
                title_el = event.find("title")
                country_el = event.find("country")
                date_str = (date_el.text or "").strip() if date_el is not None else ""
                time_str = (time_el.text or "").strip() if time_el is not None else ""
                title_str = (title_el.text or "High Impact Event").strip() if title_el is not None else "High Impact"
                country_str = (country_el.text or "").strip() if country_el is not None else ""
                if not time_str or time_str.lower() == "all day":
                    continue
                try:
                    ev_naive = datetime.strptime(f"{date_str} {time_str}", "%m-%d-%Y %I:%M%p")
                    ev_utc = ev_naive.replace(tzinfo=NY_TZ).astimezone(timezone.utc)
                    diff = (ev_utc - now_utc).total_seconds()
                    if -1800 <= diff <= 1800:
                        high_impact_news_soon = True
                    if -21600 <= diff <= 21600:
                        headlines.append(
                            {
                                "title": f"[{country_str}] {title_str}".strip(),
                                "source": "ForexFactory",
                                "published_at": ev_utc.strftime("%Y-%m-%d %H:%M UTC"),
                                "impact": "HIGH",
                            }
                        )
                except ValueError:
                    continue
        except Exception as exc:
            logger.warning(f"ForexFactory fallback failed: {exc}")

    # 2. Macro News Headlines (Finnhub -> Investing RSS)
    news_fetched = False
    if has_finnhub_key:
        try:
            news_url = f"https://finnhub.io/api/v1/news?category=general&token={finnhub_api_key}"
            r_news = requests.get(news_url, timeout=10)
            r_news.raise_for_status()
            for item in (r_news.json() or [])[:30]:
                pub_time = parse_utc_datetime(item.get("datetime"))
                headline = str(item.get("headline") or "").strip()
                summary = str(item.get("summary") or "").upper()
                is_kw = any(kw in headline.upper() or kw in summary for kw in KEYWORDS)
                if pub_time and is_kw:
                    diff = (now_utc - pub_time).total_seconds()
                    if -60 <= diff <= 1800:
                        high_impact_news_soon = True
                    headlines.append(
                        {
                            "title": headline,
                            "source": "Finnhub",
                            "published_at": pub_time.strftime("%Y-%m-%d %H:%M UTC"),
                            "impact": "HIGH" if diff <= 3600 else "MEDIUM",
                        }
                    )
            news_fetched = True
        except Exception as exc:
            logger.warning(f"Finnhub news unavailable ({exc}). Using Investing RSS.")

    if not news_fetched:
        try:
            r_inv = requests.get(
                "https://www.investing.com/rss/news_25.rss",
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=10,
            )
            r_inv.raise_for_status()
            root = ET.fromstring(r_inv.text)
            for item in root.findall("./channel/item")[:20]:
                title_el = item.find("title")
                pub_el = item.find("pubDate")
                title = (title_el.text or "").strip() if title_el is not None else ""
                pub_str = (pub_el.text or "").strip() if pub_el is not None else ""
                if not title:
                    continue
                pub_dt = parsedate_to_datetime(pub_str) if pub_str else None
                if pub_dt and pub_dt.tzinfo is None:
                    pub_dt = pub_dt.replace(tzinfo=timezone.utc)
                is_kw = any(kw in title.upper() for kw in KEYWORDS)
                if pub_dt and is_kw:
                    diff = (now_utc - pub_dt.astimezone(timezone.utc)).total_seconds()
                    if -60 <= diff <= 1800:
                        high_impact_news_soon = True
                if is_kw or len(headlines) < 5:
                    headlines.append(
                        {
                            "title": title,
                            "source": "Investing.com",
                            "published_at": (
                                pub_dt.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
                                if pub_dt
                                else ""
                            ),
                            "impact": "HIGH" if is_kw else "INFO",
                        }
                    )
        except Exception as exc:
            logger.warning(f"Investing RSS fallback failed: {exc}")

    return high_impact_news_soon, headlines[:10]


def main() -> None:
    setup_logging()
    load_project_env()
    finnhub_key = os.getenv("FINNHUB_API_KEY", "").strip()
    db = DatabaseManager()

    logger.info("Starting Market & News Fetcher Daemon (SQLite WAL)...")

    cached = db.get_market_cache(max_age_seconds=86400)
    vix = cached["vix"]
    high_impact_news_soon = cached["high_impact_news_soon"]
    headlines = cached["headlines"]
    indicators = cached["indicators"]

    market_interval = 300   # 5 minutes
    news_interval = 1800    # 30 minutes
    last_market_time = 0.0
    last_news_time = 0.0

    while True:
        ctrl = db.get_bot_control()
        if ctrl["status"] == "STOPPED":
            logger.info("Bot status is STOPPED. Shutting down News Daemon.")
            break

        h24_mode = bool(ctrl.get("h24", False))
        try:
            start_t = datetime.strptime(ctrl.get("start_time", "09:00"), "%H:%M").time()
            end_t = datetime.strptime(ctrl.get("end_time", "21:00"), "%H:%M").time()
        except ValueError:
            start_t = datetime.strptime("09:00", "%H:%M").time()
            end_t = datetime.strptime("21:00", "%H:%M").time()

        now_time = datetime.now().time()
        is_outside_hours = (not h24_mode) and (now_time < start_t or now_time > end_t)

        if is_outside_hours:
            time.sleep(5)
            continue

        now_ts = time.time()
        updated = False

        if now_ts - last_market_time >= market_interval:
            logger.info("Fetching VIX and batch technical indicators...")
            try:
                vix = fetch_vix()
            except Exception as exc:
                logger.error(f"Failed to fetch ^VIX: {exc}. Keeping {vix}")
            try:
                indicators = analyze_all_markets()
            except Exception as exc:
                logger.error(f"Batch technical analysis failed: {exc}")
            last_market_time = now_ts
            updated = True

        if now_ts - last_news_time >= news_interval:
            logger.info("Fetching macroeconomic calendar & headlines...")
            try:
                high_impact_news_soon, headlines = fetch_news_and_calendar(finnhub_key)
            except Exception as exc:
                logger.error(f"News fetch failed: {exc}")
            last_news_time = now_ts
            updated = True

        if updated:
            db.save_market_cache(
                vix=vix,
                high_impact_news_soon=high_impact_news_soon,
                headlines=headlines,
                indicators=indicators,
            )
            logger.info(
                f"SQLite market_cache updated: vix={vix}, news_soon={high_impact_news_soon}, "
                f"assets={len(indicators)}, headlines={len(headlines)}"
            )

        time.sleep(2)


if __name__ == "__main__":
    main()
