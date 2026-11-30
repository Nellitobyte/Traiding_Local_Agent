from typing import Any, Dict, Literal

from langchain_core.prompts import PromptTemplate
from pydantic import BaseModel, Field

from src.agents.llm_decisionale import get_llm


class PositionManagementDecision(BaseModel):
    action: Literal["HOLD", "CLOSE", "UPDATE"] = Field(
        description="Azione da eseguire: HOLD, CLOSE, o UPDATE"
    )
    reasoning: str = Field(
        min_length=5,
        description="Spiegazione dettagliata della decisione",
    )
    sl_atr_multiplier: float = Field(
        default=0.0,
        ge=0.0,
        le=5.0,
        description="Se UPDATE, moltiplicatore ATR per nuovo Stop Loss",
    )
    tp_atr_multiplier: float = Field(
        default=0.0,
        ge=0.0,
        le=15.0,
        description="Se UPDATE, moltiplicatore ATR per nuovo Take Profit",
    )


def _rule_based_position_management(
    *,
    is_long: bool,
    profit_points: float,
    atr: float,
    d1_trend_str: str,
    missing_sl: bool,
    rsi_14: float,
) -> PositionManagementDecision:
    if missing_sl:
        return PositionManagementDecision(
            action="UPDATE",
            reasoning="[RuleBased] Stop Loss assente su posizione attiva: applicazione protezione 1.5x ATR.",
            sl_atr_multiplier=1.5,
            tp_atr_multiplier=3.0,
        )

    trend_against = (is_long and d1_trend_str == "BEARISH") or (
        (not is_long) and d1_trend_str == "BULLISH"
    )
    if atr > 0 and trend_against and profit_points < (-0.5 * atr):
        return PositionManagementDecision(
            action="CLOSE",
            reasoning=(
                f"[RuleBased] Inversione trend D1 ({d1_trend_str}) contro la posizione "
                f"con perdita > 0.5x ATR. Chiusura difensiva."
            ),
        )

    if atr > 0 and profit_points > (2.5 * atr):
        exhausted = (is_long and rsi_14 >= 78.0) or ((not is_long) and rsi_14 <= 22.0)
        if exhausted:
            return PositionManagementDecision(
                action="CLOSE",
                reasoning=f"[RuleBased] Profitto > 2.5x ATR con RSI estremo ({rsi_14:.1f}). Take profit anticipato.",
            )

    return PositionManagementDecision(
        action="HOLD",
        reasoning="[RuleBased] Posizione protetta e coerente con il contesto tecnico.",
    )


def node_llm_gestione_posizione(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Risk Manager attivo: protegge posizioni orfane di SL/TP, chiude su inversioni
    strutturali avverse o lascia correre i profitti.
    """
    position = state.get("position_data", {})
    market_context = state.get("market_data", {})
    external_analysis = state.get("external_analysis", {})

    symbol = position.get("symbol", state.get("current_symbol", "UNKNOWN"))
    is_long = bool(position.get("is_long", True))
    direction_str = "LONG (BUY)" if is_long else "SHORT (SELL)"
    entry_price = float(position.get("entry_price", 0.0))
    current_price = float(
        position.get("current_price", 0.0)
        or (market_context.get("price_bid", 0.0) if is_long else market_context.get("price_ask", 0.0))
    )
    sl = float(position.get("sl", 0.0))
    tp = float(position.get("tp", 0.0))
    profit_points = (current_price - entry_price) if is_long else (entry_price - current_price)

    d1_ema50 = float(market_context.get("d1_ema50", 0.0) or 0.0)
    if d1_ema50 > 0 and current_price > 0:
        d1_trend_str = "BULLISH" if current_price > d1_ema50 else "BEARISH"
    else:
        d1_trend_str = "SCONOSCIUTO"

    h4_structure = str(market_context.get("h4_structure", "NONE"))
    atr = float(market_context.get("atr", 0.0) or 0.0)
    rsi_14 = float(market_context.get("rsi_14", 50.0) or 50.0)
    missing_sl = sl <= 0.0
    missing_tp = tp <= 0.0
    macro_summary = external_analysis.get(
        "macro_summary", external_analysis.get("reason", "Nessuna notizia rilevante")
    )

    llm = get_llm()
    if llm is None:
        decision_obj = _rule_based_position_management(
            is_long=is_long,
            profit_points=profit_points,
            atr=atr,
            d1_trend_str=d1_trend_str,
            missing_sl=missing_sl,
            rsi_14=rsi_14,
        )
    else:
        structured_llm = llm.with_structured_output(PositionManagementDecision)
        prompt = PromptTemplate.from_template(
            """Sei un Risk Manager istituzionale. Valuta la posizione APERTA e decidi HOLD, CLOSE o UPDATE.

DATI POSIZIONE ({symbol}):
- Direzione: {direction} | Entry: {entry_price} | Attuale: {current_price}
- P/L (unità prezzo): {profit_points:.5f}
- Stop Loss: {sl} (Mancante: {missing_sl}) | Take Profit: {tp} (Mancante: {missing_tp})

CONTESTO TECNICO E MACRO:
- Trend D1: {d1_trend_str} | Setup H4: {h4_structure} | RSI(14): {rsi_14}
- ATR Daily (unità prezzo): {atr}
- Macro/Headline: {macro_summary}

REGOLE:
1. Trend D1 fortemente contrario + perdita < -0.5 ATR -> CLOSE.
2. Stop Loss mancante -> UPDATE con sl_atr_multiplier=1.5 e tp_atr_multiplier=3.0.
3. Forte profitto (> 2 ATR) con esaurimento momentum -> considera CLOSE.
4. Altrimenti HOLD."""
        )
        chain = prompt | structured_llm
        try:
            decision_obj = chain.invoke(
                {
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
                    "rsi_14": rsi_14,
                    "atr": atr,
                    "macro_summary": macro_summary,
                }
            )
        except Exception as exc:
            return {
                "position_decision": {
                    "ticket_id": position.get("ticket_id"),
                    "action": "HOLD",
                    "reasoning": f"Fallback sicuro HOLD su errore LLM: {exc}",
                    "sl_atr_multiplier": 0.0,
                    "tp_atr_multiplier": 0.0,
                }
            }

    return {
        "position_decision": {
            "ticket_id": position.get("ticket_id"),
            "action": decision_obj.action,
            "reasoning": decision_obj.reasoning,
            "sl_atr_multiplier": decision_obj.sl_atr_multiplier,
            "tp_atr_multiplier": decision_obj.tp_atr_multiplier,
        }
    }
