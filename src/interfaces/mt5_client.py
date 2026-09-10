from typing import Dict, Any, List
from .broker_interface import BrokerInterface

# import MetaTrader5 as mt5 # Decommentare in produzione (solo Windows)


class MT5Client(BrokerInterface):
    """
    Implementazione del client per MetaTrader 5.
    Comunica col terminale MT5 aperto sul computer locale Windows.
    Eccellente per spread bassi tramite broker come Pepperstone, ecc.
    """

    def __init__(self):
        # Inizializzazione della connessione MT5 locale
        # if not mt5.initialize():
        #     print("initialize() fallito, error code =", mt5.last_error())
        # else:
        #     print("[MT5Client] Connesso al terminale MT5")
        pass

    def get_account_balance(self) -> float:
        # account_info = mt5.account_info()
        # return account_info.balance if account_info else 0.0
        print("[MT5Client] get_account_balance() invocato")
        return 0.0

    def get_current_price(self, symbol: str) -> Dict[str, float]:
        # Formattazione eventuale del simbolo in base al broker (es. EURUSD)
        # formatted_symbol = symbol.replace("/", "")
        # tick = mt5.symbol_info_tick(formatted_symbol)
        # if tick:
        #     return {"bid": tick.bid, "ask": tick.ask}
        print(f"[MT5Client] get_current_price({symbol}) invocato")
        return {"bid": 0.0, "ask": 0.0}

    def execute_trade(
        self, symbol: str, is_long: bool, size: float, sl: float, tp: float
    ) -> str:
        # Compilazione della request per MT5 (ORDER_TYPE_BUY / ORDER_TYPE_SELL)
        print(
            f"[MT5Client] Esecuzione Market Order su {symbol} - Size: {size}"
        )
        return "MT5_MKT_TICKET_123"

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
        # ORDER_TYPE_BUY_LIMIT, ORDER_TYPE_SELL_STOP ecc.
        print(
            f"[MT5Client] Inserimento {order_type} Order su {symbol} "
            f"al prezzo {price}"
        )
        return "MT5_PENDING_TICKET_123"

    def get_open_positions(self) -> List[Dict[str, Any]]:
        # positions = mt5.positions_get()
        # ... conversione in lista di dizionari ...
        return []

    def close_position(self, ticket_id: str) -> bool:
        print(f"[MT5Client] Chiusura posizione {ticket_id}")
        return True
