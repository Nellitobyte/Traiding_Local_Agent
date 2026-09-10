import os
import csv
import uuid
from typing import Dict, Any


def node_agente_trend(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Agente Gestione Operativa (Area 2).
    Analizza la struttura a mercato (Trend D1 e Setup H4).
    """
    market = state.get("market_data", {})

    current_price = market.get("price_ask", 0.0)
    ema50_d1 = market.get("d1_ema50", 0.0)
    setup_h4 = market.get("h4_structure", "NONE")

    # Identificazione del Trend D1
    trend_d1 = "NEUTRAL"
    if current_price > ema50_d1:
        trend_d1 = "BULLISH"
    elif current_price < ema50_d1:
        trend_d1 = "BEARISH"

    # Verifica validità setup
    is_valid_setup = False
    if trend_d1 == "BULLISH" and setup_h4 in ["PULLBACK_PINBAR_BULL", "STRONG_TREND_BULL"]:
        is_valid_setup = True
    elif trend_d1 == "BEARISH" and setup_h4 in ["PULLBACK_PINBAR_BEAR", "STRONG_TREND_BEAR"]:
        is_valid_setup = True

    trend_analysis = {
        "trend_d1": trend_d1,
        "setup_h4": setup_h4,
        "is_valid": is_valid_setup,
        "summary": (
            f"Trend D1 è {trend_d1}. Setup H4 rilevato: {setup_h4}. "
            f"Condizione per entrare: {is_valid_setup}"
        )
    }

    return {"trend_analysis": trend_analysis}


def node_agente_journal(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Agente Gestione Statistica (Area 3).
    Formatta la decisione e la salva sul Trading Journal (CSV).
    """
    decision = state.get("llm_decision", {})
    action = decision.get("action", "HOLD")

    # Resolve project root dynamically and obtain the target journal path
    project_root = os.path.dirname(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    )
    env_path = os.getenv("TRADING_JOURNAL_PATH", "data/trading_journal.csv")

    if os.path.isabs(env_path):
        file_path = env_path
    else:
        file_path = os.path.abspath(os.path.join(project_root, env_path))

    file_exists = os.path.isfile(file_path)

    headers = [
        "ID", "Data_Ora", "Asset", "Dir.", "Strategia", "Rischio_EUR",
        "Size", "StopLoss", "TakeProfit", "Esito_EUR", "Esito_R",
        "Stato_Emotivo", "Motivazione_LLM", "Note_Errori"
    ]

    write_headers = True
    if file_exists:
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                reader = csv.reader(f)
                first_row = next(reader, None)
                if first_row == headers:
                    write_headers = False
        except Exception:
            pass

    # Ensure the parent directory and the file with headers exist
    try:
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        if write_headers:
            with open(file_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(headers)
    except Exception as e:
        return {"journal_entry": f"Errore nella creazione del Journal: {e}"}

    if action == "HOLD":
        # Non registriamo nulla se non entriamo a mercato
        return {
            "journal_entry": (
                "Nessuna operazione da registrare. Journal pronto/esistente."
            )
        }

    # Preparazione riga CSV con ID unico e campi esito vuoti
    unique_id = uuid.uuid4().hex[:8]
    date = state.get("current_date", "UNKNOWN")
    symbol = state.get("current_symbol", "UNKNOWN")
    strategy = state.get("trend_analysis", {}).get("setup_h4", "UNKNOWN")
    rischio_eur = decision.get("rischio_eur", 0.0)
    size = decision.get("size", 0.0)
    sl = decision.get("sl", 0.0)
    tp = decision.get("tp", 0.0)
    esito_eur = ""
    esito_r = ""
    stato_emotivo = state.get("internal_analysis", {}).get(
        "reason", "Mindset stabile."
    )
    motivazione_llm = decision.get("reasoning", "")
    ticket_id = decision.get("ticket_id", "")
    note_errori = f"Ticket Broker: {ticket_id}" if ticket_id else ""

    row_data = [
        unique_id, date, symbol, action, strategy, rischio_eur,
        size, sl, tp, esito_eur, esito_r, stato_emotivo, motivazione_llm,
        note_errori
    ]

    try:
        with open(file_path, "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(row_data)

        entry_msg = f"Operazione {action} su {symbol} registrata nel Journal."
    except Exception as e:
        entry_msg = f"Errore nel salvataggio sul Journal: {e}"

    return {"journal_entry": entry_msg}
