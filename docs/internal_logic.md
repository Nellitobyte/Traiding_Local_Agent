# Logica Interna e Interazione tra Agenti (Trading Agent)

Questo documento espande i concetti fondamentali dell'architettura descritta nel `README.md`, approfondendo le esatte mutazioni dello stato, i calcoli matematici deterministici e il comportamento del modello linguistico (LLM) all'interno del flusso decisionale.

---

## 1. Flusso dei Dati e Mutazione dello Stato (`TradingState`)

L'intero sistema si basa su una macchina a stati gestita tramite LangGraph. Il dizionario di stato condiviso, `TradingState`, è l'unica fonte di verità e viene mutato sequenzialmente da ciascun nodo (agente) nel seguente ordine:

1. **Inizializzazione**: Lo stato viene popolato con i dati di mercato (`market_data`), i dati macroeconomici (`external_data`) e le metriche del conto (`account_state`).
2. **`AgenteInterne`**: Analizza `account_state` e inietta la chiave `internal_analysis` nello stato:
   - `{ "is_blocked": bool, "reason": str, "overall_drawdown_warning": bool }`
   - Se `is_blocked` è `True`, il flusso proseguirà, ma l'LLM finale sarà forzato a rispondere con un'azione di `HOLD`.
3. **`AgenteEsterne`**: Analizza `external_data` e inietta `external_analysis`:
   - `{ "is_blocked": bool, "reason": str, "vix_size_multiplier": float }`
   - Un livello VIX tra 25.0 e 30.0 (se si opera su S&P 500) muta il moltiplicatore `vix_size_multiplier` a `0.5`, riducendo in modo preventivo la size del trade.
4. **`AgenteTrend`**: Analizza i prezzi e le medie mobili dentro `market_data`, calcolando la validità del setup operativo. Inietta `trend_analysis`:
   - `{ "trend_d1": "BULLISH"|"BEARISH", "setup_h4": str, "is_valid": bool }`
5. **`GestionePosizioniAperte` (Risk Manager)**: Legge `broker.get_open_positions()`. Se ci sono trade in corso, interroga `node_llm_gestione_posizione` che può decidere in tempo reale se:
   - Forzare una `close_position` via IG API (se il mercato è imploso).
   - Inviare una `update_position` via IG API per inserire Stop Loss / Take Profit mancanti.
   - Lasciar correre il trade (`HOLD`).
6. **`LLMDecisionale`**: Legge tutti i sotto-dizionari precedenti. Se `is_blocked` è `True` in uno qualsiasi dei controlli periferici, sovrascrive l'azione con `HOLD`. Inoltre, incorpora un **Fast-Return Elettrico**: se le analisi tecniche indicano l'assenza di setup validi, emette un `HOLD` immediato bypassando l'invocazione della rete neurale per risparmiare risorse. Altrimenti, interroga l'LLM e valuta matematicamente la risposta. Inietta il verdetto finale in `llm_decision`:
   - `{ "action": "BUY"|"SELL"|"HOLD", "reasoning": str, "size": float, "sl": float, "tp": float, "rischio_eur": float }`
7. **`AgenteEsecutore` (Opzionale/Dipendente dal flusso)**: Se `action` è `BUY` o `SELL`, inoltra i parametri calcolati al broker (IG o MockBroker).
8. **`AgenteJournal`**: Legge il risultato dell'operazione e scrive fisicamente la riga su file (CSV). Inietta `journal_entry` confermando la fine del ciclo.

---

## 2. LLM Decisionale: Prompt e Interazione Deterministica

Il nodo `LLMDecisionale` è progettato per non avere mai il controllo finale sui parametri di rischio. Il suo output testuale passa sempre attraverso un "recinto" matematico.

### Il Prompt di Sistema

L'LLM viene interrogato con un costrutto rigido tramite `LangChain`, obbligandolo a fornire una risposta strutturata in JSON. Ecco l'estratto esatto delle istruzioni fornite al modello:

