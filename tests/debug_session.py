import os
import sys
import requests

# Add root directory to path to import src
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import load_project_env

def debug_session():
    load_project_env()
    
    username = os.getenv("IG_USERNAME")
    password = os.getenv("IG_PASSWORD")
    api_key = os.getenv("IG_API_KEY")
    environment = os.getenv("IG_ENVIRONMENT", "demo")
    
    if environment == "demo":
        base_url = "https://demo-api.ig.com/gateway/deal"
    else:
        base_url = "https://api.ig.com/gateway/deal"
        
    url = f"{base_url}/session"
    headers = {
        "VERSION": "2",
        "X-IG-API-KEY": api_key,
        "Content-Type": "application/json"
    }
    payload = {
        "identifier": username,
        "password": password
    }

    response = requests.post(url, json=payload, headers=headers)
    print("Session Response Code:", response.status_code)
    try:
        data = response.json()
        print("Session Response JSON:")
        for k, v in data.items():
            if k == "accountInfo":
                print(f"  {k}: {v}")
            elif k == "accounts":
                print(f"  {k}:")
                for acc in v:
                    print(f"    {acc}")
            else:
                print(f"  {k}: {v}")
    except Exception as e:
        print("Failed to parse response:", e)

if __name__ == "__main__":
    debug_session()
