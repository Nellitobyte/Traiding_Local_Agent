# Project: Trading Agent Reorganization & Verification

## Architecture
- **Source Code**: Located under `src/`. Uses a LangGraph state graph (`graph.py`) to execute a multi-agent trading evaluation pipeline:
  - `AgenteInterne` (`src/agents/agente_interne.py`): Evaluates internal account metrics (drawdown, active positions count).
  - `AgenteEsterne` (`src/agents/agente_esterne.py`): Evaluates external market filters (VIX level, high-impact news).
  - `AgenteTrend` (`src/agents/agente_trend_journal.py`): Checks trends, historical alignment, and manages journal file writing.
  - `LLMDecisionale` (`src/agents/llm_decisionale.py`): Integrates with ChatGoogleGenerativeAI/ChatOllama to compute entry actions, SL, TP, and sizing.
- **Interfaces**:
  - `BrokerInterface` (`src/interfaces/broker_interface.py`): Common interface for brokers.
  - `IGClient`, `MT5Client` (`src/interfaces/`): Concrete broker adapters.
- **Tools**:
  - `gestione_matematica.py` (`src/tools/`): Size and risk management calculators.

## Code Layout
- `src/`: Core Python source code files.
- `docs/`: All trading plan and architecture markdown documentation.
- `configs/`: Configuration templates and environment variables.
- `data/`: In-memory and CSV files, including `trading_journal.csv` and `mock_history.csv`.
- `tests/`: Automated unit and integration tests (pytest).

## Milestones
| # | Name | Scope | Dependencies | Status |
|---|------|-------|-------------|--------|
| 1 | R2: File Reorganization | Restructure codebase, move docs to `docs/` and configs to `configs/`, fix paths | None | DONE |
| 2 | R1: IG API Verification & Alignment | Verify IG API connections, credentials configuration, and integration correctness with the LangGraph pipeline. Ensure linter passes. | M1 | DONE |
| 3 | R3: Mocked & Demo Testing | Write pytest unit and integration tests with mocked/demo IG API and LLM interfaces, verifying graph execution without crashes. | M2 | DONE |
| 4 | R4: Documentation | Create comprehensive `README.md` in root with Description, How it Works, and Usage | M3 | DONE |
| 5 | IG Price Format & API Investigation (R1) | Investigate point-based vs pip-based prices for IG, EPIC configurations, and 403 Forbidden errors | M4 | DONE |
| 6 | Mathematical Adaptation & Rate Limit Handling (R2, R3) | Implement Stop Loss, Take Profit scaling, correct mappings, and exception catcher for LLM rate limits | M5 | DONE |
| 7 | Verification & Testing (Acceptance Criteria) | Verify pipeline liveness, rate limits, correctness, lint compliance, and forensic integrity | M6 | DONE |
| 8 | Investigation & Plan Formulation | Investigate currency pricing errors on IG Demo API market orders across all configured EPICs | M7 | DONE |
| 9 | Fix Implementation & Verification Script | Apply currency resolution fix and build/verify execution script | M8 | DONE |
| 10| Verification & Forensic Auditing | Verify client, run automated execution tests, run linter and forensic audits | M9 | DONE |
| 11| Dynamic SL/TP and Trading Controls Investigation | Investigate dynamic SL/TP proposed by LLM, multiple trade prevention, cutoff hours, and continuous scanning | M10 | DONE |
| 12| Operational Logic Implementation & Test Suite | Implement controls, update tests | M11 | DONE |
| 13| Verification, Review, and Forensic Auditing | Review and run forensic audits on the controls | M12 | DONE |
| 14| Exploration & Investigation of VIX, Finnhub, and Caching Setup | Investigate yfinance VIX fetching, Finnhub API integration, JSON caching, and Streamlit execution | M13 | DONE |
| 15| Daemon Implementation & Code Integration | Implement news_fetcher.py daemon, update live_runner.py, agente_esterne.py, and dashboard.py | M14 | DONE |
| 16| Verification, Review, and Forensic Auditing | Validate news_fetcher daemon functionality, integration, and run forensic audits | M15 | DONE |


## Interface Contracts
### Agent State Schema
```python
class AgentState(TypedDict):
    balance: float
    daily_drawdown_pct: float
    active_positions_count: int
    vix_level: float
    market_news: list
    symbol: str
    decision: dict  # {'action': 'BUY'/'SELL'/'HOLD', 'size': float, 'sl': float, 'tp': float, 'reasoning': str}
    internal_blocked: bool
    external_blocked: bool
```
