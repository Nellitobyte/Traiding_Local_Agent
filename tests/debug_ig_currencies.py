import os
import sys
import json
import time

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import load_project_env
from src.interfaces.ig_client import IGClient

def test_exact_currencies():
    load_project_env()
    client = IGClient()
    symbol = "EUR/USD"
    epic = client._get_epic(symbol)
    
    # Let's get market details to inspect the currency code exactly
    market_resp = client._request("GET", f"markets/{epic}", version="1")
    market_data = market_resp.json()
    currencies = market_data.get("instrument", {}).get("currencies", [])
    print(f"Currencies in market details: {currencies}")
    
    for c in currencies:
        code = c.get("code")
        print(f"\nTesting with code: {repr(code)}")
        payload = {
            "epic": epic,
            "expiry": "DFB",
            "direction": "BUY",
            "size": 1.0,
            "orderType": "MARKET",
            "guaranteedStop": False,
            "currencyCode": code,
            "forceOpen": True
        }
        response = client._request("POST", "positions/otc", version="2", payload=payload)
        print(f"OTC status: {response.status_code}")
        try:
            resp_json = response.json()
            print(f"OTC response: {resp_json}")
            ref = resp_json.get("dealReference")
            if ref:
                time.sleep(1.0)
                conf = client._request("GET", f"confirms/{ref}", version="1").json()
                print(f"Confirm status: {conf.get('dealStatus')} | Reason: {conf.get('reason')}")
        except Exception as e:
            print(f"Error: {e}")

if __name__ == "__main__":
    test_exact_currencies()
