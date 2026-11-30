import os
import sys
import time
from datetime import datetime, timezone
from typing import Optional

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import get_app_config, load_project_env  # noqa: E402
from src.graph import TradingState, create_graph  # noqa: E402
from src.interfaces.broker_interface import BrokerInterface, PaperBroker  # noqa: E402
from src.models.assets import ASSET_CATALOG, AssetCategory, get_asset_spec  # noqa: E402
from src.storage.db import DatabaseManager  # noqa: E402
from src.utils.journal_sync import get_daily_metrics, sync_journal  # noqa: E402
from src.utils.notifications import send_notification  # noqa: E402

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG_FILE = os.path.join(BASE_DIR, "data", "bot_log.txt")


class TeeLogger:
    def __init__(self, filename: str, terminal, max_bytes: int = 5 * 1024 * 1024):
        self.terminal = terminal
        self.filename = filename
        self.max_bytes = max_bytes
        os.makedirs(os.path.dirname(self.filename), exist_ok=True)
        if not os.path.exists(self.filename):
            with open(self.filename, "a", encoding="utf-8"):
                pass

    def write(self, message: str) -> None:
        self.terminal.write(message)
        self.terminal.flush()
        try:
            with open(self.filename, "a", encoding="utf-8") as f:
                f.write(message)
            if os.path.getsize(self.filename) > self.max_bytes:
                self._trim_log()
        except Exception:
            pass

    def flush(self) -> None:
        self.terminal.flush()

    def _trim_log(self) -> None:
        try:
            with open(self.filename, "r", encoding="utf-8") as f:
                lines = f.readlines()
            keep_lines = lines[len(lines) // 5 :]
            with open(self.filename, "w", encoding="utf-8") as f:
                f.writelines(keep_lines)
        except Exception:
            pass


def setup_logging() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.stdout = TeeLogger(LOG_FILE, sys.stdout)
    sys.stderr = TeeLogger(LOG_FILE, sys.stderr)


def interruptible_sleep(total_seconds: float, db: DatabaseManager, check_interval: float = 2.0) -> str:
    """
    Sleep in short chunks while polling SQLite bot_control so PAUSED or STOPPED
    commands from the Dashboard take effect within <= 2 seconds.
    Returns the latest status string.
    """
    elapsed = 0.0
    while elapsed < total_seconds:
        ctrl = db.get_bot_control()
        status = ctrl.get("status", "STOPPED")
        if status in ("STOPPED", "PAUSED"):
            return status
        step = min(check_interval, total_seconds - elapsed)
        time.sleep(step)
        elapsed += step
    return db.get_bot_control().get("status", "RUNNING")


def _is_weekend_utc(now_utc: datetime) -> bool:
    wd = now_utc.weekday()
    hr = now_utc.hour
    if wd == 5:
        return True
    if wd == 4 and hr >= 22:
        return True
    if wd == 6 and hr < 22:
        return True
    return False


def _build_broker(db: DatabaseManager) -> BrokerInterface:
    cfg = get_app_config()
    if cfg.broker_mode == "rest" and cfg.broker_base_url:
        from src.interfaces.live_broker import LiveBrokerClient

        print("[Live Runner] Avvio LiveBrokerClient (REST)...")
        return LiveBrokerClient()
    print("[Live Runner] Avvio PaperBroker locale su SQLite WAL (Zero-Config Mode)...")
    return PaperBroker(initial_balance=cfg.initial_paper_balance, db=db, allow_live_fetch=True)


def run_live_loop(db: Optional[DatabaseManager] = None) -> None:
    """
    Esegue la scansione continua multi-asset (Forex, Indici, Materie Prime)
    controllata tramite SQLite WAL (`bot_control`).
    """
    load_project_env()
    cfg = get_app_config()
    active_db = db or DatabaseManager(initial_balance=cfg.initial_paper_balance)
    app = create_graph()
    broker: Optional[BrokerInterface] = None
    symbols = list(ASSET_CATALOG.keys())

    print("=== Avvio Trading Runner Multi-Asset (SQLite WAL + Conditional LangGraph) ===")
    notified_end_time = False
    notified_all_closed = False

    while True:
        now_dt = datetime.now()
        now_utc = datetime.now(timezone.utc)
        now_str = now_dt.strftime("%Y-%m-%d %H:%M:%S")
        ctrl = active_db.get_bot_control()
        status = ctrl.get("status", "STOPPED")

        if status == "STOPPED":
            print(f"[{now_str}] Comando STOPPED ricevuto. Chiusura pulita.")
            break

        if status == "PAUSED":
            print(f"[{now_str}] Bot in PAUSED...")
            time.sleep(2)
            continue

        if broker is None:
            try:
                broker = _build_broker(active_db)
            except Exception as exc:
                print(f"[{now_str}] Errore inizializzazione broker: {exc}. Riprovo tra 30s.")
                interruptible_sleep(30, active_db)
                continue

        h24_mode = bool(ctrl.get("h24", False))
        try:
            start_t = datetime.strptime(ctrl.get("start_time", "09:00"), "%H:%M").time()
            end_t = datetime.strptime(ctrl.get("end_time", "21:00"), "%H:%M").time()
        except ValueError:
            start_t = datetime.strptime("09:00", "%H:%M").time()
            end_t = datetime.strptime("21:00", "%H:%M").time()

        now_time = now_dt.time()
        if not h24_mode:
            if now_time < start_t:
                notified_end_time = False
                notified_all_closed = False
                print(f"[{now_str}] Attesa orario inizio ({start_t.strftime('%H:%M')})...")
                interruptible_sleep(60, active_db)
                continue
            if now_time > end_t:
                positions = broker.get_open_positions()
                if not notified_end_time:
                    if positions:
                        tickers = ", ".join(p.get("symbol", "?") for p in positions)
                        send_notification(
                            f"Orario di trading terminato ({end_t.strftime('%H:%M')}). "
                            f"Posizioni attive monitorate: {tickers}.",
                            type="warning",
                            db=active_db,
                        )
                    else:
                        notified_all_closed = True
                    notified_end_time = True
                if notified_end_time and not notified_all_closed and not positions:
                    send_notification("Tutte le posizioni della sessione risultano chiuse.", type="success", db=active_db)
                    notified_all_closed = True
                print(f"[{now_str}] Oltre orario fine ({end_t.strftime('%H:%M')}). Standby reattivo...")
                interruptible_sleep(60, active_db)
                continue

        try:
            ext_data = active_db.get_market_cache(max_age_seconds=1800)
            indicators_map = ext_data.get("indicators") or {}

            # Update PaperBroker prices & evaluate intrabar SL/TP from latest cache
            if isinstance(broker, PaperBroker):
                for sym in symbols:
                    ind = indicators_map.get(sym) or {}
                    bid = float(ind.get("bid", 0.0))
                    ask = float(ind.get("ask", 0.0))
                    last_c = float(ind.get("last_close", 0.0))
                    if bid > 0 and last_c > 0:
                        closed_events = broker.evaluate_bar(
                            sym, high=last_c, low=last_c, close=last_c, timestamp=now_str
                        )
                        for ev in closed_events:
                            active_db.record_trade_close(
                                ticket_id=ev["ticket_id"],
                                exit_price=ev["exit_price"],
                                pnl_eur=ev["pnl_eur"],
                                closed_at=ev["closed_at"],
                                notes=f"Chiusura automatica {ev['reason']}",
                            )
                            send_notification(
                                f"{ev['symbol']} chiuso ({ev['reason']}): €{ev['pnl_eur']:+.2f}",
                                type="success" if ev["pnl_eur"] >= 0 else "warning",
                                db=active_db,
                            )

            sync_journal(broker, active_db)
            balance = broker.get_account_balance()
            metrics = get_daily_metrics(active_db, balance, reference_date=now_str)
            positions = broker.get_open_positions()

            # 1. Gestione posizioni attive tramite DAG LangGraph
            for pos in positions:
                sym = pos.get("symbol", "UNKNOWN")
                ind = indicators_map.get(sym) or {}
                prices = broker.get_current_price(sym)
                pos_state: TradingState = {
                    "current_date": now_str,
                    "current_symbol": sym,
                    "h24_mode": h24_mode,
                    "position_data": pos,
                    "market_data": {
                        "price_bid": prices.get("bid", 0.0),
                        "price_ask": prices.get("ask", 0.0),
                        "d1_ema50": ind.get("d1_ema50", 0.0),
                        "h4_structure": ind.get("h4_structure", "NONE"),
                        "atr": ind.get("atr_price", 0.0),
                        "rsi_14": ind.get("rsi_14", 50.0),
                    },
                    "external_data": ext_data,
                    "account_state": {
                        "balance": balance,
                        "open_positions": positions,
                        **metrics,
                    },
                }
                res = app.invoke(pos_state, config={"configurable": {"broker": broker, "db": active_db}})
                p_dec = res.get("position_decision") or {}
                print(
                    f"[{now_str}] Risk Manager {sym} ({pos.get('ticket_id')}): "
                    f"{p_dec.get('action', 'HOLD')} | {p_dec.get('reasoning', '')}"
                )

            # 2. Scansione nuove opportunità
            weekend_now = _is_weekend_utc(now_utc)
            positions = broker.get_open_positions()
            for symbol in symbols:
                spec = get_asset_spec(symbol)
                if weekend_now and spec and spec.category in (
                    AssetCategory.FOREX,
                    AssetCategory.INDEX,
                    AssetCategory.COMMODITY,
                ):
                    continue

                ind = indicators_map.get(symbol) or {}
                prices = broker.get_current_price(symbol)
                bid = float(prices.get("bid", 0.0) or ind.get("bid", 0.0))
                ask = float(prices.get("ask", 0.0) or ind.get("ask", 0.0))
                if bid <= 0:
                    continue

                state: TradingState = {
                    "current_date": now_str,
                    "current_symbol": symbol,
                    "h24_mode": h24_mode,
                    "market_data": {
                        "price_bid": bid,
                        "price_ask": ask,
                        "d1_ema50": ind.get("d1_ema50", 0.0),
                        "ema50_distance_pct": ind.get("ema50_distance_pct", 0.0),
                        "h4_ema20": ind.get("h4_ema20", 0.0),
                        "adx_14": ind.get("adx_14", 0.0),
                        "rsi_14": ind.get("rsi_14", 50.0),
                        "h4_structure": ind.get("h4_structure", "NONE"),
                        "recent_candles": ind.get("recent_candles", []),
                        "atr": ind.get("atr_price", 0.0),
                        "atr_pips": ind.get("atr_pips", 0.0),
                        "pip_value": prices.get("pip_value", 1.0),
                    },
                    "external_data": ext_data,
                    "account_state": {
                        "balance": balance,
                        "open_positions": positions,
                        **metrics,
                    },
                }

                result = app.invoke(state, config={"configurable": {"broker": broker, "db": active_db}})
                dec = result.get("llm_decision") or {}
                if dec.get("action") in ("BUY", "SELL"):
                    print(
                        f"[{now_str}] +++ ESEGUITO {dec['action']} su {symbol} | "
                        f"Size={dec.get('size')} | SL={dec.get('sl')} | TP={dec.get('tp')} +++"
                    )
                    send_notification(
                        f"Nuovo ordine {dec['action']} su {symbol} (Size: {dec.get('size')})",
                        type="info",
                        db=active_db,
                    )
                    positions = broker.get_open_positions()

        except Exception as exc:
            print(f"[{now_str}] Errore durante il ciclo live: {exc}")

        print(f"[{now_str}] Scansione completata. Prossimo ciclo tra 15 minuti (controllo IPC attivo).")
        interruptible_sleep(900, active_db)


if __name__ == "__main__":
    setup_logging()
    run_live_loop()
