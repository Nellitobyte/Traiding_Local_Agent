import os
import sys
import json
import requests

# Add project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import load_project_env

def debug_session():
    load_project_env()
    
    username = os.getenv("IG_USERNAME")
    password = os.getenv("IG_PASSWORD")
    api_key = os.getenv("IG_API_KEY")
    environment = os.getenv("IG_ENVIRONMENT") or "demo"
    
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
    print(f"Session Response status code: {response.status_code}")
    try:
        data = response.json()
        print(f"Session JSON:\n{json.dumps(data, indent=2)}")
        print(f"Headers:\n{json.dumps(dict(response.headers), indent=2)}")
    except Exception as e:
        print(f"Failed to parse session response: {e}")

if __name__ == "__main__":
    debug_session()
