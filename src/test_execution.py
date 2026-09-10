"""
Test singolo e pulito per verificare se il bot può ora piazzare ordini.
Usa l'LiveBrokerClient corretto con currencyCode=EUR e _method=DELETE per le chiusure.
"""
import os
import sys
import time

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.config import load_project_env
load_project_env()

from src.interfaces.live_broker import LiveBrokerClient


def main():
    print("=== INIZIALIZZAZIONE ===")
    if not os.getenv("BROKER_API_KEY") or not os.getenv("BROKER_USERNAME"):
        print("[AVVISO] Credenziali Broker non configurate in configs/.env. Esecuzione saltata.")
        return

    client = LiveBrokerClient()

    balance = client.get_account_balance()
    print(f"Saldo: {balance} EUR")

    # Test 1: Prezzo di mercato (lettura)
    print("\n=== TEST LETTURA PREZZI ===")
    from src.tools.technical_analysis import SYMBOL_MAP
    for symbol in SYMBOL_MAP:
        prices = client.get_current_price(symbol)
        epic = client._get_epic(symbol)
        print(f"  {symbol} ({epic}): Bid={prices['bid']}, Ask={prices['ask']}")
        time.sleep(0.5)

    # Test 2: Singolo ordine su S&P 500
    print("\n=== TEST SINGOLO ORDINE: S&P 500 ===")
    deal_id = client.execute_trade(
        symbol="S&P 500",
        is_long=True,
        size=1.0,
        sl=0,
        tp=0
    )
    if deal_id:
        print(f"  [OK] SUCCESSO! Deal ID: {deal_id}")
        time.sleep(2)
        # Chiudi subito
        closed = client.close_position(deal_id, direction="SELL", size=1.0)
        print(f"  Chiusura: {'[OK] FATTO' if closed else '[X] FALLITA'}")
    else:
        print("  [X] ORDINE RIFIUTATO")
        print("  Il server Demo potrebbe avere un blocco temporaneo.")
        print("  Riprova tra qualche ora oppure verifica manualmente")
        print("  piazzando un ordine dalla piattaforma web del broker.")

    # Test 3: Posizioni aperte
    print("\n=== POSIZIONI APERTE ===")
    positions = client.get_open_positions()
    print(f"Totale: {len(positions)}")
    for p in positions:
        print(f"  {p['symbol']}: {'LONG' if p['is_long'] else 'SHORT'}, size={p['size']}, dealId={p['ticket_id']}")


if __name__ == "__main__":
    main()
