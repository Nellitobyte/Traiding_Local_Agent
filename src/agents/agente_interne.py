import datetime as dt_module
from datetime import datetime
from typing import Any, Dict

from src.config import get_app_config
from src.models.assets import normalize_symbol


def node_agente_interne(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Agente Gestione Emotiva e Comportamentale (Area 4).
    Verifica drawdown, perdite consecutive, limite posizioni, cutoff orario
    (rispettando h24_mode) e duplicazione sull'asset.
    """
    cfg = get_app_config()
    account = state.get("account_state", {})

    consecutive_losses = int(account.get("consecutive_losses_today", 0))
    daily_drawdown_pct = float(account.get("daily_drawdown_pct", 0.0))
    overall_drawdown_pct = float(
        account.get("overall_drawdown_pct", account.get("drawdown_pct", 0.0))
    )
    open_positions = account.get("open_positions", [])
    positions_count = len(open_positions)
    h24_mode = bool(state.get("h24_mode", False))

    is_blocked = False
    reasons = []

    current_date_str = state.get("current_date")
    if current_date_str:
        dt = None
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
            try:
                dt = dt_module.datetime.strptime(current_date_str[:19], fmt)
                break
            except ValueError:
                continue
        if dt is None:
            dt = datetime.now()
    else:
        dt = datetime.now()

    if not h24_mode and dt.hour >= 21:
        is_blocked = True
        reasons.append(
            f"Regola Temporale Violata: Orario {dt.strftime('%H:%M:%S')} >= cutoff 21:00 (H24 disattivo)."
        )

    if consecutive_losses >= cfg.max_consecutive_losses:
        is_blocked = True
        reasons.append(
            f"Regola Emotiva Violata: {consecutive_losses} perdite consecutive "
            f"(limite: {cfg.max_consecutive_losses})."
        )

    if daily_drawdown_pct >= cfg.max_daily_drawdown_pct:
        is_blocked = True
        reasons.append(
            f"Regola Rischio Violata: Drawdown giornaliero {daily_drawdown_pct:.2f}% "
            f">= limite {cfg.max_daily_drawdown_pct:.2f}%."
        )

    if overall_drawdown_pct >= cfg.max_overall_drawdown_pct:
        is_blocked = True
        reasons.append(
            f"Regola Rischio Violata: Drawdown complessivo {overall_drawdown_pct:.2f}% "
            f">= limite {cfg.max_overall_drawdown_pct:.2f}%."
        )

    if positions_count >= cfg.max_open_positions:
        is_blocked = True
        reasons.append(
            f"Regola Operativa Violata: Limite posizioni raggiunto ({positions_count}/{cfg.max_open_positions})."
        )

    current_symbol = state.get("current_symbol") or state.get("symbol") or ""
    normalized_current = normalize_symbol(current_symbol)
    has_open_pos = False
    if normalized_current:
        for pos in open_positions:
            pos_symbol = pos.get("symbol", "")
            if pos_symbol and normalize_symbol(pos_symbol) == normalized_current:
                has_open_pos = True
                if not state.get("position_data"):
                    is_blocked = True
                    reasons.append(
                        f"Regola Operativa Violata: Posizione già aperta per {current_symbol}."
                    )
                break

    overall_drawdown_warning = overall_drawdown_pct >= cfg.warning_overall_drawdown_pct

    return {
        "internal_analysis": {
            "is_blocked": is_blocked,
            "has_open_position": has_open_pos,
            "overall_drawdown_warning": overall_drawdown_warning,
            "reason": " | ".join(reasons) if is_blocked else "Nessun blocco emotivo. Mindset stabile.",
        }
    }
