# Multi-Agent Algorithmic Trading System

[![CI](https://github.com/Nellitobyte/Traiding_Local_Agent/actions/workflows/ci.yml/badge.svg)](https://github.com/Nellitobyte/Traiding_Local_Agent/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![LangGraph](https://img.shields.io/badge/orchestration-LangGraph-orange.svg)](https://github.com/langchain-ai/langgraph)
[![Streamlit](https://img.shields.io/badge/GUI-Streamlit-red.svg)](https://streamlit.io/)
[![SQLite WAL](https://img.shields.io/badge/storage-SQLite%20WAL-003B57.svg)](https://www.sqlite.org/wal.html)
[![Ruff](https://img.shields.io/badge/code%20style-Ruff-purple.svg)](https://docs.astral.sh/ruff/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

A modular, multi-agent algorithmic trading system engineered for disciplined capital preservation, automated trade evaluation, and deterministic risk-based execution across **Forex**, **Equity Indices**, and **Commodities**.

Built with **LangGraph** as a true conditional Directed Acyclic Graph (DAG) and backed by **SQLite WAL** persistence, the system runs **out-of-the-box in Zero-Config Paper Trading & Historical OHLC Backtest mode**—no external broker credentials required—while supporting local **Ollama** models, **Google Gemini**, or a deterministic quantitative policy fallback (`rule_based`).

---

## Key Engineering Highlights

* **Conditional LangGraph DAG (`src/graph.py`)**: Uses `add_conditional_edges` for immediate short-circuit exits on risk/macro/trend blocks and separates runtime dependencies (`BrokerInterface`, `DatabaseManager`) via `RunnableConfig` so `TradingState` remains 100% JSON-serializable.
* **Unified Multi-Asset Risk Engine (`src/models/assets.py`, `src/tools/gestione_matematica.py`)**: Typed `AssetSpec` catalog covering **17 instruments** (5 Forex pairs, 8 Equity Indices, 4 Commodities) with native price-unit ATR sizing, leverage caps, and strict enforcement of Risk-to-Reward ($R:R \ge 2.0$).
* **Closed-Bar Technical Pipeline (`src/tools/technical_analysis.py`)**: Vectorized 2-call `yfinance` batch ingestion with 4-hour (`4h`) OHLCV resampling on **closed bars only**, computing `EMA50 D1`, `EMA20 H4`, `ADX(14)`, `RSI(14)`, and `ATR(14)`.
* **Real Macro Context (`src/tools/news_fetcher.py`)**: Multi-source calendar & headline aggregator (Finnhub $\rightarrow$ ForexFactory XML with `America/New_York` DST $\rightarrow$ Investing RSS) feeding real headlines and VIX levels to the LLM agents.
* **ACID SQLite WAL Persistence (`src/storage/db.py`)**: Replaces concurrent JSON/CSV polling with a single WAL-mode SQLite database (`data/trading_agent.db`) shared safely across the Streamlit Command Center, Live Scanner, and News Daemon, plus one-click CSV export.
* **Zero-Lookahead OHLC Backtester (`src/backtest/engine.py`)**: Simulates bar-by-bar entries, spreads, conservative intrabar SL/TP hits, and trailing stop ratchets, outputting institutional metrics (*Win Rate*, *Profit Factor*, *Expectancy in R*, *Max Drawdown %*, *Sharpe Ratio*).
* **Modern Streamlit Command Center (`src/ui/dashboard.py`)**: Uses native `@st.fragment(run_every="3s")` for flicker-free live telemetry, an interactive **Backtest Strategia** tab, and non-blocking system diagnostics (`psutil`, optional `nvidia-ml-py`).

---

## Conditional Architecture (`TradingState` + `RunnableConfig`)

```
                    [TradingState + RunnableConfig(broker, db)]
                                        │
                                        ▼
                            ┌───────────────────────┐   Blocked (new entry)
                            │     AgenteInterne     │ ──────────────────────► [END]
                            └───────────┬───────────┘
                                        │
                                        ▼
                            ┌───────────────────────┐   Blocked (new entry)
                            │     AgenteEsterne     │ ──────────────────────► [END]
                            └───────────┬───────────┘
                                        │
                      ┌─────────────────┴─────────────────┐
           (Active Position)                     (New Evaluation)
                      ▼                                   ▼
         ┌────────────────────────┐          ┌───────────────────────┐  Invalid
         │  LLMGestionePosizione  │          │      AgenteTrend      │ ────────► [END]
         └────────────┬───────────┘          └───────────┬───────────┘
                      │ (CLOSE/UPDATE)                   │ (Valid)
                      │                                  ▼
                      │                      ┌───────────────────────┐   HOLD
                      │                      │     LLMDecisionale    │ ────────► [END]
                      │                      └───────────┬───────────┘
                      │                                  │ (BUY/SELL)
                      └─────────────────┬────────────────┘
                                        ▼
                            ┌───────────────────────┐
                            │    AgenteEsecutore    │
                            └───────────┬───────────┘
                                        ▼
                            ┌───────────────────────┐
                            │     AgenteJournal     │ ──► SQLite WAL (+ CSV) ──► [END]
                            └───────────────────────┘
```

---

## Supported Multi-Asset Catalog (`src/models/assets.py`)

| Category | Instruments | Sizing Unit |
| :--- | :--- | :--- |
| **Forex (5)** | `EUR/USD`, `GBP/USD`, `USD/JPY`, `USD/CHF`, `AUD/USD` | Standard / Micro Lots (`0.01`) |
| **Indices (8)** | `S&P 500`, `NASDAQ 100`, `DOW JONES`, `GERMANY 40`, `FRANCE 40`, `UK 100`, `JAPAN 225`, `EU STOCKS 50` | CFD Contracts (`0.1`) |
| **Commodities (4)** | `GOLD`, `SILVER`, `US CRUDE`, `BRENT CRUDE` | CFD Contracts (`0.1`) |

---

## Getting Started (Zero-Config)

### 1. Clone & Create Virtual Environment
```bash
git clone https://github.com/Nellitobyte/Traiding_Local_Agent.git
cd Traiding_Local_Agent
python -m venv .venv
```
Activate the environment:
* **Windows (PowerShell)**: `.\.venv\Scripts\Activate.ps1`
* **Linux / macOS**: `source .venv/bin/activate`

### 2. Install Dependencies
```bash
pip install --upgrade pip
pip install -e ".[dev]"
# Or via requirements.txt:
pip install -r requirements.txt
```

### 3. (Optional) Configure `.env`
No configuration is required for Paper Trading or Backtesting. To enable **Google Gemini**, **Ollama**, **Finnhub**, or an external **REST Broker**:
```bash
cp configs/.env.example configs/.env
```
Key variables in `configs/.env`:
* `BROKER_MODE=paper` (`paper` by default; `rest` requires `BROKER_BASE_URL` and API credentials)
* `LLM_PROVIDER=auto` (`auto` tries Gemini $\rightarrow$ local Ollama $\rightarrow$ deterministic `rule_based` fallback)

---

## Execution Modes

### 1. Streamlit Command Center
```bash
streamlit run src/ui/dashboard.py
```
*(On Windows, `TradingAgent.vbs` also launches the dashboard in the background.)*

### 2. Historical OHLC Backtest (Offline Sample Dataset)
```bash
python src/backtest/engine.py
```
Runs bar-by-bar across `data/sample_history.csv` (`EUR/USD`, `S&P 500`, `GOLD`), simulating intrabar SL/TP hits and trailing stops, and prints full performance KPIs plus `data/backtest_journal.csv`.

### 3. Single-Cycle Dry Run
```bash
python src/main.py
```

### 4. Live / Paper Market Scanner
```bash
python src/live_runner.py
```
Runs alongside `python src/tools/news_fetcher.py` (or both can be started/stopped directly from the Streamlit Dashboard via SQLite IPC).

---

## Verification & Quality Assurance

```bash
# Lint check
ruff check src/ tests/

# Run automated unit & integration tests
pytest tests/ -v
```
Every push and pull request to `main` is automatically verified by [`.github/workflows/ci.yml`](.github/workflows/ci.yml) across Python 3.12 and 3.13.

---

## Repository Structure

```text
.
├── .github/workflows/ci.yml     # Automated Ruff + Pytest CI pipeline
├── configs/.env.example         # Environment configuration template
├── data/
│   ├── historical_data/.gitkeep # Cached yfinance historical downloads
│   ├── sample_history.csv       # Multi-asset H4 OHLC dataset for offline backtests
│   ├── backtest_journal.csv     # Backtest CSV export target
│   └── trading_journal.csv      # Live/Paper CSV export target
├── docs/                        # Trading rules, math guides, and internal specs
├── src/
│   ├── agents/                  # LangGraph nodes (internal, external, trend, LLM, execution, journal)
│   ├── backtest/engine.py       # Bar-by-bar OHLC BacktestEngine & BacktestReport
│   ├── interfaces/              # BrokerInterface, PaperBroker, LiveBrokerClient
│   ├── models/assets.py         # Typed AssetSpec catalog (Forex, Indices, Commodities)
│   ├── storage/db.py            # SQLite WAL DatabaseManager
│   ├── tools/                   # Deterministic math, vectorized TA, news/VIX daemon
│   ├── ui/dashboard.py          # Modern Streamlit Command Center (@st.fragment)
│   ├── utils/                   # Broker journal sync & SQLite notifications
│   ├── config.py                # Typed AppConfig loader
│   ├── graph.py                 # Conditional LangGraph DAG definition
│   ├── live_runner.py           # Reactive multi-asset scanner loop
│   └── main.py                  # Single-cycle evaluation entrypoint
├── tests/                       # Comprehensive pytest suite
├── pyproject.toml               # PEP 621 project metadata, Ruff & Pytest config
├── requirements.txt             # Pinned minimum runtime dependencies
└── README.md
```

---

## Disclaimer & License

> **Disclaimer**: This software is developed for educational, research, and portfolio demonstration purposes only. Algorithmic trading involves substantial risk of capital loss. Past performance in backtesting or paper trading is not indicative of future results.

Distributed under the **MIT License**.
