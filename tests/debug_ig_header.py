import os
import sys
import json
import time

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import load_project_env
from src.interfaces.ig_client import IGClient

def test_headers():
    load_project_env()
    client = IGClient()
    symbol = "EUR/USD"
    epic = client._get_epic(symbol)
    
    accounts = [
        os.getenv("IG_ACCOUNT_ID", "DEMO_CFD_ACCOUNT"),
        os.getenv("IG_OPTIONS_ACCOUNT_ID", "DEMO_OPTIONS_ACCOUNT")
    ]
    for acc in accounts:
        print(f"\n--- Testing with IG-ACCOUNT-ID header = {acc} ---")
        
        # Override _get_auth_headers temporarily
        def get_auth_headers_override(version="1"):
            return {
                "VERSION": version,
                "X-IG-API-KEY": client.api_key,
                "CST": client.cst_token,
                "X-SECURITY-TOKEN": client.x_sec_token,
                "IG-ACCOUNT-ID": acc,
                "Content-Type": "application/json",
                "Accept": "application/json; charset=UTF-8"
            }
            
        client._get_auth_headers = get_auth_headers_override
        
        payload = {
            "epic": epic,
            "expiry": "DFB",
            "direction": "BUY",
            "size": 1.0,
            "orderType": "MARKET",
            "guaranteedStop": False,
            "currencyCode": "USD",
            "forceOpen": True
        }
        
        response = client._request("POST", "positions/otc", version="2", payload=payload)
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
    test_headers()
