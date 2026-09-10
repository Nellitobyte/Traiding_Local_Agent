import os
import sys
import json
import time
import requests
from dotenv import load_dotenv

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__))))
load_dotenv(os.path.join(os.path.dirname(__file__), '..', 'configs', '.env'))

def main():
    api_key = os.getenv("BROKER_API_KEY")
    username = os.getenv("BROKER_USERNAME")
    password = os.getenv("BROKER_PASSWORD")
    base_url = "https://demo.api.broker.com/v1"

    if not api_key or not username or not password:
        print("[AVVISO] Credenziali Broker non configurate in configs/.env. Diagnostica saltata.")
        return

    auth_res = requests.post(
        f"{base_url}/session",
        json={"identifier": username, "password": password},
        headers={"VERSION": "2", "X-API-KEY": api_key, "Content-Type": "application/json"}
    )
    print(f"Auth: {auth_res.status_code}, Account: {auth_res.json().get('currentAccountId')}")
    cst = auth_res.headers.get("CST")
    xst = auth_res.headers.get("X-SECURITY-TOKEN")

    def h(ver="1"):
        return {"VERSION": ver, "X-API-KEY": api_key, "CST": cst, "X-SECURITY-TOKEN": xst,
                "Content-Type": "application/json", "Accept": "application/json; charset=UTF-8"}

    # Test with GBP/USD CFD - the one that worked yesterday with old key
    epic = "CS.D.GBPUSD.CFD.IP"
    payload = {
        "epic": epic,
        "expiry": "DFB",
        "direction": "BUY",
        "size": 0.5,
        "orderType": "MARKET",
        "guaranteedStop": False,
        "currencyCode": "EUR",
        "forceOpen": True,
    }
    print(f"\nOrder attempt on {epic}")
    trade_res = requests.post(f"{base_url}/positions/otc", json=payload, headers=h("2"))
    print(f"HTTP: {trade_res.status_code}")
    trade_data = trade_res.json()
    deal_ref = trade_data.get("dealReference")
    if deal_ref:
        time.sleep(3)
        confirm_res = requests.get(f"{base_url}/confirms/{deal_ref}", headers=h("1"))
        c = confirm_res.json()
        print("FULL CONFIRM RESPONSE:")
        print(json.dumps(c, indent=2))

    # Also check all response headers from the trade request
    print("\nTrade Response Headers:")
    for key, val in trade_res.headers.items():
        print(f"  {key}: {val}")


if __name__ == "__main__":
    main()
