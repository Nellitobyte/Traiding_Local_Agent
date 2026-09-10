# Area 3: Gestione Statistica e Monitoraggio (Performance & Record Keeping)

Questa area raggruppa le competenze necessarie per misurare, archiviare e analizzare i dati operativi, garantendo che la strategia mantenga un vantaggio statistico (edge) sul mercato nel lungo periodo.

---

## 1. L'Importanza del Trading Journal
Il Trading Journal è lo strumento per passare da un approccio emotivo/amatoriale a uno professionale basato sui dati. Serve a identificare gli errori ricorrenti, fornire prove statistiche di profitto e isolare i punti di forza (asset, giorni o orari migliori).

---

## 2. I Dati Quantitativi e Qualitativi da Registrare
Ogni riga del diario deve contenere:
* **Dati Quantitativi (I Numeri):** ID Operazione progressivo, Data e Ora (apertura/chiusura), Asset, Direzione (Long/Short), Prezzo di Ingresso, Stop Loss, Take Profit, Size (Lotti/Contratti), ed Esito finanziario netto in valuta (€), percentuale (%) o in R (Rapporto di Rischio).
* **Dati Qualitativi (Il Setup):** Nome della strategia (es. *Pullback su Media Mobile*) e Screenshot del grafico al momento dell'ingresso (prima) e della chiusura (dopo).

---

## 3. Modello di Trading Journal (Tabella Operativa Mensile)

| ID | Data/Ora | Asset | Dir. | Strategia | Rischio (€) | Esito (€) | Esito (R) | Stato Emotivo | Note / Errori |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| #001 | 09/06 10:15 | EUR/USD | Long | Pullback H4 | 150 € | +300 € | +2.0 R | 5 (Calmo) | Esecuzione perfetta secondo il piano. |
| #002 | 11/06 15:45 | S&P 500 | Short | Breakout D1 | 150 € | -150 € | -1.0 R | 3 (Ansioso) | Entrato in ritardo. Lo Stop Loss era corretto. |
| #003 | 11/06 16:30 | S&P 500 | Long | Revenge | 150 € | -150 € | -1.0 R | 1 (Rabbia) | **ERRORE:** Trade di vendetta fuori piano! |

---

## 4. Analisi Statistica della Performance (Formule)

### A. Win Rate (Tasso di Vincita)
La percentuale di operazioni chiuse in profitto sul totale dei trade effettuati.
$$	ext{Win Rate (\%)} = \left( rac{	ext{Numero di Trade Vincenti}}{	ext{Numero di Trade Totali}} ight) 	imes 100$$

### B. Profit Factor (Fattore di Profitto)
Indica quanti euro si guadagnano per ogni euro perso. È una metrica chiave per la valutazione di sostenibilità.
$$	ext{Profit Factor} = rac{	ext{Somma di tutti i Profitti Lordi (€)}}{	ext{Somma di tutti i Margin/Perdite Lorde (€)}}$$
*Un Profit Factor $> 1$ indica una strategia profittevole. Un ottimo parametro ideale è maggiore di **1.2** (superiore a 1.5 indica un'ottima strategia).*

### C. Aspettativa Statistica (Expected Value / Expectancy)
Calcola il guadagno (o la perdita) medio atteso per ogni singolo trade futuro. Se l'Expectancy è positiva, la strategia genererà profitto nel lungo periodo.
$$	ext{Expectancy} = (	ext{Win Rate} 	imes 	ext{Guadagno Medio}) - (	ext{Loss Rate} 	imes 	ext{Perdita Media})$$
*Nota: Il Loss Rate è $(100\% - 	ext{Win Rate})$.*

### D. Massimo Drawdown (Max Drawdown)
La massima perdita percentuale consecutiva registrata dal conto dal suo punto di picco più alto. La soglia di guardia deve rimanere **sotto il 15% - 20%** per evitare il blocco psicologico.

---

## 5. Routine di Revisione Periodica
* **Ogni Fine Settimana (Sabato/Domenica):** Controllare i grafici di tutti i trade della settimana. Analizzare quanti trade sono stati eseguiti seguendo il piano al 100% e quanti dettati dall'emotività.
* **Ogni Fine Mese:** Calcolare Win Rate, Profit Factor ed Expectancy. Eseguire l'analisi degli errori: se gli errori emotivi superano il 10% dei trade totali, è necessario ridurre la size o fare una pausa. Se il Profit Factor è inferiore a 1, ridurre il rischio per trade all'1% nella settimana successiva.
