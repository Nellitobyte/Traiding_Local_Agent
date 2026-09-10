import os
import sys

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import load_project_env
from src.interfaces.ig_client import IGClient

def search_all():
    load_project_env()
    client = IGClient()
    
    terms = ["EURUSD", "GBPUSD", "USDJPY", "US500", "USTECH", "WALLSTREET", "GOLD", "CRUDE"]
    
    for term in terms:
        print(f"\nSearching for '{term}'...")
        response = client._request("GET", f"markets?searchTerm={term}", version="1")
        if response.status_code != 200:
            print(f"  Error: {response.status_code} - {response.text}")
            continue
        markets = response.json().get("markets", [])
        for m in markets:
            print(f"  EPIC: {m.get('epic')} | Name: {m.get('instrumentName')} | Type: {m.get('instrumentType')} | Status: {m.get('marketStatus')}")

if __name__ == "__main__":
    search_all()
