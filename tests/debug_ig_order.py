import os
import sys
import json
import time

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import load_project_env
from src.interfaces.ig_client import IGClient

def debug_order():
    load_project_env()
    client = IGClient()
    
    symbol = "EUR/USD"
    epic = client._get_epic(symbol)
    
    # Fetch price
    prices = client.get_current_price(symbol)
    print(f"Prices: {prices}")
    
    ask = prices["ask"]
    # 50 pips stop loss and 150 pips take profit
    sl = round(ask - 0.0050, 5)
    tp = round(ask + 0.0150, 5)
    
    payload = {
        "epic": epic,
        "expiry": "DFB",
        "direction": "BUY",
        "size": 1.0,
        "orderType": "MARKET",
        "guaranteedStop": False,
        "currencyCode": "EUR",
        "forceOpen": True,
        "stopLevel": sl,
        "limitLevel": tp
    }
    
    print(f"Payload: {json.dumps(payload, indent=2)}")
    
    # Send order
    response = client._request("POST", "positions/otc", version="2", payload=payload)
    print(f"OTC Position Response Status Code: {response.status_code}")
    try:
        resp_json = response.json()
        print(f"OTC Position Response JSON:\n{json.dumps(resp_json, indent=2)}")
    except Exception as e:
        print(f"Failed to parse OTC response: {e}")
        return
        
    deal_reference = resp_json.get("dealReference")
    if not deal_reference:
        print("No dealReference found in response.")
        return
        
    # Poll confirmation
    for i in range(5):
        time.sleep(1.0)
        conf_response = client._request("GET", f"confirms/{deal_reference}", version="1")
        print(f"Confirm Poll {i+1} Status Code: {conf_response.status_code}")
        try:
            conf_json = conf_response.json()
            print(f"Confirm Poll {i+1} JSON:\n{json.dumps(conf_json, indent=2)}")
        except Exception as e:
            print(f"Failed to parse Confirm response: {e}")

if __name__ == "__main__":
    debug_order()
