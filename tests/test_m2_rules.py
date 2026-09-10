import unittest
from unittest.mock import patch, MagicMock

from src.agents.agente_interne import node_agente_interne
from src.agents.agente_esterne import node_agente_esterne
from src.agents.llm_decisionale import node_llm_decisionale


class TestMilestone2Rules(unittest.TestCase):

    def setUp(self):
        self.env_patcher = patch.dict("os.environ", {
            "MAX_OPEN_POSITIONS": "3",
            "MAX_DAILY_DRAWDOWN_PCT": "5.0",
            "MAX_CONSECUTIVE_LOSSES": "4"
        })
        self.env_patcher.start()

    def tearDown(self):
        self.env_patcher.stop()

    def test_internal_agent_blocking_positions(self):
        # Having 2 open positions should NOT block under the new limit of 3
        state = {
            "account_state": {
                "balance": 10000.0,
                "consecutive_losses_today": 0,
                "daily_drawdown_pct": 1.0,
                "overall_drawdown_pct": 5.0,
                "open_positions": [{"id": 1}, {"id": 2}]
            }
        }
        res = node_agente_interne(state)
        self.assertFalse(res["internal_analysis"]["is_blocked"])

        # Having 3 open positions SHOULD block
        state_blocked = {
            "account_state": {
                "balance": 10000.0,
                "consecutive_losses_today": 0,
                "daily_drawdown_pct": 1.0,
                "overall_drawdown_pct": 5.0,
                "open_positions": [{"id": 1}, {"id": 2}, {"id": 3}]
            }
        }
        res_blocked = node_agente_interne(state_blocked)
        self.assertTrue(res_blocked["internal_analysis"]["is_blocked"])
        self.assertIn("posizioni", res_blocked["internal_analysis"]["reason"])

    def test_internal_agent_drawdown_limits(self):
        # Block if daily DD >= 5%
        state = {
            "account_state": {
                "balance": 10000.0,
                "consecutive_losses_today": 0,
                "daily_drawdown_pct": 5.0,
                "overall_drawdown_pct": 5.0,
                "open_positions": []
            }
        }
        res = node_agente_interne(state)
        self.assertTrue(res["internal_analysis"]["is_blocked"])

        # Block if overall DD >= 30%
        state = {
            "account_state": {
                "balance": 10000.0,
                "consecutive_losses_today": 0,
                "daily_drawdown_pct": 1.0,
                "overall_drawdown_pct": 30.0,
                "open_positions": []
            }
        }
        res = node_agente_interne(state)
        self.assertTrue(res["internal_analysis"]["is_blocked"])

        # Warning and no block if overall DD >= 15% but < 30%
        state = {
            "account_state": {
                "balance": 10000.0,
                "consecutive_losses_today": 0,
                "daily_drawdown_pct": 1.0,
                "overall_drawdown_pct": 16.0,
                "open_positions": []
            }
        }
        res = node_agente_interne(state)
        self.assertFalse(res["internal_analysis"]["is_blocked"])
        self.assertTrue(res["internal_analysis"]["overall_drawdown_warning"])

    def test_external_agent_vix_limits(self):
        # VIX >= 30: block all trading
        state = {
            "external_data": {
                "vix": 30.5,
                "high_impact_news_soon": False
            },
            "current_symbol": "EUR/USD"
        }
        res = node_agente_esterne(state)
        self.assertTrue(res["external_analysis"]["is_blocked"])

        # VIX 25-30 on S&P 500: do not block but set multiplier = 0.5
        state = {
            "external_data": {
                "vix": 26.0,
                "high_impact_news_soon": False
            },
            "current_symbol": "SP500"
        }
        res = node_agente_esterne(state)
        self.assertFalse(res["external_analysis"]["is_blocked"])
        self.assertEqual(res["external_analysis"]["vix_size_multiplier"], 0.5)
        self.assertTrue(res["external_analysis"]["reduce_size"])

        # VIX 25-30 on EUR/USD: do not block, multiplier = 1.0
        state = {
            "external_data": {
                "vix": 26.0,
                "high_impact_news_soon": False
            },
            "current_symbol": "EUR/USD"
        }
        res = node_agente_esterne(state)
        self.assertFalse(res["external_analysis"]["is_blocked"])
        self.assertEqual(res["external_analysis"]["vix_size_multiplier"], 1.0)
        self.assertFalse(res["external_analysis"]["reduce_size"])

    @patch("src.agents.llm_decisionale.get_llm")
    def test_llm_decision_calculations(self, mock_get_llm):
        from src.agents.llm_decisionale import TradingDecision

        # Mocking chain.invoke
        mock_chain = MagicMock()
        mock_decision = TradingDecision(
            action="BUY",
            reasoning="Market structure looks bullish.",
            sl_atr_multiplier=1.0,
            tp_atr_multiplier=2.5
        )
        mock_chain.invoke.return_value = mock_decision
        mock_chain.return_value = mock_decision

        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value = mock_chain
        mock_get_llm.return_value = mock_llm

        # 1. Normal risk (1.5%), EUR/USD (Forex), entry Ask = 1.0800
        state = {
            "current_symbol": "EUR/USD",
            "market_data": {
                "price_bid": 1.0798,
                "price_ask": 1.0800,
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
            }
        }
        res = node_llm_decisionale(state)
        dec = res["llm_decision"]
        self.assertEqual(dec["action"], "BUY")
        self.assertEqual(dec["rischio_eur"], 150.0)  # 1.5% of 10000
        # size = 150 / (20 * 9.0) = 0.8333 -> round(0.83)
        self.assertEqual(dec["size"], 0.83)
        # sl = 1.0800 - 20 * 0.0001 = 1.0780
        self.assertEqual(dec["sl"], 1.0780)
        # tp = 1.0800 + 50 * 0.0001 = 1.0850
        self.assertEqual(dec["tp"], 1.0850)

        # 2. Risk scale down (1.0%) due to drawdown warning, and VIX multiplier
        state["internal_analysis"]["overall_drawdown_warning"] = True
        state["external_analysis"]["vix_size_multiplier"] = 0.5
        res = node_llm_decisionale(state)
        dec = res["llm_decision"]
        self.assertEqual(dec["rischio_eur"], 100.0)  # 1.0% of 10000
        # size = 100 / (20 * 9.0) = 0.5555 -> 0.56 * 0.5 = 0.28
        self.assertEqual(dec["size"], 0.28)

        # 3. R:R check fail override to HOLD
        # Change tp to be very close so R:R = 10 / 20 = 0.5 < 2.0
        mock_decision.tp_atr_multiplier = 0.5
        res = node_llm_decisionale(state)
        dec = res["llm_decision"]
        self.assertEqual(dec["action"], "HOLD")
        self.assertIn("Rapporto R:R", dec["reasoning"])
        self.assertEqual(dec["size"], 0.0)

    @patch("src.agents.llm_decisionale.get_llm")
    def test_llm_decision_dynamic_pip_size_detection(self, mock_get_llm):
        from src.agents.llm_decisionale import TradingDecision

        # Mocking chain.invoke
        mock_chain = MagicMock()
        mock_decision = TradingDecision(
            action="BUY",
            reasoning="Market structure looks bullish.",
            sl_atr_multiplier=1.0,
            tp_atr_multiplier=2.5
        )
        mock_chain.invoke.return_value = mock_decision
        mock_chain.return_value = mock_decision

        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value = mock_chain
        mock_get_llm.return_value = mock_llm

        # Helper state generator
        def get_test_state(symbol, ask, bid):
            return {
                "current_symbol": symbol,
                "market_data": {
                    "price_bid": bid,
                    "price_ask": ask,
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
                }
            }

        # Case A: JPY pair with price <= 1000.0 (non-point, pip_size=0.01)
        # Entry = 150.0, SL dist = 20, TP dist = 50
        # sl = 150 - 20*0.01 = 149.80, tp = 150 + 50*0.01 = 150.50
        state = get_test_state("USD/JPY", 150.00, 149.98)
        res = node_llm_decisionale(state)
        self.assertEqual(res["llm_decision"]["sl"], 149.80)
        self.assertEqual(res["llm_decision"]["tp"], 150.50)

        # Case B: JPY pair with price > 1000.0 (point-based, pip_size=1.0)
        # Entry = 1050.0, SL dist = 20, TP dist = 50
        # sl = 1050 - 20*1 = 1030.0, tp = 1050 + 50*1 = 1100.0
        state = get_test_state("NK225.JPY", 1050.0, 1049.8)
        res = node_llm_decisionale(state)
        self.assertEqual(res["llm_decision"]["sl"], 1030.0)
        self.assertEqual(res["llm_decision"]["tp"], 1100.0)

        # Case C: Non-JPY pair with price <= 10.0 (pip_size=0.0001)
        # Entry = 1.0800, SL dist = 20, TP dist = 50
        # sl = 1.08 - 20*0.0001 = 1.078, tp = 1.08 + 50*0.0001 = 1.085
        state = get_test_state("EUR/USD", 1.0800, 1.0798)
        res = node_llm_decisionale(state)
        self.assertEqual(res["llm_decision"]["sl"], 1.0780)
        self.assertEqual(res["llm_decision"]["tp"], 1.0850)

        # Case D: Non-JPY pair with price > 10.0 (point-based, pip_size=1.0)
        # Entry = 2300.0, SL dist = 20, TP dist = 50
        # sl = 2300 - 20*1 = 2280.0, tp = 2300 + 50*1 = 2350.0
        state = get_test_state("GOLD", 2300.0, 2299.0)
        res = node_llm_decisionale(state)
        self.assertEqual(res["llm_decision"]["sl"], 2280.0)
        self.assertEqual(res["llm_decision"]["tp"], 2350.0)

    @patch("src.agents.llm_decisionale.get_llm")
    def test_llm_decision_rate_limit_exception_handling(self, mock_get_llm):
        # Mocking chain.invoke to raise a rate limit error
        mock_chain = MagicMock()

        # Define custom exception for ResourceExhausted or HTTP 429
        class ResourceExhaustedException(Exception):
            pass

        mock_chain.side_effect = ResourceExhaustedException(
            "Rate limit 429: ResourceExhausted quota exceeded"
        )

        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value = mock_chain
        mock_get_llm.return_value = mock_llm

        state = {
            "current_symbol": "EUR/USD",
            "market_data": {
                "price_bid": 1.0798,
                "price_ask": 1.0800,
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
            }
        }

        # Invoke node and verify it returns a HOLD decision and does not crash
        res = node_llm_decisionale(state)
        dec = res["llm_decision"]
        self.assertEqual(dec["action"], "HOLD")
        self.assertIn("LLM rate limit was hit", dec["reasoning"])
        self.assertEqual(dec["rischio_eur"], 0.0)
        self.assertEqual(dec["size"], 0.0)

    @patch("src.agents.llm_decisionale.get_llm")
    def test_llm_decision_general_exception_handling(self, mock_get_llm):
        # Mocking chain.invoke to raise a general error
        mock_chain = MagicMock()
        mock_chain.side_effect = ValueError("Some internal LLM parsing error")

        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value = mock_chain
        mock_get_llm.return_value = mock_llm

        state = {
            "current_symbol": "EUR/USD",
            "market_data": {
                "price_bid": 1.0798,
                "price_ask": 1.0800,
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
            }
        }

        # Invoke node and verify it returns a HOLD decision and does not crash
        res = node_llm_decisionale(state)
        dec = res["llm_decision"]
        self.assertEqual(dec["action"], "HOLD")
        self.assertIn("Errore nell'invocazione del LLM", dec["reasoning"])
        self.assertEqual(dec["rischio_eur"], 0.0)
        self.assertEqual(dec["size"], 0.0)

    @patch("src.agents.llm_decisionale.get_llm")
    def test_llm_decision_dynamic_sl_tp_forex_vs_indices(self, mock_get_llm):
        from src.agents.llm_decisionale import TradingDecision

        # 1. Test Forex (EUR/USD)
        mock_chain_forex = MagicMock()
        mock_decision_forex = TradingDecision(
            action="BUY",
            reasoning="Forex dynamic test",
            sl_atr_multiplier=1.25,
            tp_atr_multiplier=3.0
        )
        mock_chain_forex.invoke.return_value = mock_decision_forex
        mock_chain_forex.return_value = mock_decision_forex

        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value = mock_chain_forex
        mock_get_llm.return_value = mock_llm

        state_forex = {
            "current_symbol": "EUR/USD",
            "market_data": {
                "price_bid": 1.0800,
                "price_ask": 1.0800,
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
                "setup_h4": "PULLBACK"
            },
            "account_state": {
                "balance": 10000.0
            },
            "external_data": {
                "vix": 14.5
            }
        }

        res_forex = node_llm_decisionale(state_forex)
        dec_forex = res_forex["llm_decision"]
        self.assertEqual(dec_forex["action"], "BUY")
        self.assertEqual(dec_forex["sl"], 1.0775)
        self.assertEqual(dec_forex["tp"], 1.0860)

        # 2. Test Index (SP500)
        mock_chain_index = MagicMock()
        mock_decision_index = TradingDecision(
            action="BUY",
            reasoning="Index dynamic test",
            sl_atr_multiplier=2.5,
            tp_atr_multiplier=6.0
        )
        mock_chain_index.invoke.return_value = mock_decision_index
        mock_chain_index.return_value = mock_decision_index
        mock_llm.with_structured_output.return_value = mock_chain_index

        state_index = {
            "current_symbol": "SP500",
            "market_data": {
                "price_bid": 5000.0,
                "price_ask": 5000.0,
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
                "setup_h4": "PULLBACK"
            },
            "account_state": {
                "balance": 10000.0
            },
            "external_data": {
                "vix": 16.0
            }
        }

        res_index = node_llm_decisionale(state_index)
        dec_index = res_index["llm_decision"]
        self.assertEqual(dec_index["action"], "BUY")
        self.assertEqual(dec_index["sl"], 4950.0)
        self.assertEqual(dec_index["tp"], 5120.0)

    def test_internal_agent_prevents_multiple_trades_same_asset(self):
        # Case 1: Open position on "EUR/USD", state current_symbol is "EUR/USD" -> should block
        state = {
            "current_symbol": "EUR/USD",
            "account_state": {
                "balance": 10000.0,
                "consecutive_losses_today": 0,
                "daily_drawdown_pct": 1.0,
                "overall_drawdown_pct": 5.0,
                "open_positions": [{"symbol": "EUR/USD"}]
            }
        }
        res = node_agente_interne(state)
        self.assertTrue(res["internal_analysis"]["is_blocked"])
        self.assertIn("Posizione già aperta per l'asset", res["internal_analysis"]["reason"])

        # Case 2: Open position on "EUR/USD", state current_symbol is "EURUSD" -> should block (normalization check)
        state_norm = {
            "current_symbol": "EURUSD",
            "account_state": {
                "balance": 10000.0,
                "consecutive_losses_today": 0,
                "daily_drawdown_pct": 1.0,
                "overall_drawdown_pct": 5.0,
                "open_positions": [{"symbol": "EUR/USD"}]
            }
        }
        res_norm = node_agente_interne(state_norm)
        self.assertTrue(res_norm["internal_analysis"]["is_blocked"])

        # Case 3: Open position on "EUR/USD", state current_symbol is "GBP/USD" -> should NOT block
        state_diff = {
            "current_symbol": "GBP/USD",
            "account_state": {
                "balance": 10000.0,
                "consecutive_losses_today": 0,
                "daily_drawdown_pct": 1.0,
                "overall_drawdown_pct": 5.0,
                "open_positions": [{"symbol": "EUR/USD"}]
            }
        }
        res_diff = node_agente_interne(state_diff)
        self.assertFalse(res_diff["internal_analysis"]["is_blocked"])

    def test_internal_agent_daily_cutoff_time(self):
        # Case 1: Before cutoff (20:59:59) -> should NOT block
        state_before = {
            "current_date": "2026-06-19 20:59:59",
            "account_state": {
                "balance": 10000.0,
                "consecutive_losses_today": 0,
                "daily_drawdown_pct": 0.0,
                "overall_drawdown_pct": 0.0,
                "open_positions": []
            }
        }
        res_before = node_agente_interne(state_before)
        self.assertFalse(res_before["internal_analysis"]["is_blocked"])

        # Case 2: At cutoff (21:00:00) -> should block
        state_at = {
            "current_date": "2026-06-19 21:00:00",
            "account_state": {
                "balance": 10000.0,
                "consecutive_losses_today": 0,
                "daily_drawdown_pct": 0.0,
                "overall_drawdown_pct": 0.0,
                "open_positions": []
            }
        }
        res_at = node_agente_interne(state_at)
        self.assertTrue(res_at["internal_analysis"]["is_blocked"])
        self.assertIn("Regola Temporale Violata", res_at["internal_analysis"]["reason"])

        # Case 3: After cutoff (22:30:00) -> should block
        state_after = {
            "current_date": "2026-06-19 22:30:00",
            "account_state": {
                "balance": 10000.0,
                "consecutive_losses_today": 0,
                "daily_drawdown_pct": 0.0,
                "overall_drawdown_pct": 0.0,
                "open_positions": []
            }
        }
        res_after = node_agente_interne(state_after)
        self.assertTrue(res_after["internal_analysis"]["is_blocked"])

    @patch("src.agents.agente_interne.datetime")
    def test_internal_agent_daily_cutoff_time_with_system_mock(self, mock_datetime):
        from datetime import datetime as real_datetime
        mock_datetime.now.return_value = real_datetime(2026, 6, 19, 21, 15, 0)

        state = {
            "account_state": {
                "balance": 10000.0,
                "consecutive_losses_today": 0,
                "daily_drawdown_pct": 0.0,
                "overall_drawdown_pct": 0.0,
                "open_positions": []
            }
        }
        res = node_agente_interne(state)
        self.assertTrue(res["internal_analysis"]["is_blocked"])
        self.assertIn("Regola Temporale Violata", res["internal_analysis"]["reason"])

    @patch("src.agents.llm_decisionale.get_llm")
    def test_continuous_scanning_at_position_limit(self, mock_get_llm):
        # Create state with 3 positions -> blocks internal agent
        state = {
            "current_symbol": "EUR/USD",
            "market_data": {
                "price_bid": 1.0800,
                "price_ask": 1.0800,
            },
            "internal_analysis": {
                "is_blocked": True,
                "overall_drawdown_warning": False,
                "reason": "Regola Operativa Violata: 3 posizioni aperte attive."
            },
            "external_analysis": {
                "is_blocked": False,
                "vix_size_multiplier": 1.0,
                "reason": "OK"
            },
            "trend_analysis": {
                "is_valid": True,
                "trend_d1": "BULLISH",
                "setup_h4": "PULLBACK"
            },
            "account_state": {
                "balance": 10000.0,
                "open_positions": [{"id": 1}, {"id": 2}, {"id": 3}]
            }
        }

        # Invoke node_llm_decisionale
        res = node_llm_decisionale(state)
        dec = res["llm_decision"]

        # Assert action is HOLD and reasons mention blocks
        self.assertEqual(dec["action"], "HOLD")
        self.assertIn("Bloccato dalle regole periferiche", dec["reasoning"])
        self.assertIn("3 posizioni", dec["reasoning"])

        # Assert get_llm was NEVER called
        mock_get_llm.assert_not_called()

    @patch("src.agents.llm_decisionale.get_llm")
    def test_llm_decision_fast_return_elettrico_hold(self, mock_get_llm):
        # When trend setup is not valid, we expect HOLD immediately without calling LLM
        state = {
            "current_symbol": "EUR/USD",
            "market_data": {
                "price_bid": 1.0800,
                "price_ask": 1.0800,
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
                "is_valid": False,
                "trend_d1": "BULLISH",
                "setup_h4": "PULLBACK"
            },
            "account_state": {
                "balance": 10000.0
            }
        }
        res = node_llm_decisionale(state)
        dec = res["llm_decision"]
        self.assertEqual(dec["action"], "HOLD")
        self.assertIn("Fast-Return Elettrico", dec["reasoning"])
        mock_get_llm.assert_not_called()

    @patch("src.agents.llm_decisionale.get_llm")
    def test_llm_decision_post_llm_risk_reward_ratio_override_to_hold(self, mock_get_llm):
        from src.agents.llm_decisionale import TradingDecision
        # LLM returns BUY but with R:R of 1.5 (< 2.0)
        mock_chain = MagicMock()
        mock_decision = TradingDecision(
            action="BUY",
            reasoning="Valid setup structure.",
            suggested_sl_distance=20.0,
            suggested_tp_distance=30.0  # R:R = 1.5
        )
        mock_chain.invoke.return_value = mock_decision
        mock_chain.return_value = mock_decision
        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value = mock_chain
        mock_get_llm.return_value = mock_llm

        state = {
            "current_symbol": "EUR/USD",
            "market_data": {
                "price_bid": 1.0800,
                "price_ask": 1.0800,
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
                "setup_h4": "PULLBACK"
            },
            "account_state": {
                "balance": 10000.0
            }
        }
        res = node_llm_decisionale(state)
        dec = res["llm_decision"]
        self.assertEqual(dec["action"], "HOLD")
        self.assertIn("Rapporto R:R", dec["reasoning"])
        self.assertEqual(dec["rischio_eur"], 0.0)
        self.assertEqual(dec["size"], 0.0)


if __name__ == "__main__":
    unittest.main()
