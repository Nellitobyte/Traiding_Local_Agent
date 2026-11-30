from datetime import datetime, timedelta, timezone

import pandas as pd

from src.backtest.engine import DEFAULT_SAMPLE_CSV, BacktestEngine
from src.interfaces.broker_interface import PaperBroker
from src.tools.technical_analysis import compute_indicators_from_ohlcv


def test_paper_broker_conservative_sl_and_trailing_stop():
    broker = PaperBroker(initial_balance=10000.0)
    broker.set_market_price("GOLD", bid=2600.0, ask=2600.4)
    ticket = broker.execute_trade(
        symbol="GOLD",
        is_long=True,
        size=1.0,
        sl=2580.0,
        tp=2640.0,
        use_trailing_stop=True,
        sl_distance=20.0,
        trailing_step=5.0,
    )
    assert ticket.startswith("PAPER_")

    # Price rallies to 2630 -> SL should ratchet up to 2610 (2630 - 20)
    closed = broker.evaluate_bar("GOLD", high=2630.0, low=2595.0, close=2625.0, timestamp="2026-11-30 12:00:00")
    assert closed == []
    pos = broker.get_open_positions()[0]
    assert pos["sl"] == 2610.0

    # Conservative rule: if bar hits BOTH SL and TP, SL wins
    closed_both = broker.evaluate_bar("GOLD", high=2650.0, low=2605.0, close=2615.0, timestamp="2026-11-30 16:00:00")
    assert len(closed_both) == 1
    assert closed_both[0]["reason"] == "SL_HIT"
    assert closed_both[0]["exit_price"] == 2610.0


def test_closed_bar_indicator_computation_offline():
    now = datetime(2026, 11, 30, 14, 15, tzinfo=timezone.utc)
    d1_idx = pd.date_range(end=now.date(), periods=70, freq="1D", tz="UTC")
    d1_prices = [1.0500 + (i * 0.0005) for i in range(70)]
    d1_df = pd.DataFrame(
        {
            "Open": d1_prices,
            "High": [p + 0.003 for p in d1_prices],
            "Low": [p - 0.003 for p in d1_prices],
            "Close": d1_prices,
            "Volume": [1000] * 70,
        },
        index=d1_idx,
    )

    h1_idx = [now - timedelta(hours=i) for i in range(160, -1, -1)]
    h1_prices = [1.0700 + (i * 0.00015) for i in range(len(h1_idx))]
    h1_df = pd.DataFrame(
        {
            "Open": h1_prices,
            "High": [p + 0.0010 for p in h1_prices],
            "Low": [p - 0.0010 for p in h1_prices],
            "Close": h1_prices,
            "Volume": [500] * len(h1_idx),
        },
        index=pd.DatetimeIndex(h1_idx),
    )

    ind = compute_indicators_from_ohlcv(d1_df, h1_df, "EUR/USD", already_h4=False, now_utc=now)
    assert ind["d1_ema50"] > 0
    assert ind["atr_price"] > 0
    assert ind["adx_14"] > 0
    assert len(ind["recent_candles"]) == 3


def test_backtest_engine_sample_dataset(tmp_path):
    journal_out = tmp_path / "bt_journal.csv"
    engine = BacktestEngine(
        initial_balance=10000.0,
        use_rule_based_llm=True,
        export_journal_path=str(journal_out),
    )
    report = engine.run_csv(DEFAULT_SAMPLE_CSV)
    assert report.total_trades > 0
    assert len(report.equity_curve) == 360
    assert report.max_drawdown_pct >= 0.0
    assert journal_out.exists()
