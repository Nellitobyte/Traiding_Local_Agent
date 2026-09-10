from typing import Dict, Any


def node_agente_esterne(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Agente Gestione Ambiente Esterno e Macroeconomia (Area 6).
    Filtra le operazioni basandosi sul calendario economico e sul VIX.
    """
    external = state.get("external_data", {})
    symbol = state.get("current_symbol", state.get("symbol", ""))

    vix_level = external.get("vix", 15.0)
    high_impact_news = external.get("high_impact_news_soon", False)

    is_blocked = False
    reasons = []
    vix_size_multiplier = 1.0
    reduce_size = False

    # Block if VIX >= 30
    if vix_level >= 30.0:
        is_blocked = True
        reasons.append(
            f"Regola Macro Violata: VIX a {vix_level} >= 30.0 "
            f"(Mercato in panico/estrema volatilità)."
        )
    # If VIX is between 25 and 30
    elif 25.0 <= vix_level < 30.0:
        # Check if the symbol is S&P 500 (e.g. SP500, SPX)
        symbol_upper = symbol.upper() if symbol else ""
        is_sp500 = any(
            x in symbol_upper for x in ["SP500", "SPX", "S&P 500"]
        )
        if is_sp500:
            vix_size_multiplier = 0.5
            reduce_size = True
            # VIX doesn't block, but size is reduced
        else:
            # For other assets, VIX doesn't block and no reduction is applied
            pass

    if high_impact_news:
        is_blocked = True
        reasons.append(
            "Regola Macro Violata: Notizia ad alto impatto (es. CPI, NFP) "
            "prevista a breve (Filtro 30 minuti)."
        )

    external_analysis = {
        "is_blocked": is_blocked,
        "vix_size_multiplier": vix_size_multiplier,
        "reduce_size": reduce_size,
        "reason": (
            " | ".join(reasons)
            if is_blocked
            else "Condizioni macroeconomiche sicure per operare."
        )
    }

    return {"external_analysis": external_analysis}
