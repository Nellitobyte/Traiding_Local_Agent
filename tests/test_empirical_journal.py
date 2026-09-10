import os
import csv
import unittest
from unittest.mock import patch, MagicMock
from src.graph import create_graph
from src.agents.llm_decisionale import TradingDecision


class TestEmpiricalJournal(unittest.TestCase):

    def setUp(self):
        self.journal_path = os.path.abspath(
            os.path.join(
                os.path.dirname(__file__),
                "..",
                "data",
                "test_temp_journal.csv"
            )
        )
        if os.path.exists(self.journal_path):
            os.remove(self.journal_path)
        os.environ["TRADING_JOURNAL_PATH"] = self.journal_path

    def tearDown(self):
        if os.path.exists(self.journal_path):
            os.remove(self.journal_path)
        if "TRADING_JOURNAL_PATH" in os.environ:
            del os.environ["TRADING_JOURNAL_PATH"]

    @patch("src.agents.llm_decisionale.get_llm")
    def test_journal_writing_on_buy(self, mock_get_llm):
        # Mocking chain/LLM
        mock_chain = MagicMock()
        mock_decision = TradingDecision(
            action="BUY",
            reasoning="Integration test BUY decision",
            sl_atr_multiplier=1.0,
            tp_atr_multiplier=2.5
        )
        mock_chain.invoke.return_value = mock_decision
        mock_chain.return_value = mock_decision
        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value = mock_chain
        mock_get_llm.return_value = mock_llm

        state = {
            "current_date": "2026-06-15",
            "current_symbol": "EUR/USD",
            "market_data": {
                "price_bid": 1.0800,
                "price_ask": 1.0802,
                "d1_ema50": 1.0700,
                "h4_structure": "PULLBACK_PINBAR_BULL"
            },
            "external_data": {
                "vix": 14.5,
                "high_impact_news_soon": False
            },
            "account_state": {
                "balance": 10000.0,
                "consecutive_losses_today": 0,
                "daily_drawdown_pct": 0.0,
                "overall_drawdown_pct": 0.0,
                "open_positions": []
            }
        }

        app = create_graph()
        result = app.invoke(state)

        # Confirm results
        self.assertEqual(result["llm_decision"]["action"], "BUY")
        self.assertIn(
            "Operazione BUY su EUR/USD registrata nel Journal.",
            result["journal_entry"]
        )

        # Check file
        self.assertTrue(os.path.exists(self.journal_path))
        with open(self.journal_path, "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            rows = list(reader)

        # Expected 2 rows: 1 header, 1 trade row
        self.assertEqual(len(rows), 2)
        headers = rows[0]
        trade_row = rows[1]

        # Verify correct 14 headers
        expected_headers = [
            "ID", "Data_Ora", "Asset", "Dir.", "Strategia", "Rischio_EUR",
            "Size", "StopLoss", "TakeProfit", "Esito_EUR", "Esito_R",
            "Stato_Emotivo", "Motivazione_LLM", "Note_Errori"
        ]
        self.assertEqual(headers, expected_headers)
        self.assertEqual(len(headers), 14)

        # Verify trade row length is 14
        self.assertEqual(len(trade_row), 14)

        # Verify values
        self.assertEqual(trade_row[1], "2026-06-15")  # Data_Ora
        self.assertEqual(trade_row[2], "EUR/USD")     # Asset
        self.assertEqual(trade_row[3], "BUY")         # Dir.
        # Strategia
        self.assertEqual(trade_row[4], "PULLBACK_PINBAR_BULL")
        # Rischio_EUR (1.5% of 10000)
        self.assertEqual(float(trade_row[5]), 150.0)
        self.assertEqual(float(trade_row[6]), 0.83)   # Size
        # StopLoss: 1.0802 - 20 * 0.0001 = 1.0782
        self.assertEqual(float(trade_row[7]), 1.0782)
        # TakeProfit: 1.0802 + 50 * 0.0001 = 1.0852
        self.assertEqual(float(trade_row[8]), 1.0852)
        self.assertEqual(trade_row[9], "")           # Esito_EUR (empty)
        self.assertEqual(trade_row[10], "")          # Esito_R (empty)
        # Stato_Emotivo
        self.assertEqual(
            trade_row[11],
            "Nessun blocco emotivo. Mindset stabile."
        )
        # Motivazione_LLM
        self.assertEqual(
            trade_row[12],
            "Integration test BUY decision"
        )
        self.assertEqual(trade_row[13], "")          # Note_Errori


if __name__ == "__main__":
    unittest.main()
