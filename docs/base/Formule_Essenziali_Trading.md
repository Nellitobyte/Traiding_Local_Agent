# Le Formule Matematiche Essenziali per il Trading

Il trading professionale si basa sulla matematica e sulla statistica, non sulle intuizioni. Per gestire il rischio e capire se una strategia è profittevole nel lungo periodo, un trader deve conoscere e applicare regolarmente queste formule.

---

## 1. Gestione del Rischio e Dimensionamento della Posizione

Queste formule devono essere applicate **prima** di aprire qualsiasi operazione a mercato per evitare di bruciare il conto.

### A. Calcolo della Size della Posizione (Position Sizing)
Permette di calcolare quanti lotti, azioni o contratti acquistare o vendere, affinché la perdita massima corrisponda esattamente al rischio prefissato.

$$\text{Size (Unità o Azioni)} = \frac{\text{Capitale a Rischio (€)}}{\text{Distanza dello Stop Loss (in € per unità)}}$$

*Nel Forex, dove si ragiona in pips:*
$$\text{Size (Lotti)} = \frac{\text{Capitale a Rischio (€)}}{\text{Distanza Stop Loss (in pips)} \times \text{Valore del Pip per Lotto}}$$

### B. Capitale a Rischio (Risk per Trade)
La cifra monetaria che accetti di perdere sul singolo trade, calcolata come percentuale del tuo capitale totale.

$$\text{Capitale a Rischio (€)} = \text{Capitale Totale (€)} \times \left( \frac{\text{Percentuale di Rischio (\%)}}{100} \right)$$
*Esempio con conto da 10.000 € e rischio all'1,5%: $10.000 \times 0.015 = 150 \text{ €}$.*

### C. Rapporto Rischio/Rendimento (Risk/Reward Ratio)
Misura la proporzione tra la perdita potenziale e il profitto potenziale del trade.

$$\text{Rapporto R:R} = \frac{\text{Prezzo Target} - \text{Prezzo Ingresso}}{\text{Prezzo Ingresso} - \text{Prezzo Stop Loss}}$$
O più semplicemente in termini monetari:
$$\text{Rapporto R:R} = \frac{\text{Profitto Potenziale (€)}}{\text{Perdita Potenziale (€)}}$$

---

## 2. Analisi Statistica della Strategia (Performance)

Queste formule servono ad analizzare il tuo Trading Journal per capire se il tuo sistema ha un vantaggio statistico sul mercato.

### A. Win Rate (Tasso di Vincita)
La percentuale di operazioni chiuse in profitto sul totale dei trade effettuati.

$$\text{Win Rate (\%)} = \left( \frac{\text{Numero di Trade Vincenti}}{\text{Numero di Trade Totali}} \right) \times 100$$

### B. Profit Factor (Fattore di Profitto)
Indica quanti euro guadagni per ogni euro che perdi. È uno dei parametri più importanti per i fondi d'investimento.

$$\text{Profit Factor} = \frac{\text{Somma di tutti i Profitti Lordi (€)}}{\text{Somma di tutti i Margin/Perdite Lorde (€)}}$$
*Un Profit Factor $> 1$ indica una strategia profittevole. Un ottimo valore è compreso tra $1.3$ e $2$.*

### C. Aspettativa Statistica (Expected Value / Expectancy)
Calcola il guadagno (o la perdita) medio atteso per ogni singolo trade futuro, tenendo conto sia del Win Rate che del guadagno/perdita medio.

$$\text{Expectancy} = (\text{Win Rate} \times \text{Guadagno Medio}) - (\text{Loss Rate} \times \text{Perdita Media})$$
*Nota: Il Loss Rate è semplicemente $(100\% - \text{Win Rate})$. Se l'Expectancy è positiva, la strategia genererà profitto nel lungo periodo.*

---

## 3. Meccaniche di Conto (Margine e Leva)

Formule necessarie per comprendere i requisiti richiesti dal broker ed evitare la chiusura forzata delle posizioni.

### A. Livello di Margine (Margin Level)
Esprime lo stato di salute del tuo conto di trading. Se questo valore scende sotto determinate soglie (es. 100% o 50%), scattano il Margin Call o lo Stop Out.

$$\text{Livello di Margine (\%)} = \left( \frac{\text{Equity / Conto Netto (€)}}{\text{Margine Usato (€)}} \right) \times 100$$

### B. Calcolo del Margine Richiesto
La quantità di denaro che il broker blocca per permetterti di usare la leva finanziaria.

$$\text{Margine Richiesto (€)} = \frac{\text{Valore Nominale della Posizione (€)}}{\text{Leva Finanziaria (es. 30)}}$$
*Esempio: Se apri una posizione da 30.000 € con leva 1:30, il margine richiesto fissa sarà: $30.000 / 30 = 1.000 \text{ €}$.*

---

## Riepilogo per il Calcolo Rapido

| Obiettivo | Formula Sintetica | Quando si usa |
| :--- | :--- | :--- |
| **Size del Trade** | Rischio monetario / Distanza SL | Prima di entrare a mercato |
| **Sostenibilità** | Profitti Totali / Perdite Totali | Durante la revisione mensile |
| **Vantaggio Reale** | $(WR \times \text{Gain}) - (LR \times \text{Loss})$ | Per testare una nuova strategia |
| **Sicurezza Conto** | $(\text{Equity} / \text{Margine Usato}) \times 100$ | Durante la gestione di trade aperti |
