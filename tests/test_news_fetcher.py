import os
import sys
import json
import time
import unittest
from unittest.mock import patch, MagicMock, mock_open
from datetime import datetime, timezone, timedelta
import pandas as pd

# Add src to python path first
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# noqa: E402
from src.tools.news_fetcher import (  # noqa: E402
    parse_utc_datetime,
    fetch_vix,
    fetch_news_and_calendar,
    write_market_cache,
    check_bot_status
)
from src.live_runner import read_market_cache  # noqa: E402


class TestNewsFetcher(unittest.TestCase):

    def test_parse_utc_datetime(self):
        # 1. Float epoch
        dt1 = parse_utc_datetime(1582602300)
        self.assertIsNotNone(dt1)
        self.assertEqual(dt1.tzinfo, timezone.utc)
        self.assertEqual(dt1.timestamp(), 1582602300)

        # 2. String epoch
        dt2 = parse_utc_datetime("1582602300")
        self.assertIsNotNone(dt2)
        self.assertEqual(dt2.tzinfo, timezone.utc)
        self.assertEqual(dt2.timestamp(), 1582602300)

        # 3. ISO-8601 UTC string
        dt3 = parse_utc_datetime("2026-06-22T21:30:00Z")
        self.assertIsNotNone(dt3)
        self.assertEqual(dt3.tzinfo, timezone.utc)
        self.assertEqual(dt3.year, 2026)
        self.assertEqual(dt3.month, 6)
        self.assertEqual(dt3.day, 22)
        self.assertEqual(dt3.hour, 21)
        self.assertEqual(dt3.minute, 30)

        # 4. UTC string with timezone offset
        dt4 = parse_utc_datetime("2026-06-22T23:30:00+02:00")
        self.assertIsNotNone(dt4)
        self.assertEqual(dt4.tzinfo, timezone.utc)
        self.assertEqual(dt4.hour, 21)  # 23:30 - 2 hours

        # 5. Naive datetime string (should assume UTC)
        dt5 = parse_utc_datetime("2026-06-22 21:30:00")
        self.assertIsNotNone(dt5)
        self.assertEqual(dt5.tzinfo, timezone.utc)
        self.assertEqual(dt5.hour, 21)

        # 6. Invalid input
        self.assertIsNone(parse_utc_datetime(None))
        self.assertIsNone(parse_utc_datetime("invalid-date-string"))

    @patch("yfinance.Ticker")
    def test_fetch_vix_happy(self, mock_ticker):
        mock_instance = MagicMock()
        mock_ticker.return_value = mock_instance

        # Mock DataFrame
        df = pd.DataFrame(
            {"Close": [14.0, 14.5, None, 15.2, None]},
            index=pd.date_range("2026-06-18", periods=5)
        )
        mock_instance.history.return_value = df

        vix = fetch_vix()
        self.assertEqual(vix, 15.2)  # Last non-null closing price
        mock_instance.history.assert_called_once_with(period="5d")

    @patch("yfinance.Ticker")
    def test_fetch_vix_errors(self, mock_ticker):
        mock_instance = MagicMock()
        mock_ticker.return_value = mock_instance

        # Case 1: Empty DataFrame
        mock_instance.history.return_value = pd.DataFrame()
        with self.assertRaises(ValueError):
            fetch_vix()

        # Case 2: DataFrame with no Close column
        mock_instance.history.return_value = pd.DataFrame(
            {"Open": [14.0, 14.5]}
        )
        with self.assertRaises(ValueError):
            fetch_vix()

        # Case 3: DataFrame with only null Close values
        mock_instance.history.return_value = pd.DataFrame(
            {"Close": [None, None]}
        )
        with self.assertRaises(ValueError):
            fetch_vix()

    @patch("requests.get")
    def test_fetch_news_and_calendar_happy(self, mock_get):
        # Setup mocks
        mock_response_cal = MagicMock()
        mock_response_cal.status_code = 200
        mock_response_cal.json.return_value = {"economicCalendar": []}

        mock_response_news = MagicMock()
        mock_response_news.status_code = 200
        mock_response_news.json.return_value = []

        mock_get.side_effect = [mock_response_cal, mock_response_news]

        high_impact = fetch_news_and_calendar()
        self.assertFalse(high_impact)

    @patch("requests.get")
    def test_fetch_news_and_calendar_high_impact_event(self, mock_get):
        # Calendar event within the next 30 minutes
        now_utc = datetime.now(timezone.utc)
        event_time = now_utc + timedelta(minutes=15)

        mock_response_cal = MagicMock()
        mock_response_cal.status_code = 200
        mock_response_cal.json.return_value = {
            "economicCalendar": [
                {
                    "event": "FOMC Press Conference",
                    "impact": "high",
                    "time": event_time.isoformat()
                }
            ]
        }

        mock_response_news = MagicMock()
        mock_response_news.status_code = 200
        mock_response_news.json.return_value = []

        mock_get.side_effect = [mock_response_cal, mock_response_news]

        high_impact = fetch_news_and_calendar()
        self.assertTrue(high_impact)

    @patch("requests.get")
    def test_fetch_news_and_calendar_high_impact_news(self, mock_get):
        # General news published 10 minutes ago with headline containing "CPI"
        now_utc = datetime.now(timezone.utc)
        news_time = now_utc - timedelta(minutes=10)

        mock_response_cal = MagicMock()
        mock_response_cal.status_code = 200
        mock_response_cal.json.return_value = {"economicCalendar": []}

        mock_response_news = MagicMock()
        mock_response_news.status_code = 200
        mock_response_news.json.return_value = [
            {
                "headline": "BREAKING: CPI Inflation jumps higher",
                "summary": "Inflation remains a key concern for markets.",
                "datetime": news_time.timestamp()
            }
        ]

        mock_get.side_effect = [mock_response_cal, mock_response_news]

        high_impact = fetch_news_and_calendar()
        self.assertTrue(high_impact)

    @patch("requests.get")
    def test_fetch_news_and_calendar_api_failure(self, mock_get):
        mock_get.side_effect = Exception("API error")
        high_impact = fetch_news_and_calendar()
        self.assertTrue(high_impact)

    @patch("os.replace")
    @patch("builtins.open", new_callable=mock_open)
    @patch("os.makedirs")
    def test_write_market_cache(
        self, mock_makedirs, mock_open_file, mock_replace
    ):
        write_market_cache(16.5, True)
        mock_makedirs.assert_called_once()
        mock_open_file.assert_called_once()
        mock_replace.assert_called_once()

    @patch("time.sleep")
    @patch("os.replace")
    @patch("builtins.open", new_callable=mock_open)
    @patch("os.makedirs")
    def test_write_market_cache_permission_error_retry(
        self, mock_makedirs, mock_open_file, mock_replace, mock_sleep
    ):
        mock_replace.side_effect = [PermissionError("Locked"), PermissionError("Locked"), None]
        write_market_cache(16.5, True)
        self.assertEqual(mock_replace.call_count, 3)
        self.assertEqual(mock_sleep.call_count, 2)


    @patch("os.path.exists")
    @patch("builtins.open", new_callable=mock_open,
           read_data='{"status": "STOPPED"}')
    def test_check_bot_status(self, mock_open_file, mock_exists):
        mock_exists.return_value = True
        status = check_bot_status()
        self.assertEqual(status, "STOPPED")

    @patch("os.path.exists")
    @patch("builtins.open", new_callable=mock_open)
    def test_read_market_cache_happy(self, mock_open_file, mock_exists):
        mock_exists.return_value = True
        cache_data = {
            "vix": 14.2,
            "high_impact_news_soon": True,
            "timestamp": time.time(),
            "last_updated": "2026-06-22T21:30:00Z"
        }
        mock_open_file.return_value.read.return_value = json.dumps(cache_data)

        res = read_market_cache()
        self.assertEqual(res["vix"], 14.2)
        self.assertTrue(res["high_impact_news_soon"])

    @patch("os.path.exists")
    @patch("builtins.open", new_callable=mock_open)
    def test_read_market_cache_stale(self, mock_open_file, mock_exists):
        mock_exists.return_value = True
        # Timestamp older than 30 minutes (e.g. 40 minutes = 2400 seconds)
        cache_data = {
            "vix": 14.2,
            "high_impact_news_soon": True,
            "timestamp": time.time() - 2400,
            "last_updated": "2026-06-22T21:30:00Z"
        }
        mock_open_file.return_value.read.return_value = json.dumps(cache_data)

        res = read_market_cache()
        # Should fallback to defaults
        self.assertEqual(res["vix"], 15.0)
        self.assertFalse(res["high_impact_news_soon"])

    @patch("os.path.exists")
    @patch("builtins.open", new_callable=mock_open)
    def test_read_market_cache_corrupt(self, mock_open_file, mock_exists):
        mock_exists.return_value = True
        mock_open_file.return_value.read.return_value = "invalid-json-content"

        res = read_market_cache()
        # Should fallback to defaults on JSONDecodeError
        self.assertEqual(res["vix"], 15.0)
        self.assertFalse(res["high_impact_news_soon"])

    @patch("os.path.exists")
    @patch("time.sleep")
    def test_read_market_cache_permission_retry(self, mock_sleep, mock_exists):
        mock_exists.return_value = True

        # Simulate open raising PermissionError twice, then succeeding on 3rd
        call_count = 0
        cache_data = {
            "vix": 13.8,
            "high_impact_news_soon": True,
            "timestamp": time.time(),
            "last_updated": "2026-06-22T21:30:00Z"
        }

        # Custom mock open
        def side_effect(file, mode="r", *args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise PermissionError("Mock Windows File Lock")

            # Return a mock file handle with valid json
            m = MagicMock()
            m.__enter__.return_value = m
            m.read.return_value = json.dumps(cache_data)
            return m

        with patch("builtins.open", side_effect):
            res = read_market_cache()
            self.assertEqual(res["vix"], 13.8)
            self.assertTrue(res["high_impact_news_soon"])
            self.assertEqual(call_count, 3)
            self.assertEqual(mock_sleep.call_count, 2)


if __name__ == "__main__":
    unittest.main()
