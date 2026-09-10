import os
import sys

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import load_project_env
from src.interfaces.ig_client import IGClient

def check_epic():
    load_project_env()
    client = IGClient()
    
    epics = ["CS.D.EURUSD.CFD.IP", "CS.D.EURUSD.CEB.IP", "CS.D.EURUSD.CEBM.IP"]
    for epic in epics:
        print(f"\nChecking epic: {epic}")
        response = client._request("GET", f"markets/{epic}", version="1")
        print(f"Status Code: {response.status_code}")
        if response.status_code == 200:
            data = response.json()
            instrument = data.get("instrument", {})
            print(f"  Name: {instrument.get('name')}")
            print(f"  Currencies: {instrument.get('currencies')}")
        else:
            print(f"  Error: {response.text}")

if __name__ == "__main__":
    check_epic()
