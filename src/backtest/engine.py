import math
import os
import sys
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import pandas as pd

sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from src.config import load_project_env  # noqa: E402
from src.graph import TradingState, create_graph  # noqa: E402
from src.interfaces.broker_interface import PaperBroker  # noqa: E402
from src.models.assets import get_asset_spec, normalize_symbol  # noqa: E402
from src.storage.db import DatabaseManager  # noqa: E402
from src.tools.technical_analysis import compute_indicators_from_ohlcv  # noqa: E402

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_SAMPLE_CSV = os.path.join(PROJECT_ROOT, "data", "sample_history.csv")
DEFAULT_BACKTEST_JOURNAL = os.path.join(PROJECT_ROOT, "data", "backtest_journal.csv")


@dataclass
class BacktestReport:
    initial_balance: float
    final_balance: float
    net_profit_eur: float
    return_pct: float
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate_pct: float
    avg_win_eur: float
    avg_loss_eur: float
    profit_factor: float
    expectancy_eur: float
    expectancy_r: float
    max_drawdown_pct: float
    sharpe_ratio: float
    equity_curve: List[Dict[str, Any]] = field(default_factory=list)
    trades: List[Dict[str, Any]] = field(default_factory=list)


def download_symbol_history(
    symbol: str,
    period: str = "60d",
    cache_dir: Optional[str] = None,
) -> pd.DataFrame:
    """
    Download historical 1h bars from yfinance, resample to closed 4h bars,
    and cache locally under data/historical_data/.
    """
    import yfinance as yf

    canonical = normalize_symbol(symbol)
    spec = get_asset_spec(canonical)
    if not spec:
        raise ValueError(f"Simbolo non supportato nel catalogo: {symbol}")

    target_dir = cache_dir or os.path.join(PROJECT_ROOT, "data", "historical_data")
    os.makedirs(target_dir, exist_ok=True)
    safe_name = canonical.replace("/", "_").replace(" ", "_")
    out_csv = os.path.join(target_dir, f"{safe_name}_{period}.csv")

    h1 = yf.download(spec.yf_ticker, period=period, interval="1h", progress=False, auto_adjust=False)
    d1 = yf.download(spec.yf_ticker, period="180d", interval="1d", progress=False, auto_adjust=False)
    if h1.empty or d1.empty:
        raise RuntimeError(f"Dati storici non disponibili da yfinance per {canonical}.")

    if isinstance(h1.columns, pd.MultiIndex):
        h1 = h1.xs(spec.yf_ticker, level=1, axis=1)
    if isinstance(d1.columns, pd.MultiIndex):
        d1 = d1.xs(spec.yf_ticker, level=1, axis=1)

    h4 = (
        h1.resample("4h")
        .agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"})
        .dropna(subset=["Open", "High", "Low", "Close"])
    )
    d1_ema50 = d1["Close"].ewm(span=50, adjust=False).mean()
    tr = pd.concat(
        [
            d1["High"] - d1["Low"],
            (d1["High"] - d1["Close"].shift(1)).abs(),
            (d1["Low"] - d1["Close"].shift(1)).abs(),
        ],
        axis=1,
    ).max(axis=1)
    d1_atr = tr.ewm(alpha=1.0 / 14.0, adjust=False).mean()

    rows: List[Dict[str, Any]] = []
    for i in range(30, len(h4)):
        window_h4 = h4.iloc[: i + 1]
        ts = window_h4.index[-1]
        d1_slice = d1[d1.index.date <= ts.date()]
        if len(d1_slice) < 20:
            continue
        ind = compute_indicators_from_ohlcv(d1_slice, window_h4, canonical, already_h4=True)
        bar = window_h4.iloc[-1]
        d1_idx = d1_slice.index[-1]
        ema_val = float(d1_ema50.loc[d1_idx]) if d1_idx in d1_ema50.index else ind["d1_ema50"]
        atr_val = float(d1_atr.loc[d1_idx]) if d1_idx in d1_atr.index else ind["atr_price"]
        rows.append(
            {
                "Timestamp": ts.strftime("%Y-%m-%d %H:%M:%S"),
                "Symbol": canonical,
                "Open": round(float(bar["Open"]), spec.price_decimals),
                "High": round(float(bar["High"]), spec.price_decimals),
                "Low": round(float(bar["Low"]), spec.price_decimals),
                "Close": round(float(bar["Close"]), spec.price_decimals),
                "Volume": int(bar["Volume"]) if pd.notna(bar["Volume"]) else 1000,
                "EMA50_D1": round(ema_val, spec.price_decimals),
                "ATR_14": round(atr_val, spec.price_decimals + 1),
                "ADX_14": ind["adx_14"],
                "RSI_14": ind["rsi_14"],
                "H4_Structure": ind["h4_structure"],
                "VIX": 16.0,
                "News": "False",
            }
        )

    df_out = pd.DataFrame(rows)
    df_out.to_csv(out_csv, index=False, encoding="utf-8")
    return df_out


