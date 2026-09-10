# Area 5: Gestione Amministrativa e Infrastrutturale (Costi, Fisco e Setup)

Questa competenza copre gli aspetti strutturali, legali, fiscali e i costi fissi/variabili legati all'attività di trading in quanto impresa.

---

## 1. La Fiscalità nel Trading (In Italia)
Il trading genera reddito ed è soggetto a tassazione. In Italia l'aliquota sulle plusvalenze (i guadagni netti) è attualmente al **26%**. Esistono due regimi applicabili:
* **Regime Amministrato:** Il broker (se ha sede in Italia o agisce come sostituto d'imposta) calcola, trattiene e versa le tasse allo Stato per ogni operazione in profitto. Il trader non deve inserire nulla nella dichiarazione dei redditi. Soluzione ideale per chi inizia.
* **Regime Dichiarativo:** Il broker (solitamente estero, come Interactive Brokers o Trading212) non trattiene nulla. A fine anno fornisce un report fiscale che il trader (o il commercialista) dovrà inserire nei quadri specifici (**quadro RW, RT, RM**) della dichiarazione dei redditi.

---

## 2. I Costi del Trading (Friction Costs)
I costi operativi incidono direttamente sulla redditività della strategia e devono essere calcolati nel piano finanziario:
1. **Lo Spread:** La differenza tra il prezzo di acquisto (**Ask**) e il prezzo di vendita (**Bid**). Più il mercato è liquido (es. EUR/USD nelle ore centrali), più lo spread è basso. Durante notizie macro o alla chiusura dei mercati, lo spread può allargarsi notevolmente (*Spread Widening*).
2. **Le Commissioni:** Costi fissi applicati dal broker per ogni lotto o azione scambiata. I conti "Raw" o "ECN" offrono spread vicini allo zero ma applicano commissioni fisse.
3. **Lo Swap (o Rollover):** Il tasso di interesse che si paga (o si riceve) per mantenere una posizione aperta durante la notte (overnight, calcolato solitamente alle 23:00 CET). 
   * *Nota per l'operatività a bassa frequenza:* Dato che questo piano prevede trade su timeframe H4/D1 che possono durare più giorni, lo Swap è un parametro fondamentale da controllare per evitare che eroda i profitti.

---

## 3. Infrastruttura Tecnica Richiesta
* **Connessione Internet:** Una linea stabile e veloce (fibra o backup 4G/5G) per evitare disconnessioni critiche durante l'esecuzione degli ordini.
* **Hardware:** Un computer affidabile. Inizialmente è sufficiente un buon laptop abbinato a uno schermo esterno (non servono postazioni a 6 monitor per iniziare).
* **Broker Regolamentato:** Scegliere esclusivamente broker autorizzati e vigilati da enti di riconoscimento globale (es. **CONSOB** in Italia, **CySEC** in Europa, **FCA** nel Regno Unito). Questo garantisce la segregazione dei fondi e la trasparenza dei prezzi storici.
