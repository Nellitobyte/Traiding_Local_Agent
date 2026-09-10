import os
import csv
import sys

# Aggiungi root al PYTHONPATH
sys.path.append(
    os.path.dirname(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    )
)

from src.config import load_project_env  # noqa: E402
from src.main import run_simulation  # noqa: E402


def start_backtest(csv_path: str):
    """Legge un CSV storico riga per riga e alimenta il LangGraph."""
    print(f"Avvio Backtest usando il file: {csv_path}")

    if not os.path.exists(csv_path):
        print(f"Errore: File {csv_path} non trovato.")
        return

    # Stato mock iniziale dell'account
    # (in un backtest reale verrebbe aggiornato riga per riga)
    account_state = {
        "balance": 10000.0,
        "consecutive_losses_today": 0,
        "daily_drawdown_pct": 0.0
    }

    with open(csv_path, mode="r", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        for row in reader:
            # Parsing dei dati dalla riga del CSV
            state = {
                "current_date": row.get("Date", "UNKNOWN"),
                "current_symbol": row.get("Symbol", "EUR/USD"),
                "market_data": {
                    "price_bid": float(row.get("Bid", 0.0)),
                    "price_ask": float(row.get("Ask", 0.0)),
                    "d1_ema50": float(row.get("EMA50_D1", 0.0)),
                    "h4_structure": row.get("H4_Structure", "NONE")
                },
                "external_data": {
                    "vix": float(row.get("VIX", 15.0)),
                    "high_impact_news_soon": (
                        row.get("News", "False") == "True"
                    )
                },
                # Passato per riferimento e aggiornato se necessario
                "account_state": account_state
            }

            # Esecuzione per questa "giornata" o tick
            run_simulation(state)


if __name__ == "__main__":
    load_project_env()
    os.environ["TRADING_JOURNAL_PATH"] = "data/backtest_journal.csv"

    project_root = os.path.dirname(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    )
    csv_file = os.path.join(project_root, "data", "mock_history.csv")
    start_backtest(csv_file)
