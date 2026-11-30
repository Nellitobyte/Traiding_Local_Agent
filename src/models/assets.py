from dataclasses import dataclass
from enum import Enum
from typing import Dict, List, Optional


class AssetCategory(str, Enum):
    FOREX = "FOREX"
    INDEX = "INDEX"
    COMMODITY = "COMMODITY"


@dataclass(frozen=True)
class AssetSpec:
    """Immutable specification of a tradable financial instrument."""

    symbol: str
    yf_ticker: str
    category: AssetCategory
    pip_size: float
    value_per_pip_per_unit_eur: float
    min_size: float
    size_decimals: int
    price_decimals: int
    default_spread: float
    broker_epic: str = ""
    quote_currency: str = "USD"

    def price_to_pips(self, price_diff: float) -> float:
        """Convert an absolute price distance to pips/points."""
        if self.pip_size <= 0:
            return abs(price_diff)
        return abs(price_diff) / self.pip_size

    def pips_to_price(self, pips: float) -> float:
        """Convert pips/points to native price distance."""
        return pips * self.pip_size

    def risk_per_unit_for_price_distance(self, price_distance: float) -> float:
        """
        Return the EUR monetary P/L or risk for 1.0 unit (or 1.0 lot in Forex)
        across a given native price distance.
        """
        pips = self.price_to_pips(price_distance)
        return pips * self.value_per_pip_per_unit_eur

    def round_size(self, raw_size: float) -> float:
        return round(raw_size, self.size_decimals)

    def round_price(self, raw_price: float) -> float:
        return round(raw_price, self.price_decimals)


