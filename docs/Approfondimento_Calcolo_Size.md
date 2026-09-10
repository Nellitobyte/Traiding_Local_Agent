# Approfondimento Tecnico: Il Calcolo della Size della Posizione (Position Sizing)

Il dimensionamento della posizione (Position Sizing) è il pilastro fondamentale della sopravvivenza finanziaria nel trading. Molti trader amatoriali si concentrano esclusivamente sulla direzione del mercato (Long o Short), lasciando la dimensione della posizione al caso o all'intuizione del momento. Nel trading professionale, la dimensione della posizione viene determinata rigorosamente in modo matematico prima dell'ingresso a mercato, fungendo da vero e proprio "scudo protettivo" per il capitale.

---

## 1. La Filosofia del Rischio Simmetrico

L'obiettivo fondamentale del Position Sizing è l'ottenimento di un **Rischio Monetario Costante o Controllato**. Indipendentemente dal fatto che l'analisi tecnica richieda uno Stop Loss "stretto" (es. 10 pips sul Forex o 5 punti su un indice) o uno Stop Loss "largo" (es. 50 pips o 25 punti), la perdita monetaria potenziale in caso di scatto dello Stop Loss deve rimanere esattamente la stessa, corrispondente alla percentuale di rischio prefissata (es. 1.5% del capitale).

```
[Stop Loss Largo]  --> Dimensione Posizione Piccola  --> Perdita = 1.5% del Capitale
[Stop Loss Stretto] --> Dimensione Posizione Grande   --> Perdita = 1.5% del Capitale
```

Questo approccio garantisce che una singola operazione andata male non possa mai compromettere la stabilità del conto, e permette alla legge dei grandi numeri di operare a favore del trader.

---

## 2. Le Variabili della Formula Universale

Per calcolare la corretta dimensione di una posizione, è necessario isolare e definire quattro variabili fondamentali:

