import os
import sys
import time

# Add root directory to path to import src
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest

from src.config import load_project_env
from src.interfaces.ig_client import IGClient

def test_orders():
    load_project_env()
    if not os.getenv("IG_API_KEY") or not os.getenv("IG_USERNAME"):
        pytest.skip("Live IG credentials not configured in environment")
    client = IGClient()
    
    test_cases = [
        # (epic, size)
        ("CS.D.EURUSD.CEBM.IP", 0.5),
        ("CS.D.EURUSD.CEBM.IP", 1.0),
        ("CS.D.EURUSD.CEBM.IP", 2.0),
        ("CS.D.EURUSD.CEB.IP", 0.5),
        ("CS.D.EURUSD.CEB.IP", 1.0),
        ("CS.D.EURUSD.CEB.IP", 2.0),
    ]
    
    for epic, size in test_cases:
        print(f"\n==============================================")
        print(f"TESTING EPIC: {epic} | SIZE: {size}")
        print(f"==============================================")
        
        payload = {
            "epic": epic,
            "expiry": "DFB",
            "direction": "BUY",
            "size": size,
            "orderType": "MARKET",
            "guaranteedStop": False,
            "currencyCode": "EUR",
            "forceOpen": True
        }
        
        response = client._request("POST", "positions/otc", version="2", payload=payload)
        print(f"OTC Response Status: {response.status_code}")
        try:
            otc_data = response.json()
            print("OTC Response JSON:", otc_data)
            deal_reference = otc_data.get("dealReference")
        except Exception as e:
            print("Failed to parse OTC response:", e)
            continue
            
        if deal_reference:
            for attempt in range(3):
                time.sleep(1.0)
                confirm_resp = client._request("GET", f"confirms/{deal_reference}", version="1")
                try:
                    confirm_data = confirm_resp.json()
                    deal_status = confirm_data.get('dealStatus')
                    reason = confirm_data.get('reason')
                    deal_id = confirm_data.get('dealId')
                    print(f"  Poll {attempt+1}: dealStatus={deal_status}, reason={reason}, dealId={deal_id}")
                    if deal_status in ['ACCEPTED', 'OPENED']:
                        print(f"  SUCCESS! Opened position: {deal_id}")
                        # Close it immediately
                        print(f"  Closing position {deal_id}...")
                        closed = client.close_position(deal_id)
                        print(f"  Closed status: {closed}")
                        break
                except Exception as e:
                    print("  Failed to parse confirm response:", e)
                    
if __name__ == "__main__":
    test_orders()
