from typing import Any, Dict, Optional

from langchain_core.runnables import RunnableConfig


def _resolve_broker(state: Dict[str, Any], config: Optional[RunnableConfig]):
    configurable = (config or {}).get("configurable", {})
    broker = configurable.get("broker")
    if broker is not None:
        return broker
    return state.get("broker_instance")


def node_agente_esecuzione(
    state: Dict[str, Any],
    config: Optional[RunnableConfig] = None,
) -> Dict[str, Any]:
    """
    Agente di Esecuzione (Area 4).
    Esegue sul broker sia nuovi ordini (llm_decision) sia chiusure/aggiornamenti
    di posizioni aperte (position_decision).
    """
    broker = _resolve_broker(state, config)
    if broker is None:
        return {
            "execution_result": {
                "type": "SKIPPED",
                "reason": "Nessun broker disponibile in RunnableConfig.",
            }
        }

    # 1. Active Position Management Path
    pos_decision = state.get("position_decision") or {}
    pos_action = str(pos_decision.get("action", "")).upper()
    if pos_action in ("CLOSE", "UPDATE"):
        pos_data = state.get("position_data") or {}
        ticket_id = pos_decision.get("ticket_id") or pos_data.get("ticket_id", "")
        if not ticket_id:
            return {"execution_result": {"type": "SKIPPED", "reason": "ticket_id mancante."}}

        if pos_action == "CLOSE":
            direction_to_close = "SELL" if pos_data.get("is_long", True) else "BUY"
            closure = broker.close_position(
                ticket_id,
                direction=direction_to_close,
                size=pos_data.get("size"),
            )
            return {
                "execution_result": {
                    "type": "CLOSE" if closure else "FAILED",
                    "ticket_id": ticket_id,
                    "closure": closure,
                    "reasoning": pos_decision.get("reasoning", ""),
                }
            }

        # UPDATE SL / TP
        market = state.get("market_data", {})
        atr_val = float(market.get("atr", 0.0) or 0.0)
        entry_price = float(pos_data.get("entry_price", 0.0))
        is_long = bool(pos_data.get("is_long", True))
        sl_mult = float(pos_decision.get("sl_atr_multiplier", 1.5) or 1.5)
        tp_mult = float(pos_decision.get("tp_atr_multiplier", 3.0) or 3.0)

        sl_dist = sl_mult * atr_val
        tp_dist = tp_mult * atr_val
        new_sl = (entry_price - sl_dist) if is_long else (entry_price + sl_dist)
        new_tp = (entry_price + tp_dist) if is_long else (entry_price - tp_dist)

        ok = broker.update_position(
            ticket_id,
            sl=round(max(new_sl, 0.0), 5),
            tp=round(max(new_tp, 0.0), 5),
            use_trailing_stop=True,
            trailing_distance=round(sl_dist, 5),
            trailing_step=round(sl_dist / 3.0, 5),
        )
        return {
            "execution_result": {
                "type": "UPDATE" if ok else "FAILED",
                "ticket_id": ticket_id,
                "new_sl": round(new_sl, 5),
                "new_tp": round(new_tp, 5),
                "reasoning": pos_decision.get("reasoning", ""),
            }
        }

    # 2. New Entry Path
    decision = dict(state.get("llm_decision") or {})
    action = str(decision.get("action", "HOLD")).upper()
    if action not in ("BUY", "SELL"):
        return {"execution_result": {"type": "NONE"}}

    size = float(decision.get("size", 0.0))
    if size <= 0:
        return {"execution_result": {"type": "SKIPPED", "reason": "Size <= 0"}}

    symbol = state.get("current_symbol", "UNKNOWN")
    is_long = action == "BUY"
    sl = float(decision.get("sl", 0.0))
    tp = float(decision.get("tp", 0.0))

    try:
        ticket_id = broker.execute_trade(
            symbol=symbol,
            is_long=is_long,
            size=size,
            sl=sl,
            tp=tp,
            guaranteed_stop=bool(decision.get("guaranteed_stop", False)),
            use_trailing_stop=bool(decision.get("use_trailing_stop", False)),
            sl_distance=float(decision.get("sl_distance", 0.0)),
            trailing_step=float(decision.get("trailing_step", 0.0)),
        )
        if ticket_id:
            decision["ticket_id"] = ticket_id
            market = state.get("market_data", {})
            entry_price = float(
                market.get("price_ask", 0.0) if is_long else market.get("price_bid", 0.0)
            )
            return {
                "llm_decision": decision,
                "execution_result": {
                    "type": "OPEN",
                    "ticket_id": ticket_id,
                    "symbol": symbol,
                    "entry_price": entry_price,
                },
            }
    except Exception as exc:
        print(f"[AgenteEsecutore] Eccezione esecuzione ordine su {symbol}: {exc}")

    return {"execution_result": {"type": "FAILED"}}
