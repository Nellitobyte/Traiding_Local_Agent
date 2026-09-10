import os
import sys
import json
import time

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import load_project_env
from src.interfaces.ig_client import IGClient

def test_payloads():
    load_project_env()
    client = IGClient()
    symbol = "EUR/USD"
    epic = client._get_epic(symbol)
    
    # We will test:
    # 1. USD currencyCode with SL/TP
    # 2. EUR currencyCode with NO SL/TP
    # 3. USD currencyCode with NO SL/TP
    
    prices = client.get_current_price(symbol)
    ask = prices["ask"]
    
    payloads = [
        {
            "name": "USD with NO SL/TP",
            "epic": epic,
            "expiry": "DFB",
            "direction": "BUY",
            "size": 1.0,
            "orderType": "MARKET",
            "guaranteedStop": False,
            "currencyCode": "USD",
            "forceOpen": True
        },
        {
            "name": "EUR with NO SL/TP",
            "epic": epic,
            "expiry": "DFB",
            "direction": "BUY",
            "size": 1.0,
            "orderType": "MARKET",
            "guaranteedStop": False,
            "currencyCode": "EUR",
            "forceOpen": True
        },
        {
            "name": "USD with SL/TP",
            "epic": epic,
            "expiry": "DFB",
            "direction": "BUY",
            "size": 1.0,
            "orderType": "MARKET",
            "guaranteedStop": False,
            "currencyCode": "USD",
            "forceOpen": True,
            "stopLevel": round(ask - 0.0050, 5),
            "limitLevel": round(ask + 0.0150, 5)
        }
    ]
    
    for payload_info in payloads:
        name = payload_info.pop("name")
        print(f"\n--- Testing payload: {name} ---")
        response = client._request("POST", "positions/otc", version="2", payload=payload_info)
        print(f"Status Code: {response.status_code}")
        try:
            resp_json = response.json()
            print(f"Response: {json.dumps(resp_json, indent=2)}")
            deal_ref = resp_json.get("dealReference")
            if deal_ref:
                time.sleep(1.0)
                conf_resp = client._request("GET", f"confirms/{deal_ref}", version="1")
                print(f"Confirm status: {conf_resp.status_code}")
                print(f"Confirm: {json.dumps(conf_resp.json(), indent=2)}")
        except Exception as e:
            print(f"Error: {e}")

if __name__ == "__main__":
    test_payloads()
