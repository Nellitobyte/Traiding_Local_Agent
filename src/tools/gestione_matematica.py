from typing import Any, Dict

from src.models.assets import AssetCategory, AssetSpec, get_asset_spec


def calcola_capitale_rischio(
    capitale_totale: float,
    percentuale_rischio: float = 1.5,
) -> float:
    """Calcola la cifra esatta in EUR da rischiare per singolo trade."""
    return capitale_totale * (percentuale_rischio / 100.0)


def calcola_size_unita(
    capitale_rischio: float,
    distanza_sl_valuta: float,
    valore_punto_eur: float = 1.0,
) -> float:
    """Calcola il numero di unità/contratti CFD da aprire."""
    if distanza_sl_valuta <= 0 or valore_punto_eur <= 0:
        raise ValueError("Distanza SL e valore punto devono essere maggiori di zero.")
    return capitale_rischio / (distanza_sl_valuta * valore_punto_eur)


def calcola_size_forex_lotti(
    capitale_rischio: float,
    distanza_sl_pips: float,
    valore_pip_per_lotto: float = 9.2,
) -> float:
    """Calcola la size in lotti standard Forex arrotondata a 2 decimali."""
    if distanza_sl_pips <= 0 or valore_pip_per_lotto <= 0:
        raise ValueError("Distanza SL e Valore Pip devono essere maggiori di zero.")
    lotti_grezzi = capitale_rischio / (distanza_sl_pips * valore_pip_per_lotto)
    return round(lotti_grezzi, 2)


def calcola_risk_reward(
    prezzo_ingresso: float,
    prezzo_sl: float,
    prezzo_tp: float,
    is_long: bool = True,
) -> float:
    """Calcola il rapporto Rischio:Rendimento (R:R)."""
    if is_long:
        rischio = prezzo_ingresso - prezzo_sl
        rendimento = prezzo_tp - prezzo_ingresso
    else:
        rischio = prezzo_sl - prezzo_ingresso
        rendimento = prezzo_ingresso - prezzo_tp

    if rischio <= 0:
        raise ValueError(
            "Lo Stop Loss non è logicamente valido (rischio nullo o negativo)."
        )

    return round(rendimento / rischio, 2)


def calcola_expectancy(
    win_rate_percent: float,
    avg_win_valuta: float,
    avg_loss_valuta: float,
) -> float:
    """Calcola l'aspettativa statistica per trade."""
    win_rate = win_rate_percent / 100.0
    loss_rate = 1.0 - win_rate
    return (win_rate * avg_win_valuta) - (loss_rate * avg_loss_valuta)


def _fallback_spec(symbol: str) -> AssetSpec:
    return AssetSpec(
        symbol=symbol,
        yf_ticker=symbol,
        category=AssetCategory.INDEX,
        pip_size=1.0,
        value_per_pip_per_unit_eur=1.0,
        min_size=0.1,
        size_decimals=2,
        price_decimals=4,
        default_spread=0.0,
    )


def calcola_parametri_ordine(
    *,
    symbol: str,
    balance: float,
    risk_pct: float,
    entry_price: float,
    is_long: bool,
    sl_atr_multiplier: float,
    tp_atr_multiplier: float,
    atr_price: float,
    vix_multiplier: float = 1.0,
    max_leverage: float = 10.0,
) -> Dict[str, Any]:
    """
    Calcola in modo completamente deterministico SL, TP, Size, Rischio EUR,
    Trailing Step e Risk-to-Reward usando l'AssetSpec dello strumento.
    Lavora direttamente con `atr_price` in unità di prezzo native, evitando
    errori di doppia scalatura su Forex/Commodity/Indici.
    """
    spec = get_asset_spec(symbol) or _fallback_spec(symbol)

    if entry_price <= 0 or atr_price <= 0 or balance <= 0:
        return {
            "is_valid": False,
            "reason": "Parametri di mercato o saldo non validi (<= 0).",
        }
    if sl_atr_multiplier <= 0 or tp_atr_multiplier <= 0:
        return {
            "is_valid": False,
            "reason": "Moltiplicatori ATR per SL/TP devono essere maggiori di zero.",
        }

    sl_price_dist = sl_atr_multiplier * atr_price
    tp_price_dist = tp_atr_multiplier * atr_price

    if is_long:
        sl_price = spec.round_price(entry_price - sl_price_dist)
        tp_price = spec.round_price(entry_price + tp_price_dist)
    else:
        sl_price = spec.round_price(entry_price + sl_price_dist)
        tp_price = spec.round_price(entry_price - tp_price_dist)

    if sl_price <= 0 or tp_price <= 0:
        return {
            "is_valid": False,
            "reason": f"Prezzi calcolati non validi (SL={sl_price}, TP={tp_price}).",
        }

    try:
        rr = calcola_risk_reward(entry_price, sl_price, tp_price, is_long=is_long)
    except ValueError as exc:
        return {"is_valid": False, "reason": str(exc), "rr": 0.0}

    if rr < 2.0:
        return {
            "is_valid": False,
            "reason": f"Rapporto R:R ({rr:.2f}) inferiore al minimo istituzionale 2.0.",
            "rr": rr,
        }

    target_risk_eur = calcola_capitale_rischio(balance, risk_pct) * vix_multiplier
    unit_risk_eur = spec.risk_per_unit_for_price_distance(sl_price_dist)
    if unit_risk_eur <= 0:
        return {"is_valid": False, "reason": "Rischio unitario nullo.", "rr": rr}

    raw_size = target_risk_eur / unit_risk_eur

    # Margin / leverage safety cap
    if spec.category == AssetCategory.FOREX:
        # 1 standard lot ~ 100,000 EUR notional approximation
        notional_per_unit = 100_000.0
    else:
        notional_per_unit = entry_price * spec.value_per_pip_per_unit_eur

    max_notional = balance * max_leverage
    if notional_per_unit > 0:
        max_size_by_margin = max_notional / notional_per_unit
        raw_size = min(raw_size, max_size_by_margin)

    size = spec.round_size(raw_size)
    if size < spec.min_size:
        min_size_risk = spec.min_size * unit_risk_eur
        if min_size_risk > target_risk_eur * 2.0:
            return {
                "is_valid": False,
                "reason": (
                    f"Capitale insufficiente per size minima {spec.min_size} "
                    f"(rischio richiesto €{min_size_risk:.2f} > 2x budget €{target_risk_eur:.2f})."
                ),
                "rr": rr,
            }
        size = spec.min_size

    actual_risk_eur = round(size * unit_risk_eur, 2)
    trailing_step = round(sl_price_dist / 3.0, spec.price_decimals)

    return {
        "is_valid": True,
        "size": size,
        "sl": sl_price,
        "tp": tp_price,
        "rr": rr,
        "rischio_eur": actual_risk_eur,
        "sl_distance": round(sl_price_dist, spec.price_decimals),
        "tp_distance": round(tp_price_dist, spec.price_decimals),
        "sl_pips": round(spec.price_to_pips(sl_price_dist), 2),
        "tp_pips": round(spec.price_to_pips(tp_price_dist), 2),
        "trailing_step": trailing_step,
    }
