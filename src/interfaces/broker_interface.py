from abc import ABC, abstractmethod
from typing import Dict, Any, List


class BrokerInterface(ABC):
    """Interfaccia base per il collegamento ai broker (reali o mock)."""

    @abstractmethod
    def get_account_balance(self) -> float:
        pass

    @abstractmethod
    def get_current_price(self, symbol: str) -> Dict[str, float]:
        """Restituisce Bid e Ask correnti."""
        pass

    @abstractmethod
    def execute_trade(
        self, symbol: str, is_long: bool, size: float, sl: float, tp: float
    ) -> str:
        """Esegue un trade a mercato e restituisce un ticket ID."""
        pass

    @abstractmethod
    def place_pending_order(
        self,
        symbol: str,
        order_type: str,
        is_long: bool,
        size: float,
        price: float,
        sl: float,
        tp: float,
    ) -> str:
        """Piazza un ordine pendente (Limit o Stop) e restituisce ticket ID."""
        pass

    @abstractmethod
    def get_open_positions(self) -> List[Dict[str, Any]]:
        """Restituisce le posizioni attualmente aperte."""
        pass

    @abstractmethod
    def close_position(self, ticket_id: str) -> bool:
        """Chiude una posizione aperta."""
        pass


class MockBroker(BrokerInterface):
    """Simulatore di broker per la fase di backtest."""

    def __init__(self, initial_balance: float = 10000.0):
        self.balance = initial_balance
        self.positions = []
        self._current_prices = {}
        self._ticket_counter = 0

    def set_mock_price(self, symbol: str, bid: float, ask: float):
        self._current_prices[symbol] = {"bid": bid, "ask": ask}

    def get_account_balance(self) -> float:
        return self.balance

    def get_current_price(self, symbol: str) -> Dict[str, float]:
        return self._current_prices.get(symbol, {"bid": 0.0, "ask": 0.0})

    def execute_trade(
        self, symbol: str, is_long: bool, size: float, sl: float, tp: float
    ) -> str:
        self._ticket_counter += 1
        ticket = f"MOCK_{self._ticket_counter}"

        # Simula il blocco del margine (molto semplificato nel mock)
        price = self._current_prices.get(symbol, {"ask": 1.0, "bid": 1.0})
        entry_price = price["ask"] if is_long else price["bid"]

        position = {
            "ticket_id": ticket,
            "symbol": symbol,
            "is_long": is_long,
            "size": size,
            "entry_price": entry_price,
            "sl": sl,
            "tp": tp,
            "status": "OPEN"
        }
        self.positions.append(position)
        return ticket

    def place_pending_order(
        self,
        symbol: str,
        order_type: str,
        is_long: bool,
        size: float,
        price: float,
        sl: float,
        tp: float,
    ) -> str:
        self._ticket_counter += 1
        ticket = f"MOCK_PENDING_{self._ticket_counter}"

        position = {
            "ticket_id": ticket,
            "symbol": symbol,
            "type": order_type,
            "is_long": is_long,
            "size": size,
            "entry_price": price,
            "sl": sl,
            "tp": tp,
            "status": "PENDING"
        }
        self.positions.append(position)
        return ticket

    def get_open_positions(self) -> List[Dict[str, Any]]:
        return self.positions

    def close_position(self, ticket_id: str) -> bool:
        for p in self.positions:
            if p["ticket_id"] == ticket_id:
                self.positions.remove(p)
                return True
        return False
