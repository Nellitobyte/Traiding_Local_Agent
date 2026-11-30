import os
import sys
from datetime import datetime, timezone
from typing import Any, Dict, Optional

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import get_app_config, load_project_env  # noqa: E402
from src.graph import TradingState, create_graph  # noqa: E402
from src.interfaces.broker_interface import BrokerInterface, PaperBroker  # noqa: E402
from src.storage.db import DatabaseManager  # noqa: E402


def run_simulation(
    initial_state: TradingState,
    *,
    broker: Optional[BrokerInterface] = None,
    db: Optional[DatabaseManager] = None,
    graph_app: Any = None,
) -> Dict[str, Any]:
    """
    Execute a single evaluation cycle across the conditional LangGraph DAG
    using PaperBroker (or configured REST broker) and SQLite storage.
    """
    cfg = get_app_config()
    active_db = db or DatabaseManager(initial_balance=cfg.initial_paper_balance)

    if broker is None:
        if cfg.broker_mode == "rest" and cfg.broker_base_url:
            from src.interfaces.live_broker import LiveBrokerClient

            active_broker: BrokerInterface = LiveBrokerClient()
        else:
            paper = PaperBroker(initial_balance=cfg.initial_paper_balance)
            mkt = initial_state.get("market_data") or {}
            bid = float(mkt.get("price_bid", 0.0))
            ask = float(mkt.get("price_ask", 0.0))
            if bid > 0:
                paper.set_market_price(
                    initial_state.get("current_symbol", "S&P 500"),
                    bid=bid,
                    ask=ask if ask > 0 else None,
                )
            active_broker = paper
    else:
        active_broker = broker

    app = graph_app or create_graph()
    run_cfg = {"configurable": {"broker": active_broker, "db": active_db}}
    result = app.invoke(initial_state, config=run_cfg)

    print(
        f"\n--- Simulazione {initial_state.get('current_date')} | "
        f"{initial_state.get('current_symbol')} ---"
    )
    print(f"Blocchi Interni:  {(result.get('internal_analysis') or {}).get('reason', 'N/A')}")
    print(f"Blocchi Esterni:  {(result.get('external_analysis') or {}).get('reason', 'N/A')}")
    print(f"Analisi Trend:    {(result.get('trend_analysis') or {}).get('summary', 'Skipped')}")
    llm_dec = result.get("llm_decision") or {}
    print(f"Decisione:        {llm_dec.get('action', 'HOLD')} | {llm_dec.get('reasoning', '-')}")
    print(f"Journal:          {result.get('journal_entry', 'Nessuna registrazione')}")
    print("-" * 72)

    return result


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    load_project_env()

    sample_state: TradingState = {
        "current_date": datetime.now(timezone.utc).strftime("%Y-%m-%d 10:30:00"),
        "current_symbol": "EUR/USD",
        "h24_mode": True,
        "market_data": {
            "price_bid": 1.08490,
            "price_ask": 1.08502,
            "d1_ema50": 1.07800,
            "ema50_distance_pct": 0.65,
            "h4_ema20": 1.08350,
            "adx_14": 28.4,
            "rsi_14": 54.2,
            "h4_structure": "PULLBACK_PINBAR_BULL",
            "atr": 0.0062,
            "atr_pips": 62.0,
        },
        "external_data": {
            "vix": 15.2,
            "high_impact_news_soon": False,
            "headlines": [
                {
                    "title": "ECB officials signal data-dependent steady policy path",
                    "source": "DemoFeed",
                    "published_at": "2026-11-30 09:00 UTC",
                    "impact": "MEDIUM",
                }
            ],
        },
        "account_state": {
            "balance": 10000.0,
            "open_positions": [],
            "consecutive_losses_today": 0,
            "daily_drawdown_pct": 0.0,
            "overall_drawdown_pct": 0.0,
        },
    }
    demo_db = DatabaseManager(db_path=":memory:")
    run_simulation(sample_state, db=demo_db)
