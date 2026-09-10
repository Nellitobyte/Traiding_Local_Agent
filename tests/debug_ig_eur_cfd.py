import os
import sys
import json
import time

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import load_project_env
from src.interfaces.ig_client import IGClient

def test_eur_cfd():
    load_project_env()
    client = IGClient()
    symbol = "EUR/USD"
    epic = client._get_epic(symbol)
    
    account_id = os.getenv("IG_ACCOUNT_ID", "DEMO_CFD_ACCOUNT")

    # Let's override headers to include IG-ACCOUNT-ID
    def get_auth_headers_override(version="1"):
        return {
            "VERSION": version,
            "X-IG-API-KEY": client.api_key,
            "CST": client.cst_token,
            "X-SECURITY-TOKEN": client.x_sec_token,
            "IG-ACCOUNT-ID": account_id,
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
        "currencyCode": "EUR",
        "forceOpen": True
    }
    
    print(f"Sending order with currencyCode='EUR' and IG-ACCOUNT-ID='{account_id}'...")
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
    test_eur_cfd()
