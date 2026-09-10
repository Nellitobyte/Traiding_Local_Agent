import os
import csv
from datetime import datetime, timezone
import json
from src.interfaces.live_broker import LiveBrokerClient

def sync_journal(broker: LiveBrokerClient, journal_path: str):
    """
    Legge il trading_journal.csv, trova i trade senza Esito_EUR (aperti),
    verifica sul broker se sono stati chiusi e aggiorna il CSV con il PnL.
    """
    if not os.path.exists(journal_path):
        return

    # 1. Legge il CSV
    rows = []
    headers = []
    with open(journal_path, "r", encoding="utf-8") as f:
        reader = csv.reader(f)
        try:
            headers = next(reader)
        except StopIteration:
            return
        for row in reader:
            rows.append(row)

    if not rows:
        return

    # Trova le colonne necessarie
    try:
        idx_esito_eur = headers.index("Esito_EUR")
        idx_note = headers.index("Note_Errori")
        idx_date = headers.index("Data_Ora")
    except ValueError:
        print("[Sync] Errore: Colonne necessarie non trovate nel CSV.")
        return

    open_trades_indices = [
        i for i, r in enumerate(rows) 
        if r[idx_esito_eur].strip() == "" and "Ticket Broker:" in r[idx_note]
    ]

    if not open_trades_indices:
        return  # Nessun trade aperto da aggiornare

    print(f"[Sync] Trovati {len(open_trades_indices)} trade aperti nel Journal. Verifica chiusura in corso...")

    # Fetch broker data
    activities = broker.get_recent_activity(days=5)
    transactions = broker.get_recent_transactions(days=5)

    updated = False

    for i in open_trades_indices:
        row = rows[i]
        ticket_note = row[idx_note]
        # Estrai il ticket ID originale (es. "Ticket Broker: ST96W4AC" -> "ST96W4AC")
        original_ticket = ticket_note.replace("Ticket Broker:", "").strip()

        # Cerchiamo nell'activity un evento di chiusura per questo ticket
        # L'activity di chiusura ha description "Posizioni chiuse: ST96W4AC" o simili
        closing_activity = None
        for act in activities:
            desc = act.get("description", "")
            if f"chiuse: {original_ticket}" in desc or f"chiusa: {original_ticket}" in desc:
                closing_activity = act
                break
        
        if closing_activity:
            # Abbiamo trovato la chiusura. Il dealId della chiusura ci serve per trovare la transazione finanziaria
            closing_deal_id = closing_activity.get("dealId", "")
            # Il broker spesso aggiunge un prefisso in activity (es. DIAAAAXST99JWAP) ma usa il suffisso corto (ST99JWAP) in transactions
            short_close_id = closing_deal_id[-8:] if len(closing_deal_id) > 8 else closing_deal_id
            
            # Cerca nella transazioni
            pnl_str = ""
            for t in transactions:
                ref = t.get("reference", "")
                if ref == short_close_id or ref == closing_deal_id:
                    pnl_str = t.get("profitAndLoss", "0")
                    break
            
            if pnl_str:
                # Estrai il valore numerico rimuovendo la valuta (es. "E-618.76" -> "-618.76")
                pnl_val = "".join([c for c in pnl_str if c.isdigit() or c in ".-"])
                try:
                    pnl_float = float(pnl_val)
                    row[idx_esito_eur] = str(pnl_float)
                    updated = True
                    print(f"[Sync] Trade {original_ticket} chiuso con PnL: {pnl_float}")
                except ValueError:
                    pass

    # Se abbiamo aggiornato qualcosa, riscriviamo il CSV
    if updated:
        with open(journal_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            writer.writerows(rows)
        print("[Sync] Journal aggiornato con successo.")


def get_daily_metrics(journal_path: str, balance: float) -> dict:
    """
    Calcola le perdite consecutive di oggi e il drawdown odierno 
    leggendo esclusivamente il trading_journal.csv.
    """
    default_metrics = {
        "consecutive_losses_today": 0,
        "daily_drawdown_pct": 0.0
    }

    if not os.path.exists(journal_path):
        return default_metrics

    today_str = datetime.now().strftime("%Y-%m-%d")
    consecutive_losses = 0
    total_daily_loss = 0.0

    with open(journal_path, "r", encoding="utf-8") as f:
        reader = csv.reader(f)
        try:
            headers = next(reader)
            idx_date = headers.index("Data_Ora")
            idx_esito = headers.index("Esito_EUR")
        except (StopIteration, ValueError):
            return default_metrics
        
        for row in reader:
            if len(row) <= max(idx_date, idx_esito):
                continue
            
            date_val = row[idx_date]
            esito_val = row[idx_esito]

            # Consideriamo solo i trade di oggi
            if date_val.startswith(today_str) and esito_val.strip() != "":
                try:
                    pnl = float(esito_val)
                    if pnl < 0:
                        consecutive_losses += 1
                        total_daily_loss += abs(pnl)
                    else:
                        # Se c'è una vincita, si azzerano le perdite consecutive
                        consecutive_losses = 0
                except ValueError:
                    pass

    daily_dd_pct = (total_daily_loss / balance * 100) if balance > 0 else 0.0

    return {
        "consecutive_losses_today": consecutive_losses,
        "daily_drawdown_pct": round(daily_dd_pct, 2)
    }
