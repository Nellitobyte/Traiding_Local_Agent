import csv
import json
import os
import sqlite3
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Dict, Iterator, List, Optional

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_DB_PATH = os.path.join(PROJECT_ROOT, "data", "trading_agent.db")


class DatabaseManager:
    """
    Unified SQLite storage manager using Write-Ahead Logging (WAL) for
    safe concurrent access across Streamlit UI, Live Runner, and News Daemon.
    """

    def __init__(self, db_path: Optional[str] = None, initial_balance: float = 10000.0):
        resolved = db_path or os.getenv("TRADING_DB_PATH") or DEFAULT_DB_PATH
        self.db_path = resolved
        self._is_memory = resolved == ":memory:"
        self._mem_conn: Optional[sqlite3.Connection] = None

        if not self._is_memory:
            parent = os.path.dirname(os.path.abspath(resolved))
            if parent:
                os.makedirs(parent, exist_ok=True)
        else:
            self._mem_conn = sqlite3.connect(":memory:", check_same_thread=False)
            self._mem_conn.row_factory = sqlite3.Row

        self._init_schema(initial_balance=initial_balance)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        if self._is_memory:
            assert self._mem_conn is not None
            conn = self._mem_conn
            try:
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            return

        conn = sqlite3.connect(self.db_path, timeout=10.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            conn.execute("PRAGMA busy_timeout=5000;")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self, initial_balance: float) -> None:
        now_ts = time.time()
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS bot_control (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    status TEXT NOT NULL DEFAULT 'STOPPED',
                    start_time TEXT NOT NULL DEFAULT '09:00',
                    end_time TEXT NOT NULL DEFAULT '21:00',
                    h24 INTEGER NOT NULL DEFAULT 0,
                    broker_mode TEXT NOT NULL DEFAULT 'paper',
                    updated_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS market_cache (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    vix REAL NOT NULL DEFAULT 15.0,
                    high_impact_news_soon INTEGER NOT NULL DEFAULT 0,
                    headlines_json TEXT NOT NULL DEFAULT '[]',
                    indicators_json TEXT NOT NULL DEFAULT '{}',
                    updated_at REAL NOT NULL DEFAULT 0.0
                );

                CREATE TABLE IF NOT EXISTS paper_account (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    initial_balance REAL NOT NULL DEFAULT 10000.0,
                    balance REAL NOT NULL DEFAULT 10000.0,
                    peak_balance REAL NOT NULL DEFAULT 10000.0,
                    updated_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS paper_positions (
                    ticket_id TEXT PRIMARY KEY,
                    symbol TEXT NOT NULL,
                    is_long INTEGER NOT NULL,
                    size REAL NOT NULL,
                    entry_price REAL NOT NULL,
                    current_price REAL NOT NULL,
                    sl REAL NOT NULL DEFAULT 0.0,
                    tp REAL NOT NULL DEFAULT 0.0,
                    use_trailing_stop INTEGER NOT NULL DEFAULT 0,
                    trailing_distance REAL NOT NULL DEFAULT 0.0,
                    trailing_step REAL NOT NULL DEFAULT 0.0,
                    risk_eur REAL NOT NULL DEFAULT 0.0,
                    strategy TEXT NOT NULL DEFAULT '',
                    opened_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS trades (
                    id TEXT PRIMARY KEY,
                    ticket_id TEXT UNIQUE,
                    opened_at TEXT NOT NULL,
                    closed_at TEXT,
                    symbol TEXT NOT NULL,
                    direction TEXT NOT NULL,
                    strategy TEXT NOT NULL,
                    risk_eur REAL NOT NULL,
                    size REAL NOT NULL,
                    entry_price REAL NOT NULL,
                    exit_price REAL,
                    sl REAL NOT NULL,
                    tp REAL NOT NULL,
                    pnl_eur REAL,
                    pnl_r REAL,
                    status TEXT NOT NULL DEFAULT 'OPEN',
                    emotional_state TEXT NOT NULL DEFAULT '',
                    llm_reasoning TEXT NOT NULL DEFAULT '',
                    notes TEXT NOT NULL DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS notifications (
                    id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    message TEXT NOT NULL,
                    type TEXT NOT NULL DEFAULT 'info',
                    is_read INTEGER NOT NULL DEFAULT 0
                );
                """
            )
            conn.execute(
                """
                INSERT OR IGNORE INTO bot_control
                    (id, status, start_time, end_time, h24, broker_mode, updated_at)
                VALUES (1, 'STOPPED', '09:00', '21:00', 0, 'paper', ?)
                """,
                (now_ts,),
            )
            conn.execute(
                """
                INSERT OR IGNORE INTO market_cache
                    (id, vix, high_impact_news_soon, headlines_json, indicators_json, updated_at)
                VALUES (1, 15.0, 0, '[]', '{}', 0.0)
                """,
            )
            conn.execute(
                """
                INSERT OR IGNORE INTO paper_account
                    (id, initial_balance, balance, peak_balance, updated_at)
                VALUES (1, ?, ?, ?, ?)
                """,
                (initial_balance, initial_balance, initial_balance, now_ts),
            )

    # ------------------------------------------------------------------
    # Bot Control (IPC)
    # ------------------------------------------------------------------
    def get_bot_control(self) -> Dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM bot_control WHERE id = 1").fetchone()
            if not row:
                return {
                    "status": "STOPPED",
                    "start_time": "09:00",
                    "end_time": "21:00",
                    "h24": False,
                    "broker_mode": "paper",
                    "updated_at": time.time(),
                }
            return {
                "status": row["status"],
                "start_time": row["start_time"],
                "end_time": row["end_time"],
                "h24": bool(row["h24"]),
                "broker_mode": row["broker_mode"],
                "updated_at": float(row["updated_at"]),
            }

    def update_bot_control(
        self,
        *,
        status: Optional[str] = None,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        h24: Optional[bool] = None,
        broker_mode: Optional[str] = None,
    ) -> Dict[str, Any]:
        current = self.get_bot_control()
        new_status = status if status is not None else current["status"]
        new_start = start_time if start_time is not None else current["start_time"]
        new_end = end_time if end_time is not None else current["end_time"]
        new_h24 = int(bool(h24)) if h24 is not None else int(bool(current["h24"]))
        new_mode = broker_mode if broker_mode is not None else current["broker_mode"]

        with self._connect() as conn:
            conn.execute(
                """
                UPDATE bot_control
                SET status = ?, start_time = ?, end_time = ?, h24 = ?, broker_mode = ?, updated_at = ?
                WHERE id = 1
                """,
                (new_status, new_start, new_end, new_h24, new_mode, time.time()),
            )
        return self.get_bot_control()

    # ------------------------------------------------------------------
    # Market & Macro Cache
    # ------------------------------------------------------------------
    def save_market_cache(
        self,
        *,
        vix: float,
        high_impact_news_soon: bool,
        headlines: Optional[List[Dict[str, Any]]] = None,
        indicators: Optional[Dict[str, Dict[str, Any]]] = None,
        updated_at: Optional[float] = None,
    ) -> None:
        ts = updated_at if updated_at is not None else time.time()
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE market_cache
                SET vix = ?, high_impact_news_soon = ?, headlines_json = ?, indicators_json = ?, updated_at = ?
                WHERE id = 1
                """,
                (
                    float(vix),
                    int(bool(high_impact_news_soon)),
                    json.dumps(headlines or [], ensure_ascii=False),
                    json.dumps(indicators or {}, ensure_ascii=False),
                    ts,
                ),
            )

    def get_market_cache(self, max_age_seconds: int = 1800) -> Dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM market_cache WHERE id = 1").fetchone()

        if not row:
            return {
                "vix": 15.0,
                "high_impact_news_soon": False,
                "headlines": [],
                "indicators": {},
                "updated_at": 0.0,
                "is_stale": True,
            }

        updated_at = float(row["updated_at"])
        is_stale = updated_at <= 0.0 or (time.time() - updated_at > max_age_seconds)
        try:
            headlines = json.loads(row["headlines_json"] or "[]")
        except json.JSONDecodeError:
            headlines = []
        try:
            indicators = json.loads(row["indicators_json"] or "{}")
        except json.JSONDecodeError:
            indicators = {}

        return {
            "vix": float(row["vix"]),
            "high_impact_news_soon": bool(row["high_impact_news_soon"]),
            "headlines": headlines,
            "indicators": indicators,
            "updated_at": updated_at,
            "is_stale": is_stale,
        }

    # ------------------------------------------------------------------
    # Paper Account & Open Positions
    # ------------------------------------------------------------------
    def get_paper_account(self) -> Dict[str, float]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM paper_account WHERE id = 1").fetchone()
            if not row:
                return {"initial_balance": 10000.0, "balance": 10000.0, "peak_balance": 10000.0}
            return {
                "initial_balance": float(row["initial_balance"]),
                "balance": float(row["balance"]),
                "peak_balance": float(row["peak_balance"]),
            }

    def reset_paper_account(self, initial_balance: float = 10000.0) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE paper_account
                SET initial_balance = ?, balance = ?, peak_balance = ?, updated_at = ?
                WHERE id = 1
                """,
                (initial_balance, initial_balance, initial_balance, time.time()),
            )
            conn.execute("DELETE FROM paper_positions")

    def apply_paper_pnl(self, pnl_eur: float) -> float:
        with self._connect() as conn:
            row = conn.execute("SELECT balance, peak_balance FROM paper_account WHERE id = 1").fetchone()
            current = float(row["balance"]) if row else 10000.0
            peak = float(row["peak_balance"]) if row else current
            new_balance = round(current + pnl_eur, 2)
            new_peak = max(peak, new_balance)
            conn.execute(
                "UPDATE paper_account SET balance = ?, peak_balance = ?, updated_at = ? WHERE id = 1",
                (new_balance, new_peak, time.time()),
            )
            return new_balance

    def upsert_paper_position(self, pos: Dict[str, Any]) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO paper_positions (
                    ticket_id, symbol, is_long, size, entry_price, current_price,
                    sl, tp, use_trailing_stop, trailing_distance, trailing_step,
                    risk_eur, strategy, opened_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(ticket_id) DO UPDATE SET
                    current_price = excluded.current_price,
                    sl = excluded.sl,
                    tp = excluded.tp,
                    use_trailing_stop = excluded.use_trailing_stop,
                    trailing_distance = excluded.trailing_distance,
                    trailing_step = excluded.trailing_step
                """,
                (
                    pos["ticket_id"],
                    pos["symbol"],
                    int(bool(pos["is_long"])),
                    float(pos["size"]),
                    float(pos["entry_price"]),
                    float(pos.get("current_price", pos["entry_price"])),
                    float(pos.get("sl", 0.0)),
                    float(pos.get("tp", 0.0)),
                    int(bool(pos.get("use_trailing_stop", False))),
                    float(pos.get("trailing_distance", 0.0)),
                    float(pos.get("trailing_step", 0.0)),
                    float(pos.get("risk_eur", 0.0)),
                    str(pos.get("strategy", "")),
                    str(pos.get("opened_at", datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"))),
                ),
            )

    def get_paper_positions(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM paper_positions ORDER BY opened_at ASC").fetchall()
        return [
            {
                "ticket_id": r["ticket_id"],
                "symbol": r["symbol"],
                "instrument_name": r["symbol"],
                "is_long": bool(r["is_long"]),
                "size": float(r["size"]),
                "entry_price": float(r["entry_price"]),
                "current_price": float(r["current_price"]),
                "sl": float(r["sl"]),
                "tp": float(r["tp"]),
                "use_trailing_stop": bool(r["use_trailing_stop"]),
                "trailing_distance": float(r["trailing_distance"]),
                "trailing_step": float(r["trailing_step"]),
                "risk_eur": float(r["risk_eur"]),
                "strategy": r["strategy"],
                "opened_at": r["opened_at"],
                "status": "OPEN",
            }
            for r in rows
        ]

    def delete_paper_position(self, ticket_id: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM paper_positions WHERE ticket_id = ?", (ticket_id,))

    # ------------------------------------------------------------------
    # Trades & Risk Metrics
    # ------------------------------------------------------------------
    def record_trade_open(self, trade: Dict[str, Any]) -> str:
        trade_id = trade.get("id") or uuid.uuid4().hex[:8]
        ticket_id = trade.get("ticket_id") or trade_id
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO trades (
                    id, ticket_id, opened_at, closed_at, symbol, direction,
                    strategy, risk_eur, size, entry_price, exit_price, sl, tp,
                    pnl_eur, pnl_r, status, emotional_state, llm_reasoning, notes
                ) VALUES (?, ?, ?, NULL, ?, ?, ?, ?, ?, ?, NULL, ?, ?, NULL, NULL, 'OPEN', ?, ?, ?)
                """,
                (
                    trade_id,
                    ticket_id,
                    str(trade.get("opened_at") or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")),
                    str(trade["symbol"]),
                    str(trade["direction"]),
                    str(trade.get("strategy", "UNKNOWN")),
                    float(trade.get("risk_eur", 0.0)),
                    float(trade.get("size", 0.0)),
                    float(trade.get("entry_price", 0.0)),
                    float(trade.get("sl", 0.0)),
                    float(trade.get("tp", 0.0)),
                    str(trade.get("emotional_state", "")),
                    str(trade.get("llm_reasoning", "")),
                    str(trade.get("notes", f"Ticket: {ticket_id}")),
                ),
            )
        return trade_id

    def record_trade_close(
        self,
        *,
        ticket_id: str,
        exit_price: Optional[float],
        pnl_eur: float,
        closed_at: Optional[str] = None,
        status: str = "CLOSED",
        notes: Optional[str] = None,
    ) -> bool:
        close_ts = closed_at or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id, risk_eur, notes FROM trades WHERE ticket_id = ? AND status = 'OPEN'",
                (ticket_id,),
            ).fetchone()
            if not row:
                return False

            risk_eur = float(row["risk_eur"] or 0.0)
            pnl_r = round(pnl_eur / risk_eur, 2) if risk_eur > 0 else 0.0
            merged_notes = notes if notes is not None else row["notes"]
            conn.execute(
                """
                UPDATE trades
                SET closed_at = ?, exit_price = ?, pnl_eur = ?, pnl_r = ?, status = ?, notes = ?
                WHERE id = ?
                """,
                (close_ts, exit_price, round(pnl_eur, 2), pnl_r, status, merged_notes, row["id"]),
            )
            return True

    def get_trades(self, status: Optional[str] = None, limit: int = 1000) -> List[Dict[str, Any]]:
        query = "SELECT * FROM trades"
        params: List[Any] = []
        if status:
            query += " WHERE status = ?"
            params.append(status)
        query += " ORDER BY opened_at ASC LIMIT ?"
        params.append(limit)

        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]

    def get_risk_metrics(
        self,
        current_balance: float,
        reference_date: Optional[str] = None,
        peak_balance: Optional[float] = None,
    ) -> Dict[str, float | int]:
        day_prefix = (reference_date or datetime.now(timezone.utc).strftime("%Y-%m-%d"))[:10]
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT pnl_eur, opened_at, closed_at
                FROM trades
                WHERE status IN ('CLOSED', 'REJECTED') AND pnl_eur IS NOT NULL
                ORDER BY COALESCE(closed_at, opened_at) ASC
                """
            ).fetchall()

        consecutive_losses = 0
        total_daily_loss = 0.0
        for row in rows:
            ts = str(row["closed_at"] or row["opened_at"] or "")
            if not ts.startswith(day_prefix):
                continue
            pnl = float(row["pnl_eur"])
            if pnl < 0:
                consecutive_losses += 1
                total_daily_loss += abs(pnl)
            elif pnl > 0:
                consecutive_losses = 0

        daily_dd_pct = round((total_daily_loss / current_balance * 100.0), 2) if current_balance > 0 else 0.0

        if peak_balance is None:
            peak_balance = self.get_paper_account().get("peak_balance", current_balance)
        effective_peak = max(float(peak_balance or 0.0), current_balance)
        overall_dd_pct = (
            round(((effective_peak - current_balance) / effective_peak) * 100.0, 2)
            if effective_peak > 0
            else 0.0
        )

        return {
            "consecutive_losses_today": consecutive_losses,
            "daily_drawdown_pct": daily_dd_pct,
            "overall_drawdown_pct": max(0.0, overall_dd_pct),
        }

    def export_trades_to_csv(self, csv_path: str) -> str:
        trades = self.get_trades(limit=10000)
        parent = os.path.dirname(os.path.abspath(csv_path))
        if parent:
            os.makedirs(parent, exist_ok=True)

        headers = [
            "ID",
            "Data_Ora",
            "Chiusura_Ora",
            "Asset",
            "Dir.",
            "Strategia",
            "Rischio_EUR",
            "Size",
            "Prezzo_Ingresso",
            "Prezzo_Uscita",
            "StopLoss",
            "TakeProfit",
            "Esito_EUR",
            "Esito_R",
            "Stato",
            "Stato_Emotivo",
            "Motivazione_LLM",
            "Note_Errori",
        ]
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            for t in trades:
                writer.writerow(
                    [
                        t["id"],
                        t["opened_at"],
                        t["closed_at"] or "",
                        t["symbol"],
                        t["direction"],
                        t["strategy"],
                        t["risk_eur"],
                        t["size"],
                        t["entry_price"],
                        t["exit_price"] if t["exit_price"] is not None else "",
                        t["sl"],
                        t["tp"],
                        t["pnl_eur"] if t["pnl_eur"] is not None else "",
                        t["pnl_r"] if t["pnl_r"] is not None else "",
                        t["status"],
                        t["emotional_state"],
                        t["llm_reasoning"],
                        t["notes"],
                    ]
                )
        return csv_path

    # ------------------------------------------------------------------
    # Notifications
    # ------------------------------------------------------------------
    def add_notification(self, message: str, level: str = "info") -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO notifications (id, created_at, message, type, is_read)
                VALUES (?, ?, ?, ?, 0)
                """,
                (
                    str(uuid.uuid4()),
                    datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                    message,
                    level,
                ),
            )

    def pop_unread_notifications(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM notifications WHERE is_read = 0 ORDER BY created_at ASC"
            ).fetchall()
            if rows:
                ids = [(r["id"],) for r in rows]
                conn.executemany("UPDATE notifications SET is_read = 1 WHERE id = ?", ids)
        return [dict(r) for r in rows]
