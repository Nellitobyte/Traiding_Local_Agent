import os
import uuid
from typing import Any, Dict, Optional

from langchain_core.runnables import RunnableConfig

from src.storage.db import DatabaseManager


def node_agente_trend(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Agente Gestione Operativa (Area 2).
    Valuta coerenza tra bias D1 (EMA 50), struttura H4 su candele chiuse e ADX/RSI.
    """
    market = state.get("market_data", {})

    current_price = float(market.get("price_ask", 0.0) or market.get("price_bid", 0.0))
    ema50_d1 = float(market.get("d1_ema50", 0.0))
    setup_h4 = str(market.get("h4_structure", "NONE"))
    adx_14 = float(market.get("adx_14", 0.0))
    rsi_14 = float(market.get("rsi_14", 50.0))

    trend_d1 = "NEUTRAL"
    if ema50_d1 > 0 and current_price > ema50_d1:
        trend_d1 = "BULLISH"
    elif ema50_d1 > 0 and current_price < ema50_d1:
        trend_d1 = "BEARISH"

    is_valid_setup = False
    if setup_h4 != "SIDEWAYS_CHOPPY":
        if trend_d1 == "BULLISH" and setup_h4 in ("PULLBACK_PINBAR_BULL", "STRONG_TREND_BULL"):
            is_valid_setup = True
        elif trend_d1 == "BEARISH" and setup_h4 in ("PULLBACK_PINBAR_BEAR", "STRONG_TREND_BEAR"):
            is_valid_setup = True

    ema50_dist = float(market.get("ema50_distance_pct", 0.0))
    if ema50_dist == 0.0 and ema50_d1 > 0 and current_price > 0:
        ema50_dist = round(((current_price - ema50_d1) / ema50_d1) * 100.0, 3)

    return {
        "trend_analysis": {
            "trend_d1": trend_d1,
            "setup_h4": setup_h4,
            "adx_14": adx_14,
            "rsi_14": rsi_14,
            "ema50_distance_pct": ema50_dist,
            "is_valid": is_valid_setup,
            "summary": (
                f"Trend D1: {trend_d1} (dist. EMA50: {ema50_dist:+.2f}%). "
                f"Setup H4: {setup_h4} | ADX: {adx_14:.1f} | RSI: {rsi_14:.1f} | "
                f"Valido: {is_valid_setup}"
            ),
        }
    }


def _resolve_db(config: Optional[RunnableConfig]) -> DatabaseManager:
    configurable = (config or {}).get("configurable", {})
    db = configurable.get("db")
    if isinstance(db, DatabaseManager):
        return db
    return DatabaseManager()


def node_agente_journal(
    state: Dict[str, Any],
    config: Optional[RunnableConfig] = None,
) -> Dict[str, Any]:
    """
    Agente Gestione Statistica (Area 3).
    Registra aperture, chiusure e aggiornamenti su SQLite WAL (e opzionale export CSV).
    """
    db = _resolve_db(config)
    exec_result = state.get("execution_result") or {}
    exec_type = exec_result.get("type", "")

    if exec_type == "CLOSE" and exec_result.get("ticket_id"):
        closed = exec_result.get("closure") or {}
        pnl_eur = float(closed.get("pnl_eur", 0.0))
        db.record_trade_close(
            ticket_id=exec_result["ticket_id"],
            exit_price=closed.get("exit_price"),
            pnl_eur=pnl_eur,
            closed_at=closed.get("closed_at") or state.get("current_date"),
            status="CLOSED",
            notes=f"Chiusura dinamica Risk Manager: {exec_result.get('reasoning', '')}",
        )
        msg = f"Chiusura posizione {exec_result['ticket_id']} registrata (PnL: €{pnl_eur:+.2f})."
    elif exec_type == "OPEN" and exec_result.get("ticket_id"):
        decision = state.get("llm_decision", {})
        action = decision.get("action", "HOLD")
        symbol = state.get("current_symbol", "UNKNOWN")
        ticket_id = exec_result["ticket_id"]
        entry_price = float(exec_result.get("entry_price", 0.0))
        db.record_trade_open(
            {
                "id": uuid.uuid4().hex[:8],
                "ticket_id": ticket_id,
                "opened_at": state.get("current_date", ""),
                "symbol": symbol,
                "direction": action,
                "strategy": state.get("trend_analysis", {}).get("setup_h4", "UNKNOWN"),
                "risk_eur": float(decision.get("rischio_eur", 0.0)),
                "size": float(decision.get("size", 0.0)),
                "entry_price": entry_price,
                "sl": float(decision.get("sl", 0.0)),
                "tp": float(decision.get("tp", 0.0)),
                "emotional_state": state.get("internal_analysis", {}).get("reason", "Mindset stabile."),
                "llm_reasoning": decision.get("reasoning", ""),
                "notes": f"Ticket: {ticket_id}",
            }
        )
        msg = f"Operazione {action} su {symbol} (Ticket {ticket_id}) registrata su SQLite."
    elif exec_type == "UPDATE":
        msg = f"Aggiornamento SL/TP per {exec_result.get('ticket_id')} registrato."
    else:
        msg = "Nessuna operazione eseguita da registrare."

    export_csv = os.getenv("TRADING_JOURNAL_PATH", "").strip()
    if export_csv:
        db.export_trades_to_csv(export_csv)

    return {"journal_entry": msg}