class BacktestEngine:
    """
    Zero-lookahead OHLC bar-by-bar backtester integrated with PaperBroker,
    SQLite WAL metrics, and the conditional LangGraph trading DAG.
    """

    def __init__(
        self,
        *,
        initial_balance: float = 10000.0,
        use_rule_based_llm: bool = True,
        export_journal_path: Optional[str] = DEFAULT_BACKTEST_JOURNAL,
    ):
        self.initial_balance = float(initial_balance)
        self.use_rule_based_llm = use_rule_based_llm
        self.export_journal_path = export_journal_path

    def run_dataframe(
        self,
        df: pd.DataFrame,
        *,
        symbol_filter: Optional[str] = None,
    ) -> BacktestReport:
        prev_provider = os.environ.get("LLM_PROVIDER")
        if self.use_rule_based_llm:
            os.environ["LLM_PROVIDER"] = "rule_based"

        try:
            work_df = df.copy()
            if symbol_filter and symbol_filter != "ALL":
                target = normalize_symbol(symbol_filter)
                work_df["Symbol"] = work_df["Symbol"].map(normalize_symbol)
                work_df = work_df[work_df["Symbol"] == target]

            if "Timestamp" in work_df.columns:
                work_df = work_df.sort_values("Timestamp").reset_index(drop=True)

            db = DatabaseManager(db_path=":memory:", initial_balance=self.initial_balance)
            broker = PaperBroker(initial_balance=self.initial_balance, db=db)
            app = create_graph()
            run_cfg = {"configurable": {"broker": broker, "db": db}}

            equity_curve: List[Dict[str, Any]] = []
            peak_equity = self.initial_balance
            max_dd_pct = 0.0

            for _, row in work_df.iterrows():
                ts = str(row.get("Timestamp") or row.get("Date") or "")
                sym = normalize_symbol(str(row.get("Symbol", "EUR/USD")))
                spec = get_asset_spec(sym)
                spread = spec.default_spread if spec else 0.0

                high_v = float(row.get("High", row.get("Ask", 0.0)))
                low_v = float(row.get("Low", row.get("Bid", 0.0)))
                close_v = float(row.get("Close", row.get("Bid", 0.0)))

                # 1. Simulate intrabar SL / TP / Trailing Stop BEFORE new bar decision
                closed_events = broker.evaluate_bar(
                    sym, high=high_v, low=low_v, close=close_v, timestamp=ts
                )
                for ev in closed_events:
                    db.record_trade_close(
                        ticket_id=ev["ticket_id"],
                        exit_price=ev["exit_price"],
                        pnl_eur=ev["pnl_eur"],
                        closed_at=ts,
                        status="CLOSED",
                        notes=f"Backtest {ev['reason']}",
                    )

                bid = round(close_v - spread / 2.0, spec.price_decimals if spec else 5)
                ask = round(close_v + spread / 2.0, spec.price_decimals if spec else 5)
                broker.set_market_price(sym, bid=bid, ask=ask)

                balance = broker.get_account_balance()
                peak_equity = max(peak_equity, balance)
                if peak_equity > 0:
                    dd_now = ((peak_equity - balance) / peak_equity) * 100.0
                    max_dd_pct = max(max_dd_pct, dd_now)

                equity_curve.append({"Timestamp": ts, "Symbol": sym, "Equity": balance})

                metrics = db.get_risk_metrics(
                    current_balance=balance, reference_date=ts, peak_balance=peak_equity
                )
                open_positions = broker.get_open_positions()
                pos_on_sym = next((p for p in open_positions if p.get("symbol") == sym), None)

                market_data = {
                    "price_bid": bid,
                    "price_ask": ask,
                    "d1_ema50": float(row.get("EMA50_D1", 0.0)),
                    "h4_structure": str(row.get("H4_Structure", "NONE")),
                    "atr": float(row.get("ATR_14", 0.0)),
                    "adx_14": float(row.get("ADX_14", 25.0)),
                    "rsi_14": float(row.get("RSI_14", 50.0)),
                    "pip_value": spec.value_per_pip_per_unit_eur if spec else 1.0,
                }
                external_data = {
                    "vix": float(row.get("VIX", 15.0)),
                    "high_impact_news_soon": str(row.get("News", "False")).lower() == "true",
                    "headlines": [],
                }

                state: TradingState = {
                    "current_date": ts,
                    "current_symbol": sym,
                    "h24_mode": True,
                    "position_data": pos_on_sym,
                    "market_data": market_data,
                    "external_data": external_data,
                    "account_state": {
                        "balance": balance,
                        "open_positions": open_positions,
                        **metrics,
                    },
                }
                app.invoke(state, config=run_cfg)

            if self.export_journal_path:
                db.export_trades_to_csv(self.export_journal_path)

            all_trades = db.get_trades(limit=10000)
            return self._build_report(all_trades, equity_curve, max_dd_pct)
        finally:
            if prev_provider is None:
                os.environ.pop("LLM_PROVIDER", None)
            else:
                os.environ["LLM_PROVIDER"] = prev_provider

    def run_csv(
        self,
        csv_path: str = DEFAULT_SAMPLE_CSV,
        *,
        symbol_filter: Optional[str] = None,
    ) -> BacktestReport:
        if not os.path.exists(csv_path):
            raise FileNotFoundError(f"Dataset backtest non trovato: {csv_path}")
        df = pd.read_csv(csv_path, encoding="utf-8")
        return self.run_dataframe(df, symbol_filter=symbol_filter)

    def _build_report(
        self,
        all_trades: List[Dict[str, Any]],
        equity_curve: List[Dict[str, Any]],
        max_dd_pct: float,
    ) -> BacktestReport:
        closed = [t for t in all_trades if t["status"] == "CLOSED" and t["pnl_eur"] is not None]
        pnls = [float(t["pnl_eur"]) for t in closed]
        r_vals = [float(t["pnl_r"] or 0.0) for t in closed]

        wins = [p for p in pnls if p > 0]
        losses = [p for p in pnls if p < 0]

        total_trades = len(closed)
        winning_trades = len(wins)
        losing_trades = len(losses)
        win_rate_pct = (winning_trades / total_trades * 100.0) if total_trades > 0 else 0.0

        gross_profit = sum(wins)
        gross_loss = abs(sum(losses))
        profit_factor = (
            round(gross_profit / gross_loss, 2)
            if gross_loss > 0
            else (round(gross_profit, 2) if gross_profit > 0 else 0.0)
        )

        avg_win = (gross_profit / winning_trades) if winning_trades > 0 else 0.0
        avg_loss = (sum(losses) / losing_trades) if losing_trades > 0 else 0.0
        net_profit = round(sum(pnls), 2)
        final_balance = round(self.initial_balance + net_profit, 2)
        return_pct = round((net_profit / self.initial_balance) * 100.0, 2) if self.initial_balance > 0 else 0.0

        expectancy_eur = round(net_profit / total_trades, 2) if total_trades > 0 else 0.0
        expectancy_r = round(sum(r_vals) / total_trades, 2) if total_trades > 0 else 0.0

        # Trade-return Sharpe approximation (annualized over ~252 trading days / 6 H4 bars/day)
        sharpe = 0.0
        if len(pnls) >= 2:
            ret_series = [p / self.initial_balance for p in pnls]
            mean_r = sum(ret_series) / len(ret_series)
            var_r = sum((r - mean_r) ** 2 for r in ret_series) / (len(ret_series) - 1)
            std_r = math.sqrt(var_r)
            if std_r > 0:
                sharpe = round((mean_r / std_r) * math.sqrt(min(len(pnls), 252)), 2)

        return BacktestReport(
            initial_balance=self.initial_balance,
            final_balance=final_balance,
            net_profit_eur=net_profit,
            return_pct=return_pct,
            total_trades=total_trades,
            winning_trades=winning_trades,
            losing_trades=losing_trades,
            win_rate_pct=round(win_rate_pct, 2),
            avg_win_eur=round(avg_win, 2),
            avg_loss_eur=round(avg_loss, 2),
            profit_factor=profit_factor,
            expectancy_eur=expectancy_eur,
            expectancy_r=expectancy_r,
            max_drawdown_pct=round(max_dd_pct, 2),
            sharpe_ratio=sharpe,
            equity_curve=equity_curve,
            trades=all_trades,
        )


