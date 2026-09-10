import unittest
from unittest.mock import patch, MagicMock
from src.agents.llm_decisionale import node_llm_decisionale, TradingDecision


class TestGreenSniperModeChallenger(unittest.TestCase):

    def setUp(self):
        # Base state with valid setup
        self.base_state = {
            "current_symbol": "EUR/USD",
            "market_data": {
                "price_bid": 1.0800,
                "price_ask": 1.0802,
                "atr": 50.0,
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
            "trend_analysis": {
                "is_valid": True,
                "trend_d1": "BULLISH",
                "setup_h4": "PULLBACK_PINBAR_BULL"
            },
            "account_state": {
                "balance": 10000.0
            },
            "external_data": {
                "vix": 14.0,
                "high_impact_news_soon": False
            }
        }

    @patch("src.agents.llm_decisionale.get_llm")
    def test_fast_return_elettrico_check_bypass(self, mock_get_llm):
        """
        1. Fast-Return Elettrico check bypasses the LLM when trend.get("is_valid") is False.
        """
        # Set is_valid to False
        state = self.base_state.copy()
        state["trend_analysis"] = {
            "is_valid": False,
            "trend_d1": "BULLISH",
            "setup_h4": "PULLBACK_PINBAR_BULL"
        }

        # Invoke the node
        res = node_llm_decisionale(state)
        dec = res["llm_decision"]

        # Assertions
        self.assertEqual(dec["action"], "HOLD")
        self.assertEqual(dec["reasoning"], "Setup meccanico non valido (Fast-Return Elettrico).")
        self.assertEqual(dec["sl_distance"], 0.0)
        self.assertEqual(dec["tp_distance"], 0.0)
        self.assertEqual(dec["size"], 0.0)
        self.assertEqual(dec["sl"], 0.0)
        self.assertEqual(dec["tp"], 0.0)

        # Verify LLM was NOT called
        mock_get_llm.assert_not_called()

    @patch("src.agents.llm_decisionale.get_llm")
    def test_llm_called_when_setup_is_valid(self, mock_get_llm):
        """
        2. If setup is valid, LLM is called and suggested SL/TP distances are requested.
        """
        # Setup mock for LLM chain
        mock_chain = MagicMock()
        mock_decision = TradingDecision(
            action="BUY",
            reasoning="Valid setup, strong trend.",
            sl_atr_multiplier=0.4,
            tp_atr_multiplier=1.0
        )
        mock_chain.invoke.return_value = mock_decision
        mock_chain.return_value = mock_decision

        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value = mock_chain
        mock_get_llm.return_value = mock_llm

        # Invoke node with is_valid = True
        res = node_llm_decisionale(self.base_state)
        dec = res["llm_decision"]

        # Verify LLM was called
        mock_get_llm.assert_called_once()
        mock_llm.with_structured_output.assert_called_once_with(TradingDecision)

        # Verify output is processed based on LLM suggestions
        self.assertEqual(dec["action"], "BUY")
        self.assertEqual(dec["sl_distance"], 20.0)
        self.assertEqual(dec["tp_distance"], 50.0)
        self.assertEqual(dec["reasoning"], "Valid setup, strong trend.")

    @patch("src.agents.llm_decisionale.get_llm")
    def test_post_llm_rr_ratio_less_than_two_overrides_to_hold(self, mock_get_llm):
        """
        3. Post-LLM Risk/Reward check overrides action to HOLD and updates reasoning if tp_distance / sl_distance < 2.0.
        """
        # Scenario A: tp_distance / sl_distance = 1.9 (< 2.0)
        mock_chain = MagicMock()
        mock_decision = TradingDecision(
            action="BUY",
            reasoning="Valid setup, strong trend.",
            sl_atr_multiplier=0.4,
            tp_atr_multiplier=0.76
        )
        mock_chain.invoke.return_value = mock_decision
        mock_chain.return_value = mock_decision
        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value = mock_chain
        mock_get_llm.return_value = mock_llm

        res = node_llm_decisionale(self.base_state)
        dec = res["llm_decision"]

        # Assert it was overridden to HOLD
        self.assertEqual(dec["action"], "HOLD")
        self.assertIn("Rapporto R:R su distanze LLM", dec["reasoning"])
        self.assertIn("inferiore a 2.0", dec["reasoning"])
        self.assertEqual(dec["size"], 0.0)
        self.assertEqual(dec["sl"], 0.0)
        self.assertEqual(dec["tp"], 0.0)

    @patch("src.agents.llm_decisionale.get_llm")
    def test_boundary_zero_sl_distance(self, mock_get_llm):
        """
        Boundary Check: sl_distance = 0.0 should not cause division by zero, and should override action to HOLD.
        """
        mock_chain = MagicMock()
        mock_decision = TradingDecision(
            action="BUY",
            reasoning="Valid setup, strong trend.",
            sl_atr_multiplier=0.0,
            tp_atr_multiplier=1.0
        )
        mock_chain.invoke.return_value = mock_decision
        mock_chain.return_value = mock_decision
        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value = mock_chain
        mock_get_llm.return_value = mock_llm

        res = node_llm_decisionale(self.base_state)
        dec = res["llm_decision"]

        self.assertEqual(dec["action"], "HOLD")
        self.assertIn("sl_distance <= 0.0", dec["reasoning"])
        self.assertEqual(dec["size"], 0.0)
        self.assertEqual(dec["sl"], 0.0)
        self.assertEqual(dec["tp"], 0.0)

    @patch("src.agents.llm_decisionale.get_llm")
    def test_boundary_negative_sl_distance(self, mock_get_llm):
        """
        Boundary Check: sl_distance = -10.0 should override action to HOLD.
        """
        mock_chain = MagicMock()
        mock_decision = TradingDecision(
            action="BUY",
            reasoning="Valid setup, strong trend.",
            sl_atr_multiplier=-0.2,
            tp_atr_multiplier=1.0
        )
        mock_chain.invoke.return_value = mock_decision
        mock_chain.return_value = mock_decision
        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value = mock_chain
        mock_get_llm.return_value = mock_llm

        res = node_llm_decisionale(self.base_state)
        dec = res["llm_decision"]

        self.assertEqual(dec["action"], "HOLD")
        self.assertIn("sl_distance <= 0.0", dec["reasoning"])
        self.assertEqual(dec["size"], 0.0)

    @patch("src.agents.llm_decisionale.get_llm")
    def test_boundary_negative_tp_distance(self, mock_get_llm):
        """
        Boundary Check: tp_distance = -50.0 and sl_distance = 10.0 should result in negative R:R (< 2) and override action to HOLD.
        """
        mock_chain = MagicMock()
        mock_decision = TradingDecision(
            action="BUY",
            reasoning="Valid setup, strong trend.",
            sl_atr_multiplier=0.2,
            tp_atr_multiplier=-1.0
        )
        mock_chain.invoke.return_value = mock_decision
        mock_chain.return_value = mock_decision
        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value = mock_chain
        mock_get_llm.return_value = mock_llm

        res = node_llm_decisionale(self.base_state)
        dec = res["llm_decision"]

        self.assertEqual(dec["action"], "HOLD")
        self.assertIn("inferiore a 2.0", dec["reasoning"])
        self.assertEqual(dec["size"], 0.0)

    @patch("src.agents.llm_decisionale.get_llm")
    def test_boundary_both_negative_distances(self, mock_get_llm):
        """
        Boundary Check: sl_distance = -10.0, tp_distance = -20.0 should override action to HOLD due to sl_distance <= 0.0.
        """
        mock_chain = MagicMock()
        mock_decision = TradingDecision(
            action="BUY",
            reasoning="Valid setup, strong trend.",
            sl_atr_multiplier=-0.2,
            tp_atr_multiplier=-0.4
        )
        mock_chain.invoke.return_value = mock_decision
        mock_chain.return_value = mock_decision
        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value = mock_chain
        mock_get_llm.return_value = mock_llm

        res = node_llm_decisionale(self.base_state)
        dec = res["llm_decision"]

        self.assertEqual(dec["action"], "HOLD")
        self.assertIn("sl_distance <= 0.0", dec["reasoning"])
        self.assertEqual(dec["size"], 0.0)

    @patch("src.agents.llm_decisionale.get_llm")
    def test_boundary_extreme_small_sl_distance(self, mock_get_llm):
        """
        Boundary Check: sl_distance = 1e-9 should result in sl_price and entry_price rounding to same value,
        leading to risk <= 0 in calcola_risk_reward, throwing ValueError, caught and overridden to HOLD.
        """
        mock_chain = MagicMock()
        mock_decision = TradingDecision(
            action="BUY",
            reasoning="Valid setup, strong trend.",
            sl_atr_multiplier=2e-11,
            tp_atr_multiplier=0.2
        )
        mock_chain.invoke.return_value = mock_decision
        mock_chain.return_value = mock_decision
        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value = mock_chain
        mock_get_llm.return_value = mock_llm

        res = node_llm_decisionale(self.base_state)
        dec = res["llm_decision"]

        self.assertEqual(dec["action"], "HOLD")
        self.assertIn("inferiore a 2.0", dec["reasoning"])
        self.assertEqual(dec["size"], 0.0)

    @patch("src.agents.llm_decisionale.get_llm")
    def test_boundary_extreme_large_sl_distance(self, mock_get_llm):
        """
        Boundary Check: sl_distance = 1e9, tp_distance = 2e9 should calculate correct prices but result in
        size = 0.0 (Forex) or size = 0.5 (Indices due to max(0.5, ...)).
        We check that no crash occurs and size calculation behaves predictably.
        """
        mock_chain = MagicMock()
        mock_decision = TradingDecision(
            action="BUY",
            reasoning="Valid setup, strong trend.",
            sl_atr_multiplier=2e7,
            tp_atr_multiplier=4e7
        )
        mock_chain.invoke.return_value = mock_decision
        mock_chain.return_value = mock_decision
        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value = mock_chain
        mock_get_llm.return_value = mock_llm

        # Forex Case
        res = node_llm_decisionale(self.base_state)
        dec = res["llm_decision"]
        self.assertEqual(dec["action"], "BUY")
        self.assertEqual(dec["size"], 0.0) # due to size = round(size, 2) on tiny size

        # Non-Forex Case
        state_index = self.base_state.copy()
        state_index["current_symbol"] = "US500" # not len 6 or not alpha
        res_index = node_llm_decisionale(state_index)
        dec_index = res_index["llm_decision"]
        self.assertEqual(dec_index["action"], "BUY")
        self.assertEqual(dec_index["size"], 0.5) # due to max(0.5, round(size, 1))

if __name__ == "__main__":
    unittest.main()