ASSET_CATALOG: Dict[str, AssetSpec] = {
    # --- Major Forex Pairs (size expressed in standard lots: 1.0 = 100k units) ---
    "EUR/USD": AssetSpec(
        symbol="EUR/USD",
        yf_ticker="EURUSD=X",
        category=AssetCategory.FOREX,
        pip_size=0.0001,
        value_per_pip_per_unit_eur=9.2,
        min_size=0.01,
        size_decimals=2,
        price_decimals=5,
        default_spread=0.00012,
        broker_epic="CS.D.EURUSD.CFD.IP",
        quote_currency="USD",
    ),
    "GBP/USD": AssetSpec(
        symbol="GBP/USD",
        yf_ticker="GBPUSD=X",
        category=AssetCategory.FOREX,
        pip_size=0.0001,
        value_per_pip_per_unit_eur=9.2,
        min_size=0.01,
        size_decimals=2,
        price_decimals=5,
        default_spread=0.00015,
        broker_epic="CS.D.GBPUSD.CFD.IP",
        quote_currency="USD",
    ),
    "USD/JPY": AssetSpec(
        symbol="USD/JPY",
        yf_ticker="USDJPY=X",
        category=AssetCategory.FOREX,
        pip_size=0.01,
        value_per_pip_per_unit_eur=6.2,
        min_size=0.01,
        size_decimals=2,
        price_decimals=3,
        default_spread=0.015,
        broker_epic="CS.D.USDJPY.CFD.IP",
        quote_currency="JPY",
    ),
    "USD/CHF": AssetSpec(
        symbol="USD/CHF",
        yf_ticker="USDCHF=X",
        category=AssetCategory.FOREX,
        pip_size=0.0001,
        value_per_pip_per_unit_eur=10.5,
        min_size=0.01,
        size_decimals=2,
        price_decimals=5,
        default_spread=0.00016,
        broker_epic="CS.D.USDCHF.CFD.IP",
        quote_currency="CHF",
    ),
    "AUD/USD": AssetSpec(
        symbol="AUD/USD",
        yf_ticker="AUDUSD=X",
        category=AssetCategory.FOREX,
        pip_size=0.0001,
        value_per_pip_per_unit_eur=9.2,
        min_size=0.01,
        size_decimals=2,
        price_decimals=5,
        default_spread=0.00015,
        broker_epic="CS.D.AUDUSD.CFD.IP",
        quote_currency="USD",
    ),
    # --- Equity Indices (size in CFD contracts, 1 point = 1.0 price unit) ---
    "S&P 500": AssetSpec(
        symbol="S&P 500",
        yf_ticker="^GSPC",
        category=AssetCategory.INDEX,
        pip_size=1.0,
        value_per_pip_per_unit_eur=1.0,
        min_size=0.1,
        size_decimals=2,
        price_decimals=2,
        default_spread=0.6,
        broker_epic="IX.D.SPTRD.IBE.IP",
        quote_currency="USD",
    ),
    "NASDAQ 100": AssetSpec(
        symbol="NASDAQ 100",
        yf_ticker="^NDX",
        category=AssetCategory.INDEX,
        pip_size=1.0,
        value_per_pip_per_unit_eur=1.0,
        min_size=0.1,
        size_decimals=2,
        price_decimals=2,
        default_spread=1.5,
        broker_epic="IX.D.NASDAQ.IBE.IP",
        quote_currency="USD",
    ),
    "DOW JONES": AssetSpec(
        symbol="DOW JONES",
        yf_ticker="^DJI",
        category=AssetCategory.INDEX,
        pip_size=1.0,
        value_per_pip_per_unit_eur=1.0,
        min_size=0.1,
        size_decimals=2,
        price_decimals=2,
        default_spread=2.5,
        broker_epic="IX.D.DOW.IBE.IP",
        quote_currency="USD",
    ),
    "GERMANY 40": AssetSpec(
        symbol="GERMANY 40",
        yf_ticker="^GDAXI",
        category=AssetCategory.INDEX,
        pip_size=1.0,
        value_per_pip_per_unit_eur=1.0,
        min_size=0.1,
        size_decimals=2,
        price_decimals=2,
        default_spread=1.5,
        broker_epic="IX.D.DAX.IBE.IP",
        quote_currency="EUR",
    ),
    "FRANCE 40": AssetSpec(
        symbol="FRANCE 40",
        yf_ticker="^FCHI",
        category=AssetCategory.INDEX,
        pip_size=1.0,
        value_per_pip_per_unit_eur=1.0,
        min_size=0.1,
        size_decimals=2,
        price_decimals=2,
        default_spread=1.2,
        broker_epic="IX.D.CAC.IFE.IP",
        quote_currency="EUR",
    ),
    "UK 100": AssetSpec(
        symbol="UK 100",
        yf_ticker="^FTSE",
        category=AssetCategory.INDEX,
        pip_size=1.0,
        value_per_pip_per_unit_eur=1.15,
        min_size=0.1,
        size_decimals=2,
        price_decimals=2,
        default_spread=1.2,
        broker_epic="IX.D.FTSE.IFE.IP",
        quote_currency="GBP",
    ),
    "JAPAN 225": AssetSpec(
        symbol="JAPAN 225",
        yf_ticker="^N225",
        category=AssetCategory.INDEX,
        pip_size=1.0,
        value_per_pip_per_unit_eur=0.65,
        min_size=0.1,
        size_decimals=2,
        price_decimals=2,
        default_spread=8.0,
        broker_epic="IX.D.NIKKEI.IFM.IP",
        quote_currency="JPY",
    ),
    "EU STOCKS 50": AssetSpec(
        symbol="EU STOCKS 50",
        yf_ticker="^STOXX50E",
        category=AssetCategory.INDEX,
        pip_size=1.0,
        value_per_pip_per_unit_eur=1.0,
        min_size=0.1,
        size_decimals=2,
        price_decimals=2,
        default_spread=1.5,
        broker_epic="IX.D.STXE.IFM.IP",
        quote_currency="EUR",
    ),
    # --- Commodities ---
    "GOLD": AssetSpec(
        symbol="GOLD",
        yf_ticker="GC=F",
        category=AssetCategory.COMMODITY,
        pip_size=1.0,
        value_per_pip_per_unit_eur=1.0,
        min_size=0.1,
        size_decimals=2,
        price_decimals=2,
        default_spread=0.4,
        broker_epic="CS.D.CFEGOLD.CEB.IP",
        quote_currency="USD",
    ),
    "SILVER": AssetSpec(
        symbol="SILVER",
        yf_ticker="SI=F",
        category=AssetCategory.COMMODITY,
        pip_size=0.01,
        value_per_pip_per_unit_eur=1.0,
        min_size=0.1,
        size_decimals=2,
        price_decimals=3,
        default_spread=0.03,
        broker_epic="CS.D.CFDSILVER.CFM.IP",
        quote_currency="USD",
    ),
    "US CRUDE": AssetSpec(
        symbol="US CRUDE",
        yf_ticker="CL=F",
        category=AssetCategory.COMMODITY,
        pip_size=0.01,
        value_per_pip_per_unit_eur=1.0,
        min_size=0.1,
        size_decimals=2,
        price_decimals=2,
        default_spread=0.04,
        broker_epic="CC.D.CL.UEB.IP",
        quote_currency="USD",
    ),
    "BRENT CRUDE": AssetSpec(
        symbol="BRENT CRUDE",
        yf_ticker="BZ=F",
        category=AssetCategory.COMMODITY,
        pip_size=0.01,
        value_per_pip_per_unit_eur=1.0,
        min_size=0.1,
        size_decimals=2,
        price_decimals=2,
        default_spread=0.04,
        broker_epic="CC.D.LCO.UNC.IP",
        quote_currency="USD",
    ),
}

