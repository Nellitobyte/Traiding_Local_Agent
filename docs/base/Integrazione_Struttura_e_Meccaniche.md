# Integrazione al Trading Plan: Struttura, Costi e Meccaniche di Mercato

Questo documento contiene le nozioni avanzate essenziali da padroneggiare prima di iniziare a operare con capitale reale. Rappresenta l'integrazione tecnica ai parametri fondamentali e al Trading Journal già definiti.

---

## 1. La Struttura di Mercato (Market Structure)

Capire la struttura del mercato permette di determinare la direzione del trend e di evitare le trappole di liquidità in cui cade la maggior parte dei trader principianti.

### A. I Cicli di Trend (Massimi e Minimi)
Il mercato non si muove in linea retta, ma attraverso onde di espansione e rintracciamento.
* **Trend Rialzista (Bullish):** Caratterizzato da Massimi Crescenti (*Higher Highs - HH*) e Minimi Crescenti (*Higher Lows - HL*). Ogni volta che il prezzo supera il massimo precedente, si verifica una Rottura della Struttura (*Break of Structure - BoS*).
* **Trend Ribassista (Bearish):** Caratterizzato da Massimi Decrescenti (*Lower Highs - LH*) e Minimi Decrescenti (*Lower Lows - LL*).
* **Cambio di Struttura (CHoCH - Change of Character):** Si verifica quando il prezzo fallisce nel creare un nuovo massimo/minimo e viola l'ultimo minimo/massimo strutturale. È il primo segnale di una possibile inversione di trend.

### B. I Concetti di Liquidità
Il mercato si muove per unire compratori e venditori. Le aree in cui si concentrano la maggior parte degli ordini protettivi (Stop Loss) prendono il nome di zone di liquidità.
* **Buy-side Liquidity:** Si trova sopra i massimi relativi (es. doppi massimi). I grandi operatori istituzionali spesso spingono il prezzo sopra questi livelli per far scattare gli Stop Loss dei venditori (che diventano ordini di acquisto) per poter posizionare i propri ordini Short.
* **Sell-side Liquidity:** Si trova sotto i minimi relativi (es. doppi minimi). Corrisponde agli Stop Loss dei compratori retail.
* *Regola operativa:* Evitare di posizionare lo Stop Loss esattamente sui minimi o massimi evidenti, ma lasciarsi sempre un margine di sicurezza per evitare le "cacciate di stop" (*Liquidity Sweeps*).

---

## 2. I Costi del Trading (Friction Costs)

Il trading ha dei costi operativi che incidono direttamente sulla redditività della strategia. Devono essere calcolati all'interno del proprio piano finanziario.

* **1. Lo Spread:** È la differenza tra il prezzo di acquisto (**Ask**) e il prezzo di vendita (**Bid**). Più il mercato è liquido (es. EUR/USD nelle ore centrali), più lo spread è basso. Durante il rilascio di notizie macroeconomiche o alla chiusura dei mercati, lo spread può allargarsi notevolmente (*Spread Widening*).
* **2. Le Commissioni:** Costi fissi applicati dal broker per ogni lotto o azione scambiata. I conti "Raw" o "ECN" offrono spread vicini allo zero ma applicano commissioni fisse.
* **3. Lo Swap (o Rollover):** È il tasso di interesse che si paga (o si riceve) per mantenere una posizione aperta durante la notte (overnight, solitamente calcolato alle 23:00 CET). 
    * *Nota per l'operatività a bassa frequenza:* Dato che questo piano prevede trade su timeframe H4/D1 che possono durare più giorni, lo Swap è un parametro esterno fondamentale da controllare per evitare che eroda i profitti.

---

## 3. Leva Finanziaria e Gestione del Margine

La leva consente di controllare posizioni finanziarie di valore superiore rispetto al capitale depositato, ma amplifica sia i guadagni che le perdite.

### A. Meccanismi Chiave
* **Leva Finanziaria (Leverage):** Se si utilizza una leva 1:30 (il massimo consentito in Europa per i clienti retail sul Forex), con 1.000 € di margine si può controllare una posizione del valore di 30.000 €.
* **Margine Richiesto:** La somma di denaro reale che il broker blocca temporaneamente sul conto come garanzia per mantenere aperta la posizione.
* **Margine Libero:** Il capitale disponibile sul conto per aprire nuove posizioni o per assorbire eventuali perdite latenti.

### B. I Rischi di una Cattiva Gestione
* **Margin Call (Richiamo di Margine):** Se il mercato si muove contro la tua posizione e il Margine Libero scende vicino allo zero, il broker invia una notifica richiedendo un deposito di fondi aggiuntivi.
* **Stop Out:** Se le perdite continuano ad aumentare e il livello di margine scende sotto una determinata soglia critica (solitamente il 50% del margine richiesto), il broker chiude automaticamente e forzatamente le posizioni in perdita per evitare che il conto vada in negativo.

---

## 4. Checklist di Verifica Prima di Andare a Mercato

Prima di cliccare sul tasto "Compra" o "Vendi", rispondi a queste domande:

1. [ ] Il trend sul grafico giornaliero (D1) concorda con la direzione del mio trade?
2. [ ] Ho individuato dove si trova la liquidità (i vecchi massimi/minimi) per evitare falsi breakout?
3. [ ] Lo spread attuale è sufficientemente basso da non penalizzare il mio ingresso?
4. [ ] Qual è il costo dello Swap se decido di mantenere la posizione aperta per 3 giorni?
5. [ ] Quanto margine mi bloccherà il broker per questa dimensione di posizione (size)?
6. [ ] Lo Stop Loss calcolato mi tiene al sicuro da un eventuale Stop Out precoce?
