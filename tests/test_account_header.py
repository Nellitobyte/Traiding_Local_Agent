import os
import sys
import time

# Add root directory to path to import src
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest

from src.config import load_project_env
from src.interfaces.ig_client import IGClient

def test_account_header():
    load_project_env()
    if not os.getenv("IG_API_KEY") or not os.getenv("IG_USERNAME"):
        pytest.skip("Live IG credentials not configured in environment")

    account_id = os.getenv("IG_ACCOUNT_ID", "DEMO_CFD_ACCOUNT")

    # We subclass IGClient to inject the IG-ACCOUNT-ID header
    class IGClientWithHeader(IGClient):
        def _get_auth_headers(self, version: str = "1"):
            headers = super()._get_auth_headers(version)
            headers["IG-ACCOUNT-ID"] = account_id
            return headers

    client = IGClientWithHeader()
    
    # Test EUR/USD Mini with currencyCode="USD"
    payload = {
        "epic": "CS.D.EURUSD.CEBM.IP",
        "expiry": "DFB",
        "direction": "BUY",
        "size": 1.0,
        "orderType": "MARKET",
        "guaranteedStop": False,
        "currencyCode": "USD",
        "forceOpen": True
    }
    
    print(f"\n--- Submitting EUR/USD Mini with IG-ACCOUNT-ID: {account_id} ---")
    print("Payload:", payload)
    
    response = client._request(
        "POST", "positions/otc", version="2", payload=payload
    )
    print("OTC Response code:", response.status_code)
    try:
        otc_data = response.json()
        print("OTC Response JSON:", otc_data)
        deal_reference = otc_data.get("dealReference")
    except Exception as e:
        print("Failed to parse OTC response:", e)
        return
        
    if deal_reference:
        for i in range(5):
            time.sleep(1.0)
            confirm_resp = client._request("GET", f"confirms/{deal_reference}", version="1")
            print(f"Poll {i+1} status code: {confirm_resp.status_code}")
            try:
                confirm_data = confirm_resp.json()
                print(f"Poll {i+1} Response JSON:")
                print(f"  dealStatus: {confirm_data.get('dealStatus')}")
                print(f"  reason: {confirm_data.get('reason')}")
                print(f"  dealId: {confirm_data.get('dealId')}")
                if confirm_data.get('dealStatus') in ['ACCEPTED', 'OPENED']:
                    print("SUCCESS!")
                    break
            except Exception as e:
                print("Failed to parse confirm response:", e)
                
        # List open positions after trade
        positions = client.get_open_positions()
        print("\nOpen positions after trade:", positions)
        for pos in positions:
            print(f"Closing position {pos['ticket_id']}...")
            closed = client.close_position(pos['ticket_id'])
            print(f"Closed: {closed}")

if __name__ == "__main__":
    test_account_header()