1. **Capitale Totale ($C_t$):** Il saldo liquido attuale del conto di trading (es. 10.000 €).
2. **Percentuale di Rischio ($R_\%$):** La frazione del capitale totale che si accetta di perdere nel singolo trade (fissata nel piano tra l'1% e il 2%, es. 1.5%).
3. **Distanza dello Stop Loss ($\Delta_{SL}$):** La differenza di prezzo tra il punto di ingresso pianificato e il livello di invalidazione del setup grafico (espressa in pips per il Forex, in punti per gli indici o in valuta per le azioni).
4. **Valore dello Step Minimo ($V_s$):** Il valore monetario del movimento minimo dell'asset (valore del pip per lotto nel Forex, valore del punto nei contratti di indici/commodities).

### La Formula Madre:
$$	ext{Size (Unità Nominali)} = rac{	ext{Capitale Totale} 	imes \left( rac{	ext{Percentuale di Rischio}}{100} ight)}{	ext{Distanza Stop Loss} 	imes 	ext{Valore Unitario dello Spostamento}}$$

---

## 3. Applicazioni Pratiche per Asset Class

### A. Il Mercato Forex (Lotti e Pips)
Nel Forex, i contratti standard sono espressi in **Lotti** (1 Lotto Standard = 100.000 unità della valuta di base). Di conseguenza, si utilizzano frazioni chiamate Mini-lotti (0.10 lotti = 10.000 unità) e Micro-lotti (0.01 lotti = 1.000 unità).

Sulle coppie valutarie principali con il Dollaro come valuta di quotazione (es. EUR/USD, GBP/USD), il valore di un pip per un intero lotto standard è convenzionalmente pari a **10 USD** (circa 9 € a seconda del tasso di cambio attuale).

#### Formula Specifica Forex:
$$	ext{Size (Lotti)} = rac{	ext{Capitale a Rischio (€)}}{	ext{Distanza Stop Loss (in pips)} 	imes 	ext{Valore del Pip in € per Lotto}}$$

#### Scenario di Calcolo Reale su EUR/USD:
* **Conto di Trading:** 10.000 €
* **Rischio scelto:** 1.5% $ightarrow$ **Capitale a Rischio = 150 €**
* **Prezzo d'Ingresso Long:** 1.0850
* **Livello Stop Loss:** 1.0820
* **Distanza Stop Loss:** $1.0850 - 1.0820 = 30 	ext{ pips}$
* **Valore del Pip attuale (in € per un lotto):** Assumiamo 9.20 €

$$	ext{Size} = rac{150 €}{30 	imes 9.20 €} = rac{150}{276} = 0.543 ightarrow 	extbf{0.54 Lotti}$$

Il trader inserirà a mercato un ordine di **0.54 Lotti** (corrispondenti a 5 mini-lotti e 4 micro-lotti). Se il mercato scende di 30 pips colpendo lo Stop Loss, la perdita sarà di esattamente $30 	imes 9.20 	imes 0.54 pprox 149.04 €$, rispettando perfettamente il vincolo del budget a rischio.

---

### B. Indici Azionari e Commodities (S&P 500 e Oro)
Per gli indici (es. S&P 500) e le materie prime (es. Oro - XAU/USD), il calcolo dipende dalle specifiche del contratto fornite dal broker (molto spesso basate su contratti CFD o Futures).

* **S&P 500:** Solitamente 1 contratto CFD equivale a un valore di 1 USD per punto di indice.
* **Oro (XAU/USD):** 1 lotto standard equivale a 100 once d'oro. Di conseguenza, uno spostamento di 1.00 $nel prezzo dell'oro (es. da 2300$ a 2301 $) equivale a un valore di 100 $per lotto standard, ovvero 1$ per singolo contratto/oncia.

#### Scenario di Calcolo Reale su Oro (XAU/USD):
* **Conto di Trading:** 5.000 €
* **Rischio scelto:** 1.5% $ightarrow$ **Capitale a Rischio = 75 €** (pari a circa 81 USD, assumendo tasso cambio 1.08)
* **Prezzo d'Ingresso Short:** 2.320.00 $* **Livello Stop Loss:** 2.325.00$
* **Distanza Stop Loss:** 5.00 $ (o 50 pips/tick a seconda della quotazione del broker)
* **Valore dello spostamento:** 1 USD per ogni oncia/contratto aperta.

$$	ext{Size (Once/Contratti)} = rac{81 	ext{ USD}}{5 	ext{ USD}} = 	extbf{16.2 Contratti d'Oro}$$

Se il broker richiede l'inserimento in lotti (dove 1 lotto = 100 once): $16.2 / 100 = 	extbf{0.16 Lotti}$.

---

## 4. Dinamiche Avanzate: L'Impatto dei Costi di Attrito

Il calcolo teorico della size deve fare i conti con l'ambiente reale del mercato, caratterizzato da due fattori asimmetrici: lo **Spread** e lo **Slippage**.

### A. Lo Spread e il suo allargamento (Spread Widening)
Lo spread (differenza tra prezzo Bid e Ask) rappresenta un costo immediato all'ingresso. Se lo spread su EUR/USD è normalmente di 0.5 pips, ma durante il rilascio di una notizia macroeconomica si allarga a 4 pips, la distanza reale del tuo Stop Loss si riduce efficacemente se entri a mercato, oppure rischi un'attivazione anticipata dello stop.
* **Regola Correttiva:** Nelle fasi di spread allargato, la distanza dello Stop Loss deve includere lo spread corrente nel calcolo della size, riducendo di conseguenza il volume investito.

### B. Lo Slippage (Slittamento d'Esecuzione)
In mercati ad altissima volatilità o bassa liquidità (es. gap del weekend o rilasci di dati macro), lo Stop Loss potrebbe non essere eseguito al prezzo esatto richiesto, ma al primo prezzo utile successivo. Questo crea una perdita superiore a quella pianificata.
* **Prevenzione:** Se operi su timeframe H4/D1 e mantieni posizioni per più giorni, riduci leggermente la size teorica (es. operando all'1.2% anziché all'1.5%) se l'asset è storicamente soggetto a forti slittamenti o se le condizioni di mercato globali sono instabili (VIX > 25).

---

## 5. Algoritmo Operativo Pre-Trade (Sotto i 10 Secondi)

Per evitare l'esitazione o l'errore matematico nelle sessioni operative del Martedì e del Giovedì, applica questa sequenza standardizzata prima di aprire la posizione:

```
[Fase 1: Individua Setup] 
   --> Trova l'ingresso e posiziona lo Stop Loss logico oltre la struttura.
[Fase 2: Misura la Distanza] 
   --> Conta quanti punti/pips separano l'ingresso dallo Stop Loss.
[Fase 3: Richiama il Rischio] 
   --> Sappi già che il tuo budget è di X € (calcolato sul saldo del conto attuale).
[Fase 4: Applica la Formula] 
   --> Dividi il budget per la (distanza * valore del punto).
[Fase 5: Inserisci gli Ordini] 
   --> Digita la size risultante e inserisci IMMEDIATAMENTE Stop Loss e Take Profit insieme alla size.
```

Non alterare mai la distanza dello Stop Loss per poter comprare più lotti: è la struttura del mercato che comanda la posizione dello stop, ed è la formula matematica che comanda il volume della tua size.
