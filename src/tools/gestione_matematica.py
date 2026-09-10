def calcola_capitale_rischio(
    capitale_totale: float, percentuale_rischio: float = 1.5
) -> float:
    """Calcola la cifra esatta da rischiare per singolo trade."""
    return capitale_totale * (percentuale_rischio / 100.0)


def calcola_size_unita(
    capitale_rischio: float, distanza_sl_valuta: float, valore_punto_eur: float = 1.0
) -> float:
    """
    Calcola quante unità comprare/vendere basandosi sul capitale a rischio,
    la distanza dello SL in punti, e il valore economico di 1 punto.
    """
    if distanza_sl_valuta <= 0:
        raise ValueError(
            "La distanza dello Stop Loss deve essere maggiore di zero."
        )
    return capitale_rischio / (distanza_sl_valuta * valore_punto_eur)


def calcola_size_forex_lotti(
    capitale_rischio: float,
    distanza_sl_pips: float,
    valore_pip_per_lotto: float
) -> float:
    """Calcola la size in lotti per il Forex."""
    if distanza_sl_pips <= 0 or valore_pip_per_lotto <= 0:
        raise ValueError(
            "Distanza SL e Valore Pip devono essere maggiori di zero."
        )
    # Arrotondamento a 2 decimali (micro lotti)
    lotti_grezzi = capitale_rischio / (
        distanza_sl_pips * valore_pip_per_lotto
    )
    return round(lotti_grezzi, 2)


def calcola_risk_reward(
    prezzo_ingresso: float,
    prezzo_sl: float,
    prezzo_tp: float,
    is_long: bool = True
) -> float:
    """Calcola il rapporto Rischio:Rendimento."""
    if is_long:
        rischio = prezzo_ingresso - prezzo_sl
        rendimento = prezzo_tp - prezzo_ingresso
    else:
        rischio = prezzo_sl - prezzo_ingresso
        rendimento = prezzo_ingresso - prezzo_tp

    if rischio <= 0:
        raise ValueError(
            "Lo Stop Loss non è logicamente valido (nessun rischio "
            "calcolabile o negativo)."
        )

    return round(rendimento / rischio, 2)


def calcola_expectancy(
    win_rate_percent: float, avg_win_valuta: float, avg_loss_valuta: float
) -> float:
    """Calcola l'aspettativa statistica per trade futuro."""
    win_rate = win_rate_percent / 100.0
    loss_rate = 1.0 - win_rate
    return (win_rate * avg_win_valuta) - (loss_rate * avg_loss_valuta)
