import os
import random
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import requests

from src.interfaces.broker_interface import BrokerInterface
from src.models.assets import ASSET_CATALOG, normalize_symbol


class LiveBrokerClient(BrokerInterface):
    """
    Optional REST API broker client (compatible with CST / X-SECURITY-TOKEN
    session-based CFD gateways). Requires explicit BROKER_BASE_URL configuration.
    """

    SYMBOL_TO_EPIC: Dict[str, str] = {
        sym: spec.broker_epic
        for sym, spec in ASSET_CATALOG.items()
        if spec.broker_epic
    }

    def __init__(
        self,
        username: Optional[str] = None,
        password: Optional[str] = None,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        environment: Optional[str] = None,
    ):
        self.username = username or os.getenv("BROKER_USERNAME", "").strip()
        self.password = password or os.getenv("BROKER_PASSWORD", "").strip()
        self.api_key = api_key or os.getenv("BROKER_API_KEY", "").strip()
        self.environment = environment or os.getenv("BROKER_ENVIRONMENT", "demo").strip()
        self.base_url = (base_url or os.getenv("BROKER_BASE_URL", "")).strip().rstrip("/")

        if not self.base_url:
            raise ValueError(
                "BROKER_BASE_URL non configurato. Imposta BROKER_MODE=paper per "
                "usare PaperBroker locale oppure specifica BROKER_BASE_URL in configs/.env."
            )
        if not self.username or not self.password or not self.api_key:
            raise ValueError(
                "Credenziali REST mancanti (BROKER_USERNAME, BROKER_PASSWORD, BROKER_API_KEY)."
            )

        self.cst_token: Optional[str] = None
        self.x_sec_token: Optional[str] = None
        self._epic_currency_cache: Dict[str, str] = {}
        self._authenticate()

    def _get_epic(self, symbol: str) -> str:
        canonical = normalize_symbol(symbol)
        return self.SYMBOL_TO_EPIC.get(canonical, symbol)

    def _get_currency_code(self, epic: str) -> str:
        return self._epic_currency_cache.get(epic, "EUR")

    def _authenticate(self) -> None:
        url = f"{self.base_url}/session"
        headers = {
            "VERSION": "2",
            "X-API-KEY": self.api_key,
            "Content-Type": "application/json",
        }
        payload = {
            "identifier": self.username,
            "password": self.password,
        }
        response = requests.post(url, json=payload, headers=headers, timeout=15.0)
        response.raise_for_status()

        self.cst_token = response.headers.get("CST")
        self.x_sec_token = response.headers.get("X-SECURITY-TOKEN")
        if not self.cst_token or not self.x_sec_token:
            raise ValueError(
                "Autenticazione riuscita ma header CST o X-SECURITY-TOKEN mancanti."
            )

    def _get_auth_headers(self, version: str = "1") -> Dict[str, str]:
        return {
            "VERSION": version,
            "X-API-KEY": self.api_key,
            "CST": self.cst_token or "",
            "X-SECURITY-TOKEN": self.x_sec_token or "",
            "Content-Type": "application/json",
            "Accept": "application/json; charset=UTF-8",
        }

    def _request(
        self,
        method: str,
        endpoint: str,
        version: str = "1",
        payload: Optional[Dict[str, Any]] = None,
        custom_headers: Optional[Dict[str, str]] = None,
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

                if response.status_code in (401, 403) and not reauthenticated:
                    self._authenticate()
                    reauthenticated = True
                    headers = self._get_auth_headers(version)
                    if custom_headers:
                        headers.update(custom_headers)
                    response = req_func(url, json=payload, headers=headers, timeout=15.0)

                if response.status_code == 429 or (500 <= response.status_code < 600):
                    response.raise_for_status()

                return response

            except (requests.exceptions.RequestException, requests.exceptions.HTTPError) as exc:
                if attempt == max_retries:
                    if isinstance(exc, requests.exceptions.HTTPError) and exc.response is not None:
                        return exc.response
                    raise
                sleep_time = base_delay * (2**attempt) + random.uniform(0.0, 0.5)
                time.sleep(sleep_time)

        raise RuntimeError("Richiesta HTTP fallita oltre il limite di tentativi.")

    def _poll_confirmation(self, deal_reference: str) -> str:
        for _ in range(5):
            time.sleep(1.0)
            try:
                response = self._request("GET", f"confirms/{deal_reference}", version="1")
                response.raise_for_status()
                data = response.json()
                status = data.get("status")
                deal_status = data.get("dealStatus")
                deal_id = data.get("dealId", "")
                if status in ("CONFIRMED", "OPENED") or deal_status == "ACCEPTED":
                    return str(deal_id)
            except Exception:
                continue
        return ""

    def get_account_balance(self) -> float:
        if not self.cst_token:
            return 0.0
        try:
            response = self._request("GET", "accounts", version="1")
            response.raise_for_status()
            data = response.json()
            for acc in data.get("accounts", []):
                if acc.get("preferred"):
                    return float(acc.get("balance", {}).get("balance", 0.0))
            return 0.0
        except Exception as exc:
            print(f"[LiveBrokerClient] Errore nel recupero saldo: {exc}")
            return 0.0

    def get_current_price(self, symbol: str) -> Dict[str, float]:
        epic = self._get_epic(symbol)
        if not self.cst_token:
            return {"bid": 0.0, "ask": 0.0, "pip_value": 1.0}
        try:
            response = self._request("GET", f"markets/{epic}", version="1")
            response.raise_for_status()
            payload = response.json()
            currencies = payload.get("instrument", {}).get("currencies", [])
            if currencies:
                curr_name = currencies[0].get("name")
                if curr_name:
                    self._epic_currency_cache[epic] = curr_name
            snapshot = payload.get("snapshot", {})
            return {
                "bid": float(snapshot.get("bid", 0.0)),
                "ask": float(snapshot.get("offer", 0.0)),
                "pip_value": float(payload.get("instrument", {}).get("valueOfOnePip", 1.0)),
            }
        except Exception as exc:
            print(f"[LiveBrokerClient] Errore recupero prezzo {epic}: {exc}")
            return {"bid": 0.0, "ask": 0.0, "pip_value": 1.0}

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
        epic = self._get_epic(symbol)
        payload: Dict[str, Any] = {
            "epic": epic,
            "expiry": "-" if "IX.D" in epic else "DFB",
            "direction": "BUY" if is_long else "SELL",
            "size": size,
            "orderType": "MARKET",
            "guaranteedStop": guaranteed_stop,
            "currencyCode": self._get_currency_code(epic),
            "forceOpen": True,
        }
        if use_trailing_stop and sl_distance > 0:
            payload["trailingStop"] = True
            payload["trailingStopIncrement"] = round(trailing_step, 1)
            payload["stopDistance"] = round(sl_distance, 1)
        elif sl > 0:
            payload["stopLevel"] = round(sl, 5)
        if tp > 0:
            payload["limitLevel"] = round(tp, 5)

        try:
            response = self._request("POST", "positions/otc", version="2", payload=payload)
            response.raise_for_status()
            deal_reference = response.json().get("dealReference")
            return self._poll_confirmation(deal_reference) if deal_reference else ""
        except Exception as exc:
            print(f"[LiveBrokerClient] Errore execute_trade: {exc}")
            return ""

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
        epic = self._get_epic(symbol)
        payload: Dict[str, Any] = {
            "epic": epic,
            "expiry": "-" if "IX.D" in epic else "DFB",
            "direction": "BUY" if is_long else "SELL",
            "size": size,
            "level": round(price, 5),
            "type": order_type.upper(),
            "guaranteedStop": False,
            "currencyCode": self._get_currency_code(epic),
            "timeInForce": "GOOD_TILL_CANCELLED",
            "forceOpen": True,
        }
        if sl > 0:
            payload["stopLevel"] = round(sl, 5)
        if tp > 0:
            payload["limitLevel"] = round(tp, 5)

        try:
            response = self._request("POST", "workingorders/otc", version="2", payload=payload)
            response.raise_for_status()
            deal_reference = response.json().get("dealReference")
            return self._poll_confirmation(deal_reference) if deal_reference else ""
        except Exception as exc:
            print(f"[LiveBrokerClient] Errore place_pending_order: {exc}")
            return ""

    def update_position(
        self,
        ticket_id: str,
        sl: float = 0.0,
        tp: float = 0.0,
        use_trailing_stop: bool = False,
        trailing_distance: float = 0.0,
        trailing_step: float = 0.0,
    ) -> bool:
        try:
            payload: Dict[str, Any] = {}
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

            res = self._request("PUT", f"positions/otc/{ticket_id}", version="2", payload=payload)
            if res.status_code == 200:
                conf_ref = res.json().get("dealReference", "")
                return bool(self._poll_confirmation(conf_ref)) if conf_ref else True
            return False
        except Exception as exc:
            print(f"[LiveBrokerClient] Errore update_position ({ticket_id}): {exc}")
            return False

    def get_open_positions(self) -> List[Dict[str, Any]]:
        if not self.cst_token:
            return []
        try:
            response = self._request("GET", "positions", version="2")
            response.raise_for_status()
            raw_positions = response.json().get("positions", [])
            epic_to_symbol = {v: k for k, v in self.SYMBOL_TO_EPIC.items()}

            normalized: List[Dict[str, Any]] = []
            for pos in raw_positions:
                p_data = pos.get("position", {})
                m_data = pos.get("market", {})
                epic = m_data.get("epic")
                symbol = epic_to_symbol.get(epic, epic) if epic else "UNKNOWN"
                is_long = p_data.get("direction") == "BUY"
                bid = float(m_data.get("bid") or 0.0)
                offer = float(m_data.get("offer") or 0.0)

                normalized.append(
                    {
                        "ticket_id": p_data.get("dealId"),
                        "symbol": symbol,
                        "instrument_name": m_data.get("instrumentName", symbol),
                        "is_long": is_long,
                        "size": float(p_data.get("size") or 0.0),
                        "entry_price": float(p_data.get("level") or 0.0),
                        "current_price": bid if is_long else offer,
                        "sl": float(p_data.get("stopLevel") or 0.0),
                        "tp": float(p_data.get("limitLevel") or 0.0),
                        "status": "OPEN",
                    }
                )
            return normalized
        except Exception as exc:
            print(f"[LiveBrokerClient] Errore get_open_positions: {exc}")
            return []

    def close_position(
        self,
        ticket_id: str,
        direction: Optional[str] = None,
        size: Optional[float] = None,
    ) -> Optional[Dict[str, Any]]:
        try:
            if direction is None or size is None:
                for pos in self.get_open_positions():
                    if pos.get("ticket_id") == ticket_id:
                        direction = direction or ("SELL" if pos.get("is_long") else "BUY")
                        size = size if size is not None else pos.get("size")
                        break
            if direction is None or size is None:
                return None

            payload = {
                "dealId": ticket_id,
                "direction": direction,
                "size": str(size),
                "orderType": "MARKET",
            }
            res = self._request(
                "POST",
                "positions/otc",
                version="1",
                payload=payload,
                custom_headers={"_method": "DELETE"},
            )
            if res.status_code == 200:
                conf_ref = res.json().get("dealReference", "")
                confirmed = bool(self._poll_confirmation(conf_ref)) if conf_ref else True
                if confirmed:
                    return {
                        "ticket_id": ticket_id,
                        "closed_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                    }
            return None
        except Exception as exc:
            print(f"[LiveBrokerClient] Errore close_position ({ticket_id}): {exc}")
            return None

    def get_recent_transactions(self, days: int = 7) -> List[Dict[str, Any]]:
        try:
            to_date = datetime.now(timezone.utc) + timedelta(days=1)
            from_date = to_date - timedelta(days=days + 1)
            endpoint = (
                f"history/transactions?from={from_date:%Y-%m-%dT%H:%M:%S}"
                f"&to={to_date:%Y-%m-%dT%H:%M:%S}&pageSize=50"
            )
            res = self._request("GET", endpoint, version="2")
            if res.status_code == 200:
                return res.json().get("transactions", [])
            return []
        except Exception as exc:
            print(f"[LiveBrokerClient] Errore get_recent_transactions: {exc}")
            return []

    def get_recent_activity(self, days: int = 7) -> List[Dict[str, Any]]:
        try:
            to_date = datetime.now(timezone.utc) + timedelta(days=1)
            from_date = to_date - timedelta(days=days + 1)
            endpoint = (
                f"history/activity?from={from_date:%Y-%m-%dT%H:%M:%S}"
                f"&to={to_date:%Y-%m-%dT%H:%M:%S}&pageSize=500"
            )
            res = self._request("GET", endpoint, version="3")
            if res.status_code == 200:
                data = res.json()
                if isinstance(data, dict):
                    return data.get("activities", [])
                if isinstance(data, list):
                    return data
            return []
        except Exception as exc:
            print(f"[LiveBrokerClient] Errore get_recent_activity: {exc}")
            return []
