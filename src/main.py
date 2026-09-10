import os
import sys

# Aggiungi la root al PYTHONPATH in modo da poter importare i moduli 'src'
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import load_project_env, is_mock_broker  # noqa: E402
from src.graph import create_graph, TradingState  # noqa: E402


def run_simulation(initial_state: TradingState):
    """
    Inizializza l'Agente Manager ed esegue il grafo su un singolo tick/giorno.
    """
    print(
        f"\n--- Inizio Simulazione per {initial_state['current_date']} "
        f"su {initial_state['current_symbol']} ---"
    )

    if not is_mock_broker():
        print(
            "[Simulation] USE_MOCK_BROKER is False. "
            "Dynamically loading LiveBrokerClient..."
        )
        from src.interfaces.live_broker import LiveBrokerClient
        try:
            broker = LiveBrokerClient()
            symbol = initial_state.get("current_symbol", "S&P 500")
            balance = broker.get_account_balance()
            prices = broker.get_current_price(symbol)
            positions = broker.get_open_positions()

            print(f"[Simulation] Real Account Balance: {balance}")
            print(
                f"[Simulation] Real Price for {symbol}: "
                f"Bid={prices.get('bid')}, Ask={prices.get('ask')}"
            )
            print(f"[Simulation] Real Open Positions: {positions}")

            if "account_state" not in initial_state:
                initial_state["account_state"] = {}
            initial_state["account_state"]["balance"] = balance
            initial_state["account_state"]["open_positions"] = positions
            initial_state["broker_instance"] = broker

            if "market_data" not in initial_state:
                initial_state["market_data"] = {}
            initial_state["market_data"]["price_bid"] = prices.get("bid", 0.0)
            initial_state["market_data"]["price_ask"] = prices.get("ask", 0.0)
        except Exception as e:
            print(f"[Simulation] Errore nel caricamento dati di LiveBrokerClient: {e}")

    app = create_graph()

    # Esegue il grafo
    result = app.invoke(initial_state)

    # Output Manager (Agente Manager)
    print("\n[Agente Manager] - Risultato dell'iterazione:")
    print(f"Blocchi Interni: {result['internal_analysis']['reason']}")
    print(f"Blocchi Esterne: {result['external_analysis']['reason']}")
    print(f"Analisi Trend:   {result['trend_analysis']['summary']}")
    print(
        f"Decisione LLM:   {result['llm_decision']['action']} - "
        f"{result['llm_decision']['reasoning']}"
    )
    print(f"Agg. Journal:    {result['journal_entry']}")
    print("----------------------------------------------------------------\n")

    return result


if __name__ == "__main__":
    load_project_env()

    # Esempio di stato iniziale (Mock)
    mock_state = {
        "current_date": "2026-06-12",
        "current_symbol": "S&P 500",
        "market_data": {
            "price_bid": 1.0800,
            "price_ask": 1.0802,
            "d1_ema50": 1.0700,  # Prezzo > EMA -> BULLISH
            "h4_structure": "PULLBACK_PINBAR_BULL"
        },
        "external_data": {
            "vix": 14.5,
            "high_impact_news_soon": False
        },
        "account_state": {
            "balance": 10000.0,
            "consecutive_losses_today": 0,
            "daily_drawdown_pct": 0.0
        }
    }

    run_simulation(mock_state)
