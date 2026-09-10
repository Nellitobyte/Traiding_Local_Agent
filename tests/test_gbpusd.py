import os
import sys
import time
import json

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest

from src.config import load_project_env
from src.interfaces.ig_client import IGClient

def test_gbpusd():
    load_project_env()
    if not os.getenv("IG_API_KEY") or not os.getenv("IG_USERNAME"):
        pytest.skip("Live IG credentials not configured in environment")
    client = IGClient()
    
    epic = "CS.D.GBPUSD.CFD.IP"
    print(f"Testing GBP/USD Standard CFD epic: {epic}")
    
    # Get details first
    m_resp = client._request("GET", f"markets/{epic}", version="1")
    if m_resp.status_code == 200:
        currencies = m_resp.json().get("instrument", {}).get("currencies", [])
        print(f"Currencies in GBP/USD details: {currencies}")
    
    payloads = [
        {"currencyCode": "USD", "name": "USD"},
        {"currencyCode": "EUR", "name": "EUR"},
        {"currencyCode": "GBP", "name": "GBP"}
    ]
    
    for p in payloads:
        print(f"\n--- Testing currencyCode: {p['name']} ---")
        payload = {
            "epic": epic,
            "expiry": "DFB",
            "direction": "BUY",
            "size": 1.0,
            "orderType": "MARKET",
            "guaranteedStop": False,
            "currencyCode": p["currencyCode"],
            "forceOpen": True
        }
        response = client._request("POST", "positions/otc", version="2", payload=payload)
        print(f"OTC Status: {response.status_code}")
        try:
            resp_json = response.json()
            print("OTC Response:", resp_json)
            ref = resp_json.get("dealReference")
            if ref:
                time.sleep(1.0)
                conf = client._request("GET", f"confirms/{ref}", version="1").json()
                print(f"Confirm Status: {conf.get('dealStatus')} | Reason: {conf.get('reason')}")
        except Exception as e:
            print("Error:", e)

if __name__ == "__main__":
    test_gbpusd()
