# Multi-Agent Algorithmic Trading System

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![LangGraph](https://img.shields.io/badge/orchestration-LangGraph-orange.svg)](https://github.com/langchain-ai/langgraph)
[![Streamlit](https://img.shields.io/badge/GUI-Streamlit-red.svg)](https://streamlit.io/)
[![Code Style: PEP 8](https://img.shields.io/badge/code%20style-PEP%208-green.svg)](https://peps.python.org/pep-0008/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

An enterprise-grade, modular, multi-agent algorithmic trading system engineered for disciplined capital preservation, automated trade evaluation, and rule-based market execution across Forex, stock indices, and commodities.

Built with **LangGraph**, the system models the complete decision lifecycle as a deterministic, stateful directed acyclic graph (DAG). The architecture strictly decouples peripheral risk, behavioral, and macroeconomic validations from the central reasoning engine, eliminating emotional bias, preventing revenge trading, and enforcing mathematical risk management on every order.

---

## Executive Summary & Engineering Highlights

* **Stateful Graph Orchestration**: Built upon **LangGraph** `StateGraph`, propagating a unified typed `TradingState` across specialized peripheral and core decision nodes.
* **Deterministic Risk Layer**: Fully separates LLM qualitative pattern recognition from monetary calculations. Position sizing, stop-loss / take-profit levels, and minimum risk-to-reward ($R:R \ge 2.0$) thresholds are enforced strictly via deterministic Python mathematical formulas.
* **Psychological & Behavioral Circuit Breakers**: Built-in emotional controls halt operations after consecutive daily losses or severe drawdowns to prevent tilt and revenge trading.
* **Macroeconomic & Volatility Shield**: Live feeds track VIX panic spikes ($VIX \ge 30.0$) and schedule-aware high-impact economic news (CPI, NFP, FOMC) with a cascading multi-source fallback (Finnhub API $\rightarrow$ ForexFactory XML $\rightarrow$ Yahoo/Investing).
* **Dual Broker Execution Layer**: Abstracted broker contract supporting both production REST trading with **Live REST Broker** (featuring automatic session token rotation and asynchronous order confirmation polling) and an offline, zero-network **MockBroker** for simulation and backtesting.
* **Real-Time Streamlit Command Center**: Full-featured interactive GUI providing live account telemetry, hardware resource monitoring (CPU, RAM, GPU), dynamic session scheduling, and IPC-based bot control (`START`, `PAUSE`, `STOP`).

---

## Architecture & Workflow

The pipeline executes a peripheral-to-core evaluation flow before committing any order to market:

```
                      [Market & Account Data Input]
                                    │
                                    ▼
                        ┌───────────────────────┐
                        │     AgenteInterne     │ ──► Drawdown & Position Limits Check
                        └───────────┬───────────┘
                                    │ (Passed)
                                    ▼
                        ┌───────────────────────┐
                        │     AgenteEsterne     │ ──► VIX Panic & High-Impact News Filter
                        └───────────┬───────────┘
                                    │ (Passed)
                                    ▼
                        ┌───────────────────────┐
                        │      AgenteTrend      │ ──► D1 EMA50 Trend & H4 Setup Alignment
                        └───────────┬───────────┘
                                    │ (Aligned)
                                    ▼
                        ┌───────────────────────┐
                        │  LLMGestionePosizione │ ──► Active Trade Shielding & Emergency Exit
                        └───────────┬───────────┘
                                    │
                                    ▼
                        ┌───────────────────────┐
                        │     LLMDecisionale    │ ──► Structured LLM Signal + Deterministic Math
                        └───────────┬───────────┘
                                    │ (R:R >= 2.0 & Valid)
                                    ▼
                        ┌───────────────────────┐
                        │     AgenteJournal     │ ──► CSV Journal Audit Trail & Registry
                        └───────────┬───────────┘
                                    │
                                    ▼
                                  [END]
```

### Shared State Schema (`TradingState`)

Nodes communicate by reading and updating a centralized state object:
```python
class TradingState(TypedDict):
    current_date: str            # ISO date or timestamp of evaluation
    current_symbol: str          # Asset symbol (e.g. 'EUR/USD', 'S&P 500')
    market_data: dict            # Bid/Ask quotes, D1 EMA50, H4 structure setup
    external_data: dict          # Current VIX level, news calendar events
    account_state: dict          # Equity, balance, active positions, daily drawdown
    internal_analysis: dict      # Output flags from AgenteInterne
    external_analysis: dict      # Output flags from AgenteEsterne
    trend_analysis: dict         # Output flags from AgenteTrend
    llm_decision: dict           # Action (BUY/SELL/HOLD), sizing, absolute SL/TP
    journal_entry: str           # Status confirmation message
```

---

## Pipeline Nodes & Agents

### 1. `AgenteInterne` (Risk & Behavioral Sentinel)
* **File**: `src/agents/agente_interne.py`
* **Objective**: Guard trading capital against reckless sizing and psychological burnout.
* **Rules Enforced**:
  * **Max Active Positions**: Configurable ceiling via `MAX_OPEN_POSITIONS` (default: **5**, evaluated as `positions_count >= max_open_pos`).
  * **Daily Drawdown Limit**: Halts trading if daily drawdown reaches or exceeds **5.0%** (`MAX_DAILY_DRAWDOWN_PCT`, default: `5.0`).
  * **Overall Drawdown Limit**: Emergency circuit breaker if overall drawdown reaches **30.0%** (`overall_drawdown_pct >= 30.0`).
  * **Revenge Trading Circuit Breaker**: Disables trading for the day if the account records consecutive losses reaching `MAX_CONSECUTIVE_LOSSES` (default: **4**).
  * **Pre-emptive Risk Scaling**: If overall drawdown reaches **15.0%** (below the 30% hard stop), an `overall_drawdown_warning` flag is raised to scale down subsequent position risk from 1.5% to 1.0%.

### 2. `AgenteEsterne` (Macroeconomic & Volatility Shield)
* **File**: `src/agents/agente_esterne.py`
* **Objective**: Prevent entering low-liquidity whipsaws or high-volatility spikes.
* **Rules Enforced**:
  * **VIX Panic Gate**: Completely blocks trading if the CBOE Volatility Index reaches or exceeds **30.0** (`vix_level >= 30.0`).
  * **S&P 500 Exposure Dampener**: If VIX is elevated (**25.0 to 30.0**), S&P 500 sizing is reduced by 50% (`vix_size_multiplier = 0.5`). Other assets trade normally.
  * **High-Impact News Quarantine**: Halts trading within a **30-minute window** before or after scheduled high-impact events (NFP, CPI, FOMC, Rate Decisions).
  * **Resilient News Daemon**: The background worker (`src/tools/news_fetcher.py`) utilizes a multi-source fallback hierarchy: Finnhub API $\rightarrow$ ForexFactory RSS/XML $\rightarrow$ Yahoo/Investing scraping.
  * **Weekend Trading Freeze**: Automatically blocks evaluations between **Friday 23:00 and Sunday 23:00 UTC**, with continuous 24/7 exceptions for cryptocurrency assets (e.g. `BITCOIN`).

### 3. `AgenteTrend` (Technical Structure & Trend Alignment)
* **File**: `src/agents/agente_trend_journal.py`
* **Objective**: Ensure all trade candidates follow higher-timeframe directional bias.
* **Rules Enforced**:
  * **Daily Trend Bias (D1 EMA 50)**:
    * `BULLISH`: Price above Daily EMA 50.
    * `BEARISH`: Price below Daily EMA 50.
  * **4-Hour (H4) Execution Setup**: Validates price action patterns against the D1 trend:
    * Bullish setup: `PULLBACK_PINBAR_BULL` or momentum `STRONG_TREND_BULL` (ADX $\ge$ 25, Volume > SMA20).
    * Bearish setup: `PULLBACK_PINBAR_BEAR` or momentum `STRONG_TREND_BEAR` (ADX $\ge$ 25, Volume > SMA20).
  * Fast-rejects any market state that lacks structural confirmation.

### 4. `LLMGestionePosizione` (Active Risk Manager)
* **File**: `src/agents/llm_gestione_posizione.py`
* **Objective**: Continuously monitor and protect active market exposures.
* **Rules Enforced**:
  * **Dynamic ATR Trailing / Shielding**: Detects orphan positions without stops and calculates ATR-based Stop Loss and Take Profit levels via broker API PUT updates.
  * **Emergency Exit**: Triggers an immediate market CLOSE if an open position experiences substantial adverse movement aligned with a higher-timeframe trend reversal.
  * **Profit Running**: Maintains active winning trades when trend momentum remains intact.

### 5. `LLMDecisionale` (Core Reasoning & Deterministic Mathematics)
* **File**: `src/agents/llm_decisionale.py`
* **Objective**: Combine deep reasoning with mathematical rigor.
* **Rules Enforced**:
  * **Pre-Check Bypass (Fast-Return)**: If preceding risk agents indicate a block or invalid technical setup, the node bypasses LLM invocation immediately, returning `HOLD` to conserve API tokens and compute latency.
  * **Structured LLM Signal**: Queries LLM (`Gemini-2.5-Pro` or local `Ollama` models) using LangChain's structured output format to obtain direction and candidate setups.
  * **Deterministic Mathematical Override** (`src/tools/gestione_matematica.py`):
    1. **Monetary Risk Sizing**: Allocates **1.5% of equity** (or **1.0%** if drawdown warning is active).
    2. **Asset-Specific Sizing**:
       * *Forex*: Lot-size calculation $\text{Size} = \frac{\text{Risk EUR}}{\text{SL Distance} \times \text{Pip Value (9.0)}}$, rounded to 2 decimal places.
       * *Indices / Commodities*: Unit sizing $\text{Size} = \frac{\text{Risk EUR}}{\text{SL Distance}}$, rounded to 4 decimal places.
       * *Volatility Multiplier*: Multiplied by `vix_size_multiplier` when applicable.
    3. **Stop Loss & Take Profit Price Calculation**:
       * Long: $\text{SL} = \text{Ask} - (\text{SL Distance} \times \text{Pip Size})$, $\text{TP} = \text{Ask} + (\text{TP Distance} \times \text{Pip Size})$.
       * Short: $\text{SL} = \text{Bid} + (\text{SL Distance} \times \text{Pip Size})$, $\text{TP} = \text{Bid} - (\text{TP Distance} \times \text{Pip Size})$.
       * Forex pip size is automatically set to `0.01` for JPY crosses and `0.0001` for standard currency pairs.
    4. **Hard Risk-to-Reward ($R:R$) Gate**: Enforces $R:R = \frac{\text{TP Distance}}{\text{SL Distance}} \ge 2.0$. Any setup falling below $2.0$ is strictly vetoed and reset to `HOLD`.

### 6. `AgenteJournal` (Audit Trail & Trade Journaling)
* **File**: `src/agents/agente_trend_journal.py`
* **Objective**: Provide an immutable audit log for post-trade statistical analysis.
* **Format**: Generates a unique UUID hash and records timestamps, asset, direction, strategy setup, risk EUR, lot size, entry price, SL, TP, emotional state, and LLM rationale into `data/trading_journal.csv`.

---

## Broker Interfaces & Abstraction Layer

The broker integration layer is abstracted in `src/interfaces/`:

```
                    ┌─────────────────────────┐
                    │     BrokerInterface     │ (Abstract Base Class)
                    └────────────┬────────────┘
                                 │
                 ┌───────────────┴───────────────┐
                 ▼                               ▼
       ┌───────────────────┐           ┌───────────────────┐
       │     LiveBrokerClient      │           │    MockBroker     │
       │ (Live REST Gateway) │           │(In-Memory Testing)│
       └───────────────────┘           └───────────────────┘
```

* **`BrokerInterface`** (`src/interfaces/broker_interface.py`):
  Standard contract defining `get_account_balance()`, `get_current_price()`, `execute_trade()`, `place_pending_order()`, `get_open_positions()`, and `close_position()`.
* **`LiveBrokerClient`** (`src/interfaces/ig_client.py`):
  Production adapter for Live REST Broker REST API (Demo & Live environments). Includes:
  * Automatic session renewal handling HTTP 401/403 status codes by regenerating `CST` and `X-SECURITY-TOKEN` headers.
  * Asynchronous order confirmation polling (`confirms/{dealReference}`) to retrieve definitive ticket IDs.
  * Normalization and flattening of nested Broker position and market payload objects into uniform schemas.
* **`MockBroker`** (`src/interfaces/broker_interface.py`):
  In-memory simulated broker tracking balances and positions with zero external dependencies, ideal for automated testing and CI/CD pipelines.

---

## Repository Structure

```
.
├── configs/
│   └── .env.example             # Template for API keys, broker, and model settings
├── data/
│   ├── historical_data/         # Historical tick/bar datasets (.gitkeep)
│   ├── backtest_journal.csv     # Backtest execution audit log template
│   ├── bot_control.json         # IPC process control bridge
│   ├── bot_log.txt              # Live execution runtime log template
│   ├── market_cache.json        # Macroeconomic and technical indicators cache
│   ├── mock_history.csv         # Simulation price feed template
│   ├── news_fetcher.log         # Background news fetcher log template
│   ├── notifications.json       # System alerts and notifications store
│   └── trading_journal.csv      # Live trade journal template
├── docs/
│   ├── base/                    # Core trading rules, formulas, and guidelines
│   ├── 1_Risk_and_Money_Management.md
│   ├── 2_Gestione_Operativa_e_Strategica.md
│   ├── 3_Gestione_Statistica_e_Monitoraggio.md
│   ├── 4_Gestione_Emotiva_e_Comportamentale.md
│   ├── 5_Gestione_Amministrativa_e_Infrastrutturale.md
│   ├── 6_Gestione_Ambiente_Esterno_e_Macroeconomia.md
│   └── internal_logic.md        # Detailed internal design specifications
├── src/
│   ├── agents/                  # LangGraph agent nodes (risk, trend, LLM brain, journal)
│   ├── backtest/                # Historical backtesting engine
│   ├── interfaces/              # Broker adapters (LiveBrokerClient, MockBroker, MT5Client)
│   ├── tools/                   # Math calculators, news fetcher, technical analysis
│   ├── ui/                      # Streamlit interactive dashboard
│   ├── utils/                   # Notification and sync utilities
│   ├── config.py                # Environment configuration loader
│   ├── graph.py                 # Core LangGraph StateGraph pipeline definition
│   ├── live_runner.py           # Real-time multi-asset market scanning loop
│   └── main.py                  # Single evaluation cycle dry-run entrypoint
├── tests/                       # Unit, integration, and mock test suite
├── .gitignore                   # Standard Python gitignore
├── requirements.txt             # Project dependencies
├── TradingAgent.vbs             # Windows background desktop launcher
└── README.md                    # Project documentation
```

---

## Getting Started

### Prerequisites
* Python 3.10 or higher
* (Optional) [Ollama](https://ollama.com/) if running local open-source LLMs (e.g. `llama3`, `mistral`)
* (Optional) An Live Trading Demo or Live account for broker connectivity

### Installation

1. **Clone the repository**:
   ```bash
   git clone <REPO_URL>
   cd traiding_agent
   ```

2. **Create and activate a virtual environment**:
   * Windows:
     ```powershell
     python -m venv .venv
     .\.venv\Scripts\Activate.ps1
     ```
   * Linux / macOS:
     ```bash
     python3 -m venv .venv
     source .venv/bin/activate
     ```

3. **Install dependencies**:
   ```bash
   pip install --upgrade pip
   pip install -r requirements.txt
   ```

4. **Configure environment variables**:
   Copy the example template to create your `.env` file:
   ```bash
   cp configs/.env.example configs/.env
   ```
   Open `configs/.env` and specify your credentials:
   ```env
   # LLM Model Configuration
   GEMINI_API_KEY=your_gemini_api_key_here
   OLLAMA_BASE_URL=http://localhost:11434
   USE_LOCAL_MODEL=true

   # Broker Configuration
   BROKER_USERNAME=your_BROKER_USERNAME
   BROKER_PASSWORD=your_BROKER_PASSWORD
   BROKER_API_KEY=your_BROKER_API_KEY
   BROKER_ACCOUNT_ID=your_BROKER_ACCOUNT_ID
   BROKER_ENVIRONMENT=demo
   USE_MOCK_BROKER=true

   # Risk Limits
   MAX_OPEN_POSITIONS=5
   MAX_CONSECUTIVE_LOSSES=4
   MAX_DAILY_DRAWDOWN_PCT=5.0

   # News API (Optional)
   FINNHUB_API_KEY=your_finnhub_api_key
   ```

---

## Execution Modes

### 1. Interactive GUI Dashboard (Streamlit)
Launch the real-time Command Center to monitor account balance, equity curve, hardware usage, and system logs:

```bash
streamlit run src/ui/dashboard.py
```
*On Windows, you can also launch the dashboard directly in the background using `TradingAgent.vbs`.*

### 2. Live Market Scanner Loop
Executes continuous scanning over configured market instruments with scheduled operation windows:

```bash
python src/live_runner.py
```

### 3. Dry-Run Evaluation (Single Cycle)
Executes a single end-to-end evaluation cycle across the LangGraph state graph using mock inputs without placing actual trades:

```bash
python src/main.py
```

### 4. Historical Backtester
Evaluates historical bar data from `data/mock_history.csv` through the LangGraph pipeline, logging outcomes to `data/backtest_journal.csv`:

```bash
python src/backtest/engine.py
```

---

## Verification & Quality Assurance

### Running Automated Tests
Run the comprehensive test suite with pytest:

```bash
pytest -v
```

Or using Python's built-in `unittest`:
```bash
python -m unittest discover -s tests -p "test_*.py"
```

### Code Style Compliance
Verify PEP 8 compliance across the codebase:

```bash
flake8 src/
```

---

## Portfolio & Technical Highlights

This project demonstrates core competencies in:
* **Production AI Engineering**: Structuring non-deterministic LLMs inside reliable, stateful graph architectures (LangGraph) with guaranteed output structures via Pydantic.
* **Financial Risk Engineering**: Enforcing algorithmic capital preservation rules (VIX scaling, ATR-based SL/TP, $R:R$ filters, drawdown limits) where code strictly supersedes LLM suggestions.
* **Fault-Tolerant Systems**: Multi-source fallback data ingestion, automatic session re-authentication, IPC file-lock collision handling, and headless background workers.
* **Full-Stack Python Development**: Modern async/sync workflows, REST API integrations, clean OOP interfaces, and real-time Streamlit data visualization.

---

## Disclaimer & License

> **Disclaimer**: This software is developed for educational, research, and portfolio demonstration purposes only. Algorithmic trading involves substantial risk of capital loss. Past performance in backtesting or paper trading is not indicative of future results. The authors assume no liability for financial losses incurred through the use of this software.

Distributed under the **MIT License**.