```text
Sei un trader professionista algoritmico.
Rispondi in formato JSON aderendo strettamente a queste regole.

STATO DEL MERCATO ({symbol}):
- Prezzo Attuale (Bid/Ask): {bid} / {ask}
- Trend D1: {trend_d1}
- Setup H4: {setup_h4}
- Validità Setup secondo le regole: {is_valid}

ANALISI PERIFERICA:
- Emotiva/Interna: {internal_reason}
- Macro/Esterna: {external_reason}

REGOLE DECISIONALI (SEGUILE ALLA LETTERA):
1. FILTRO LATERALITÀ E FALSI SEGNALI: Se nel punto 1 deduci che il mercato è laterale, privo di direzionalità o a rischio di falso segnale, la tua azione DEVE ESSERE HOLD, anche se Validità Setup è True.
2. FILTRO MACROECONOMICO: Se le comunicazioni in "Macro/Esterna" sono fortemente contrarie al setup tecnico o generano eccessiva incertezza fondamentale, l'azione DEVE ESSERE HOLD.
3. INGRESSO: Se (e solo se) Validità Setup è True, il mercato è direzionale (BULLISH=BUY, BEARISH=SELL) e il quadro Macroeconomico è allineato o neutrale, puoi entrare a mercato.
4. GESTIONE DEL RISCHIO DINAMICA (Stop Loss):
   - VIX < 15: Stop Loss standard (es. 1.0x ATR).
   - VIX tra 15 e 25: Stop Loss allargato per tollerare maggiore escursione (es. 1.5x ATR).
   - VIX > 25: Altissima prudenza, distanze massime (es. 2.0x ATR).
   - ECCEZIONE TREND FORTE: Se Setup H4 è 'STRONG_TREND_BULL' o 'STRONG_TREND_BEAR' (assenza di Pinbar ma con ADX >= 25 e Volume confermato), DEVI usare rigorosamente un fattore minimo di 1.5x ATR per lo Stop Loss, a prescindere dal VIX.
5. GESTIONE DEL RENDIMENTO: suggested_tp_distance deve essere matematicamente impostato per garantire un Risk-to-Reward (R:R) di almeno 2.0 (TP >= 2 * SL).

ATTENZIONE FINALE: Nel campo "action" puoi scrivere unicamente "BUY", "SELL" o "HOLD".
```

### Sovrascrittura Deterministica (`gestione_matematica.py`)

Nonostante l'LLM restituisca delle distanze di Take Profit e Stop Loss (`suggested_sl_distance` e `suggested_tp_distance`), **il Python subentra per neutralizzare le allucinazioni o gli errori di calcolo**:
1. Le distanze fornite dal modello vengono trasformate in size e prezzi reali tramite funzioni strettamente tipizzate.
2. Viene ricalcolato il rapporto di Rischio:Rendimento (R:R).
3. Se il calcolo matematico dimostra che il trade proposto dall'LLM porta a un R:R inferiore a `2.0`, l'intera operazione viene **rifiutata e forzata a HOLD**.
4. In caso di rate-limiting o interruzione di connessione all'API Google/Ollama (es. `WinError 10061`), il codice intercetta l'eccezione (es. `429 Resource Exhausted` o `Connection Refused`) e converte autonomamente l'azione in `HOLD`, garantendo che il bot non crasci mai.
5. **Filtro Anti-Spam (1 Posizione per Mercato)**: A livello di `live_runner`, il bot verifica se esiste già una posizione attiva (algoritmica o manuale) per uno specifico asset. In tal caso, la valutazione direzionale del mercato viene **saltata a priori**, impedendo lo spam di posizioni multiple sullo stesso strumento.

---

## 3. Formule di Risk Management e Calcolo della Size

Tutte le operazioni matematiche di conversione sono centralizzate in `src/tools/gestione_matematica.py` e differiscono per tipologia di asset (Forex vs. Indici).

### A. Capitale di Rischio

Il capitale messo a rischio per singola operazione dipende dalla flag di *warning* passata dall'Agente Interno:
* **Normale**: `Risk_EUR = Balance * 1.5%`
* **Warning (Drawdown > 15%)**: `Risk_EUR = Balance * 1.0%`

### B. Calcolo della Size

