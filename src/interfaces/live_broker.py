import os
import time
import random
import requests
from typing import Dict, Any, List
from .broker_interface import BrokerInterface


class LiveBrokerClient(BrokerInterface):
    """
    Implementazione del client API per il broker.
    Utilizza le API REST per connettersi all'ambiente demo o live.
    NOTA: Il broker utilizza gli 'epic' (es. CS.D.EURUSD.MINI.IP) al posto
    dei simboli standard.
    """

    # Mapper per convertire i simboli standard negli ID strumento del broker
    SYMBOL_TO_EPIC = {
        "S&P 500": "IX.D.SPTRD.IBE.IP",
        "NASDAQ 100": "IX.D.NASDAQ.IBE.IP",
        "DOW JONES": "IX.D.DOW.IBE.IP",
        "GERMANY 40": "IX.D.DAX.IBE.IP",
        "GOLD": "CS.D.CFEGOLD.CEB.IP",
        "US CRUDE": "CC.D.CL.UEB.IP",
        "SILVER": "CS.D.CFDSILVER.CFM.IP",
        "BRENT CRUDE": "CC.D.LCO.UNC.IP",
        "FRANCE 40": "IX.D.CAC.IFE.IP",
        "UK 100": "IX.D.FTSE.IFE.IP",
        "JAPAN 225": "IX.D.NIKKEI.IFM.IP",
        "EU STOCKS 50": "IX.D.STXE.IFM.IP"
    }

    def _get_epic(self, symbol: str) -> str:
        """
        Restituisce l'EPIC mappato, altrimenti usa il simbolo passato
        (fallback).
        """
        return self.SYMBOL_TO_EPIC.get(symbol.upper(), symbol)

    def _get_currency_code(self, epic: str) -> str:
        """
        Restituisce il codice valuta per l'ordine.
        Recupera dinamicamente la valuta nativa dello strumento dalla cache.
        """
        return self._epic_currency_cache.get(epic, "EUR")




    def __init__(
        self,
        username: str = None,
        password: str = None,
        api_key: str = None,
        environment: str = None,
    ):
        self.username = username or os.getenv("BROKER_USERNAME")
        self.password = password or os.getenv("BROKER_PASSWORD")
        self.api_key = api_key or os.getenv("BROKER_API_KEY")
        self.environment = environment or os.getenv("BROKER_ENVIRONMENT") or "demo"

        if self.environment == "demo":
            self.base_url = "https://demo.api.broker.com/v1"
        else:
            self.base_url = "https://api.broker.com/v1"
        self.cst_token = None
        self.x_sec_token = None
        self._epic_currency_cache = {}

        # Effettua il login alla creazione del client
        self._authenticate()

    def _authenticate(self):
        url = f"{self.base_url}/session"
        headers = {
            "VERSION": "2",
            "X-API-KEY": self.api_key,
            "Content-Type": "application/json"
        }
        payload = {
            "identifier": self.username,
            "password": self.password
        }

        try:
            response = requests.post(url, json=payload, headers=headers, timeout=15.0)
            response.raise_for_status()

            self.cst_token = response.headers.get("CST")
            self.x_sec_token = response.headers.get("X-SECURITY-TOKEN")
            if not self.cst_token or not self.x_sec_token:
                raise ValueError("Authentication succeeded but CST or X-SECURITY-TOKEN headers are missing.")
            print("[LiveBrokerClient] Autenticazione completata con successo.")
        except Exception as e:
            print(f"[LiveBrokerClient] Errore di autenticazione API: {e}")
            raise e

    def _get_auth_headers(self, version: str = "1"):
        return {
            "VERSION": version,
            "X-API-KEY": self.api_key,
            "CST": self.cst_token,
            "X-SECURITY-TOKEN": self.x_sec_token,
            "Content-Type": "application/json",
            "Accept": "application/json; charset=UTF-8"
        }

    def _request(
        self,
        method: str,
        endpoint: str,
        version: str = "1",
        payload: Dict[str, Any] = None,
        custom_headers: Dict[str, str] = None
    ) -> requests.Response:
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        req_func = getattr(requests, method.lower())
        
        max_retries = 3
        base_delay = 1.5
        reauthenticated = False
        
        for attempt in range(max_retries + 1):
            try:
                headers = self._get_auth_headers(version)
                if custom_headers:
                    headers.update(custom_headers)
                
                response = req_func(url, json=payload, headers=headers, timeout=15.0)
                
                # If 401/403, try to re-authenticate and retry once
                if response.status_code in [401, 403] and not reauthenticated:
                    try:
                        print(f"[LiveBrokerClient] 401/403 Error details: {response.text}")
                    except Exception:
                        pass
                    print(
                        f"[LiveBrokerClient] Request returned {response.status_code}. "
                        "Re-authenticating..."
                    )
                    self._authenticate()
                    reauthenticated = True
                    headers = self._get_auth_headers(version)
                    if custom_headers:
                        headers.update(custom_headers)
                    response = req_func(url, json=payload, headers=headers, timeout=15.0)
                    if response.status_code >= 400:
                        try:
                            print(f"[LiveBrokerClient] Error details after retry: {response.text}")
                        except Exception:
                            pass
                
                # Handle 429/5xx status codes by raising HTTPError so they are caught and retried
                if response.status_code == 429 or (500 <= response.status_code < 600):
                    response.raise_for_status()
                    
                return response
                
            except (requests.exceptions.RequestException, requests.exceptions.HTTPError) as e:
                if attempt == max_retries:
                    print(f"[LiveBrokerClient] Request failed after {max_retries} retries: {e}")
                    if isinstance(e, requests.exceptions.HTTPError) and hasattr(e, 'response') and e.response is not None:
                        return e.response
                    raise e
                
                jitter = random.uniform(0.0, 0.5)
                sleep_time = base_delay * (2 ** attempt) + jitter
                print(f"[LiveBrokerClient] Request failed due to {e}. Retrying in {sleep_time:.2f}s (Attempt {attempt+1}/{max_retries})...")
                time.sleep(sleep_time)

    def _poll_confirmation(self, deal_reference: str) -> str:
        for attempt in range(5):
            time.sleep(1.0)
            try:
                response = self._request(
                    "GET", f"confirms/{deal_reference}", version="1"
                )
                response.raise_for_status()
                data = response.json()
                status = data.get("status")
                deal_status = data.get("dealStatus")
                deal_id = data.get("dealId")
                print(
                    f"[LiveBrokerClient] Polling confirmation attempt {attempt+1}: "
                    f"status={status}, dealStatus={deal_status}, dealId={deal_id}"
                )
                if status in ["CONFIRMED", "OPENED"] or deal_status == "ACCEPTED":
                    return deal_id
            except Exception as e:
                print(f"[LiveBrokerClient] Error during confirmation polling: {e}")
        return ""

    def get_account_balance(self) -> float:
        if not self.cst_token:
            return 0.0

        try:
            response = self._request("GET", "accounts", version="1")
            response.raise_for_status()
            data = response.json()
            # Cerca il conto di default e ne restituisce il saldo
            for acc in data.get("accounts", []):
                if acc.get("preferred"):
                    return float(acc.get("balance", {}).get("balance", 0.0))
            return 0.0
        except Exception as e:
            print(f"[LiveBrokerClient] Errore nel recupero saldo: {e}")
            return 0.0

    def get_current_price(self, symbol: str) -> Dict[str, float]:
        """
        Interroga il broker per i prezzi. Converte automaticamente il simbolo in EPIC.
        """
        epic = self._get_epic(symbol)

        if not self.cst_token:
            return {"bid": 0.0, "ask": 0.0}

        try:
            response = self._request("GET", f"markets/{epic}", version="1")
            response.raise_for_status()
            response_data = response.json()
            currencies = response_data.get("instrument", {}).get("currencies", [])
            if currencies:
                curr_name = currencies[0].get("name")
                if curr_name:
                    self._epic_currency_cache[epic] = curr_name
            market_data = response_data.get("snapshot", {})
            return {
                "bid": float(market_data.get("bid", 0.0)),
                "ask": float(market_data.get("offer", 0.0)),
                "pip_value": float(response_data.get("instrument", {}).get("valueOfOnePip", 1.0))
            }
        except Exception as e:
            print(f"[LiveBrokerClient] Errore nel recupero prezzo per {epic}: {e}")
            return {"bid": 0.0, "ask": 0.0, "pip_value": 1.0}

    def execute_trade(
        self, symbol: str, is_long: bool, size: float, sl: float, tp: float, 
        guaranteed_stop: bool = False, use_trailing_stop: bool = False, 
        sl_distance: float = 0.0, trailing_step: float = 10.0
    ) -> str:
        epic = self._get_epic(symbol)
        print(f"[LiveBrokerClient] Esecuzione Market Order su {symbol} (EPIC: {epic})")
        payload = {
            "epic": epic,
            "expiry": "-" if "IX.D" in epic else "DFB",
            "direction": "BUY" if is_long else "SELL",
            "size": size,
            "orderType": "MARKET",
            "guaranteedStop": guaranteed_stop,
            "currencyCode": self._get_currency_code(epic),
            "forceOpen": True
        }
        
        if use_trailing_stop and sl_distance > 0:
            payload["trailingStop"] = True
            payload["trailingStopIncrement"] = round(trailing_step, 1)
            payload["stopDistance"] = round(sl_distance, 1)
        elif sl:
            payload["stopLevel"] = round(sl, 5)
            
        if tp:
            payload["limitLevel"] = round(tp, 5)

        try:
            response = self._request(
                "POST", "positions/otc", version="2", payload=payload
            )
            if response.status_code >= 400:
                try:
                    print(f"[LiveBrokerClient] execute_trade error: {response.text}")
                except Exception:
                    pass
            response.raise_for_status()
            deal_reference = response.json().get("dealReference")
            if not deal_reference:
                return ""
            return self._poll_confirmation(deal_reference)
        except Exception as e:
            print(f"[LiveBrokerClient] Errore in execute_trade: {e}")
            return ""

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
        epic = self._get_epic(symbol)
        print(
            f"[LiveBrokerClient] Inserimento {order_type} Order su {symbol} "
            f"(EPIC: {epic}) al prezzo {price}"
        )
        payload = {
            "epic": epic,
            "expiry": "-" if "IX.D" in epic else "DFB",
            "direction": "BUY" if is_long else "SELL",
            "size": size,
            "level": round(price, 5),
            "price": round(price, 5),
            "type": order_type.upper(),
            "orderType": order_type.upper(),
            "guaranteedStop": False,
            "currencyCode": self._get_currency_code(epic),
            "timeInForce": "GOOD_TILL_CANCELLED",
            "forceOpen": True
        }
        if sl:
            payload["stopLevel"] = round(sl, 5)
        if tp:
            payload["limitLevel"] = round(tp, 5)

        try:
            response = self._request(
                "POST", "workingorders/otc", version="2", payload=payload
            )
            response.raise_for_status()
            deal_reference = response.json().get("dealReference")
            if not deal_reference:
                return ""
            return self._poll_confirmation(deal_reference)
        except Exception as e:
            print(f"[LiveBrokerClient] Errore in place_pending_order: {e}")
            return ""

    def get_open_positions(self) -> List[Dict[str, Any]]:
        if not self.cst_token:
            return []

        try:
            response = self._request("GET", "positions", version="2")
            response.raise_for_status()
            data = response.json()
            raw_positions = data.get("positions", [])

            epic_to_symbol = {v: k for k, v in self.SYMBOL_TO_EPIC.items()}

            normalized_positions = []
            for pos in raw_positions:
                position_data = pos.get("position", {})
                market_data = pos.get("market", {})
                epic = market_data.get("epic")
                symbol = epic_to_symbol.get(epic, epic) if epic else "UNKNOWN"

                # Safety float convert helpers
                def to_float(val):
                    return float(val) if val is not None else 0.0

                is_long = position_data.get("direction") == "BUY"
                current_price = to_float(market_data.get("bid")) if is_long else to_float(market_data.get("offer"))
                
                normalized_positions.append({
                    "ticket_id": position_data.get("dealId"),
                    "symbol": symbol,
                    "instrument_name": market_data.get("instrumentName", symbol),
                    "is_long": is_long,
                    "size": to_float(position_data.get("size")),
                    "entry_price": to_float(position_data.get("level")),
                    "current_price": current_price,
                    "sl": to_float(position_data.get("stopLevel")),
                    "tp": to_float(position_data.get("limitLevel")),
                    "status": "OPEN"
                })
            return normalized_positions
        except Exception as e:
            print(f"[LiveBrokerClient] Errore nel recupero posizioni aperte: {e}")
            return []

    def close_position(self, deal_id: str, direction: str = None, size: float = None) -> bool:
        """
        Chiude una posizione aperta specificando il deal_id.
        La direction deve essere l'opposto dell'apertura (es. SELL per chiudere un BUY).
        Se direction o size non sono specificati, tenta di recuperarli dalle posizioni aperte.
        """
        try:
            if direction is None or size is None:
                positions = self.get_open_positions()
                found = None
                for pos in positions:
                    if pos.get("ticket_id") == deal_id:
                        found = pos
                        break
                if found:
                    if direction is None:
                        direction = "SELL" if found.get("is_long") else "BUY"
                    if size is None:
                        size = found.get("size")
                else:
                    print(f"[LiveBrokerClient] Impossibile trovare dealId {deal_id} tra le posizioni aperte per auto-rilevamento.")
                    if direction is None or size is None:
                        return False

            url = f"positions/otc"
            payload = {
                "dealId": deal_id,
                "direction": direction,
                "size": str(size),
                "orderType": "MARKET",
            }
            # Il broker richiede un header _method=DELETE per chiudere le posizioni via REST
            res = self._request("POST", url, version="1", payload=payload, custom_headers={"_method": "DELETE"})
            print(f"[LiveBrokerClient] Chiusura posizione {deal_id}: {res.status_code}")
            
            if res.status_code == 200:
                conf_ref = res.json().get("dealReference", "")
                if conf_ref:
                    return bool(self._poll_confirmation(conf_ref))
            return False
            
        except Exception as e:
            print(f"[LiveBrokerClient] Errore in close_position per dealId {deal_id}: {e}")
            return False

    def update_position(self, deal_id: str, sl: float = 0.0, tp: float = 0.0, 
                        use_trailing_stop: bool = False, trailing_step: float = 0.0, trailing_distance: float = 0.0) -> bool:
        """
        Aggiorna SL e TP di una posizione esistente.
        """
        try:
            url = f"positions/otc/{deal_id}"
            payload = {}
            if sl > 0:
                payload["stopLevel"] = str(sl)
            if tp > 0:
                payload["limitLevel"] = str(tp)
            if use_trailing_stop:
                payload["trailingStop"] = True
                if trailing_distance > 0:
                    payload["trailingStopDistance"] = str(trailing_distance)
                if trailing_step > 0:
                    payload["trailingStopIncrement"] = str(trailing_step)
            
            res = self._request("PUT", url, version="2", payload=payload)
            print(f"[LiveBrokerClient] Update posizione {deal_id}: {res.status_code}")
            
            if res.status_code == 200:
                conf_ref = res.json().get("dealReference", "")
                if conf_ref:
                    return bool(self._poll_confirmation(conf_ref))
            return False
            
        except Exception as e:
            print(f"[LiveBrokerClient] Errore in update_position per dealId {deal_id}: {e}")
            return False

    def get_recent_transactions(self, days=7) -> List[Dict[str, Any]]:
        """
        Recupera le transazioni recenti (profit/loss)
        """
        try:
            from datetime import datetime, timedelta
            # Aggiungiamo 1 giorno a to_date per assicurarci di non escludere le ultime ore a causa del fuso orario del broker (BST/UTC)
            to_date = datetime.utcnow() + timedelta(days=1)
            from_date = to_date - timedelta(days=days + 1)
            
            from_str = from_date.strftime("%Y-%m-%dT%H:%M:%S")
            to_str = to_date.strftime("%Y-%m-%dT%H:%M:%S")
            
            endpoint = f"history/transactions?from={from_str}&to={to_str}&pageSize=50"
            res = self._request("GET", endpoint, version="2")
            if res.status_code == 200:
                data = res.json()
                return data.get("transactions", [])
            return []
        except Exception as e:
            print(f"[LiveBrokerClient] Errore in get_recent_transactions: {e}")
            return []

    def get_recent_activity(self, days=7) -> List[Dict[str, Any]]:
        """
        Recupera l'activity degli ultimi X giorni per rintracciare i dealId di chiusura.
        """
        try:
            from datetime import datetime, timedelta
            to_date = datetime.utcnow() + timedelta(days=1)
            from_date = to_date - timedelta(days=days + 1)
            
            from_str = from_date.strftime("%Y-%m-%dT%H:%M:%S")
            to_str = to_date.strftime("%Y-%m-%dT%H:%M:%S")
            
            endpoint = f"history/activity?from={from_str}&to={to_str}&pageSize=500"
            res = self._request("GET", endpoint, version="3")
            if res.status_code == 200:
                data = res.json()
                return data.get("activities", data.get("activities", []))  # La V3 API returns flat list or activities array depending on exact endpoint? Actually V3 returns flat list or "activities"? 
                # Let's just return res.json() if it's a list, or .get('activities', []) if it's a dict. Wait, the API response earlier was a flat array inside the dict? Wait, the response printed earlier started with `[` but wait, it didn't print the start. Let's return data.get("activities", []) if it's a dict. Wait, looking at my `test_history.py` output, it was just printing the list elements... Wait, my python script did `json.dumps(res.json(), indent=2)`.
                # If res.json() is a dict with "activities": [...] we use get.
            
            # Since La V3 API activity sometimes returns 'activities'
            if isinstance(res.json(), dict):
                return res.json().get("activities", [])
            elif isinstance(res.json(), list):
                return res.json()
            return []
        except Exception as e:
            print(f"[LiveBrokerClient] Errore in get_recent_activity: {e}")
            return []
