import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from src.models.assets import get_asset_spec, normalize_symbol
from src.storage.db import DatabaseManager


class BrokerInterface(ABC):
    """Unified broker contract for Paper/Backtest and Live REST adapters."""

    @abstractmethod
    def get_account_balance(self) -> float:
        pass

    @abstractmethod
    def get_current_price(self, symbol: str) -> Dict[str, float]:
        """Return {'bid': float, 'ask': float, 'pip_value': float}."""
        pass

    @abstractmethod
    def execute_trade(
        self,
        symbol: str,
        is_long: bool,
        size: float,
        sl: float = 0.0,
        tp: float = 0.0,
        guaranteed_stop: bool = False,
        use_trailing_stop: bool = False,
        sl_distance: float = 0.0,
        trailing_step: float = 0.0,
    ) -> str:
        """Execute a market order and return ticket ID (empty string on failure)."""
        pass

    @abstractmethod
    def place_pending_order(
        self,
        symbol: str,
        order_type: str,
        is_long: bool,
        size: float,
        price: float,
        sl: float = 0.0,
        tp: float = 0.0,
    ) -> str:
        """Place a pending limit/stop order and return ticket ID."""
        pass

    @abstractmethod
    def update_position(
        self,
        ticket_id: str,
        sl: float = 0.0,
        tp: float = 0.0,
        use_trailing_stop: bool = False,
        trailing_distance: float = 0.0,
        trailing_step: float = 0.0,
    ) -> bool:
        """Update SL/TP/trailing settings of an open position."""
        pass

    @abstractmethod
    def get_open_positions(self) -> List[Dict[str, Any]]:
        """Return currently open positions."""
        pass

    @abstractmethod
    def close_position(
        self,
        ticket_id: str,
        direction: Optional[str] = None,
        size: Optional[float] = None,
    ) -> Optional[Dict[str, Any]]:
        """Close an open position and return closure summary dict or None."""
        pass


