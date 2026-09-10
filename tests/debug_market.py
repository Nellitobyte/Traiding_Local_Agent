import os
import sys

# Add root directory to path to import src
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import load_project_env
from src.interfaces.ig_client import IGClient

def debug_market():
    load_project_env()
    client = IGClient()
    epic = client._get_epic("EUR/USD")
    print(f"Querying market details for epic: {epic}")
    
    response = client._request("GET", f"markets/{epic}", version="1")
    print("Market Response code:", response.status_code)
    try:
        data = response.json()
        print("Market Response JSON keys:", data.keys())
        instrument = data.get("instrument", {})
        print("Instrument info:")
        for k, v in instrument.items():
            if k not in ["currencies", "openingHours"]:
                print(f"  {k}: {v}")
        dealing_rules = data.get("dealingRules", {})
        print("Dealing rules:")
        for k, v in dealing_rules.items():
            print(f"  {k}: {v}")
    except Exception as e:
        print("Failed to parse market response:", e)

if __name__ == "__main__":
    debug_market()