Il sistema esegue una _regex/lunghezza_ sul nome dell'asset per discriminare automaticamente il calcolo della size.

#### Mercato Forex (Es. `EUR/USD`, `GBP/JPY`)
Identificato se il ticker, ripulito da slash, è lungo esattamente 6 caratteri alfabetici.
La formula lavora per **lotti**:
* `Size (Lotti) = Risk_EUR / (Distanza_SL_Pips * Valore_Pip_Lotto)`
* Il valore pip di base è cablato a `9.0` per lotto standard.
* Il risultato viene **arrotondato a 2 cifre decimali** (per supportare i micro-lotti).

#### Mercati Indici/Materie Prime (Es. `SP500`, `US30`)
Non possedendo la struttura a 6 lettere, ricadono nel calcolo per **unità**:
* `Size (Unità) = Risk_EUR / Distanza_SL_Punti`
* Se la variabile `vix_size_multiplier` (valutata dall'agente esterno) è attivata, la `Size` finale viene moltiplicata per `0.5`.
* Il risultato viene **arrotondato a 4 cifre decimali**.

### C. Calcolo dei Prezzi Assoluti di SL/TP

A seconda dell'azione (BUY/SELL) e dell'asset, le distanze intere fornite in pips o punti vengono convertite in prezzi di mercato.
Viene inoltre calcolato un `pip_size` dinamico basato sul prezzo di mercato e sull'inclusione o meno della valuta "JPY" nel ticker:
* Per asset JPY (es. `USD/JPY`): se il prezzo di ingresso è > 1000.0 il moltiplicatore è `1.0`, altrimenti `0.01`.
* Per gli altri asset: se il prezzo di ingresso è > 10.0 (come gli Indici) il moltiplicatore è `1.0`, altrimenti `0.0001`.

**Formule (Esempio BUY):**
* `SL Price = Entry_Price - (SL_Distance * pip_size)`
* `TP Price = Entry_Price + (TP_Distance * pip_size)`
* Entrambi i valori vengono sempre arrotondati a **5 cifre decimali**.

---

## 4. Interfaccia Grafica (GUI) e Comunicazione IPC

Il sistema è dotato di un Command Center (Dashboard) sviluppato in **Streamlit**. 

### 4.1. Architettura di Comunicazione (IPC)
Streamlit gira in un processo separato rispetto al demone in background (`live_runner.py`). Per comunicare i comandi dell'utente (Avvia, Pausa, Stop) senza dover inviare segnali di sistema o gestire socket complesse, è stata implementata una comunicazione via file JSON locale, fungendo da Inter-Process Communication (IPC).
- **Il file**: `data/bot_control.json` fa da ponte.
- **La Scrittura**: La UI aggiorna nel file di controllo lo stato desiderato e gli orari impostati dall'utente.
- **La Lettura**: Ad ogni ciclo operativo il `live_runner.py` estrae il contenuto del JSON prima di interrogare il mercato.
- **Transizioni di Stato**:
  - `RUNNING`: Il bot procede normalmente se l'orario attuale rientra nella finestra `start_time` / `end_time`. Altrimenti va in standby passivo (sleep 60s).
  - `PAUSED`: Il bot si interrompe istantaneamente con un mini-ciclo (`sleep(10)`) saltando il controllo dei prezzi, finché lo stato non cambia in RUNNING.
  - `STOPPED`: Il demone chiude l'esecuzione uscendo dal `while True` e terminando il processo in sicurezza. Le posizioni aperte non vengono chiuse forzatamente dal codice, lasciando i target (TP/SL) al motore di garanzia del Broker.

### 4.2. Lanciatore Desktop Invisibile
Per fornire un'esperienza "one-click", Windows utilizza lo script `TradingAgent.vbs`. Questo file esegue il processo Python (`dashboard.py`) all'interno dell'ambiente virtuale `uv`, inviando il flag `0` a *Windows Script Host* per nascondere integralmente l'interfaccia a riga di comando (CMD). In seguito, l'applicativo fa una chiamata a sistema per lanciare il default browser su `http://localhost:8501`.
