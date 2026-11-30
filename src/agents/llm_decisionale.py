import os
from typing import Any, Dict, Literal

import requests
from langchain_core.prompts import PromptTemplate
from pydantic import BaseModel, Field

from src.config import get_app_config
from src.tools.gestione_matematica import calcola_parametri_ordine


class TradingDecision(BaseModel):
    action: Literal["BUY", "SELL", "HOLD"] = Field(
        description="Azione da eseguire: BUY, SELL o HOLD"
    )
    reasoning: str = Field(
        min_length=10,
        description="Spiegazione dettagliata basata sul contesto tecnico, macro e volatilità",
    )
    sl_atr_multiplier: float = Field(
        default=0.0,
        ge=0.0,
        le=5.0,
        description="Moltiplicatore ATR per Stop Loss (es. 1.0, 1.5, 2.0). 0 se HOLD",
    )
    tp_atr_multiplier: float = Field(
        default=0.0,
        ge=0.0,
        le=15.0,
        description="Moltiplicatore ATR per Take Profit (deve garantire R:R >= 2.0). 0 se HOLD",
    )
    use_guaranteed_stop: bool = Field(
        default=False,
        description="True solo se VIX > 25 o news ad alto impatto imminenti",
    )
    use_trailing_stop: bool = Field(
        default=True,
        description="True per attivare il trailing stop sui trade trend-following",
    )


def _ollama_model_available(base_url: str, model_name: str) -> bool:
    try:
        resp = requests.get(f"{base_url.rstrip('/')}/api/tags", timeout=1.5)
        if resp.status_code != 200:
            return False
        models = [m.get("name", "") for m in (resp.json().get("models") or [])]
        return any(m == model_name or m.startswith(f"{model_name}:") for m in models)
    except Exception:
        return False


