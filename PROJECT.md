# Project: Multi-Agent Algorithmic Trading System (`traiding_agent`)

## Architecture
- **Orchestration (`src/graph.py`)**: Conditional LangGraph `StateGraph` propagating a JSON-serializable `TradingState`. Runtime dependencies (`broker`, `db`) are injected via `RunnableConfig["configurable"]`.
- **Models (`src/models/assets.py`)**: Immutable `AssetSpec` catalog covering 17 instruments across Forex (`EUR/USD`, `GBP/USD`, `USD/JPY`, `USD/CHF`, `AUD/USD`), Equity Indices (`S&P 500`, `NASDAQ 100`, `DOW JONES`, `GERMANY 40`, `FRANCE 40`, `UK 100`, `JAPAN 225`, `EU STOCKS 50`), and Commodities (`GOLD`, `SILVER`, `US CRUDE`, `BRENT CRUDE`).
- **Storage (`src/storage/db.py`)**: Unified `DatabaseManager` using SQLite in `WAL` mode (`data/trading_agent.db`) for `bot_control`, `market_cache`, `paper_account`, `paper_positions`, `trades`, and `notifications`, with on-demand CSV export.
- **Agents (`src/agents/`)**:
  - `AgenteInterne` (`agente_interne.py`): Account-level risk/behavioral circuit breakers (daily drawdown, overall drawdown, consecutive losses, max open positions, time cutoff respecting `h24_mode`).
  - `AgenteEsterne` (`agente_esterne.py`): VIX panic/dampener filters, ±30 min high-impact news filter, and structured macro headline formatting.
  - `AgenteTrend` (`agente_trend_journal.py`): D1 EMA50 bias, closed-bar H4 structure, ADX(14), and RSI(14) validation.
  - `LLMDecisionale` (`llm_decisionale.py`): Strict `Literal` Pydantic output (`Gemini` / `Ollama` / `rule_based` fallback) + deterministic multi-asset math override (`gestione_matematica.py`).
  - `LLMGestionePosizione` (`llm_gestione_posizione.py`): Active open-position protection (`HOLD` / `CLOSE` / `UPDATE` SL-TP), always reachable even when new entries are blocked.
  - `AgenteEsecutore` (`agente_esecuzione.py`) & `AgenteJournal` (`agente_trend_journal.py`): Broker execution and SQLite audit logging.
- **Interfaces (`src/interfaces/`)**:
  - `BrokerInterface`, `PaperBroker` (alias `MockBroker`) with intrabar `evaluate_bar()` simulation, and optional `LiveBrokerClient` (requires explicit `BROKER_BASE_URL`).
- **Backtesting (`src/backtest/engine.py`)**: Bar-by-bar zero-lookahead `BacktestEngine` outputting `BacktestReport` KPIs.
- **UI (`src/ui/dashboard.py`)**: Streamlit Command Center using `@st.fragment(run_every="3s")` and interactive backtest runner.

## Interface Contracts
### `TradingState` Schema (`src/graph.py`)
```python
class TradingState(TypedDict, total=False):
    current_date: str
    current_symbol: str
    h24_mode: bool
    market_data: Dict[str, Any]
    external_data: Dict[str, Any]
    account_state: Dict[str, Any]
    position_data: Optional[Dict[str, Any]]
    internal_analysis: Dict[str, Any]
    external_analysis: Dict[str, Any]
    trend_analysis: Dict[str, Any]
    llm_decision: Dict[str, Any]
    position_decision: Dict[str, Any]
    execution_result: Dict[str, Any]
    journal_entry: str
```
