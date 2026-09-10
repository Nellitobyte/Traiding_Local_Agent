from typing import Dict, Any
from datetime import datetime
import datetime as dt_module
from src.config import (
    get_max_open_positions,
    get_max_daily_drawdown_pct,
    get_max_consecutive_losses
)

def normalize_symbol(symbol: str) -> str:
    if not symbol:
        return ""
    if symbol.count(".") >= 2:
        parts = symbol.split(".")
        if len(parts) > 2:
            symbol = parts[2]
    symbol = symbol.split(".")[0]
    for char in ["/", "-", " ", "_"]:
        symbol = symbol.replace(char, "")
    return symbol.upper()


def node_agente_interne(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Agente Gestione Emotiva e Comportamentale (Area 4).
    Analizza lo stato del conto per prevenire revenge trading o
    operazioni emotive.
    I limiti sono configurabili via .env.
    """
    account = state.get("account_state", {})

    consecutive_losses = account.get("consecutive_losses_today", 0)
    daily_drawdown_pct = account.get("daily_drawdown_pct", 0.0)
    overall_drawdown_pct = account.get(
        "overall_drawdown_pct", account.get("drawdown_pct", 0.0)
    )
    positions_count = len(account.get("open_positions", []))

    max_open_pos = get_max_open_positions()
    max_daily_dd = get_max_daily_drawdown_pct()
    max_cons_losses = get_max_consecutive_losses()

    is_blocked = False
    reasons = []

    # Daily time cutoff check (21:00:00)
    current_date_str = state.get("current_date")
    if current_date_str:
        try:
            dt = dt_module.datetime.strptime(current_date_str, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            dt = datetime.now()
    else:
        dt = datetime.now()

    if dt.hour >= 21:
        is_blocked = True
        reasons.append(
            f"Regola Temporale Violata: Orario corrente {dt.strftime('%H:%M:%S')} superato o pari al cutoff (21:00:00)."
        )

    if consecutive_losses >= max_cons_losses:
        is_blocked = True
        reasons.append(
            f"Regola Emotiva Violata: {consecutive_losses} perdite "
            f"consecutive rilevate. Limite massimo: {max_cons_losses}."
        )

    if daily_drawdown_pct >= max_daily_dd:
        is_blocked = True
        reasons.append(
            f"Regola Rischio Violata: Drawdown giornaliero del "
            f"{daily_drawdown_pct}% supera il limite di guardia ({max_daily_dd}%)."
        )

    if overall_drawdown_pct >= 30.0:
        is_blocked = True
        reasons.append(
            f"Regola Rischio Violata: Drawdown complessivo del "
            f"{overall_drawdown_pct}% supera il limite massimo (30.0%)."
        )

    if positions_count >= max_open_pos:
        is_blocked = True
        reasons.append(
            f"Regola Operativa Violata: Limite posizioni contemporanee raggiunto ({positions_count}/{max_open_pos})."
        )

    # R2: Prevention of Multiple Trading on Same Asset
    current_symbol = state.get("current_symbol") or state.get("symbol")
    if current_symbol:
        normalized_current = normalize_symbol(current_symbol)
        open_positions = account.get("open_positions", [])
        for pos in open_positions:
            pos_symbol = pos.get("symbol")
            if (
                pos_symbol
                and normalize_symbol(pos_symbol) == normalized_current
            ):
                is_blocked = True
                reasons.append(
                    f"Regola Operativa Violata: Posizione già aperta per "
                    f"l'asset {current_symbol} (rilevata corrispondenza "
                    f"con {pos_symbol})."
                )

    overall_drawdown_warning = overall_drawdown_pct >= 15.0

    internal_analysis = {
        "is_blocked": is_blocked,
        "overall_drawdown_warning": overall_drawdown_warning,
        "reason": (
            " | ".join(reasons)
            if is_blocked
            else "Nessun blocco emotivo. Mindset stabile."
        )
    }

    return {"internal_analysis": internal_analysis}
