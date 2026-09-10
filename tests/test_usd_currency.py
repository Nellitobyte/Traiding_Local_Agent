import os
import sys
import time

# Add root directory to path to import src
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest

from src.config import load_project_env
from src.interfaces.ig_client import IGClient

def test_usd_currency():
    load_project_env()
    if not os.getenv("IG_API_KEY") or not os.getenv("IG_USERNAME"):
        pytest.skip("Live IG credentials not configured in environment")
    client = IGClient()
    
    symbol = "EUR/USD"
    epic = client._get_epic(symbol)
    
    # Let's try placing a trade with currencyCode="USD"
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
    
    print("\n--- Submitting trade with currencyCode=USD ---")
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
    test_usd_currency()
