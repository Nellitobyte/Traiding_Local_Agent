import os
import sys
import json
import time
import unittest
from unittest.mock import patch, MagicMock
from datetime import datetime, timezone, timedelta
import pandas as pd

# Add src to python path first
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.tools.news_fetcher import fetch_vix
from src.live_runner import read_market_cache

class TestChallengeData(unittest.TestCase):

    @patch("yfinance.Ticker")
    def test_vix_fetching_weekends_and_non_trading_days(self, mock_ticker):
        """
        Verify VIX fetching correctly handles weekends/non-trading days
        by dropping NaNs and returning the last active day's close price.
        """
        mock_instance = MagicMock()
        mock_ticker.return_value = mock_instance

        # Scenario: 5-day window with NaNs on weekend/holidays (Saturday, Sunday, Monday holiday)
        # Friday (active), Saturday (non-trading), Sunday (non-trading), Monday (holiday), Tuesday (non-trading)
        dates = pd.date_range(start="2026-06-19", periods=5, freq="D")
        df = pd.DataFrame(
            {"Close": [16.8, None, None, None, None]},
            index=dates
        )
        mock_instance.history.return_value = df

        vix = fetch_vix()
        print(f"\n[Test] VIX Fetching Weekends - Result: {vix} (Expected: 16.8)")
        self.assertEqual(vix, 16.8)

    @patch("os.path.exists")
    @patch("src.live_runner.CACHE_FILE", "dummy_cache.json")
    def test_cache_staleness_fallback(self, mock_exists):
        """
        Verify cache staleness evaluation logic:
        Falls back to default VIX=15.0 and high_impact_news_soon=False if timestamp is > 30 mins old.
        """
        mock_exists.return_value = True
        now = time.time()

        # Case A: Cache is fresh (29 minutes old = 1740 seconds)
        fresh_data = {
            "vix": 18.5,
            "high_impact_news_soon": True,
            "timestamp": now - 1740,
            "last_updated": "2026-06-22T22:41:00Z"
        }

        # Case B: Cache is stale (31 minutes old = 1860 seconds)
        stale_data = {
            "vix": 18.5,
            "high_impact_news_soon": True,
            "timestamp": now - 1860,
            "last_updated": "2026-06-22T22:39:00Z"
        }

        # Test Fresh Cache
        with patch("builtins.open", unittest.mock.mock_open(read_data=json.dumps(fresh_data))):
            res = read_market_cache()
            print(f"[Test] Fresh Cache - VIX: {res['vix']}, News: {res['high_impact_news_soon']}")
            self.assertEqual(res["vix"], 18.5)
            self.assertTrue(res["high_impact_news_soon"])

        # Test Stale Cache
        with patch("builtins.open", unittest.mock.mock_open(read_data=json.dumps(stale_data))):
            res = read_market_cache()
            print(f"[Test] Stale Cache - VIX: {res['vix']}, News: {res['high_impact_news_soon']}")
            self.assertEqual(res["vix"], 15.0)
            self.assertFalse(res["high_impact_news_soon"])

    @patch("os.path.exists")
    @patch("time.sleep")
    @patch("src.live_runner.CACHE_FILE", "dummy_cache.json")
    def test_file_locked_permission_error(self, mock_sleep, mock_exists):
        """
        Verify that a PermissionError (locked file on Windows) is retried,
        and if it keeps failing, falls back to defaults.
        """
        mock_exists.return_value = True

        # Case A: File is temporarily locked, raises PermissionError twice, then succeeds
        success_data = {
            "vix": 22.0,
            "high_impact_news_soon": True,
            "timestamp": time.time(),
            "last_updated": "2026-06-22T22:50:00Z"
        }

        attempts = 0
        def open_side_effect_retry(*args, **kwargs):
            nonlocal attempts
            attempts += 1
            if attempts < 3:
                raise PermissionError("[Simulated] Windows File Lock")
            mock_file = MagicMock()
            mock_file.__enter__.return_value = mock_file
            mock_file.read.return_value = json.dumps(success_data)
            return mock_file

        with patch("builtins.open", open_side_effect_retry):
            res = read_market_cache()
            print(f"[Test] File Lock Retry Success - VIX: {res['vix']}, Attempts: {attempts}")
            self.assertEqual(res["vix"], 22.0)
            self.assertTrue(res["high_impact_news_soon"])
            self.assertEqual(attempts, 3)

        # Case B: File is permanently locked, raises PermissionError all 3 times, fallback to defaults
        attempts = 0
        def open_side_effect_fail(*args, **kwargs):
            nonlocal attempts
            attempts += 1
            raise PermissionError("[Simulated] Windows File Lock Permanent")

        with patch("builtins.open", open_side_effect_fail):
            res = read_market_cache()
            print(f"[Test] File Lock Permanent Fail - VIX: {res['vix']}, Attempts: {attempts}")
            self.assertEqual(res["vix"], 15.0)
            self.assertFalse(res["high_impact_news_soon"])
            self.assertEqual(attempts, 3)

    @patch("os.path.exists")
    @patch("src.live_runner.CACHE_FILE", "dummy_cache.json")
    def test_corrupt_json(self, mock_exists):
        """
        Verify corrupt JSON cache file triggers fallback to defaults.
        """
        mock_exists.return_value = True
        corrupt_data = "{invalid_json_content"

        with patch("builtins.open", unittest.mock.mock_open(read_data=corrupt_data)):
            res = read_market_cache()
            print(f"[Test] Corrupt JSON Cache - VIX: {res['vix']}, News: {res['high_impact_news_soon']}")
            self.assertEqual(res["vix"], 15.0)
            self.assertFalse(res["high_impact_news_soon"])

    @patch("os.path.exists")
    @patch("src.live_runner.CACHE_FILE", "dummy_cache.json")
    def test_invalid_vix_floats(self, mock_exists):
        """
        Verify that invalid or malformed VIX float values in JSON cause fallback to defaults.
        """
        mock_exists.return_value = True

        # Case A: VIX is a string that cannot be parsed as float
        invalid_vix_data = {
            "vix": "not-a-float",
            "high_impact_news_soon": False,
            "timestamp": time.time()
        }

        with patch("builtins.open", unittest.mock.mock_open(read_data=json.dumps(invalid_vix_data))):
            res = read_market_cache()
            print(f"[Test] Invalid VIX String - VIX: {res['vix']}")
            self.assertEqual(res["vix"], 15.0)

        # Case B: VIX is an object
        object_vix_data = {
            "vix": {"nested": "value"},
            "high_impact_news_soon": False,
            "timestamp": time.time()
        }

        with patch("builtins.open", unittest.mock.mock_open(read_data=json.dumps(object_vix_data))):
            res = read_market_cache()
            print(f"[Test] Invalid VIX Object - VIX: {res['vix']}")
            self.assertEqual(res["vix"], 15.0)


if __name__ == "__main__":
    unittest.main()