class PaperBroker(BrokerInterface):
    """
    Deterministic multi-asset Paper Trading & Backtest broker.
    Supports both pure in-memory simulation (db=None) and persistent
    SQLite-backed paper trading shared across processes (db=DatabaseManager).
    """

    def __init__(
        self,
        initial_balance: float = 10000.0,
        db: Optional[DatabaseManager] = None,
        allow_live_fetch: bool = False,
    ):
        self.db = db
        self.allow_live_fetch = allow_live_fetch
        self._current_prices: Dict[str, Dict[str, float]] = {}
        self._pending_orders: List[Dict[str, Any]] = []
        self._ticket_counter = 0

        if self.db is not None:
            acc = self.db.get_paper_account()
            self.balance = float(acc["balance"])
            self._positions = self.db.get_paper_positions()
        else:
            self.balance = float(initial_balance)
            self._positions: List[Dict[str, Any]] = []

    def _sync_from_db(self) -> None:
        if self.db is not None:
            self.balance = float(self.db.get_paper_account()["balance"])
            self._positions = self.db.get_paper_positions()

    def set_market_price(
        self,
        symbol: str,
        bid: float,
        ask: Optional[float] = None,
        pip_value: Optional[float] = None,
    ) -> None:
        canonical = normalize_symbol(symbol)
        spec = get_asset_spec(canonical)
        spread = spec.default_spread if spec else 0.0
        resolved_ask = float(ask) if ask is not None else round(float(bid) + spread, 6)
        resolved_pip_val = (
            float(pip_value)
            if pip_value is not None
            else (spec.value_per_pip_per_unit_eur if spec else 1.0)
        )
        self._current_prices[canonical] = {
            "bid": float(bid),
            "ask": resolved_ask,
            "pip_value": resolved_pip_val,
        }

    def set_mock_price(self, symbol: str, bid: float, ask: float) -> None:
        """Backward-compatible alias for set_market_price."""
        self.set_market_price(symbol, bid=bid, ask=ask)

    def get_account_balance(self) -> float:
        if self.db is not None:
            self.balance = float(self.db.get_paper_account()["balance"])
        return self.balance

    def get_current_price(self, symbol: str) -> Dict[str, float]:
        canonical = normalize_symbol(symbol)
        if canonical in self._current_prices:
            return dict(self._current_prices[canonical])

        # Try reading cached quote from SQLite market_cache if available
        if self.db is not None:
            cache = self.db.get_market_cache(max_age_seconds=3600)
            ind = (cache.get("indicators") or {}).get(canonical)
            if ind and ind.get("bid", 0.0) > 0:
                self.set_market_price(canonical, bid=ind["bid"], ask=ind.get("ask"))
                return dict(self._current_prices[canonical])

        if self.allow_live_fetch:
            spec = get_asset_spec(canonical)
            if spec:
                try:
                    import yfinance as yf

                    hist = yf.Ticker(spec.yf_ticker).history(period="5d", interval="1h")
                    if not hist.empty:
                        close_val = float(hist["Close"].dropna().iloc[-1])
                        half = spec.default_spread / 2.0
                        self.set_market_price(
                            canonical,
                            bid=spec.round_price(close_val - half),
                            ask=spec.round_price(close_val + half),
                        )
                        return dict(self._current_prices[canonical])
                except Exception:
                    pass

        spec = get_asset_spec(canonical)
        return {
            "bid": 0.0,
            "ask": 0.0,
            "pip_value": spec.value_per_pip_per_unit_eur if spec else 1.0,
        }

    def _compute_pnl_eur(
        self, symbol: str, is_long: bool, entry_price: float, exit_price: float, size: float
    ) -> float:
        spec = get_asset_spec(symbol)
        signed_diff = (exit_price - entry_price) if is_long else (entry_price - exit_price)
        if spec is None:
            return round(signed_diff * size, 2)
        pips_signed = signed_diff / spec.pip_size if spec.pip_size > 0 else signed_diff
        return round(pips_signed * spec.value_per_pip_per_unit_eur * size, 2)

    def execute_trade(
        self,
        symbol: str,
        is_long: bool,
        size: float,
        sl: float = 0.0,
        tp: float = 0.0,
        guaranteed_stop: bool = False,
        use_trailing_stop: bool = False,
        sl_distance: float = 0.0,
        trailing_step: float = 0.0,
    ) -> str:
        if size <= 0:
            return ""

        canonical = normalize_symbol(symbol)
        self._ticket_counter += 1
        ticket_id = f"PAPER_{self._ticket_counter}_{uuid.uuid4().hex[:6].upper()}"

        prices = self.get_current_price(canonical)
        entry_price = prices["ask"] if is_long else prices["bid"]
        if entry_price <= 0:
            entry_price = 1.0

        now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        position = {
            "ticket_id": ticket_id,
            "symbol": canonical,
            "instrument_name": canonical,
            "is_long": bool(is_long),
            "size": float(size),
            "entry_price": float(entry_price),
            "current_price": float(entry_price),
            "sl": float(sl or 0.0),
            "tp": float(tp or 0.0),
            "guaranteed_stop": bool(guaranteed_stop),
            "use_trailing_stop": bool(use_trailing_stop),
            "trailing_distance": float(sl_distance or 0.0),
            "trailing_step": float(trailing_step or 0.0),
            "opened_at": now_str,
            "status": "OPEN",
        }
        self._positions.append(position)
        if self.db is not None:
            self.db.upsert_paper_position(position)
        return ticket_id

    def place_pending_order(
        self,
        symbol: str,
        order_type: str,
        is_long: bool,
        size: float,
        price: float,
        sl: float = 0.0,
        tp: float = 0.0,
    ) -> str:
        self._ticket_counter += 1
        ticket_id = f"PAPER_PEND_{self._ticket_counter}_{uuid.uuid4().hex[:6].upper()}"
        order = {
            "ticket_id": ticket_id,
            "symbol": normalize_symbol(symbol),
            "type": order_type.upper(),
            "is_long": bool(is_long),
            "size": float(size),
            "entry_price": float(price),
            "sl": float(sl or 0.0),
            "tp": float(tp or 0.0),
            "status": "PENDING",
        }
        self._pending_orders.append(order)
        return ticket_id

    def update_position(
        self,
        ticket_id: str,
        sl: float = 0.0,
        tp: float = 0.0,
        use_trailing_stop: bool = False,
        trailing_distance: float = 0.0,
        trailing_step: float = 0.0,
    ) -> bool:
        self._sync_from_db()
        for pos in self._positions:
            if pos["ticket_id"] == ticket_id:
                if sl > 0:
                    pos["sl"] = float(sl)
                if tp > 0:
                    pos["tp"] = float(tp)
                if use_trailing_stop:
                    pos["use_trailing_stop"] = True
                if trailing_distance > 0:
                    pos["trailing_distance"] = float(trailing_distance)
                if trailing_step > 0:
                    pos["trailing_step"] = float(trailing_step)
                if self.db is not None:
                    self.db.upsert_paper_position(pos)
                return True
        return False

    def get_open_positions(self) -> List[Dict[str, Any]]:
        self._sync_from_db()
        result: List[Dict[str, Any]] = []
        for pos in self._positions:
            p_copy = dict(pos)
            prices = self._current_prices.get(pos["symbol"])
            if prices:
                p_copy["current_price"] = (
                    prices["bid"] if pos["is_long"] else prices["ask"]
                )
            result.append(p_copy)
        return result

    def close_position(
        self,
        ticket_id: str,
        direction: Optional[str] = None,
        size: Optional[float] = None,
        exit_price: Optional[float] = None,
        reason: str = "MANUAL_CLOSE",
        closed_at: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        self._sync_from_db()
        target = None
        for pos in self._positions:
            if pos["ticket_id"] == ticket_id:
                target = pos
                break
        if target is None:
            return None

        if exit_price is None:
            prices = self.get_current_price(target["symbol"])
            if target["is_long"]:
                exit_price = prices["bid"] if prices["bid"] > 0 else target["current_price"]
            else:
                exit_price = prices["ask"] if prices["ask"] > 0 else target["current_price"]

        pnl_eur = self._compute_pnl_eur(
            target["symbol"],
            target["is_long"],
            target["entry_price"],
            float(exit_price),
            target["size"],
        )

        self._positions = [p for p in self._positions if p["ticket_id"] != ticket_id]
        if self.db is not None:
            self.balance = self.db.apply_paper_pnl(pnl_eur)
            self.db.delete_paper_position(ticket_id)
        else:
            self.balance = round(self.balance + pnl_eur, 2)

        close_ts = closed_at or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        return {
            "ticket_id": ticket_id,
            "symbol": target["symbol"],
            "is_long": target["is_long"],
            "size": target["size"],
            "entry_price": target["entry_price"],
            "exit_price": float(exit_price),
            "pnl_eur": pnl_eur,
            "reason": reason,
            "closed_at": close_ts,
        }

    def evaluate_bar(
        self,
        symbol: str,
        high: float,
        low: float,
        close: float,
        timestamp: str = "",
    ) -> List[Dict[str, Any]]:
        """
        Simulate intrabar Stop Loss, Take Profit, and Trailing Stop updates
        for open positions on `symbol`. Uses conservative tie-breaking: if both
        SL and TP are within [low, high], Stop Loss is assumed hit first.
        """
        canonical = normalize_symbol(symbol)
        spec = get_asset_spec(canonical)
        spread = spec.default_spread if spec else 0.0
        self.set_market_price(canonical, bid=close - spread / 2.0, ask=close + spread / 2.0)

        self._sync_from_db()
        closed_events: List[Dict[str, Any]] = []
        matching = [p for p in self._positions if p["symbol"] == canonical]

        for pos in matching:
            is_long = pos["is_long"]
            sl = float(pos.get("sl", 0.0))
            tp = float(pos.get("tp", 0.0))
            exit_price: Optional[float] = None
            close_reason = ""

            if is_long:
                sl_hit = sl > 0 and low <= sl
                tp_hit = tp > 0 and high >= tp
                if sl_hit:
                    exit_price = sl
                    close_reason = "SL_HIT"
                elif tp_hit:
                    exit_price = tp
                    close_reason = "TP_HIT"
            else:
                sl_hit = sl > 0 and high >= sl
                tp_hit = tp > 0 and low <= tp
                if sl_hit:
                    exit_price = sl
                    close_reason = "SL_HIT"
                elif tp_hit:
                    exit_price = tp
                    close_reason = "TP_HIT"

            if exit_price is not None:
                res = self.close_position(
                    pos["ticket_id"],
                    exit_price=exit_price,
                    reason=close_reason,
                    closed_at=timestamp or None,
                )
                if res:
                    closed_events.append(res)
                continue

            # Update trailing stop favorably if still open
            pos["current_price"] = close
            trail_dist = float(pos.get("trailing_distance", 0.0))
            trail_step = float(pos.get("trailing_step", 0.0))
            if pos.get("use_trailing_stop") and trail_dist > 0:
                if is_long:
                    candidate_sl = high - trail_dist
                    if candidate_sl > sl and (candidate_sl - sl) >= max(trail_step, 1e-9):
                        pos["sl"] = spec.round_price(candidate_sl) if spec else round(candidate_sl, 5)
                else:
                    candidate_sl = low + trail_dist
                    if (sl <= 0 or candidate_sl < sl) and (
                        sl <= 0 or (sl - candidate_sl) >= max(trail_step, 1e-9)
                    ):
                        pos["sl"] = spec.round_price(candidate_sl) if spec else round(candidate_sl, 5)

            if self.db is not None:
                self.db.upsert_paper_position(pos)

        return closed_events


# Backward-compatible alias
MockBroker = PaperBroker
