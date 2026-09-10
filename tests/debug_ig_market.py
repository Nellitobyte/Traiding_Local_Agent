import os
import sys
import json

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import load_project_env
from src.interfaces.ig_client import IGClient

def debug_market():
    load_project_env()
    client = IGClient()
    
    symbol = "EUR/USD"
    epic = client._get_epic(symbol)
    print(f"EPIC for EUR/USD: {epic}")
    
    response = client._request("GET", f"markets/{epic}", version="1")
    print(f"Market details response status code: {response.status_code}")
    try:
        data = response.json()
        print(f"Market details JSON:\n{json.dumps(data, indent=2)}")
    except Exception as e:
        print(f"Failed to parse market response: {e}")

if __name__ == "__main__":
    debug_market()
