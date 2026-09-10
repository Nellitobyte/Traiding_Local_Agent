import unittest
from unittest.mock import patch, MagicMock
from src.agents.llm_decisionale import node_llm_decisionale, TradingDecision

class TestGreenSniperBoundaries(unittest.TestCase):

    def setUp(self):
        # Default state
        self.state_template = {
            "current_symbol": "EUR/USD",
            "market_data": {
                "price_bid": 1.0798,
                "price_ask": 1.0800,
                "atr": 0.0100,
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
                "vix": 14.5,
                "high_impact_news_soon": False
            }
        }

    def _setup_mock_llm(self, mock_get_llm, decision_obj):
        mock_chain = MagicMock()
        mock_chain.invoke.return_value = decision_obj
        mock_chain.return_value = decision_obj
        
        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value = mock_chain
        mock_get_llm.return_value = mock_llm
        return mock_chain, mock_llm

    @patch("src.agents.llm_decisionale.get_llm")
    def test_fast_return_elettrico_bypasses_llm(self, mock_get_llm):
        """1. Fast-Return Elettrico check bypasses the LLM when trend.get('is_valid') is False."""
        state = self.state_template.copy()
        state["trend_analysis"] = {
            "is_valid": False,
            "trend_d1": "BULLISH",
            "setup_h4": "PULLBACK"
        }
        
        res = node_llm_decisionale(state)
        dec = res.get("llm_decision", {})
        
        self.assertEqual(dec.get("action"), "HOLD")
        self.assertIn("Setup meccanico non valido (Fast-Return Elettrico)", dec.get("reasoning", ""))
        mock_get_llm.assert_not_called()

    @patch("src.agents.llm_decisionale.get_llm")
    def test_llm_called_if_setup_valid(self, mock_get_llm):
        """2. If setup is valid, LLM is called and suggested SL/TP distances are requested."""
        mock_decision = TradingDecision(
            action="BUY",
            reasoning="Valid setup, structure is bullish.",
            sl_atr_multiplier=2000.0,
            tp_atr_multiplier=5000.0
        )
        self._setup_mock_llm(mock_get_llm, mock_decision)

        state = self.state_template.copy()
        res = node_llm_decisionale(state)
        dec = res.get("llm_decision", {})

        mock_get_llm.assert_called_once()
        
        self.assertEqual(dec.get("action"), "BUY")
        self.assertEqual(dec.get("sl_distance"), 20.0)
        self.assertEqual(dec.get("tp_distance"), 50.0)

    @patch("src.agents.llm_decisionale.get_llm")
    def test_risk_reward_less_than_2_overrides_to_hold(self, mock_get_llm):
        """3. Post-LLM Risk/Reward check overrides action to HOLD and updates reasoning if tp_distance / sl_distance < 2.0."""
        mock_decision = TradingDecision(
            action="BUY",
            reasoning="Setup is valid.",
            sl_atr_multiplier=2000.0,
            tp_atr_multiplier=3990.0  # R:R = 39.9 / 20 = 1.995 (< 2.0)
        )
        self._setup_mock_llm(mock_get_llm, mock_decision)

        state = self.state_template.copy()
        res = node_llm_decisionale(state)
        dec = res.get("llm_decision", {})

        self.assertEqual(dec.get("action"), "HOLD")
        self.assertIn("Rapporto R:R", dec.get("reasoning", ""))
        self.assertEqual(dec.get("size"), 0.0)

    @patch("src.agents.llm_decisionale.get_llm")
    def test_sl_distance_zero(self, mock_get_llm):
        """Boundary Check: sl_distance = 0."""
        mock_decision = TradingDecision(
            action="BUY",
            reasoning="Setup is valid.",
            sl_atr_multiplier=0.0,
            tp_atr_multiplier=5000.0
        )
        self._setup_mock_llm(mock_get_llm, mock_decision)

        state = self.state_template.copy()
        res = node_llm_decisionale(state)
        dec = res.get("llm_decision", {})

        self.assertEqual(dec.get("action"), "HOLD")
        self.assertIn("sl_distance <= 0.0", dec.get("reasoning", ""))
        self.assertEqual(dec.get("size"), 0.0)

    @patch("src.agents.llm_decisionale.get_llm")
    def test_sl_distance_negative(self, mock_get_llm):
        """Boundary Check: sl_distance < 0."""
        mock_decision = TradingDecision(
            action="BUY",
            reasoning="Setup is valid.",
            sl_atr_multiplier=-1000.0,
            tp_atr_multiplier=5000.0
        )
        self._setup_mock_llm(mock_get_llm, mock_decision)

        state = self.state_template.copy()
        res = node_llm_decisionale(state)
        dec = res.get("llm_decision", {})

        self.assertEqual(dec.get("action"), "HOLD")
        self.assertIn("sl_distance <= 0.0", dec.get("reasoning", ""))
        self.assertEqual(dec.get("size"), 0.0)

    @patch("src.agents.llm_decisionale.get_llm")
    def test_tp_distance_negative(self, mock_get_llm):
        """Boundary Check: tp_distance < 0 (R:R will be negative and thus < 2.0)."""
        mock_decision = TradingDecision(
            action="BUY",
            reasoning="Setup is valid.",
            sl_atr_multiplier=2000.0,
            tp_atr_multiplier=-4000.0
        )
        self._setup_mock_llm(mock_get_llm, mock_decision)

        state = self.state_template.copy()
        res = node_llm_decisionale(state)
        dec = res.get("llm_decision", {})

        self.assertEqual(dec.get("action"), "HOLD")
        self.assertIn("Rapporto R:R", dec.get("reasoning", ""))
        self.assertEqual(dec.get("size"), 0.0)

    @patch("src.agents.llm_decisionale.get_llm")
    def test_extreme_small_sl_distance(self, mock_get_llm):
        """Boundary Check: sl_distance is extremely small positive."""
        mock_decision = TradingDecision(
            action="BUY",
            reasoning="Setup is valid.",
            sl_atr_multiplier=1e-8,
            tp_atr_multiplier=5000.0
        )
        self._setup_mock_llm(mock_get_llm, mock_decision)

        state = self.state_template.copy()
        res = node_llm_decisionale(state)
        dec = res.get("llm_decision", {})

        # Should override to HOLD since pricing diff is too small and R:R falls below 2.0 or throws ValueError
        self.assertEqual(dec.get("action"), "HOLD")
        self.assertIn("Rapporto R:R", dec.get("reasoning", ""))
        self.assertEqual(dec.get("size"), 0.0)

    @patch("src.agents.llm_decisionale.get_llm")
    def test_extreme_large_distances(self, mock_get_llm):
        """Boundary Check: sl_distance and tp_distance are extremely large."""
        mock_decision = TradingDecision(
            action="BUY",
            reasoning="Setup is valid.",
            sl_atr_multiplier=1e8,
            tp_atr_multiplier=3e8
        )
        self._setup_mock_llm(mock_get_llm, mock_decision)

        state = self.state_template.copy()
        res = node_llm_decisionale(state)
        dec = res.get("llm_decision", {})

        # With extremely large SL, size should round down to 0.0
        self.assertEqual(dec.get("action"), "BUY")
        self.assertEqual(dec.get("size"), 0.0)
        self.assertTrue(dec.get("sl") < dec.get("tp"))

if __name__ == "__main__":
    unittest.main()
