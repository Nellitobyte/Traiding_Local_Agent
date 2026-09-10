import os
from typing import Dict, Any
from pydantic import BaseModel, Field
from langchain_core.prompts import PromptTemplate
from src.agents.llm_decisionale import get_llm

class PositionManagementDecision(BaseModel):
    action: str = Field(
        description="Azione da eseguire: HOLD, CLOSE, o UPDATE"
    )
    reasoning: str = Field(
        description="Spiegazione dettagliata della decisione"
    )
    sl_atr_multiplier: float = Field(
        default=0.0,
        description="Se action è UPDATE, il moltiplicatore ATR per il nuovo Stop Loss (0 se non va cambiato)"
    )
    tp_atr_multiplier: float = Field(
        default=0.0,
        description="Se action è UPDATE, il moltiplicatore ATR per il nuovo Take Profit (0 se non va cambiato)"
    )

def node_llm_gestione_posizione(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Agente per la gestione delle posizioni aperte.
    Valuta se chiuderle prematuramente o se aggiornare SL/TP mancanti.
    """
    position = state.get("position_data", {})
    market_context = state.get("market_data", {})
    external = state.get("external_analysis", {})
    
    symbol = position.get("symbol", "UNKNOWN")
    is_long = position.get("is_long", True)
    direction_str = "LONG (BUY)" if is_long else "SHORT (SELL)"
    entry_price = position.get("entry_price", 0.0)
    current_price = position.get("current_price", 0.0)
    sl = position.get("sl", 0.0)
    tp = position.get("tp", 0.0)
    
    # Simple profit calculation se pip_value is known
    if is_long:
        points_diff = current_price - entry_price
    else:
        points_diff = entry_price - current_price
        
    profit_points = points_diff
    
    # Context info
    trend_d1 = market_context.get("d1_ema50", "N/A")
    if trend_d1 != "N/A" and current_price > 0:
        d1_trend_str = "BULLISH" if current_price > float(trend_d1) else "BEARISH"
    else:
        d1_trend_str = "SCONOSCIUTO"
        
    h4_structure = market_context.get("h4_structure", "N/A")
    atr = market_context.get("atr", 100.0)
    
    missing_sl = sl <= 0.0
    missing_tp = tp <= 0.0

    prompt = PromptTemplate.from_template(
        """Sei un Risk Manager istituzionale. Il tuo compito è valutare una posizione attualmente APERTA sul mercato e decidere se mantenerla, chiuderla per emergenza, o aggiornarne i parametri se mancanti.
        Rispondi esclusivamente in formato JSON aderendo strettamente a queste regole.

        DATI DELLA POSIZIONE ({symbol}):
        - Direzione: {direction}
        - Prezzo Ingresso: {entry_price}
        - Prezzo Attuale: {current_price}
        - P/L Attuale (punti): {profit_points}
        - Stop Loss Impostato: {sl} (Mancante: {missing_sl})
        - Take Profit Impostato: {tp} (Mancante: {missing_tp})

        CONTESTO DI MERCATO:
        - Trend D1: {d1_trend_str}
        - Setup H4: {h4_structure}
        - ATR (Volatilità giornaliera punti): {atr}
        - Notizie Macro (Esterna): {external}

        REGOLE DECISIONALI:
        1. SE il trend D1 è fortemente contrario alla posizione (es. LONG ma Trend D1 BEARISH) E c'è una perdita in corso consistente (P/L < -0.5 ATR), DEVI restituire 'CLOSE' per tagliare le perdite.
        2. SE la posizione manca di Stop Loss (Mancante: True), è molto pericoloso! DEVI restituire 'UPDATE' fornendo un 'sl_atr_multiplier' sicuro (es. 1.5) e un 'tp_atr_multiplier' (es. 3.0) per metterla in sicurezza.
        3. SE la posizione sta generando un ottimo profitto (es. > 2 ATR) E il trend si sta esaurendo, considera 'CLOSE' per prendere profitto anticipato.
        4. In tutti gli altri casi "regolari" (es. posizione coperta, in gain normale, trend a favore), restituisci 'HOLD'.
        5. Nel campo "action" usa unicamente "HOLD", "CLOSE" o "UPDATE".

        Se usi UPDATE, specifica sl_atr_multiplier e tp_atr_multiplier in modo ragionevole. Altrimenti lasciali a 0.
        """
    )
    
    llm = get_llm()
    structured_llm = llm.with_structured_output(PositionManagementDecision)
    chain = prompt | structured_llm
    
    try:
        decision_obj = chain.invoke({
            "symbol": symbol,
            "direction": direction_str,
            "entry_price": entry_price,
            "current_price": current_price,
            "profit_points": profit_points,
            "sl": sl,
            "missing_sl": missing_sl,
            "tp": tp,
            "missing_tp": missing_tp,
            "d1_trend_str": d1_trend_str,
            "h4_structure": h4_structure,
            "atr": atr,
            "external": str(external.get("reason", "Nessuna notizia rilevante"))
        })
        
        return {
            "position_decision": {
                "ticket_id": position.get("ticket_id"),
                "action": decision_obj.action,
                "reasoning": decision_obj.reasoning,
                "sl_atr_multiplier": decision_obj.sl_atr_multiplier,
                "tp_atr_multiplier": decision_obj.tp_atr_multiplier
            }
        }
    except Exception as e:
        print(f"[RiskManager] Errore valutazione posizione {position.get('ticket_id')}: {e}")
        return {
            "position_decision": {
                "ticket_id": position.get("ticket_id"),
                "action": "HOLD",
                "reasoning": f"Errore interno: {e}"
            }
        }
