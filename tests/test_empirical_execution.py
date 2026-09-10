import unittest
import os
import sys
from unittest.mock import MagicMock, patch

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import load_project_env  # noqa: E402
from src.interfaces.ig_client import IGClient  # noqa: E402
from src.agents.llm_decisionale import (  # noqa: E402
    node_llm_decisionale,
    TradingDecision,
)


class TestEmpiricalExecution(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        load_project_env()

    def setUp(self):
        # We will keep track of opened deal IDs so we can close
        # them in tearDown
        self.opened_deals = []
        self.client = None

    def tearDown(self):
        # Clean up any positions opened during testing
        if self.opened_deals and self.client:
            print(
                f"\nTearing down: Closing {len(self.opened_deals)} "
                "position(s)..."
            )
            for deal_id in self.opened_deals:
                try:
                    success = self.client.close_position(deal_id)
                    print(f"Closed position {deal_id}: {success}")
                except Exception as e:
                    print(f"Failed to close position {deal_id}: {e}")

    def test_pip_size_math_eurusd(self):
        """
        Verify pip_size math for EUR/USD (Forex, non-JPY).
        Price around 1.16, entry_price <= 10.0, pip_size should be 0.0001.
        """
        state = {
            "current_symbol": "EUR/USD",
            "market_data": {
                "price_ask": 1.15982,
                "price_bid": 1.15974,
                "atr": 20.0,
            },
            "trend_analysis": {
                "trend_d1": "BULLISH",
                "setup_h4": "PULLBACK_PINBAR_BULL",
                "is_valid": True,
            },
            "internal_analysis": {
                "is_blocked": False,
                "overall_drawdown_warning": False,
                "reason": "OK"
            },
            "external_analysis": {
                "is_blocked": False,
                "vix_size_multiplier": 1.0,
                "reason": "OK"
            },
            "account_state": {
                "balance": 30000.0,
                "open_positions": []
            }
        }

        # Mock the LLM to return BUY and suggested distances
        mock_decision = TradingDecision(
            action="BUY",
            reasoning="Valid setup, bullish trend.",
            sl_atr_multiplier=1.0,
            tp_atr_multiplier=2.5
        )

        with patch("src.agents.llm_decisionale.get_llm") as mock_get_llm:
            mock_chain = MagicMock()
            mock_chain.invoke.return_value = mock_decision
            mock_chain.return_value = mock_decision
            (
                mock_get_llm.return_value
                .with_structured_output.return_value
            ) = mock_chain

            result = node_llm_decisionale(state)
            decision = result["llm_decision"]

            # Checks
            self.assertEqual(decision["action"], "BUY")
            self.assertEqual(decision["rischio_eur"], 450.0)  # 1.5% of 30000
            # pip_size = 0.0001 (entry <= 10.0, non-jpy)
            # size = 450.0 / (20 * 9.0) = 2.5 lotti
            self.assertEqual(decision["size"], 2.5)
            self.assertEqual(decision["sl"], 1.15782) # 1.15982 - 20 * 0.0001
            self.assertEqual(decision["tp"], 1.16482) # 1.15982 + 50 * 0.0001

    def test_pip_size_math_usdjpy(self):
        """
        Verify pip_size math for USD/JPY (Forex, JPY).
        Price around 158.00, entry_price <= 1000.0, pip_size should be 0.01.
        """
        state = {
            "current_symbol": "USD/JPY",
            "market_data": {
                "price_ask": 158.45,
                "price_bid": 158.43,
                "atr": 20.0,
            },
            "trend_analysis": {
                "trend_d1": "BULLISH",
                "setup_h4": "PULLBACK_PINBAR_BULL",
                "is_valid": True,
            },
            "internal_analysis": {
                "is_blocked": False,
                "overall_drawdown_warning": False,
                "reason": "OK"
            },
            "external_analysis": {
                "is_blocked": False,
                "vix_size_multiplier": 1.0,
                "reason": "OK"
            },
            "account_state": {
                "balance": 30000.0,
                "open_positions": []
            }
        }

        # Mock the LLM to return BUY and suggested distances
        mock_decision = TradingDecision(
            action="BUY",
            reasoning="Valid setup, bullish trend.",
            sl_atr_multiplier=2.5,
            tp_atr_multiplier=7.5
        )

        with patch("src.agents.llm_decisionale.get_llm") as mock_get_llm:
            mock_chain = MagicMock()
            mock_chain.invoke.return_value = mock_decision
            mock_chain.return_value = mock_decision
            (
                mock_get_llm.return_value
                .with_structured_output.return_value
            ) = mock_chain

            result = node_llm_decisionale(state)
            decision = result["llm_decision"]

            # Checks
            self.assertEqual(decision["action"], "BUY")
            self.assertEqual(decision["rischio_eur"], 450.0)  # 1.5% of 30000
            # pip_size = 0.01 (entry <= 1000.0, JPY)
            # size = 450.0 / (50 * 9.0) = 1.0 lotto
            self.assertEqual(decision["size"], 1.0)
            self.assertEqual(decision["sl"], 157.95) # 158.45 - 50 * 0.01
            self.assertEqual(decision["tp"], 159.95) # 158.45 + 150 * 0.01

    def test_pip_size_math_indices(self):
        """
        Verify pip_size math for non-Forex (e.g. S&P 500).
        Price around 5400.0, entry_price > 10.0, pip_size should be 1.0.
        Size should be calcola_size_unita (not lotti).
        """
        state = {
            "current_symbol": "S&P 500",
            "market_data": {
                "price_ask": 5430.0,
                "price_bid": 5429.0,
                "atr": 20.0,
            },
            "trend_analysis": {
                "trend_d1": "BULLISH",
                "setup_h4": "PULLBACK_PINBAR_BULL",
                "is_valid": True,
            },
            "internal_analysis": {
                "is_blocked": False,
                "overall_drawdown_warning": False,
                "reason": "OK"
            },
            "external_analysis": {
                "is_blocked": False,
                "vix_size_multiplier": 1.0,
                "reason": "OK"
            },
            "account_state": {
                "balance": 30000.0,
                "open_positions": []
            }
        }

        mock_decision = TradingDecision(
            action="BUY",
            reasoning="Valid index setup.",
            sl_atr_multiplier=1.5,
            tp_atr_multiplier=4.5
        )

        with patch("src.agents.llm_decisionale.get_llm") as mock_get_llm:
            mock_chain = MagicMock()
            mock_chain.invoke.return_value = mock_decision
            mock_chain.return_value = mock_decision
            (
                mock_get_llm.return_value
                .with_structured_output.return_value
            ) = mock_chain

            result = node_llm_decisionale(state)
            decision = result["llm_decision"]

            # Checks
            self.assertEqual(decision["action"], "BUY")
            self.assertEqual(decision["sl_distance"], 30.0)
            self.assertEqual(decision["tp_distance"], 90.0)

            # Sizing math for non-forex:
            # risk_eur = 30000 * 1.5% = 450.0
            # size = risk_eur / sl_distance = 450.0 / 30.0 = 15.0
            self.assertAlmostEqual(decision["size"], 15.0)

            # Price math:
            # entry_price = 5430.0
            # pip_size = 1.0 (since entry_price > 10.0 and not JPY)
            # sl = 5430.0 - 30 * 1.0 = 5400.0
            # tp = 5430.0 + 90 * 1.0 = 5520.0
            self.assertAlmostEqual(decision["sl"], 5400.0)
            self.assertAlmostEqual(decision["tp"], 5520.0)

    @unittest.skip(
        "Skipping real IG integration test because European Mini contracts "
        "are Spreadbet-only, but the demo credentials are for a CFD account."
    )
    def test_real_ig_order_execution_and_close(self):
        """
        Verify that running a graph step using IGClient actually submits an
        order on EUR/USD, returns a valid ticket_id, and then closes it.
        """
        print("\n=== Starting Real IG Client Order Execution Test ===")
        try:
            self.client = IGClient()
        except Exception as e:
            self.fail(
                f"Could not connect/authenticate to IG Europe Demo: {e}"
            )

        # Fetch current price dynamically
        prices = self.client.get_current_price("EUR/USD")
        self.assertIsNotNone(prices.get("bid"))
        self.assertIsNotNone(prices.get("ask"))
        print(f"Current EUR/USD prices: {prices}")

        # Use a very small size to minimize risk.
        # Let's say size = 0.5 (mini contract) or 1.0. Let's use 1.0.
        # Let's verify we can place a BUY order.
        # We need stop loss level and take profit level to pass validation.
        # Dynamic pip_size math for EUR/USD uses 0.0001.
        # If entry is ask (e.g. 1.15982), let's set SL distance = 50 pips
        # (0.0050) and TP = 150 pips (0.0150).
        ask = prices["ask"]
        sl = round(ask - 0.0050, 5)
        tp = round(ask + 0.0150, 5)

        print(
            f"Submitting BUY order on EUR/USD (EPIC: CS.D.EURUSD.CEBM.IP) "
            f"with size 1.0, SL: {sl}, TP: {tp}..."
        )
        deal_id = self.client.execute_trade(
            symbol="EUR/USD",
            is_long=True,
            size=1.0,
            sl=sl,
            tp=tp
        )

        self.assertTrue(
            bool(deal_id),
            "Order placement did not return a valid deal ID / ticket ID!"
        )
        print(f"Successfully executed trade. Ticket ID: {deal_id}")
        self.opened_deals.append(deal_id)

        # Confirm the position is visible in get_open_positions
        positions = self.client.get_open_positions()
        print(f"Currently open positions: {len(positions)}")
        found_our_position = False
        for pos in positions:
            print(f" - Position: {pos}")
            if pos["ticket_id"] == deal_id:
                found_our_position = True
                self.assertEqual(pos["symbol"], "EUR/USD")
                self.assertEqual(pos["size"], 1.0)
                break

        self.assertTrue(
            found_our_position,
            f"Our position with Ticket ID {deal_id} "
            "was not found in open positions list!"
        )


if __name__ == "__main__":
    unittest.main()
