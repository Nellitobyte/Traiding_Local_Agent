# Logica Interna e Interazione tra Agenti (`traiding_agent`)

Questo documento descrive il flusso reale dei dati, la persistenza SQLite WAL, il routing condizionale di LangGraph e le formule matematiche deterministiche implementate nel codebase attuale.

---

## 1. Flusso dei Dati e Mutazione dello Stato (`TradingState`)

L'orchestrazione si basa su un `StateGraph` condizionale (`src/graph.py`). `TradingState` contiene esclusivamente tipi JSON-serializzabili, mentre `broker` (`BrokerInterface`) e `db` (`DatabaseManager`) vengono passati tramite `RunnableConfig["configurable"]`.

1. **`AgenteInterne` (`src/agents/agente_interne.py`)**:
   - Valuta perdite consecutive odierne, drawdown giornaliero (`>= 5.0%`), drawdown complessivo (`>= 30.0%` blocco, `>= 15.0%` warning riduzione rischio a `1.0%`), limite posizioni aperte (`MAX_OPEN_POSITIONS`, default `5`) e cutoff orario delle `21:00` (disattivato automaticamente se `h24_mode=True`).
   - Se non c'è una `position_data` attiva e `is_blocked=True`, il grafo esce subito verso `END` senza eseguire i nodi successivi.
2. **`AgenteEsterne` (`src/agents/agente_esterne.py`)**:
   - Valuta il livello `VIX` (`>= 30.0` blocco totale; `25.0–30.0` dimezza la size sugli indici azionari via `vix_size_multiplier = 0.5`), la finestra di `±30 min` su eventi high-impact e formatta in `macro_summary` le headline macroeconomiche reali salvate in cache da `news_fetcher.py`.
3. **Bivio Gestione Posizione vs Nuova Opportunità**:
   - **Posizione già aperta (`position_data` presente)**: il flusso prosegue verso `LLMGestionePosizione` (anche se i filtri periferici bloccano nuovi ingressi), che può emettere `HOLD`, `CLOSE` o `UPDATE` (SL/TP mancanti o protezione dinamica).
   - **Nuova valutazione**: se `external_analysis["is_blocked"]` è `False`, prosegue verso `AgenteTrend`.
4. **`AgenteTrend` (`src/agents/agente_trend_journal.py`)**:
   - Verifica allineamento tra trend D1 (`EMA 50`), setup H4 su **candele chiuse** (`PULLBACK_PINBAR_BULL/BEAR`, `STRONG_TREND_BULL/BEAR`), `ADX(14)` e `RSI(14)`, scartando regimi `SIDEWAYS_CHOPPY`.
   - Se `is_valid=False`, il grafo termina immediatamente (`END`).
5. **`LLMDecisionale` (`src/agents/llm_decisionale.py`)**:
   - Utilizza `Gemini`, `Ollama` o il fallback deterministico `rule_based` con schema Pydantic `TradingDecision` (`action: Literal["BUY", "SELL", "HOLD"]`, moltiplicatori ATR limitati).
   - Applica obbligatoriamente `calcola_parametri_ordine()` (`src/tools/gestione_matematica.py`) per convertire i moltiplicatori ATR in prezzi e size deterministiche multi-asset e verificare $R:R \ge 2.0$.
6. **`AgenteEsecutore` & `AgenteJournal`**:
   - Eseguono l'ordine (`OPEN`, `CLOSE`, `UPDATE`) tramite `BrokerInterface` (`PaperBroker` o `LiveBrokerClient`) e registrano l'evento nella tabella `trades` del database SQLite WAL (`data/trading_agent.db`).

---

## 2. Calcoli Matematici Multi-Asset (`src/models/assets.py` & `gestione_matematica.py`)

Ogni strumento appartiene ad `ASSET_CATALOG` con una specifica immutabile `AssetSpec` (`pip_size`, `value_per_pip_per_unit_eur`, `min_size`, `size_decimals`, `price_decimals`, `default_spread`):

* **Capitale a Rischio**: `1.5%` del saldo (ridotto a `1.0%` se `overall_drawdown_warning=True`), moltiplicato per `vix_size_multiplier`.
* **Distanze SL / TP in unità di prezzo native**:
  * `sl_price_dist = sl_atr_multiplier * atr_price`
  * `tp_price_dist = tp_atr_multiplier * atr_price`
* **Sizing Deterministico**:
  * `pips_sl = sl_price_dist / spec.pip_size`
  * `unit_risk_eur = pips_sl * spec.value_per_pip_per_unit_eur`
  * `size = rischio_eur / unit_risk_eur`, limitata dal cap di leva massima (`10x`) e arrotondata secondo `spec.size_decimals`.
* **Filtro Hard $R:R$**: qualsiasi setup con $R:R < 2.0$ viene forzato a `HOLD`.

---

## 3. Persistenza SQLite WAL & IPC

Tutti i processi (`dashboard.py`, `live_runner.py`, `news_fetcher.py`) condividono `data/trading_agent.db` in modalità **Write-Ahead Logging (`WAL`)** attraverso `DatabaseManager` (`src/storage/db.py`), eliminando race condition su file JSON/CSV e consentendo:
* Controllo reattivo `RUNNING` / `PAUSED` / `STOPPED` e `Trading H24` tramite polling ogni 2 secondi (`interruptible_sleep`).
* Cache unificata `market_cache` (VIX, stato news, ultime 10 headline, indicatori batch per 17 asset).
* Conto e posizioni Paper persistenti (`paper_account`, `paper_positions`), notifiche toast e registro `trades` esportabile in CSV.
