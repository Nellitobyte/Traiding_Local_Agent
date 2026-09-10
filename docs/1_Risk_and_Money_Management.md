# Area 1: Gestione del Rischio e del Capitale (Risk & Money Management)

Questa area di competenza è vitale per la sopravvivenza del trader e si concentra sulla protezione del capitale, sul dimensionamento corretto delle posizioni e sulle formule matematiche che regolano la salute del conto operativo.

---

## 1. Regole di Gestione del Rischio (Risk Management)
* **Rischio per Singolo Trade:** Fissato rigorosamente all'**1.5%** del capitale totale del conto (parametro generale consigliato: **1% - 2% massimo** del capitale totale).
* **Numero massimo di trade simultanei:** Massimo 2 operazioni aperte contemporaneamente.
* **Rapporto Rischio/Rendimento (R:R) minimo:** **1:2**. Ogni operazione deve mirare a guadagnare almeno il doppio di quanto si rischia per garantire la sostenibilità matematica nel lungo periodo.
* **Stop Loss (SL):** Posizionato sempre oltre l'ultimo minimo/massimo strutturale rilevante o calcolato in base alla volatilità attuale (es. 2 volte l'indicatore ATR). È tassativamente vietato spostare lo Stop Loss in perdita.
* **Regola del Breakeven:** Se il prezzo raggiunge il 50% del target impostato (Take Profit o un rapporto parziale 1:1), lo Stop Loss viene spostato a zero (prezzo di ingresso) per eliminare completamente il rischio finanziario della posizione.

---

## 2. Formule Matematiche Essenziali

### A. Calcolo della Size della Posizione (Position Sizing)
Permette di calcolare quanti lotti, azioni o contratti acquistare o vendere, affinché la perdita massima corrisponda esattamente al rischio monetario prefissato.
* **Formula Generale (Unità o Azioni):**
  $$	ext{Size (Unità o Azioni)} = rac{	ext{Capitale a Rischio (€)}}{	ext{Distanza dello Stop Loss (in € per unità)}}$$
* **Formula per il Forex (in Pips):**
  $$	ext{Size (Lotti)} = rac{	ext{Capitale a Rischio (€)}}{	ext{Distanza Stop Loss (in pips)} 	imes 	ext{Valore del Pip per Lotto}}$$

### B. Capitale a Rischio (Risk per Trade)
La cifra monetaria esatta che si accetta di perdere sul singolo trade, calcolata come percentuale del capitale totale.
$$	ext{Capitale a Rischio (€)} = 	ext{Capitale Totale (€)} 	imes \left( rac{	ext{Percentuale di Rischio (\%)}}{100} ight)$$
*Esempio con conto da 10.000 € e rischio all'1,5%: $10.000 	imes 0.015 = 150 	ext{ €}$.*

### C. Rapporto Rischio/Rendimento (Risk/Reward Ratio)
Misura la proporzione tra la perdita potenziale e il profitto potenziale dell'operazione.
$$	ext{Rapporto R:R} = rac{	ext{Prezzo Target} - 	ext{Prezzo Ingresso}}{	ext{Prezzo Ingresso} - 	ext{Prezzo Stop Loss}} = rac{	ext{Profitto Potenziale (€)}}{	ext{Perdita Potenziale (€)}}$$

---

## 3. Meccaniche di Conto, Leva Finanziaria e Margine

* **Leva Finanziaria (Leverage):** Consente di controllare posizioni finanziarie di valore superiore rispetto al capitale depositato, amplificando sia i guadagni che le perdite. Se si utilizza una leva 1:30 (massimo consentito in Europa per clienti retail sul Forex), con 1.000 € di margine si può controllare una posizione del valore di 30.000 €.
* **Margine Richiesto:** La quantità di denaro reale che il broker blocca temporaneamente sul conto come garanzia per mantenere aperta la posizione.
  $$	ext{Margine Richiesto (€)} = rac{	ext{Valore Nominale della Posizione (€)}}{	ext{Leva Finanziaria}}$$
* **Margine Libero:** Il capitale disponibile sul conto per aprire nuove posizioni o per assorbire eventuali perdite latenti.
* **Livello di Margine (Margin Level):** Esprime numericamente lo stato di salute del conto di trading. Se questo valore scende sotto determinate soglie critiche, scattano i meccanismi di protezione del broker.
  $$	ext{Livello di Margine (\%)} = \left( rac{	ext{Equity / Conto Netto (€)}}{	ext{Margine Usato (€)}} ight) 	imes 100$$
* **Margin Call (Richiamo di Margine):** Se il mercato si muove contro la posizione e il Margine Libero scende vicino allo zero, il broker invia una notifica richiedendo un deposito di fondi aggiuntivi.
* **Stop Out:** Se le perdite continuano ad aumentare e il livello di margine scende sotto una determinata soglia critica (solitamente il 50% del margine richiesto), il broker chiude automaticamente e forzatamente le posizioni in perdita per evitare che il conto vada in negativo.

---

## 4. Tabella di Sintesi per il Calcolo Rapido

| Obiettivo | Formula / Valore di Riferimento | Quando si usa |
| :--- | :--- | :--- |
| **Capitale a Rischio** | 1% - 2% (Consigliato 1.5% del totale) | Prima di pianificare il trade |
| **Size del Trade** | Rischio monetario / Distanza SL | Prima di entrare a mercato |
| **Rapporto R:R** | Minimo 1:2 | Per valutare la bontà del setup |
| **Sicurezza Conto** | $(	ext{Equity} / 	ext{Margine Usato}) 	imes 100$ | Durante la gestione di trade aperti |
