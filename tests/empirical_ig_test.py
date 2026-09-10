import os
import sys

# Add root directory to path to import src
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import load_project_env  # noqa: E402
from src.interfaces.ig_client import IGClient  # noqa: E402
from src.tools.gestione_matematica import calcola_risk_reward  # noqa: E402


def test_empirical_ig_integration():
    print("=== STARTING EMPIRICAL IG INTEGRATION TEST ===")

    # 1. Load environment variables
    env_path = load_project_env()
    print(f"Loaded environment variables from: {env_path}")

    # Print variables to check (masking sensitive info)
    username = os.getenv("IG_USERNAME")
    api_key = os.getenv("IG_API_KEY")
    environment = os.getenv("IG_ENVIRONMENT", "demo")

    if not username or not api_key:
        import pytest
        pytest.skip("Live IG credentials not configured in environment")

    print(f"IG_USERNAME: {username}")
    print(f"IG_API_KEY: {api_key[:6] if api_key else ''}...{api_key[-6:] if api_key else ''}")
    print(f"IG_ENVIRONMENT: {environment}")

    # 2. Instantiate IGClient (this triggers authentication)
    print("\n--- Instantiating IGClient ---")
    try:
        client = IGClient()
        cst_ok = client.cst_token is not None
        sec_ok = client.x_sec_token is not None
        print(
            f"Authentication response: CST={cst_ok}, "
            f"X-SECURITY-TOKEN={sec_ok}"
        )
        if not client.cst_token or not client.x_sec_token:
            print("Authentication failed: tokens are empty.")
            return False
    except Exception as e:
        print(f"Failed to instantiate or authenticate: {e}")
        return False

    # 3. Check Account Balance
    print("\n--- Checking Account Balance ---")
    try:
        balance = client.get_account_balance()
        print(f"Account Balance: {balance} EUR")
    except Exception as e:
        print(f"Failed to get account balance: {e}")
        return False

    # 4. Fetch Current Prices for EUR/USD
    symbol = "EUR/USD"
    print(f"\n--- Checking Current Prices for {symbol} ---")
    try:
        prices = client.get_current_price(symbol)
        bid = prices.get("bid", 0.0)
        ask = prices.get("ask", 0.0)
        print(f"Bid: {bid} | Ask: {ask}")
        if bid <= 0.0 or ask <= 0.0:
            print("Invalid prices returned.")
            return False
    except Exception as e:
        print(f"Failed to get prices: {e}")
        return False

    # 5. Verify dynamic pip size math
    print("\n--- Verifying Dynamic pip_size Math ---")

    # Test cases to evaluate pip_size matching agent's logic:
    test_cases = [
        ("EUR/USD", ask, "BUY"),
        ("USD/JPY", 158.23, "BUY"),
        ("GOLD", 2330.50, "BUY"),
        ("S&P 500", 5430.25, "BUY")
    ]

    for sym, price, action in test_cases:
        is_jpy = "JPY" in sym.upper()
        if is_jpy:
            pip_size = 1.0 if price > 1000.0 else 0.01
        else:
            pip_size = 1.0 if price > 10.0 else 0.0001

        sl_distance = 20.0
        tp_distance = 50.0

        if action == "BUY":
            sl_price = price - (sl_distance * pip_size)
            tp_price = price + (tp_distance * pip_size)
            is_long = True
        else:
            sl_price = price + (sl_distance * pip_size)
            tp_price = price - (tp_distance * pip_size)
            is_long = False

        rr = calcola_risk_reward(price, sl_price, tp_price, is_long=is_long)
        print(
            f"Symbol: {sym:<10} | Price: {price:<8} | "
            f"pip_size: {pip_size:<8} | SL Price: {sl_price:<10.5f} | "
            f"TP Price: {tp_price:<10.5f} | R:R: {rr}"
        )

    # For EUR/USD specifically, let's calculate trade parameters
    is_jpy = "JPY" in symbol.upper()
    pip_size = 0.01 if is_jpy else 0.0001

    # Let's execute a BUY trade of min size
    sl_distance = 25.0
    tp_distance = 60.0

    sl_price = round(ask - (sl_distance * pip_size), 5)
    tp_price = round(ask + (tp_distance * pip_size), 5)

    # Standard min size for EUR/USD on CFD is usually 0.5 or 1 or 2
    # Let's try 1.0
    trade_size = 1.0
    print("\n--- Submitting EUR/USD BUY order ---")
    print(
        f"Direction: BUY | Size: {trade_size} | Entry Ask: {ask} | "
        f"SL: {sl_price} | TP: {tp_price}"
    )

    deal_id = ""
    try:
        deal_id = client.execute_trade(
            symbol=symbol,
            is_long=True,
            size=trade_size,
            sl=sl_price,
            tp=tp_price
        )
        print(f"Order executed! ticket_id (dealId): {deal_id}")
    except Exception as e:
        print(f"Order execution failed with exception: {e}")

    if not deal_id:
        print(
            "Verification FAILED: Could not submit order "
            "or retrieve ticket_id."
        )
        return False

    print("Verification PASSED: Order successfully submitted.")

    # 6. Retrieve open positions to check if it's visible
    print("\n--- Checking Open Positions ---")
    positions = client.get_open_positions()
    print(f"Active positions count: {len(positions)}")
    found_pos = False
    for pos in positions:
        print(f"Position: {pos}")
        if pos.get("ticket_id") == deal_id:
            found_pos = True

    if found_pos:
        print("Confirmed: Position is visible in open positions list.")
    else:
        print(
            "Warning: Position not found in open positions list "
            "(might be filled or closed instantly)."
        )

    # 7. Close the opened position to keep the account clean
    print(f"\n--- Closing position {deal_id} ---")
    try:
        closed = client.close_position(deal_id)
        print(f"Position closed status: {closed}")
    except Exception as e:
        print(f"Failed to close position: {e}")

    print("\n=== EMPIRICAL IG INTEGRATION TEST COMPLETED ===")
    return True


if __name__ == "__main__":
    test_empirical_ig_integration()
