from src.storage.db import DatabaseManager


def test_sqlite_bot_control_and_market_cache(tmp_path):
    db_file = tmp_path / "agent.db"
    db = DatabaseManager(db_path=str(db_file), initial_balance=10000.0)

    ctrl = db.get_bot_control()
    assert ctrl["status"] == "STOPPED"
    assert ctrl["h24"] is False

    updated = db.update_bot_control(status="RUNNING", h24=True, start_time="08:00")
    assert updated["status"] == "RUNNING"
    assert updated["h24"] is True
    assert updated["start_time"] == "08:00"

    # Empty cache starts stale
    stale_cache = db.get_market_cache(max_age_seconds=1800)
    assert stale_cache["is_stale"] is True

    db.save_market_cache(
        vix=18.4,
        high_impact_news_soon=False,
        headlines=[{"title": "FED holds rates steady", "source": "Test", "impact": "HIGH"}],
        indicators={"EUR/USD": {"d1_ema50": 1.08, "h4_structure": "PULLBACK_PINBAR_BULL"}},
    )
    fresh = db.get_market_cache(max_age_seconds=1800)
    assert fresh["is_stale"] is False
    assert fresh["vix"] == 18.4
    assert len(fresh["headlines"]) == 1
    assert "EUR/USD" in fresh["indicators"]


def test_sqlite_trades_risk_metrics_and_csv_export(tmp_path):
    db = DatabaseManager(db_path=str(tmp_path / "trades.db"), initial_balance=10000.0)

    db.record_trade_open(
        {
            "ticket_id": "T1",
            "opened_at": "2026-11-30 09:00:00",
            "symbol": "EUR/USD",
            "direction": "BUY",
            "strategy": "PULLBACK_PINBAR_BULL",
            "risk_eur": 150.0,
            "size": 0.25,
            "entry_price": 1.0850,
            "sl": 1.0790,
            "tp": 1.1000,
        }
    )
    db.record_trade_close(
        ticket_id="T1",
        exit_price=1.0790,
        pnl_eur=-150.0,
        closed_at="2026-11-30 11:00:00",
    )

    db.record_trade_open(
        {
            "ticket_id": "T2",
            "opened_at": "2026-11-30 12:00:00",
            "symbol": "GOLD",
            "direction": "BUY",
            "strategy": "STRONG_TREND_BULL",
            "risk_eur": 150.0,
            "size": 0.5,
            "entry_price": 2600.0,
            "sl": 2570.0,
            "tp": 2660.0,
        }
    )
    db.record_trade_close(
        ticket_id="T2",
        exit_price=2570.0,
        pnl_eur=-150.0,
        closed_at="2026-11-30 14:00:00",
    )

    metrics = db.get_risk_metrics(current_balance=9700.0, reference_date="2026-11-30", peak_balance=10000.0)
    assert metrics["consecutive_losses_today"] == 2
    assert metrics["daily_drawdown_pct"] > 3.0
    assert metrics["overall_drawdown_pct"] == 3.0

    csv_out = tmp_path / "journal.csv"
    db.export_trades_to_csv(str(csv_out))
    content = csv_out.read_text(encoding="utf-8")
    assert "EUR/USD" in content
    assert "-150.0" in content
    assert "-1.0" in content
