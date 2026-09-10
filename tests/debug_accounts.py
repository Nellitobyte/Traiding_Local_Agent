import os
import sys

# Add root directory to path to import src
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import load_project_env
from src.interfaces.ig_client import IGClient

def debug_accounts():
    load_project_env()
    client = IGClient()
    
    response = client._request("GET", "accounts", version="1")
    print("Accounts Response code:", response.status_code)
    try:
        data = response.json()
        print("Accounts Response JSON:")
        for acc in data.get("accounts", []):
            print(f"Account ID: {acc.get('accountId')}")
            print(f"  Name: {acc.get('accountName')}")
            print(f"  Alias: {acc.get('accountAlias')}")
            print(f"  Status: {acc.get('status')}")
            print(f"  Account Type: {acc.get('accountType')}")
            print(f"  Preferred: {acc.get('preferred')}")
            print(f"  Balance: {acc.get('balance')}")
            print(f"  Currency: {acc.get('currency')}")
            print(f"  Can Trade: {acc.get('canTrade')}")
    except Exception as e:
        print("Failed to parse accounts response:", e)

if __name__ == "__main__":
    debug_accounts()