def start_backtest(csv_path: str = DEFAULT_SAMPLE_CSV) -> BacktestReport:
    """Run BacktestEngine on csv_path and print a formatted institutional summary."""
    engine = BacktestEngine(initial_balance=10000.0, use_rule_based_llm=True)
    report = engine.run_csv(csv_path)

    print("\n================ BACKTEST REPORT ================")
    print(f"Dataset:          {csv_path}")
    print(f"Capitale Inizio:  EUR {report.initial_balance:,.2f}")
    print(f"Capitale Finale:  EUR {report.final_balance:,.2f} ({report.return_pct:+.2f}%)")
    print(f"Trade Chiusi:     {report.total_trades} (Win: {report.winning_trades} | Loss: {report.losing_trades})")
    print(f"Win Rate:         {report.win_rate_pct:.2f}%")
    print(f"Profit Factor:    {report.profit_factor:.2f}")
    print(f"Expectancy:       EUR {report.expectancy_eur:+.2f} | {report.expectancy_r:+.2f} R")
    print(f"Max Drawdown:     {report.max_drawdown_pct:.2f}%")
    print(f"Sharpe Ratio:     {report.sharpe_ratio:.2f}")
    print("=================================================\n")
    return report


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    load_project_env()
    start_backtest(DEFAULT_SAMPLE_CSV)
