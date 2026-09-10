import os
import sys

# Add root directory to path to import src
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import load_project_env
from src.interfaces.ig_client import IGClient

def search_markets():
    load_project_env()
    client = IGClient()
    
    # Search for EURUSD
    print("Searching for EURUSD...")
    response = client._request("GET", "markets?searchTerm=EURUSD", version="1")
    print("Search Response Code:", response.status_code)
    try:
        data = response.json()
        markets = data.get("markets", [])
        for m in markets:
            print(f"EPIC: {m.get('epic')} | Name: {m.get('instrumentName')} | Type: {m.get('instrumentType')} | Status: {m.get('marketStatus')}")
    except Exception as e:
        print("Failed to parse search response:", e)

if __name__ == "__main__":
    search_markets()
