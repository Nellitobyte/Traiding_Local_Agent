import os
import sys
import time
import json
from datetime import datetime

# Aggiungi la root al PYTHONPATH in modo da poter importare i moduli 'src'
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.config import load_project_env, is_mock_broker  # noqa: E402
from src.agents.llm_gestione_posizione import node_llm_gestione_posizione  # noqa: E402
from src.graph import create_graph, TradingState  # noqa: E402
from src.interfaces.live_broker import LiveBrokerClient  # noqa: E402
from src.utils.notifications import send_notification  # noqa: E402
from src.utils.journal_sync import sync_journal, get_daily_metrics  # noqa: E402

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTROL_FILE = os.path.join(BASE_DIR, "data", "bot_control.json")
CACHE_FILE = os.path.join(BASE_DIR, "data", "market_cache.json")
JOURNAL_FILE = os.path.join(BASE_DIR, "data", "trading_journal.csv")
LOG_FILE = os.path.join(BASE_DIR, "data", "bot_log.txt")

class TeeLogger:
    def __init__(self, filename, terminal, max_bytes=5 * 1024 * 1024):
        self.terminal = terminal
        self.filename = filename
        self.max_bytes = max_bytes
        
        # Crea il file se non esiste
        if not os.path.exists(self.filename):
            try:
                open(self.filename, 'a').close()
            except Exception:
                pass

    def write(self, message):
        self.terminal.write(message)
        self.terminal.flush()
        try:
            with open(self.filename, "a", encoding="utf-8") as f:
                f.write(message)
            if os.path.getsize(self.filename) > self.max_bytes:
                self._trim_log()
        except Exception:
            pass

    def flush(self):
        self.terminal.flush()

    def _trim_log(self):
        try:
            with open(self.filename, "r", encoding="utf-8") as f:
                lines = f.readlines()
            keep_lines = lines[len(lines)//5:] # Elimina il 20% più vecchio
            with open(self.filename, "w", encoding="utf-8") as f:
                f.writelines(keep_lines)
        except Exception:
            pass

def setup_logging():
    sys.stdout = TeeLogger(LOG_FILE, sys.stdout)
    sys.stderr = TeeLogger(LOG_FILE, sys.stderr)


def read_market_cache():
    """
    Reads data/market_cache.json safely with retries to prevent lock
    collisions. Validates staleness (30 minutes) and returns default values
    on error, missing file, or staleness.
    """
    default_data = {
        "vix": 15.0,
        "high_impact_news_soon": False,
        "atrs": {},
        "tech_analysis": {},
        "news": {},
        "pip_values": {}
    }
    if not os.path.exists(CACHE_FILE):
        return default_data

    for attempt in range(3):
        try:
            with open(CACHE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)

            if not isinstance(data, dict):
                data = {}

            timestamp = data.get("timestamp", 0.0)
            if time.time() - timestamp > 1800:
                age = time.time() - timestamp
                print(f"[Live Runner] Cache is stale ({age:.1f}s old). "
                      "Falling back to defaults.")
                return default_data

            return {
                "vix": float(data.get("vix") if data.get("vix") is not None else 15.0),
                "high_impact_news_soon": bool(data.get("high_impact_news_soon") or False),
                "atrs": data.get("atrs") or {},
                "tech_analysis": data.get("tech_analysis") or {},
                "news": data.get("news") or {},
                "pip_values": data.get("pip_values") or {}
            }
        except (PermissionError, IOError, json.JSONDecodeError) as e:
            if attempt < 2:
                time.sleep(0.1)
                continue
            else:
                print(f"[Live Runner] Failed to read cache after 3 "
                      f"attempts due to: {e}. Falling back to defaults.")
                return default_data
        except Exception as e:
            print(f"[Live Runner] Unexpected error reading cache: {e}. "
                  "Falling back to defaults.")
            return default_data

    return default_data


_last_bot_status = None


def get_bot_status():
    global _last_bot_status
    default_status = {
        "status": "STOPPED",
        "start_time": "09:00",
        "end_time": "12:30"
    }

    if not os.path.exists(CONTROL_FILE):
        if _last_bot_status is not None:
            return _last_bot_status
        return default_status

    for attempt in range(3):
        try:
            with open(CONTROL_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            _last_bot_status = data
            return data
        except (PermissionError, IOError, json.JSONDecodeError) as e:
            if attempt < 2:
                time.sleep(0.1)
                continue
            else:
                print(f"[Live Runner] Failed to read control file: {e}")
        except Exception as e:
            print(f"[Live Runner] Unexpected error reading control: {e}")
            break

    if _last_bot_status is not None:
        return _last_bot_status
    return default_status


def run_live_loop():
    """
    Esegue il ciclo live del trading agent controllato dal file
    bot_control.json.
    """
    load_project_env()

    if is_mock_broker():
        print("[Live Runner] Attenzione: USE_MOCK_BROKER è True. "
              "Imposta a False nel file .env per usare le API reali del broker.")
        return

    broker = None

    app = create_graph()
    from src.tools.technical_analysis import SYMBOL_MAP
    symbols = list(SYMBOL_MAP.keys())

    print("=== Avvio Live Runner Multi-Mercato con Controllo Remoto ===")

    notified_end_time = False
    notified_all_closed = False
    
    # Track pending positions locally to bridge the API sync delay
    pending_positions = []

    while True:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        now_time = datetime.now().time()

        ctrl = get_bot_status()
        if not isinstance(ctrl, dict):
            print(f"[{now_str}] Warning: bot control status is not a dictionary. Using defaults.")
            ctrl = {}

        status = ctrl.get("status", "STOPPED")
        start_t_str = ctrl.get("start_time", "09:00")
        end_t_str = ctrl.get("end_time", "12:30")
        h24_mode = ctrl.get("h24", False)

        if not isinstance(start_t_str, str):
            start_t_str = "09:00"
        if not isinstance(end_t_str, str):
            end_t_str = "12:30"

        try:
            start_t = datetime.strptime(start_t_str, "%H:%M").time()
        except Exception:
            start_t = datetime.strptime("09:00", "%H:%M").time()

        try:
            end_t = datetime.strptime(end_t_str, "%H:%M").time()
        except Exception:
            end_t = datetime.strptime("12:30", "%H:%M").time()

        if status == "STOPPED":
            print(f"[{now_str}] Comando STOPPED ricevuto. Chiusura del "
                  "bot. Le posizioni rimangono aperte sul broker.")
            break

        if status == "PAUSED":
            print(f"[{now_str}] Comando PAUSED. Bot in pausa...")
            time.sleep(10)
            continue

        if broker is None:
            print("Inizializzazione LiveBrokerClient...")
            init_success = False
            for attempt in range(5):
                try:
                    broker = LiveBrokerClient()
                    init_success = True
                    break
                except Exception as e:
                    print(f"[{now_str}] Tentativo {attempt+1}/5 di inizializzazione LiveBrokerClient fallito: {e}")
                    if attempt < 4:
                        time.sleep(5)
            if not init_success:
                print(f"[{now_str}] Warning: Tutte le 5 prove di inizializzazione di LiveBrokerClient sono fallite. Riprovo nel prossimo ciclo.")
                time.sleep(1800)
                continue

        is_past_time = False
        is_before_time = False

        if not h24_mode:
            if now_time > end_t:
                is_past_time = True
            if now_time < start_t:
                is_before_time = True
                notified_end_time = False
                notified_all_closed = False
        try:
            positions = broker.get_open_positions()

            if is_before_time:
                print(f"[{now_str}] In attesa dell'orario di avvio "
                      f"({start_t_str})... Pausa 60 minuti.")
                time.sleep(3600)
                continue

            if is_past_time:
                print(f"[{now_str}] Orario limite ({end_t_str}) superato. "
                      "Mantenimento posizioni aperte senza aprire nuovi "
                      "trade...")

                # --- LOGICA NOTIFICHE ---
                if not notified_end_time:
                    open_tickers = [
                        p.get('instrument_name', 'Sconosciuto')
                        for p in positions
                    ]
                    if len(open_tickers) > 0:
                        msg = (
                            f"L'orario di trading è terminato ({end_t_str}). "
                            f"Ci sono ancora {len(open_tickers)} trade "
                            f"aperti: {', '.join(open_tickers)}."
                        )
                        try:
                            send_notification(msg, type="warning")
                        except Exception as e:
                            print(f"Errore invio notifica: {e}")
                    else:
                        # Se non ci sono trade aperti, non serve inviare
                        # l'altra notifica
                        notified_all_closed = True

                    notified_end_time = True

                if (notified_end_time and not notified_all_closed
                        and len(positions) == 0):
                    msg = (
                        "Tutti i trade in corso sono stati chiusi "
                        "con successo."
                    )
                    try:
                        send_notification(msg, type="success")
                    except Exception as e:
                        print(f"Errore invio notifica: {e}")
                    notified_all_closed = True
                # ------------------------

                time.sleep(3600)
                continue

            balance = broker.get_account_balance()

            sync_journal(broker, JOURNAL_FILE)
            metrics = get_daily_metrics(JOURNAL_FILE, balance)

            # Merge pending positions: remove them if they finally appeared in the broker API
            broker_ticket_ids = {p.get("ticket_id") for p in positions if p.get("ticket_id")}
            pending_positions = [p for p in pending_positions if p.get("ticket_id") not in broker_ticket_ids]

            bot_positions = [
                p for p in positions 
                if p.get("symbol") in symbols
            ] + pending_positions



            # --- GESTIONE DINAMICA POSIZIONI APERTE ---
            ext_data = read_market_cache()
            for pos in positions:
                ticket_id = pos.get("ticket_id")
                if not ticket_id:
                    continue
                sym = pos.get("symbol", "UNKNOWN")
                print(f"\n[{now_str}] Valutazione Risk Management per posizione aperta su {sym} ({ticket_id})")
                
                pos_state = {
                    "position_data": pos,
                    "market_data": {
                        "pip_value": (ext_data.get("pip_values") or {}).get(sym, 1.0),
                        "atr": (ext_data.get("atrs") or {}).get(sym, 100.0),
                        "d1_ema50": ((ext_data.get("tech_analysis") or {}).get(sym) or {}).get("d1_ema50", "N/A"),
                        "h4_structure": ((ext_data.get("tech_analysis") or {}).get(sym) or {}).get("h4_structure", "N/A")
                    },
                    "external_analysis": (ext_data.get("news") or {}).get(sym, {})
                }
                
                rm_result = node_llm_gestione_posizione(pos_state)
                if not isinstance(rm_result, dict):
                    print(f"  [Warning] node_llm_gestione_posizione returned invalid format: {rm_result}. Defaulting to HOLD.")
                    rm_result = {}
                
                rm_decision = rm_result.get("position_decision")
                if not isinstance(rm_decision, dict):
                    rm_decision = {}
                action = rm_decision.get("action", "HOLD")
                
                print(f"  Azione Risk Manager: {action} | Ragionamento: {rm_decision.get('reasoning')}")
                
                if action == "CLOSE":
                    print(f"  >>> CHIUSURA DINAMICA ESEGUITA per {ticket_id} <<<")
                    direction_to_close = "SELL" if pos.get("is_long") else "BUY"
                    broker.close_position(ticket_id, direction=direction_to_close, size=pos.get("size"))
                    # Remove from current positions to avoid duplicates
                    positions = [p for p in positions if p.get("ticket_id") != ticket_id]
                    bot_positions = [p for p in bot_positions if p.get("ticket_id") != ticket_id]
                elif action == "UPDATE":
                    sl_mult = rm_decision.get("sl_atr_multiplier", 0.0)
                    tp_mult = rm_decision.get("tp_atr_multiplier", 0.0)
                    if sl_mult > 0 or tp_mult > 0:
                        atr_val = pos_state["market_data"]["atr"]
                        sl_dist = sl_mult * atr_val
                        tp_dist = tp_mult * atr_val
                        
                        entry = pos.get("entry_price", 0.0)
                        pip_size = pos_state["market_data"]["pip_value"] # Need real pip size?
                        # Fallback for pip_size calculation logic
                        is_jpy = "JPY" in sym.upper()
                        if "EUR" in sym or "GBP" in sym:
                            p_size = 0.0001
                        else:
                            if is_jpy:
                                p_size = 1.0 if entry > 1000.0 else 0.01
                            else:
                                p_size = 1.0 if entry > 10.0 else 0.0001
                                
                        if pos.get("is_long"):
                            new_sl = entry - (sl_dist * p_size) if sl_mult > 0 else 0.0
                            new_tp = entry + (tp_dist * p_size) if tp_mult > 0 else 0.0
                        else:
                            new_sl = entry + (sl_dist * p_size) if sl_mult > 0 else 0.0
                            new_tp = entry - (tp_dist * p_size) if tp_mult > 0 else 0.0
                            
                        print(f"  >>> UPDATE DINAMICO per {ticket_id} | Nuovo SL: {new_sl:.5f}, Nuovo TP: {new_tp:.5f}")
                        broker.update_position(
                            ticket_id, 
                            sl=round(new_sl, 5) if new_sl > 0 else 0.0, 
                            tp=round(new_tp, 5) if new_tp > 0 else 0.0,
                            use_trailing_stop=True,
                            trailing_distance=round(sl_dist, 1) if sl_dist > 0 else 0.0,
                            trailing_step=max(10.0, round(sl_dist / 3.0, 1)) if sl_dist > 0 else 0.0
                        )
            # ----------------------------------------------

            for symbol in symbols:
                print(f"\n[{now_str}] Valutazione mercato: {symbol}")

                # Filtro posizioni multiple (massimo 1 per mercato)
                has_open_pos = any(p.get("symbol") == symbol for p in bot_positions)
                if has_open_pos:
                    print(f"  Salto valutazione {symbol}: posizione già presente a mercato.")
                    continue

                # Filtro Weekend (Venerdì 23:00 - Domenica 23:00 locale)
                dt_now = datetime.now()
                wd = dt_now.weekday()
                hr = dt_now.hour
                is_weekend = False
                if wd == 5: # Sabato intero
                    is_weekend = True
                elif wd == 4 and hr >= 23: # Venerdì sera
                    is_weekend = True
                elif wd == 6 and hr < 23: # Domenica fino alle 23:00
                    is_weekend = True
                
                if is_weekend:
                    print(f"  Salto valutazione {symbol}: mercati chiusi nel weekend.")
                    continue

                prices = broker.get_current_price(symbol)
                bid_price = prices.get('bid', 0.0)
                ask_price = prices.get('ask', 0.0)
                pip_value = prices.get('pip_value', 1.0)

                if bid_price == 0.0:
                    print(f"  Prezzo non disponibile per {symbol}. Salto.")
                    continue

                print(f"  Saldo: {balance} | Prezzo Bid: {bid_price} "
                      f"Ask: {ask_price} | Pip Value: {pip_value}")
                print(f"  Posizioni Aperte Totali: {len(positions)}")
                print(f"  Posizioni Aperte Totali: {len(bot_positions)}")

                ext_data = read_market_cache()
                current_atr = (ext_data.get("atrs") or {}).get(symbol, 0.0)
                tech_data = (ext_data.get("tech_analysis") or {}).get(symbol) or {}
                d1_ema50 = tech_data.get("d1_ema50", 0.0)
                h4_structure = tech_data.get("h4_structure", "NONE")

                state: TradingState = {
                    "current_date": now_str,
                    "current_symbol": symbol,
                    "broker_instance": broker,
                    "market_data": {
                        "price_bid": bid_price,
                        "price_ask": ask_price,
                        "d1_ema50": d1_ema50,
                        "h4_structure": h4_structure,
                        "atr": current_atr,
                        "pip_value": pip_value
                    },
                    "external_data": ext_data,
                    "account_state": {
                        "balance": balance,
                        "open_positions": bot_positions,
                        "consecutive_losses_today": metrics["consecutive_losses_today"],
                        "daily_drawdown_pct": metrics["daily_drawdown_pct"],
                        "overall_drawdown_pct": 0.0
                    }
                }

                result = app.invoke(state)

                print("  --- Risultato ---")
                action_str = result.get('llm_decision', {}).get('action', 'HOLD')
                reasoning_str = result.get('llm_decision', {}).get('reasoning', 'Nessuna motivazione fornita.')
                print(f"  Decisione LLM: {action_str} | Motivazione: {reasoning_str}")

                ticket_id = result.get("llm_decision", {}).get("ticket_id")
                if ticket_id:
                    print(f"  +++ ESEGUITO TRADE su {symbol}! "
                          "+++")
                    # Aggiungiamo manualmente la posizione a bot_positions in attesa che l'API del broker si sincronizzi
                    # Questo previene l'apertura di nuovi trade sullo stesso asset nel loop successivo
                    bot_positions.append({
                        "ticket_id": ticket_id,
                        "symbol": symbol,
                        "is_long": result.get("llm_decision", {}).get("action") == "BUY",
                        "status": "OPEN_PENDING"
                    })
                    pending_positions.append(bot_positions[-1])
                    
                    # Rileggi le posizioni (potrebbe non mostrare subito il trade a causa del delay del broker)
                    positions = broker.get_open_positions()

        except Exception as e:
            print(f"[{now_str}] Errore durante l'esecuzione del ciclo: {e}")

        print("\nAttendo 30 minuti (1800 secondi) prima del prossimo giro di "
              "scansione mercati...")
        time.sleep(1800)


if __name__ == "__main__":
    setup_logging()
    run_live_loop()
