from typing import Dict, Any

def node_agente_esecuzione(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Agente di Esecuzione (Area 4).
    Prende la decisione dal LLM e, se è BUY o SELL, invia l'ordine al broker.
    """
    decision = state.get("llm_decision", {})
    action = decision.get("action", "HOLD")
    
    if action == "HOLD":
        return {}
        
    broker = state.get("broker_instance")
    if not broker:
        # Se non c'è il broker nello stato, non possiamo eseguire
        print("[AgenteEsecutore] Attenzione: Nessun broker_instance trovato nello stato. Esecuzione saltata.")
        return {}
        
    symbol = state.get("current_symbol", "UNKNOWN")
    is_long = action == "BUY"
    size = decision.get("size", 0.0)
    sl = decision.get("sl", 0.0)
    tp = decision.get("tp", 0.0)
    guaranteed_stop = decision.get("guaranteed_stop", False)
    use_trailing_stop = decision.get("use_trailing_stop", False)
    sl_distance = decision.get("sl_distance", 0.0)
    trailing_step = decision.get("trailing_step", 10.0)
    
    if size <= 0:
        print("[AgenteEsecutore] Attenzione: Size non valida (<= 0). Esecuzione saltata.")
        return {}
        
    print(f"[AgenteEsecutore] Invio ordine {action} su {symbol} (Size: {size}, SL: {sl}, TP: {tp}, GStop: {guaranteed_stop}, Trailing: {use_trailing_stop})")
    
    try:
        ticket_id = broker.execute_trade(
            symbol=symbol,
            is_long=is_long,
            size=size,
            sl=sl,
            tp=tp,
            guaranteed_stop=guaranteed_stop,
            use_trailing_stop=use_trailing_stop,
            sl_distance=sl_distance,
            trailing_step=trailing_step
        )
        if ticket_id:
            print(f"[AgenteEsecutore] Ordine eseguito con successo! Ticket ID: {ticket_id}")
            # Memorizziamo il ticket_id nella decisione per passarlo al journal
            decision["ticket_id"] = ticket_id
            return {"llm_decision": decision}
        else:
            print("[AgenteEsecutore] Errore: l'esecuzione non ha restituito un ticket_id.")
    except Exception as e:
        print(f"[AgenteEsecutore] Eccezione durante l'esecuzione dell'ordine: {e}")
        
    return {}
