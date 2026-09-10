import os
import sys
import time
import json

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest

from src.config import load_project_env
from src.interfaces.ig_client import IGClient

def test_combinations():
    load_project_env()
    if not os.getenv("IG_API_KEY") or not os.getenv("IG_USERNAME"):
        pytest.skip("Live IG credentials not configured in environment")

    client = IGClient()

    cfd_account = os.getenv("IG_ACCOUNT_ID", "DEMO_CFD_ACCOUNT")
    options_account = os.getenv("IG_OPTIONS_ACCOUNT_ID", "DEMO_OPTIONS_ACCOUNT")

    combinations = [
        # (Account ID, Epic, CurrencyCode)
        (cfd_account, "CS.D.EURUSD.CEB.IP", "USD"),
        (cfd_account, "CS.D.EURUSD.CEBM.IP", "USD"),
        (options_account, "CS.D.EURUSD.CEB.IP", "USD"),
        (options_account, "CS.D.EURUSD.CEBM.IP", "USD"),

        (cfd_account, "CS.D.EURUSD.CEB.IP", "EUR"),
        (cfd_account, "CS.D.EURUSD.CEBM.IP", "EUR"),
    ]
    
    for account_id, epic, currency in combinations:
        print(f"\n==============================================")
        print(f"ACCOUNT: {account_id} | EPIC: {epic} | CURRENCY: {currency}")
        print(f"==============================================")
        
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
        print(f"OTC Response Status: {response.status_code}")
        try:
            otc_data = response.json()
            print("OTC Response JSON:", otc_data)
            deal_ref = otc_data.get("dealReference")
            if deal_ref:
                time.sleep(2.0)
                confirm_resp = client._request("GET", f"confirms/{deal_ref}", version="1")
                confirm_data = confirm_resp.json()
                print(f"Confirm Status: {confirm_data.get('dealStatus')} | Reason: {confirm_data.get('reason')} | DealId: {confirm_data.get('dealId')}")
                
                # If accepted, close it
                if confirm_data.get('dealStatus') in ['ACCEPTED', 'OPENED']:
                    deal_id = confirm_data.get('dealId')
                    print(f"Closing position {deal_id}...")
                    closed = client.close_position(deal_id)
                    print(f"Closed: {closed}")
        except Exception as e:
            print("Failed to run combination:", e)
            
        time.sleep(3.0) # sleep between combinations to avoid rate limits

if __name__ == "__main__":
    test_combinations()
