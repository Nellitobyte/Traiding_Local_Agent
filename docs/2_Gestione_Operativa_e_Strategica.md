# Area 2: Gestione Operativa e Strategica (Analisi e Trading Plan)

Questa area definisce le regole tecniche, la routine e i meccanismi operativi per l'identificazione dei setup grafici e l'esecuzione corretta degli ordini a mercato.

---

## 1. Routine Operativa e Avvio Discrezionale (Manuale)
Questo piano è strutturato per garantire flessibilità assoluta al trader. L'intelligenza artificiale non interviene in base a orari prestabiliti, ma esegue l'analisi esclusivamente quando il trader decide di avviarla.
* **Avvio del Sistema:** **Manuale e discrezionale**. Il trader lancia l'Agente IA quando ha la possibilità e la volontà di operare o analizzare i mercati, senza vincoli di giorni o orari fissi settimanali.
* **Timeframe di riferimento:** Grafici a **4 Ore (H4)** e **Giornalieri (D1)**. I timeframe alti riducono il "rumore" di mercato e ben si adattano a un avvio asincrono a discrezione del trader.
* **Frequenza di analisi consigliata:** Sebbene l'avvio sia manuale, si consiglia l'esecuzione dell'Agente nei pressi della chiusura delle candele a 4 ore (es. 09:00, 13:00, 17:00) per massimizzare la pulizia del setup.

---

## 2. Selezione degli Asset (Watchlist Ridotta)
Per ottimizzare le sessioni, l'analisi è limitata a un paniere ristretto di asset molto liquidi:
* **Forex:** EUR/USD, GBP/USD
* **Indici / Commodities:** S&P 500, Oro (XAU/USD)

---

## 3. Analisi della Struttura di Mercato (Market Structure)
Permette di determinare la direzione del trend ed evitare le trappole di liquidità retail.
* **I Cicli di Trend (Massimi e Minimi):**
    * **Trend Rialzista (Bullish):** Caratterizzato da Massimi Crescenti (*Higher Highs - HH*) e Minimi Crescenti (*Higher Lows - HL*). Ogni volta che il prezzo supera il massimo precedente, si verifica una Rottura della Struttura (*Break of Structure - BoS*).
    * **Trend Ribassista (Bearish):** Caratterizzato da Massimi Decrescenti (*Lower Highs - LH*) e Minimi Decrescenti (*Lower Lows - LL*).
    * **Cambio di Struttura (CHoCH - Change of Character):** Si verifica quando il prezzo fallisce nel creare un nuovo massimo/minimo e viola l'ultimo minimo/massimo strutturale. È il primo segnale di inversione di trend.
* **I Concetti di Liquidità:** Il mercato si muove per unire compratori e venditori.
    * **Buy-side Liquidity:** Si trova sopra i massimi relativi (es. doppi massimi). Le istituzioni spingono il prezzo sopra questi livelli per far scattare gli Stop Loss dei venditori (ordini di acquisto) e posizionare i propri ordini Short.
    * **Sell-side Liquidity:** Si trova sotto i minimi relativi (es. doppi minimi), corrispondente agli Stop Loss dei compratori retail.
    * *Regola operativa:* Evitare lo Stop Loss esattamente su minimi o massimi evidenti; lasciare un margine di sicurezza per evitare le cacciate di stop (*Liquidity Sweeps*).

---

## 4. Strategia Operativa (Regole di Ingresso e Uscita)
* **Condizioni di Ingresso (Setup):**
    1. Si opera esclusivamente a favore del Trend strutturale verificato sul grafico giornaliero (D1).
    2. **Identificazione del Trend (D1):** Il prezzo deve trovarsi sopra la Media Mobile a 50 periodi per i trade Long, o sotto per i trade Short.
    3. **Individuazione dell'Area di Valore (H4):** Attendere un rintracciamento (pullback) del prezzo verso un livello chiave di supporto o resistenza precedentemente violato.
    4. **Segnale d'Innesco (Trigger):** Formazione di un pattern candlestick di inversione sull'area di valore (es. Pin Bar, Bullish/Bearish Engulfing).
* **Condizioni di Uscita:**
    * **Uscita in Perdita:** Scatto automatico dello Stop Loss impostato a sistema.
    * **Uscita in Profitto:** Raggiungimento del Take Profit predefinito sul livello strutturale successivo (supporto o resistenza contraria).
    * **Uscita per Tempo:** Se un'operazione rimane in stallo laterale per più di 3 giorni senza muoversi, viene valutata la chiusura manuale prima del fine settimana.

---

## 5. Parametri di Esecuzione Tecnica
* **Tipi di Ordine:** Non usare solo ordini "A Mercato" (Market Order). Utilizzare ordini **Limit** (compra/vendi solo a un prezzo specifico o migliore) e ordini **Stop** (attivati solo se il prezzo raggiunge un determinato livello) per controllare i punti di ingresso.
* **Slippage (Slittamento):** Differenza tra il prezzo a schermo e il prezzo reale di esecuzione. Nei mercati veloci l'esecuzione può avvenire a prezzi peggiori.
* **Latenza:** Tempo impiegato dal segnale del computer per raggiungere i server del broker. Una latenza alta può peggiorare lo slippage.

---

## 6. Road Map per Iniziare (Passo dopo Passo)
1. **Fase Demo (Paper Trading):** Utilizzare denaro virtuale per almeno 3-6 mesi per familiarizzare con la piattaforma, l'inserimento degli ordini e testare la strategia senza rischio reale.
2. **Creazione del Trading Plan:** Scrivere un regolamento rigido (come questo) che specifichi quando entrare, uscire e quale parametro di rischio utilizzare.
3. **Passaggio al Reale (Conto Micro):** Iniziare con un capitale ridotto. L'impatto psicologico richiede una fase di adattamento emotivo.
4. **Tenuta del Trading Journal:** Registrare ogni singola operazione per analizzare i dati a fine mese e migliorare i parametri statistici.

---

## 7. Checklist di Verifica Prima di Andare a Mercato
Prima di cliccare su "Compra" o "Vendi", rispondere a queste domande:
1. [ ] Il trend sul grafico giornaliero (D1) concorda con la direzione del mio trade?
2. [ ] Ho individuato dove si trova la liquidità (i vecchi massimi/minimi) per evitare falsi breakout?
3. [ ] Lo spread attuale è sufficientemente basso da non penalizzare il mio ingresso?
4. [ ] Qual è il costo dello Swap se decido di mantenere la posizione aperta per 3 giorni?
5. [ ] Quanto margine mi bloccherà il broker per questa dimensione di posizione (size)?
6. [ ] Lo Stop Loss calcolato mi tiene al sicuro da un eventuale Stop Out precoce?
