import os
import sys
import time
import json

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest

from src.config import load_project_env
from src.interfaces.ig_client import IGClient

def test_other():
    load_project_env()
    if not os.getenv("IG_API_KEY") or not os.getenv("IG_USERNAME"):
        pytest.skip("Live IG credentials not configured in environment")
    client = IGClient()

    account_id = os.getenv("IG_ACCOUNT_ID", "DEMO_CFD_ACCOUNT")
    
    # We will test S&P 500 (IX.D.SPTRD.IFD.IP) and GOLD (CS.D.CFEGOLD.CEB.IP)
    test_cases = [
        ("IX.D.SPTRD.IFD.IP", "USD", "S&P 500"),
        ("IX.D.SPTRD.IFD.IP", "EUR", "S&P 500"),
        ("CS.D.CFEGOLD.CEB.IP", "USD", "GOLD"),
        ("CS.D.CFEGOLD.CEB.IP", "EUR", "GOLD"),
    ]
    
    # Override headers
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
    
    for epic, currency, name in test_cases:
        print(f"\n==============================================")
        print(f"TESTING {name} | EPIC: {epic} | CURRENCY: {currency}")
        print(f"==============================================")
        
        payload = {
            "epic": epic,
            "expiry": "DFB",
            "direction": "BUY",
            "size": 1.0,
            "orderType": "MARKET",
            "guaranteedStop": False,
            "currencyCode": currency,
            "forceOpen": True
        }
        
        response = client._request("POST", "positions/otc", version="2", payload=payload)
        print(f"OTC Status: {response.status_code}")
        try:
            resp_json = response.json()
            print("OTC Response:", resp_json)
            ref = resp_json.get("dealReference")
            if ref:
                time.sleep(2.0)
                conf = client._request("GET", f"confirms/{ref}", version="1").json()
                print(f"Confirm Status: {conf.get('dealStatus')} | Reason: {conf.get('reason')} | DealId: {conf.get('dealId')}")
                if conf.get('dealStatus') in ['ACCEPTED', 'OPENED']:
                    deal_id = conf.get('dealId')
                    print(f"Closing position {deal_id}...")
                    closed = client.close_position(deal_id)
                    print(f"Closed: {closed}")
        except Exception as e:
            print("Error:", e)
        time.sleep(3.0)

if __name__ == "__main__":
    test_other()