def get_llm():
    """
    Resolve LLM backend based on LLM_PROVIDER:
    - 'rule_based': returns None (triggers deterministic institutional policy)
    - 'gemini': ChatGoogleGenerativeAI
    - 'ollama': ChatOllama
    - 'auto': Gemini if key present -> Ollama if model installed -> rule_based fallback
    """
    cfg = get_app_config()
    provider = cfg.llm_provider
    has_gemini_key = bool(os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"))

    if provider == "rule_based":
        return None

    if provider == "gemini" or (provider == "auto" and has_gemini_key):
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(
            model=cfg.gemini_model,
            temperature=0.0,
            max_retries=2,
        )

    if provider == "ollama" or (
        provider == "auto" and _ollama_model_available(cfg.ollama_base_url, cfg.ollama_model)
    ):
        from langchain_ollama import ChatOllama

        return ChatOllama(
            model=cfg.ollama_model,
            temperature=0.0,
            base_url=cfg.ollama_base_url,
        )

    return None


def _rule_based_decision(
    *,
    symbol: str,
    trend_d1: str,
    setup_h4: str,
    vix: float,
    adx_14: float,
    rsi_14: float,
    news_soon: bool,
) -> TradingDecision:
    """
    Deterministic quantitative policy used when LLM_PROVIDER=rule_based
    or when no external API / local Ollama daemon is available.
    """
    if setup_h4 == "SIDEWAYS_CHOPPY" or (adx_14 > 0 and adx_14 < 18.0):
        return TradingDecision(
            action="HOLD",
            reasoning=(
                f"[RuleBased] Mercato laterale su {symbol} (ADX={adx_14:.1f}, "
                f"Setup={setup_h4}). Preservazione capitale."
            ),
            sl_atr_multiplier=0.0,
            tp_atr_multiplier=0.0,
            use_guaranteed_stop=False,
            use_trailing_stop=False,
        )

    if trend_d1 == "BULLISH" and rsi_14 >= 76.0:
        return TradingDecision(
            action="HOLD",
            reasoning=f"[RuleBased] RSI in ipercomprato estremo ({rsi_14:.1f}) su {symbol}. Attesa pullback.",
            sl_atr_multiplier=0.0,
            tp_atr_multiplier=0.0,
        )
    if trend_d1 == "BEARISH" and rsi_14 <= 24.0:
        return TradingDecision(
            action="HOLD",
            reasoning=f"[RuleBased] RSI in ipervenduto estremo ({rsi_14:.1f}) su {symbol}. Attesa rimbalzo.",
            sl_atr_multiplier=0.0,
            tp_atr_multiplier=0.0,
        )

    if vix > 25.0:
        sl_mult = 2.0
    elif setup_h4 in ("STRONG_TREND_BULL", "STRONG_TREND_BEAR") or vix >= 15.0:
        sl_mult = 1.5
    else:
        sl_mult = 1.0

    tp_mult = round(sl_mult * 2.5, 2)
    action: Literal["BUY", "SELL", "HOLD"] = (
        "BUY" if trend_d1 == "BULLISH" else ("SELL" if trend_d1 == "BEARISH" else "HOLD")
    )

    return TradingDecision(
        action=action,
        reasoning=(
            f"[RuleBased] Segnale {action} su {symbol}: Trend D1={trend_d1}, "
            f"Setup H4={setup_h4}, ADX={adx_14:.1f}, RSI={rsi_14:.1f}, VIX={vix:.1f}. "
            f"SL={sl_mult}x ATR, TP={tp_mult}x ATR (R:R=2.5)."
        ),
        sl_atr_multiplier=sl_mult if action != "HOLD" else 0.0,
        tp_atr_multiplier=tp_mult if action != "HOLD" else 0.0,
        use_guaranteed_stop=(vix > 25.0 or news_soon),
        use_trailing_stop=True,
    )


def _hold_payload(reasoning: str) -> Dict[str, Any]:
    return {
        "llm_decision": {
            "action": "HOLD",
            "reasoning": reasoning,
            "rischio_eur": 0.0,
            "size": 0.0,
            "sl": 0.0,
            "tp": 0.0,
            "sl_distance": 0.0,
            "tp_distance": 0.0,
            "guaranteed_stop": False,
            "use_trailing_stop": False,
            "trailing_step": 0.0,
        }
    }


def node_llm_decisionale(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Cervello Decisionale.
    Combina analisi AI strutturata (o policy deterministica) con calcolo
    matematico multi-asset deterministico di SL, TP, Size e controllo R:R >= 2.0.
    """
    internal = state.get("internal_analysis", {})
    ext_analysis = state.get("external_analysis", {})
    trend = state.get("trend_analysis", {})
    market = state.get("market_data", {})
    external_data = state.get("external_data") or {}

    if internal.get("is_blocked") or ext_analysis.get("is_blocked"):
        return _hold_payload(
            f"Bloccato dalle regole periferiche. Interne: {internal.get('reason')}. "
            f"Esterne: {ext_analysis.get('reason')}."
        )

    if not trend.get("is_valid", False):
        return _hold_payload("Setup meccanico non valido.")

    symbol = state.get("current_symbol", state.get("symbol", "UNKNOWN"))
    vix_val = float(external_data.get("vix", 15.0))
    news_soon = bool(external_data.get("high_impact_news_soon", False))
    atr_val = float(market.get("atr", 0.0) or 0.0)
    adx_14 = float(market.get("adx_14", trend.get("adx_14", 0.0)))
    rsi_14 = float(market.get("rsi_14", trend.get("rsi_14", 50.0)))
    ema50_dist = float(market.get("ema50_distance_pct", trend.get("ema50_distance_pct", 0.0)))
    recent_candles = market.get("recent_candles", [])
    macro_summary = ext_analysis.get("macro_summary", ext_analysis.get("reason", "OK"))

    llm = get_llm()
    if llm is None:
        decision_obj = _rule_based_decision(
            symbol=symbol,
            trend_d1=trend.get("trend_d1", "NEUTRAL"),
            setup_h4=trend.get("setup_h4", "NONE"),
            vix=vix_val,
            adx_14=adx_14,
            rsi_14=rsi_14,
            news_soon=news_soon,
        )
    else:
        structured_llm = llm.with_structured_output(TradingDecision)
        prompt = PromptTemplate.from_template(
            """Sei un trader professionista algoritmico istituzionale.
Il tuo obiettivo primario è preservare il capitale; il profitto è secondario.

STATO DEL MERCATO ({symbol}):
- Prezzo Attuale (Bid/Ask): {bid} / {ask}
- Trend D1 (vs EMA50): {trend_d1} (distanza da EMA50: {ema50_dist}%)
- Setup H4 (su candele chiuse): {setup_h4}
- ADX(14) H4: {adx_14} | RSI(14) H4: {rsi_14}
- Ultime 3 candele H4 chiuse: {recent_candles}
- ATR Daily (unità prezzo): {atr}
- Volatilità VIX: {vix} | News ad alto impatto imminenti: {news_soon}

CONTESTO MACRO / HEADLINE REALI:
{macro_summary}

ANALISI PERIFERICA INTERNA:
{internal_reason}

REGOLE DECISIONALI:
1. LATERALITÀ: Se ADX < 18 o le ultime candele H4 mostrano congestione/falsi breakout, scegli HOLD.
2. MACRO: Se le headline macro contraddicono chiaramente la direzione tecnica, scegli HOLD.
3. INGRESSO: Solo se Trend D1 e Setup H4 sono allineati (BULLISH=BUY, BEARISH=SELL).
4. SL ATR MULTIPLIER: VIX < 15 -> ~1.0x | 15 <= VIX <= 25 o STRONG_TREND -> ~1.5x | VIX > 25 -> ~2.0x.
5. RENDIMENTO: Imposta tp_atr_multiplier >= 2.0 * sl_atr_multiplier.
6. STOP GARANTITO: True solo se VIX > 25 o news_soon=True.
7. TRAILING STOP: True per operazioni trend-following."""
        )
        chain = prompt | structured_llm
        try:
            decision_obj = chain.invoke(
                {
                    "symbol": symbol,
                    "bid": market.get("price_bid", 0.0),
                    "ask": market.get("price_ask", 0.0),
                    "trend_d1": trend.get("trend_d1", "NEUTRAL"),
                    "ema50_dist": ema50_dist,
                    "setup_h4": trend.get("setup_h4", "NONE"),
                    "adx_14": adx_14,
                    "rsi_14": rsi_14,
                    "recent_candles": str(recent_candles),
                    "atr": atr_val,
                    "vix": vix_val,
                    "news_soon": str(news_soon),
                    "macro_summary": macro_summary,
                    "internal_reason": internal.get("reason", "OK"),
                }
            )
        except Exception as exc:
            err_msg = str(exc).lower()
            is_conn_or_rate = any(
                k in err_msg
                for k in ("429", "resourceexhausted", "resource_exhausted", "ratelimit", "rate limit", "connection", "timeout", "quota")
            ) or isinstance(exc, (ConnectionError, TimeoutError))
            if is_conn_or_rate:
                return _hold_payload(f"LLM rate limit/connessione: {exc}")
            return _hold_payload(f"Errore invocazione LLM: {exc}")

    action = decision_obj.action.upper()
    if action not in ("BUY", "SELL"):
        return _hold_payload(decision_obj.reasoning)

    # Deterministic Multi-Asset Math Override
    if atr_val <= 0.0:
        return _hold_payload("Operazione rifiutata: ATR non disponibile (<= 0).")

    account = state.get("account_state", {})
    balance = float(account.get("balance", 10000.0))
    risk_pct = 1.0 if internal.get("overall_drawdown_warning", False) else 1.5
    is_long = action == "BUY"
    entry_price = float(
        market.get("price_ask", 0.0) if is_long else market.get("price_bid", 0.0)
    )
    vix_mult = float(ext_analysis.get("vix_size_multiplier", 1.0))

    calc = calcola_parametri_ordine(
        symbol=symbol,
        balance=balance,
        risk_pct=risk_pct,
        entry_price=entry_price,
        is_long=is_long,
        sl_atr_multiplier=float(decision_obj.sl_atr_multiplier),
        tp_atr_multiplier=float(decision_obj.tp_atr_multiplier),
        atr_price=atr_val,
        vix_multiplier=vix_mult,
    )

    if not calc.get("is_valid"):
        return _hold_payload(f"Operazione rifiutata: {calc.get('reason')}")

    return {
        "llm_decision": {
            "action": action,
            "reasoning": decision_obj.reasoning,
            "sl_distance": calc["sl_distance"],
            "tp_distance": calc["tp_distance"],
            "sl_pips": calc["sl_pips"],
            "tp_pips": calc["tp_pips"],
            "rischio_eur": calc["rischio_eur"],
            "size": calc["size"],
            "sl": calc["sl"],
            "tp": calc["tp"],
            "rr": calc["rr"],
            "guaranteed_stop": bool(decision_obj.use_guaranteed_stop),
            "use_trailing_stop": bool(decision_obj.use_trailing_stop),
            "trailing_step": calc["trailing_step"],
        }
    }