SYMBOL_MAP: Dict[str, str] = {sym: spec.yf_ticker for sym, spec in ASSET_CATALOG.items()}

_ALIAS_MAP: Dict[str, str] = {
    "SP500": "S&P 500",
    "SPX": "S&P 500",
    "US500": "S&P 500",
    "NAS100": "NASDAQ 100",
    "NDX": "NASDAQ 100",
    "US30": "DOW JONES",
    "DAX": "GERMANY 40",
    "DAX40": "GERMANY 40",
    "CAC40": "FRANCE 40",
    "FTSE100": "UK 100",
    "NIKKEI225": "JAPAN 225",
    "EUROSTOXX50": "EU STOCKS 50",
    "XAUUSD": "GOLD",
    "XAGUSD": "SILVER",
    "WTI": "US CRUDE",
    "BRENT": "BRENT CRUDE",
}

for _sym, _spec in ASSET_CATALOG.items():
    _clean = "".join(ch for ch in _sym.upper() if ch.isalnum())
    _ALIAS_MAP[_clean] = _sym
    _ALIAS_MAP[_sym.upper()] = _sym
    if _spec.broker_epic:
        _ALIAS_MAP[_spec.broker_epic.upper()] = _sym


def normalize_symbol(symbol: str) -> str:
    """Normalize arbitrary symbol/EPIC aliases to a canonical key where possible."""
    if not symbol:
        return ""
    raw = symbol.strip().upper()
    if raw in _ALIAS_MAP:
        return _ALIAS_MAP[raw]
    cleaned = "".join(ch for ch in raw if ch.isalnum())
    if cleaned in _ALIAS_MAP:
        return _ALIAS_MAP[cleaned]
    if raw.count(".") >= 2:
        parts = raw.split(".")
        if len(parts) > 2 and parts[2] in _ALIAS_MAP:
            return _ALIAS_MAP[parts[2]]
    return raw


def get_asset_spec(symbol: str) -> Optional[AssetSpec]:
    """Return AssetSpec for a canonical or aliased symbol, or None if unknown."""
    canonical = normalize_symbol(symbol)
    return ASSET_CATALOG.get(canonical)


def list_symbols(category: Optional[AssetCategory] = None) -> List[str]:
    """Return list of canonical symbols, optionally filtered by category."""
    if category is None:
        return list(ASSET_CATALOG.keys())
    return [sym for sym, spec in ASSET_CATALOG.items() if spec.category == category]
