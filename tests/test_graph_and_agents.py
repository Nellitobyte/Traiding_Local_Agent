import os

from src.graph import TradingState, create_graph
from src.interfaces.broker_interface import PaperBroker
from src.storage.db import DatabaseManager


def _base_state(**overrides) -> TradingState:
    state: TradingState = {
        "current_date": "2026-11-30 10:30:00",
        "current_symbol": "EUR/USD",
        "h24_mode": False,
        "market_data": {
            "price_bid": 1.0849,
            "price_ask": 1.0850,
            "d1_ema50": 1.0780,
            "ema50_distance_pct": 0.65,
            "h4_ema20": 1.0835,
            "adx_14": 29.0,
            "rsi_14": 55.0,
            "h4_structure": "PULLBACK_PINBAR_BULL",
            "atr": 0.0060,
        },
        "external_data": {
            "vix": 15.0,
            "high_impact_news_soon": False,
            "headlines": [{"title": "ECB steady", "source": "Test", "impact": "MEDIUM"}],
        },
        "account_state": {
            "balance": 10000.0,
            "open_positions": [],
            "consecutive_losses_today": 0,
            "daily_drawdown_pct": 0.0,
            "overall_drawdown_pct": 0.0,
        },
    }
    state.update(overrides)
    return state


def test_graph_short_circuits_on_internal_block(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "rule_based")
    db = DatabaseManager(db_path=":memory:")
    broker = PaperBroker(initial_balance=10000.0, db=db)
    app = create_graph()

    # 21:30 with h24_mode=False must block right after AgenteInterne
    state = _base_state(current_date="2026-11-30 21:30:00", h24_mode=False)
    res = app.invoke(state, config={"configurable": {"broker": broker, "db": db}})
    assert res["internal_analysis"]["is_blocked"] is True
    assert "external_analysis" not in res
    assert "trend_analysis" not in res
    assert "llm_decision" not in res


def test_h24_mode_allows_after_21_and_executes_trade(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "rule_based")
    db = DatabaseManager(db_path=":memory:")
    broker = PaperBroker(initial_balance=10000.0, db=db)
    broker.set_market_price("EUR/USD", bid=1.0849, ask=1.0850)
    app = create_graph()

    state = _base_state(current_date="2026-11-30 22:30:00", h24_mode=True)
    res = app.invoke(state, config={"configurable": {"broker": broker, "db": db}})

    assert res["internal_analysis"]["is_blocked"] is False
    assert res["trend_analysis"]["is_valid"] is True
    assert res["llm_decision"]["action"] == "BUY"
    assert res["execution_result"]["type"] == "OPEN"
    assert len(broker.get_open_positions()) == 1
    assert len(db.get_trades(status="OPEN")) == 1


def test_open_position_protected_even_when_max_positions_and_cutoff_reached(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "rule_based")
    db = DatabaseManager(db_path=":memory:")
    broker = PaperBroker(initial_balance=10000.0, db=db)
    broker.set_market_price("GOLD", bid=2580.0, ask=2580.4)
    ticket = broker.execute_trade("GOLD", is_long=True, size=0.5, sl=0.0, tp=0.0)
    pos = broker.get_open_positions()[0]

    app = create_graph()
    # Even at 22:15 with 5 open positions and VIX=32, active position MUST be routed to Risk Manager
    state = _base_state(
        current_date="2026-11-30 22:15:00",
        current_symbol="GOLD",
        h24_mode=False,
        position_data=pos,
        market_data={
            "price_bid": 2580.0,
            "price_ask": 2580.4,
            "d1_ema50": 2550.0,
            "h4_structure": "NONE",
            "atr": 25.0,
            "rsi_14": 52.0,
        },
        external_data={"vix": 32.0, "high_impact_news_soon": True, "headlines": []},
        account_state={
            "balance": 10000.0,
            "open_positions": [pos] * 5,
            "consecutive_losses_today": 0,
            "daily_drawdown_pct": 0.0,
            "overall_drawdown_pct": 0.0,
        },
    )
    res = app.invoke(state, config={"configurable": {"broker": broker, "db": db}})
    assert res["position_decision"]["action"] == "UPDATE"
    assert res["execution_result"]["type"] == "UPDATE"

    updated_pos = broker.get_open_positions()[0]
    assert updated_pos["ticket_id"] == ticket
    assert updated_pos["sl"] > 0
    assert updated_pos["tp"] > 0
    assert os.environ.get("LLM_PROVIDER") == "rule_based"
