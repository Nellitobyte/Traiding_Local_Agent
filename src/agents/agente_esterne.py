from typing import Any, Dict, List

from src.models.assets import AssetCategory, get_asset_spec, normalize_symbol


def _format_macro_summary(headlines: List[Dict[str, Any]]) -> str:
    if not headlines:
        return "Nessuna headline macroeconomica recente disponibile nel feed."
    lines = []
    for item in headlines[:6]:
        if isinstance(item, dict):
            title = item.get("title", "").strip()
            src = item.get("source", "")
            ts = item.get("published_at", "")
            impact = item.get("impact", "")
            if title:
                meta = " | ".join(p for p in (impact, src, ts) if p)
                lines.append(f"- {title} ({meta})" if meta else f"- {title}")
        elif isinstance(item, str) and item.strip():
            lines.append(f"- {item.strip()}")
    return "\n".join(lines) if lines else "Nessuna headline macroeconomica recente disponibile nel feed."


def node_agente_esterne(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Agente Gestione Ambiente Esterno e Macroeconomia (Area 6).
    Valuta VIX, calendario news ad alto impatto e sintetizza le headline reali.
    """
    external = state.get("external_data", {})
    symbol = state.get("current_symbol", state.get("symbol", ""))
    canonical = normalize_symbol(symbol)
    spec = get_asset_spec(canonical)

    vix_level = float(external.get("vix", 15.0))
    high_impact_news = bool(external.get("high_impact_news_soon", False))
    headlines = external.get("headlines") or []

    is_blocked = False
    reasons = []
    vix_size_multiplier = 1.0
    reduce_size = False

    if vix_level >= 30.0:
        is_blocked = True
        reasons.append(
            f"Regola Macro Violata: VIX a {vix_level:.2f} >= 30.0 (Panico/estrema volatilità)."
        )
    elif 25.0 <= vix_level < 30.0:
        is_index = (spec is not None and spec.category == AssetCategory.INDEX) or any(
            x in canonical for x in ("S&P", "SP500", "SPX", "NASDAQ", "DOW", "GERMANY", "UK 100")
        )
        if is_index:
            vix_size_multiplier = 0.5
            reduce_size = True

    if high_impact_news:
        is_blocked = True
        reasons.append(
            "Regola Macro Violata: Evento macroeconomico ad alto impatto entro ±30 minuti."
        )

    macro_summary = _format_macro_summary(headlines)

    return {
        "external_analysis": {
            "is_blocked": is_blocked,
            "vix_size_multiplier": vix_size_multiplier,
            "reduce_size": reduce_size,
            "macro_summary": macro_summary,
            "reason": (
                " | ".join(reasons)
                if is_blocked
                else "Condizioni macroeconomiche sicure per operare."
            ),
        }
    }
