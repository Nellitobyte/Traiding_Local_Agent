import os
import sys
import json

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import load_project_env
from src.interfaces.ig_client import IGClient

def search_markets():
    load_project_env()
    client = IGClient()
    
    # 1. Search for EURUSD
    response = client._request("GET", "markets?searchTerm=EURUSD", version="1")
    print(f"Search response status: {response.status_code}")
    try:
        data = response.json()
        print("EURUSD Search results:")
        for m in data.get("markets", []):
            print(f"  Name: {m.get('instrumentName')} | Epic: {m.get('epic')} | Type: {m.get('instrumentType')} | Expiry: {m.get('expiry')}")
    except Exception as e:
        print(f"Failed to parse search: {e}")

if __name__ == "__main__":
    search_markets()
