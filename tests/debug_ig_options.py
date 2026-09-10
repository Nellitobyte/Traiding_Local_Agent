import os
import sys
import json
import time

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import load_project_env
from src.interfaces.ig_client import IGClient

def test_api_versions():
    load_project_env()
    client = IGClient()
    
    # We will test:
    # 1. version 1 of positions/otc with EUR/USD mini and currencyCode = "USD"
    # 2. version 2 of positions/otc with standard EUR/USD and currencyCode = "USD"
    # 3. version 1 of positions/otc with standard EUR/USD and currencyCode = "USD"
    # 4. Omitting currencyCode in version 1 & 2
    
    cases = [
        {
            "name": "V1 Mini with USD",
            "version": "1",
            "payload": {
                "epic": "CS.D.EURUSD.CEBM.IP",
                "expiry": "DFB",
                "direction": "BUY",
                "size": 1.0,
                "orderType": "MARKET",
                "guaranteedStop": False,
                "currencyCode": "USD",
                "forceOpen": True
            }
        },
        {
            "name": "V2 Standard with USD",
            "version": "2",
            "payload": {
                "epic": "CS.D.EURUSD.CEB.IP",
                "expiry": "DFB",
                "direction": "BUY",
                "size": 1.0,
                "orderType": "MARKET",
                "guaranteedStop": False,
                "currencyCode": "USD",
                "forceOpen": True
            }
        },
        {
            "name": "V1 Standard with USD",
            "version": "1",
            "payload": {
                "epic": "CS.D.EURUSD.CEB.IP",
                "expiry": "DFB",
                "direction": "BUY",
                "size": 1.0,
                "orderType": "MARKET",
                "guaranteedStop": False,
                "currencyCode": "USD",
                "forceOpen": True
            }
        },
        {
            "name": "V2 Mini Omitting CurrencyCode",
            "version": "2",
            "payload": {
                "epic": "CS.D.EURUSD.CEBM.IP",
                "expiry": "DFB",
                "direction": "BUY",
                "size": 1.0,
                "orderType": "MARKET",
                "guaranteedStop": False,
                "forceOpen": True
            }
        }
    ]
    
    for case in cases:
        name = case["name"]
        version = case["version"]
        payload = case["payload"]
        print(f"\n--- Testing Case: {name} (Version {version}) ---")
        
        response = client._request("POST", "positions/otc", version=version, payload=payload)
        print(f"Status Code: {response.status_code}")
        try:
            resp_json = response.json()
            print(f"Response: {resp_json}")
            ref = resp_json.get("dealReference")
            if ref:
                time.sleep(1.0)
                conf = client._request("GET", f"confirms/{ref}", version="1").json()
                print(f"Confirm Status: {conf.get('dealStatus')} | Reason: {conf.get('reason')}")
        except Exception as e:
            print(f"Error: {e}")

if __name__ == "__main__":
    test_api_versions()
