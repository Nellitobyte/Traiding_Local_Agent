import os
import sys
import json

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import load_project_env
from src.interfaces.ig_client import IGClient

def diagnose_all():
    load_project_env()
    client = IGClient()
    
    markets = {
        "EUR/USD": "CS.D.EURUSD.CEBM.IP",
        "GBP/USD": "CS.D.GBPUSD.CFD.IP",
        "USD/JPY": "CS.D.USDJPY.CFD.IP",
        "S&P 500": "IX.D.SPTRD.IFD.IP",
        "NASDAQ 100": "IX.D.NASDAQ.IFD.IP",
        "DOW JONES": "IX.D.DOW.IFD.IP",
        "GOLD": "CS.D.CFEGOLD.CEB.IP",
        "WTI CRUDE": "CC.D.CL.UEB.IP"
    }
    
    print("=== IG MARKET DIAGNOSTICS ===")
    for symbol, epic in markets.items():
        print(f"\nSymbol: {symbol} | EPIC: {epic}")
        response = client._request("GET", f"markets/{epic}", version="1")
        if response.status_code != 200:
            print(f"  Failed to get details: {response.status_code} - {response.text}")
            continue
            
        data = response.json()
        instrument = data.get("instrument", {})
        currencies = instrument.get("currencies", [])
        name = instrument.get("name")
        unit = instrument.get("unit")
        
        print(f"  Name: {name}")
        print(f"  Unit: {unit}")
        print(f"  Currencies: {currencies}")

if __name__ == "__main__":
    diagnose_all()
