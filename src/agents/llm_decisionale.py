import os
from typing import Dict, Any
from pydantic import BaseModel, Field
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import PromptTemplate


class TradingDecision(BaseModel):
    action: str = Field(
        description="Azione da eseguire: BUY, SELL, o HOLD"
    )
    reasoning: str = Field(
        description="Spiegazione dettagliata basata sul Trading Plan"
    )
    sl_atr_multiplier: float = Field(
        default=0.0,
        description=(
            "Moltiplicatore dell'ATR suggerito per lo SL (es. 1.0 o 1.5). Valore decimale puro, 0 se HOLD"
        )
    )
    tp_atr_multiplier: float = Field(
        default=0.0,
        description=(
            "Moltiplicatore dell'ATR suggerito per il TP (es. 2.0 o 3.0). Valore decimale puro, 0 se HOLD"
        )
    )
    use_guaranteed_stop: bool = Field(
        default=False,
        description="True se si vuole usare lo Stop Garantito per altissima volatilità o news in arrivo"
    )
    use_trailing_stop: bool = Field(
        default=True,
        description="True se si vuole usare il Trailing Stop Nativo (fortemente consigliato per trend-following)"
    )


def get_llm():
    use_local = os.getenv("USE_LOCAL_MODEL", "true").lower() == "true"
    has_gemini_key = bool(os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"))
    if use_local or not has_gemini_key:
        from langchain_ollama import ChatOllama
        return ChatOllama(
            model="qwen3.5:9b",
            temperature=0.0,
            base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        )

    return ChatGoogleGenerativeAI(
        model="gemini-2.5-pro",
        temperature=0.0,
        max_retries=2
    )


def node_llm_decisionale(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Cervello Decisionale.
    Prende lo stato di tutti gli agenti periferici e decide se operare.
    """

    internal = state.get("internal_analysis", {})
    ext_analysis = state.get("external_analysis", {})
    trend = state.get("trend_analysis", {})
    market = state.get("market_data", {})

    # Se uno degli agenti ha bloccato, il LLM non dovrebbe nemmeno operare
    if internal.get("is_blocked") or ext_analysis.get("is_blocked"):
        return {
            "llm_decision": {
                "action": "HOLD",
                "reasoning": (
                    f"Bloccato dalle regole periferiche. "
                    f"Interne: {internal.get('reason')}. "
                    f"Esterne: {ext_analysis.get('reason')}."
                ),
                "rischio_eur": 0.0,
                "size": 0.0,
                "sl": 0.0,
                "tp": 0.0
            }
        }

    # Fast-Return: Limite posizioni (Difesa in Profondità)
    account = state.get("account_state", {})
    bot_positions = account.get("open_positions", [])
    current_symbol = state.get("current_symbol")
    if any(p.get("symbol") == current_symbol for p in bot_positions):
        return {
            "llm_decision": {
                "action": "HOLD",
                "reasoning": f"Posizione già aperta per {current_symbol}. Aperture multiple bloccate.",
                "rischio_eur": 0.0,
                "size": 0.0,
                "sl": 0.0,
                "tp": 0.0,
                "sl_distance": 0.0,
                "tp_distance": 0.0,
                "guaranteed_stop": False,
                "use_trailing_stop": False,
                "trailing_step": 0.0
            }
        }

    # Fast-Return Elettrico check
    if not trend.get("is_valid", False):
        return {
            "llm_decision": {
                "action": "HOLD",
                "reasoning": "Setup meccanico non valido (Fast-Return Elettrico).",
                "rischio_eur": 0.0,
                "size": 0.0,
                "sl": 0.0,
                "tp": 0.0,
                "sl_distance": 0.0,
                "tp_distance": 0.0,
                "guaranteed_stop": False,
                "use_trailing_stop": False,
                "trailing_step": 0.0
            }
        }

    llm = get_llm()
    structured_llm = llm.with_structured_output(TradingDecision)

    prompt = PromptTemplate.from_template(
        """Sei un trader professionista algoritmico istituzionale.
        Il tuo obiettivo primario è preservare il capitale; il profitto è secondario.
        Rispondi esclusivamente in formato JSON aderendo strettamente a queste regole.

        STATO DEL MERCATO ({symbol}):
        - Prezzo Attuale (Bid/Ask): {bid} / {ask}
        - Trend D1: {trend_d1}
        - Setup H4: {setup_h4}
        - Validità Setup Meccanico: {is_valid}
        - Volatilità corrente (VIX): {vix}
        - ATR (Volatilità giornaliera punti): {atr}
        - News ad alto impatto imminenti (30 min): {news_soon}

        ANALISI PERIFERICA:
        - Emotiva/Interna: {internal_reason}
        - Macro/Esterna (Testi/Discorsi FED/BCE/News): {external_reason}

        REGOLE DI RAGIONAMENTO (CHAIN OF THOUGHT):
        Prima di emettere il verdetto, devi scrivere un'analisi dettagliata nel campo "reasoning" seguendo questi 4 step mentali:
        1. Analisi del Trend e Lateralità: Il Trend D1 è chiaro (BULLISH/BEARISH) o ci sono segnali di mercato laterale, indecisione (SIDEWAYS, CHOPPY) o possibili falsi breakout?
        2. Ponderazione Macroeconomica: Leggi attentamente il campo "Macro/Esterna". Ci sono discorsi recenti di banche centrali (FED, BCE) o dati sull'inflazione che supportano o contraddicono il trend tecnico? Qual è il peso di queste news rispetto all'azione dei prezzi?
        3. Analisi della Volatilità: Dato il VIX a {vix}, siamo in un ambiente sicuro, instabile o di panico?
        4. Calcolo del Rischio Dinamico: Di quanti pips/punti ho bisogno per posizionare uno Stop Loss in una zona tecnica sicura, al riparo dal "rumore" del mercato?

        REGOLE DECISIONALI (SEGUILE ALLA LETTERA):
        1. FILTRO LATERALITÀ E FALSI SEGNALI: Se nel punto 1 deduci che il mercato è laterale, privo di direzionalità o a rischio di falso segnale, la tua azione DEVE ESSERE HOLD, anche se Validità Setup è True.
        2. FILTRO MACROECONOMICO: Se le comunicazioni in "Macro/Esterna" sono fortemente contrarie al setup tecnico o generano eccessiva incertezza fondamentale, l'azione DEVE ESSERE HOLD.
        3. INGRESSO: Se (e solo se) Validità Setup è True, il mercato è direzionale (BULLISH=BUY, BEARISH=SELL) e il quadro Macroeconomico è allineato o neutrale, puoi entrare a mercato.
        4. GESTIONE DEL RISCHIO DINAMICA (Stop Loss):
           - L'ATR (Average True Range) ti dice quanti punti si muove in media l'asset al giorno.
           - Usa un multiplo dell'ATR (es. 1.0x o 1.5x) per suggerire 'sl_atr_multiplier', non inventare numeri a caso.
           - VIX < 15: Stop Loss standard (es. 1.0x ATR).
           - VIX tra 15 e 25: Stop Loss allargato per tollerare maggiore escursione (es. 1.5x ATR).
           - VIX > 25: Altissima prudenza, distanze massime (es. 2.0x ATR).
           - ECCEZIONE TREND FORTE: Se Setup H4 è 'STRONG_TREND_BULL' o 'STRONG_TREND_BEAR' (assenza di Pinbar), DEVI usare rigorosamente un fattore minimo di 1.5x ATR per lo Stop Loss, a prescindere dal VIX.
        5. GESTIONE DEL RENDIMENTO: tp_atr_multiplier deve essere impostato a un moltiplicatore tale da garantire un Risk-to-Reward (R:R) di almeno 2.0 (TP >= 2 * SL).
        6. STOP LOSS GARANTITO: Imposta 'use_guaranteed_stop' a True SOLO SE il VIX è > 25 oppure se 'News ad alto impatto imminenti' è True. Altrimenti lascialo a False.
        7. TRAILING STOP: Dato che il tuo obiettivo è preservare il profitto sui mercati volatili, imposta sempre 'use_trailing_stop' a True per i trade trend-following.

        ATTENZIONE FINALE: Nel campo "action" puoi scrivere unicamente "BUY", "SELL" o "HOLD".
        """
    )

    chain = prompt | structured_llm

    try:
        try:
            external_data = state.get("external_data") or {}
            vix_val = external_data.get("vix", 15.0)
            decision_obj = chain.invoke({
                "symbol": state.get("current_symbol", "UNKNOWN"),
                "bid": market.get("price_bid", 0.0),
                "ask": market.get("price_ask", 0.0),
                "trend_d1": trend.get("trend_d1", "UNKNOWN"),
                "setup_h4": trend.get("setup_h4", "UNKNOWN"),
                "is_valid": str(trend.get("is_valid", False)),
                "internal_reason": internal.get("reason", "OK"),
                "external_reason": ext_analysis.get("reason", "OK"),
                "vix": vix_val,
                "atr": market.get("atr", 0.0),
                "news_soon": str(external_data.get("high_impact_news_soon", False))
            })
        except Exception as e:
            err_msg = str(e).lower()
            is_rate_limit_or_conn = (
                "429" in err_msg
                or "resourceexhausted" in err_msg
                or "resource_exhausted" in err_msg
                or "ratelimit" in err_msg
                or "rate_limit" in err_msg
                or "rate limit" in err_msg
                or "connection" in err_msg
                or "timeout" in err_msg
                or "connect" in err_msg
                or "resource exhausted" in err_msg
                or "quota" in err_msg
                or isinstance(e, (ConnectionError, TimeoutError))
            )
            if is_rate_limit_or_conn:
                print(
                    f"[LLMDecisionale] Rate limit or connection issue "
                    f"hit during LLM chain execution: {e}"
                )
                decision_dict = {
                    "action": "HOLD",
                    "reasoning": f"LLM rate limit was hit: {str(e)}",
                    "rischio_eur": 0.0,
                    "size": 0.0,
                    "sl": 0.0,
                    "tp": 0.0
                }
                return {"llm_decision": decision_dict}
            else:
                raise e

        action = decision_obj.action.upper()
        if action not in ["BUY", "SELL"]:
            action = "HOLD"

        reasoning_override = None
        if action in ["BUY", "SELL"]:
            atr_val = market.get("atr", 0.0)
            if atr_val <= 0.0:
                atr_val = 20.0  # Fallback di sicurezza

            # L'LLM restituisce un moltiplicatore (es. 1.5). Dobbiamo convertirlo in pips reali!
            sl_distance = decision_obj.sl_atr_multiplier * atr_val
            tp_distance = decision_obj.tp_atr_multiplier * atr_val

            if sl_distance <= 0.0:
                action = "HOLD"
                reasoning_override = "Operazione rifiutata: Rapporto R:R non valido, sl_distance <= 0.0."
            elif (tp_distance / sl_distance) < 2.0:
                action = "HOLD"
                reasoning_override = f"Operazione rifiutata: Rapporto R:R su distanze LLM ({tp_distance / sl_distance:.2f}) inferiore a 2.0."

        # Calcolo deterministico della Size e StopLoss finale se action != HOLD
        if action in ["BUY", "SELL"]:
            from src.tools.gestione_matematica import (
                calcola_capitale_rischio,
                calcola_size_forex_lotti,
                calcola_size_unita,
                calcola_risk_reward,
            )

            account = state.get("account_state", {})
            balance = account.get("balance", 10000.0)

            # Drawdown warning -> 1.0% risk, else 1.5%
            has_warning = internal.get("overall_drawdown_warning", False)
            percentuale_rischio = 1.0 if has_warning else 1.5
            rischio_eur = calcola_capitale_rischio(
                balance, percentuale_rischio
            )

            # sl_distance e tp_distance sono già calcolati in pips (moltiplicati per l'ATR) all'inizio del blocco if

            # Guard against invalid SL/TP distances
            if sl_distance <= 0.0 or tp_distance <= 0.0:
                action = "HOLD"
                decision_dict = {
                    "action": "HOLD",
                    "reasoning": (
                        f"Operazione rifiutata: Distanze Stop Loss "
                        f"({sl_distance}) o Take Profit ({tp_distance}) "
                        f"non valide."
                    ),
                    "sl_distance": sl_distance,
                    "tp_distance": tp_distance,
                    "rischio_eur": 0.0,
                    "size": 0.0,
                    "sl": 0.0,
                    "tp": 0.0
                }
            else:
                # Determine absolute entry price and direction
                if action == "BUY":
                    entry_price = market.get("price_ask", 0.0)
                    is_long = True
                else:
                    entry_price = market.get("price_bid", 0.0)
                    is_long = False

                symbol = state.get("current_symbol", state.get("symbol", ""))
                base_symbol = symbol.split(".")[0] if symbol else ""
                symbol_clean = "".join(c for c in base_symbol if c.isalnum())
                is_forex = (len(symbol_clean) == 6 and symbol_clean.isalpha())

                is_jpy = "JPY" in symbol.upper()
                if is_forex:
                    pip_size = 0.01 if is_jpy else 0.0001
                else:
                    pip_size = 0.01 if (is_jpy and entry_price <= 1000.0) else 1.0

                # Calculate base size
                if is_forex:
                    size = calcola_size_forex_lotti(
                        rischio_eur, sl_distance, valore_pip_per_lotto=9.0
                    )
                else:
                    pip_value = market.get("pip_value", 1.0)
                    size = calcola_size_unita(rischio_eur, sl_distance, pip_value)

                # VIX size multiplier
                vix_size_multiplier = ext_analysis.get(
                    "vix_size_multiplier", 1.0
                )
                size = size * vix_size_multiplier

                # Margin Safety Cap to prevent REJECTED Error 11 (insufficient margin)
                if not is_forex and entry_price > 0:
                    pip_value = market.get("pip_value", 1.0)
                    # Limit to 5x leverage per single trade (safe for retail margin)
                    max_notional = balance * 5.0 
                    max_size_by_margin = max_notional / (entry_price * pip_value)
                    if size > max_size_by_margin:
                        size = max_size_by_margin

                # Round size
                if is_forex:
                    size = round(size, 2)
                else:
                    size = max(0.5, round(size, 1))

                if is_long:
                    sl_price = entry_price - (sl_distance * pip_size)
                    tp_price = entry_price + (tp_distance * pip_size)
                else:
                    sl_price = entry_price + (sl_distance * pip_size)
                    tp_price = entry_price - (tp_distance * pip_size)

                # Round prices
                sl_price = round(sl_price, 5)
                tp_price = round(tp_price, 5)

                # Verify Risk-to-Reward ratio
                try:
                    rr = calcola_risk_reward(
                        entry_price, sl_price, tp_price, is_long=is_long
                    )
                except Exception:
                    rr = 0.0

                if rr < 2.0:
                    action = "HOLD"
                    decision_dict = {
                        "action": "HOLD",
                        "reasoning": (
                            f"Operazione rifiutata: Rapporto R:R "
                            f"({rr:.2f}) inferiore a 2.0."
                        ),
                        "sl_distance": sl_distance,
                        "tp_distance": tp_distance,
                        "rischio_eur": 0.0,
                        "size": 0.0,
                        "sl": 0.0,
                        "tp": 0.0,
                        "guaranteed_stop": False,
                        "use_trailing_stop": False,
                        "trailing_step": 0.0
                    }
                else:
                    trailing_step_val = max(10.0, round(sl_distance / 3.0, 1))
                    decision_dict = {
                        "action": action,
                        "reasoning": decision_obj.reasoning,
                        "sl_distance": sl_distance,
                        "tp_distance": tp_distance,
                        "rischio_eur": rischio_eur,
                        "size": size,
                        "sl": sl_price,
                        "tp": tp_price,
                        "guaranteed_stop": decision_obj.use_guaranteed_stop,
                        "use_trailing_stop": decision_obj.use_trailing_stop,
                        "trailing_step": trailing_step_val
                    }
        else:
            decision_dict = {
                "action": "HOLD",
                "reasoning": reasoning_override if reasoning_override is not None else decision_obj.reasoning,
                "sl_distance": decision_obj.sl_atr_multiplier,
                "tp_distance": decision_obj.tp_atr_multiplier,
                "rischio_eur": 0.0,
                "size": 0.0,
                "sl": 0.0,
                "tp": 0.0,
                "guaranteed_stop": False,
                "use_trailing_stop": False,
                "trailing_step": 0.0
            }
    except Exception as e:
        decision_dict = {
            "action": "HOLD",
            "reasoning": f"Errore nell'invocazione del LLM: {str(e)}",
            "rischio_eur": 0.0,
            "size": 0.0,
            "sl": 0.0,
            "tp": 0.0,
            "guaranteed_stop": False,
            "use_trailing_stop": False,
            "trailing_step": 0.0
        }

    return {"llm_decision": decision_dict}
