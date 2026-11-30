import pytest

from src.models.assets import AssetCategory, get_asset_spec, normalize_symbol
from src.tools.gestione_matematica import (
    calcola_parametri_ordine,
    calcola_risk_reward,
    calcola_size_forex_lotti,
)


def test_asset_catalog_and_normalization():
    assert normalize_symbol("EURUSD") == "EUR/USD"
    assert normalize_symbol("SP500") == "S&P 500"
    assert normalize_symbol("IX.D.SPTRD.IBE.IP") == "S&P 500"

    fx = get_asset_spec("EUR/USD")
    jpy = get_asset_spec("USD/JPY")
    idx = get_asset_spec("S&P 500")
    assert fx is not None and fx.category == AssetCategory.FOREX and fx.pip_size == 0.0001
    assert jpy is not None and jpy.pip_size == 0.01
    assert idx is not None and idx.category == AssetCategory.INDEX and idx.pip_size == 1.0


def test_forex_no_double_pip_multiplication():
    """
    Regression test: ensure EUR/USD with atr_price=0.0060 and 1.5x SL multiplier
    sets SL at 1.1000 - 0.0090 = 1.0910 (NOT 1.0999991).
    """
    res = calcola_parametri_ordine(
        symbol="EUR/USD",
        balance=10000.0,
        risk_pct=1.5,
        entry_price=1.1000,
        is_long=True,
        sl_atr_multiplier=1.5,
        tp_atr_multiplier=3.0,
        atr_price=0.0060,
    )
    assert res["is_valid"] is True
    assert res["sl"] == pytest.approx(1.0910, abs=1e-5)
    assert res["tp"] == pytest.approx(1.1180, abs=1e-5)
    assert res["sl_pips"] == pytest.approx(90.0, abs=0.1)
    assert res["rr"] == 2.0
    # 150 EUR risk / (90 pips * 9.2 EUR/pip) = ~0.18 lots
    assert res["size"] == pytest.approx(0.18, abs=0.02)


def test_usdjpy_and_index_sizing():
    jpy_res = calcola_parametri_ordine(
        symbol="USD/JPY",
        balance=10000.0,
        risk_pct=1.5,
        entry_price=150.000,
        is_long=False,
        sl_atr_multiplier=1.0,
        tp_atr_multiplier=2.5,
        atr_price=1.00,
    )
    assert jpy_res["is_valid"] is True
    assert jpy_res["sl"] == pytest.approx(151.000, abs=1e-3)
    assert jpy_res["tp"] == pytest.approx(147.500, abs=1e-3)
    assert jpy_res["rr"] == 2.5

    sp_res = calcola_parametri_ordine(
        symbol="S&P 500",
        balance=10000.0,
        risk_pct=1.5,
        entry_price=5500.0,
        is_long=True,
        sl_atr_multiplier=1.5,
        tp_atr_multiplier=3.0,
        atr_price=40.0,
        vix_multiplier=0.5,
    )
    assert sp_res["is_valid"] is True
    assert sp_res["sl"] == pytest.approx(5440.0, abs=0.01)
    assert sp_res["tp"] == pytest.approx(5620.0, abs=0.01)
    # 1.5% of 10k * 0.5 VIX dampener = 75 EUR; 75 / 60 pts = 1.25 contracts
    assert sp_res["size"] == pytest.approx(1.25, abs=0.02)


def test_rejects_rr_below_2():
    res = calcola_parametri_ordine(
        symbol="GOLD",
        balance=10000.0,
        risk_pct=1.5,
        entry_price=2600.0,
        is_long=True,
        sl_atr_multiplier=1.5,
        tp_atr_multiplier=2.5,
        atr_price=20.0,
    )
    assert res["is_valid"] is False
    assert res["rr"] < 2.0


def test_legacy_math_helpers():
    assert calcola_risk_reward(100.0, 90.0, 125.0, is_long=True) == 2.5
    assert calcola_size_forex_lotti(150.0, 50.0, 9.2) == 0.33
