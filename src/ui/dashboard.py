import os
import sys
import json
import time
import subprocess
from datetime import datetime, time as dt_time

import pandas as pd
import psutil
import streamlit as st
from streamlit_autorefresh import st_autorefresh

try:
    import GPUtil
except ImportError:
    GPUtil = None

# Aggiungo src al sys.path
BASE_PATH = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
sys.path.append(BASE_PATH)

CONTROL_FILE = os.path.join(BASE_PATH, "data", "bot_control.json")
SRC_DIR = os.path.join(BASE_PATH, "src")


def load_control():
    if os.path.exists(CONTROL_FILE):
        try:
            with open(CONTROL_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"status": "STOPPED", "start_time": "09:00", "end_time": "12:30"}


def save_control(data):
    os.makedirs(os.path.dirname(CONTROL_FILE), exist_ok=True)
    tmp_file = CONTROL_FILE + ".tmp"
    with open(tmp_file, "w", encoding="utf-8") as f:
        json.dump(data, f)
    os.replace(tmp_file, CONTROL_FILE)


# Provo a importare il backtest, altrimenti lascio un mock
try:
    from src.backtest.engine import start_backtest  # noqa: F401
    HAS_BACKTEST = True
except ImportError:
    HAS_BACKTEST = False

st.set_page_config(
    page_title="Trading Agent Dashboard",
    layout="wide",
    page_icon="📈"
)


def main():
    # --- AUTO-REFRESH E CONFIG ---
    # Ricarica la pagina automaticamente ogni 2 secondi
    st_autorefresh(interval=2000, limit=None, key="dashboard_refresh")

    st.title("📈 Trading Agent Command Center")

    # --- NOTIFICHE (TOAST) ---
    notifs_dir = os.path.dirname(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    )
    NOTIFICATIONS_FILE = os.path.join(
        notifs_dir, "data", "notifications.json"
    )
    if os.path.exists(NOTIFICATIONS_FILE):
        notis = []
        read_success = False
        for attempt in range(3):
            try:
                with open(NOTIFICATIONS_FILE, "r", encoding="utf-8") as f:
                    notis = json.load(f)
                read_success = True
                break
            except (PermissionError, IOError, json.JSONDecodeError):
                if attempt < 2:
                    time.sleep(0.1)
                    continue

        if read_success and notis:
            unread = [n for n in notis if not n.get("read", False)]
            if unread:
                for n in unread:
                    icon = "🔔"
                    if n.get("type") == "success":
                        icon = "✅"
                    elif n.get("type") == "warning":
                        icon = "⚠️"
                    elif n.get("type") == "error":
                        icon = "❌"
                    st.toast(n["message"], icon=icon)

                # Segna come lette
                for n in notis:
                    n["read"] = True

                tmp_file = NOTIFICATIONS_FILE + ".tmp"
                for attempt in range(3):
                    try:
                        with open(tmp_file, "w", encoding="utf-8") as f:
                            json.dump(notis, f, indent=4)
                        os.replace(tmp_file, NOTIFICATIONS_FILE)
                        break
                    except (PermissionError, IOError):
                        if attempt < 2:
                            time.sleep(0.1)
                            continue

    st.markdown(
        "Dashboard operativa per il monitoraggio e il lancio "
        "delle sessioni di trading."
    )

    # --- TOP ROW: CONTROLS ---
    ctrl_data = load_control()
    current_status = ctrl_data.get("status", "STOPPED")
    start_t_str = ctrl_data.get("start_time", "09:00")
    end_t_str = ctrl_data.get("end_time", "12:30")

    try:
        start_t = datetime.strptime(start_t_str, "%H:%M").time()
        end_t = datetime.strptime(end_t_str, "%H:%M").time()
    except ValueError:
        start_t = dt_time(9, 0)
        end_t = dt_time(12, 30)

    st.subheader("⚙️ Controllo Bot")

    time_col1, time_col2, h24_col, status_col = st.columns([1, 1, 1, 1.5])

    h24_val = ctrl_data.get("h24", False)

    with h24_col:
        st.write("")
        st.write("")
        new_h24 = st.checkbox("Trading H24", value=h24_val)

    with time_col1:
        new_start = st.time_input("Ora di Inizio", value=start_t, disabled=new_h24)
    with time_col2:
        new_end = st.time_input("Ora di Fine", value=end_t, disabled=new_h24)

    # Update JSON se gli orari o h24 cambiano
    new_start_str = new_start.strftime("%H:%M")
    new_end_str = new_end.strftime("%H:%M")
    if new_start_str != start_t_str or new_end_str != end_t_str or new_h24 != h24_val:
        ctrl_data["start_time"] = new_start_str
        ctrl_data["end_time"] = new_end_str
        ctrl_data["h24"] = new_h24
        save_control(ctrl_data)
        st.rerun()

    with status_col:
        now_time = datetime.now().time()
        display_status = current_status
        
        if current_status == "STOPPED":
            status_color = "🔴"
        elif current_status == "PAUSED":
            status_color = "🟡"
        else:
            if not h24_val and now_time > end_t:
                status_color = "🟡"
                display_status = "RUNNING (Standby Fine Orario)"
            elif not h24_val and now_time < start_t:
                status_color = "🟡"
                display_status = "RUNNING (Attesa Avvio)"
            else:
                status_color = "🟢"
                
        st.metric("Stato Attuale", f"{status_color} {display_status}")

    # Pulsanti
    btn_col1, btn_col2, btn_col3, btn_col4, btn_col5 = st.columns(
        [1, 1, 1, 1.5, 1.5]
    )

    with btn_col1:
        if st.button(
            "▶️ Avvia Trading", 
            use_container_width=True, 
            type="primary",
            disabled=(current_status == "RUNNING")
        ):
            ctrl_data["status"] = "RUNNING"
            save_control(ctrl_data)
            # Controllo se i processi sono già in esecuzione per evitare
            # doppioni
            live_runner_running = False
            news_fetcher_running = False
            for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
                try:
                    cmdline = proc.info.get('cmdline')
                    if cmdline:
                        for arg in cmdline:
                            if arg.endswith("live_runner.py"):
                                live_runner_running = True
                            if (arg.endswith("news_fetcher.py")
                                    and not arg.endswith(
                                        "test_news_fetcher.py"
                                    )):
                                news_fetcher_running = True
                except (psutil.NoSuchProcess, psutil.AccessDenied,
                        psutil.ZombieProcess):
                    pass

            creation_flags = 0x08000000 if os.name == 'nt' else 0

            # Avvia in background live_runner.py se non sta già girando
            if not live_runner_running:
                script_path = os.path.join(SRC_DIR, "live_runner.py")
                subprocess.Popen(
                    [sys.executable, script_path],
                    creationflags=creation_flags
                )

            # Avvia in background news_fetcher.py se non sta già girando
            if not news_fetcher_running:
                news_fetcher_path = os.path.join(
                    SRC_DIR, "tools", "news_fetcher.py"
                )
                subprocess.Popen(
                    [sys.executable, news_fetcher_path],
                    creationflags=creation_flags
                )

    with btn_col2:
        if st.button("⏸️ Pausa", use_container_width=True):
            ctrl_data["status"] = "PAUSED"
            save_control(ctrl_data)

    with btn_col3:
        if st.button("⏹️ Stop", use_container_width=True):
            ctrl_data["status"] = "STOPPED"
            save_control(ctrl_data)
            # Uccide fisicamente i processi (e i loro figli) per uno Stop immediato
            for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
                try:
                    cmdline = proc.info.get('cmdline')
                    if cmdline:
                        for arg in cmdline:
                            if arg.endswith("live_runner.py") or (arg.endswith("news_fetcher.py") and not arg.endswith("test_news_fetcher.py")):
                                # Uccidi prima i processi figli
                                for child in proc.children(recursive=True):
                                    try:
                                        child.kill()
                                    except psutil.NoSuchProcess:
                                        pass
                                proc.kill()
                except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                    pass

    with btn_col4:
        if st.button("🔄 Sincronizza Broker", use_container_width=True):
            with st.spinner("Sincronizzazione..."):
                try:
                    from src.config import load_project_env
                    import importlib
                    if "src.interfaces.live_broker" in sys.modules:
                        importlib.reload(
                            sys.modules["src.interfaces.live_broker"]
                        )
                    from src.interfaces.live_broker import LiveBrokerClient

                    load_project_env()
                    # Forza nuova istanza per metodi aggiornati
                    client = LiveBrokerClient()
                    st.session_state["live_broker"] = client
                    csv_path_sync = os.path.join(
                        BASE_PATH, "data", "trading_journal.csv"
                    )

                    if os.path.exists(csv_path_sync):
                        df_sync = pd.read_csv(csv_path_sync)
                        if "Esito_EUR" in df_sync.columns:
                            open_mask = df_sync["Esito_EUR"].isna()
                            if open_mask.any():
                                open_positions = client.get_open_positions()
                                open_tickets = [
                                    p.get("ticket_id") for p in open_positions
                                ]
                                transactions = client.get_recent_transactions(
                                    days=7
                                )
                                activities = client.get_recent_activity(days=7)

                                updated = 0
                                for idx, row in df_sync[open_mask].iterrows():
                                    note = str(row.get("Note_Errori", ""))
                                    ticket_broker = None
                                    if "Ticket Broker:" in note:
                                        parts = note.split("Ticket Broker: ")
                                        if len(parts) > 1:
                                            ticket_broker = parts[1].strip()

                                    if ticket_broker:
                                        if ticket_broker in open_tickets:
                                            continue

                                        short_t = (
                                            ticket_broker.split("X")[-1]
                                            if "X" in ticket_broker
                                            else ticket_broker
                                        )
                                        chiusura_deal_id = None
                                        is_rejected = False
                                        for act in activities:
                                            desc = str(act.get(
                                                "description", ""
                                            ))
                                            if short_t in desc:
                                                if "Posizioni chiuse" in desc:
                                                    chiusura_deal_id = act.get(
                                                        "dealId"
                                                    )
                                                    break
                                                elif ("Non accettato" in desc
                                                      or "Rejected" in desc):
                                                    is_rejected = True
                                                    break

                                        if is_rejected:
                                            df_sync.at[idx, "Esito_EUR"] = 0.0
                                            df_sync.at[idx, "Esito_R"] = 0.0
                                            df_sync.at[
                                                idx, "Note_Errori"
                                            ] = str(
                                                row.get("Note_Errori", "")
                                            ) + " (REJECTED)"
                                            updated += 1
                                        elif chiusura_deal_id:
                                            short_chiusura = (
                                                chiusura_deal_id.split("X")[-1]
                                                if "X" in chiusura_deal_id
                                                else chiusura_deal_id
                                            )
                                            for tx in transactions:
                                                ref = tx.get("reference", "")
                                                if (ref == chiusura_deal_id
                                                        or ref ==
                                                        short_chiusura):
                                                    pnl = tx.get(
                                                        "profitAndLoss", "E0"
                                                    ).replace("E", "")
                                                    try:
                                                        df_sync.at[
                                                            idx, "Esito_EUR"
                                                        ] = float(pnl)
                                                        df_sync.at[
                                                            idx, "Esito_R"
                                                        ] = 0.0
                                                        updated += 1
                                                    except Exception:
                                                        pass
                                                    break
                                if updated > 0:
                                    df_sync.to_csv(csv_path_sync, index=False)
                                    st.success(
                                        f"Aggiornati {updated} trade chiusi!"
                                    )
                                else:
                                    st.info("Nessun trade chiuso rilevato.")
                            else:
                                st.info("Nessun trade aperto nel database.")
                except Exception as e:
                    st.error(f"Errore sincronizzazione: {e}")

    with btn_col5:
        btn_style = (
            "display: inline-block; padding: 0.5em 1em; color: white; "
            "background-color: #1f77b4; text-decoration: none; "
            "border-radius: 4px; text-align: center; width: 100%;"
        )
        st.markdown(
            f'<a href="https://broker.com" target="_blank" '
            f'style="{btn_style}">🌐 Apri Broker</a>',
            unsafe_allow_html=True
        )

    st.divider()

    # --- ROW 2: SYSTEM HARDWARE ---
    st.subheader("🖥️ Diagnostica di Sistema")
    sys_col1, sys_col2, sys_col3 = st.columns(3)

    cpu_percent = psutil.cpu_percent(interval=0.5)
    ram = psutil.virtual_memory()

    sys_col1.metric("CPU Usage", f"{cpu_percent}%")
    sys_col2.metric(
        "RAM Usage",
        f"{ram.percent}%",
        f"{ram.used / (1024**3):.1f} / {ram.total / (1024**3):.1f} GB"
    )

    if GPUtil:
        gpus = GPUtil.getGPUs()
        if gpus:
            gpu = gpus[0]
            sys_col3.metric(
                "GPU Usage",
                f"{gpu.load * 100:.1f}%",
                f"{gpu.memoryUsed}MB / {gpu.memoryTotal}MB"
            )
        else:
            sys_col3.metric("GPU Usage", "N/A", "Nessuna GPU rilevata")
    else:
        sys_col3.metric("GPU Usage", "N/A", "GPUtil non installato")

    st.divider()

    # --- ROW 3: EQUITY CURVE E STATISTICHE ---
    st.subheader("📊 Andamento Patrimonio e Statistiche")
    csv_path = os.path.join(BASE_PATH, "data", "trading_journal.csv")

    tab_chart, tab_stats = st.tabs(
        ["📈 Grafico Patrimonio", "🔢 Statistiche Dettagliate"]
    )

    if os.path.exists(csv_path):
        df = pd.read_csv(csv_path)

        # Copia per tabella prima di riempire i NaN con 0
        raw_df = df.copy()
        if "Data_Ora" in raw_df.columns:
            raw_df["Data_Ora"] = pd.to_datetime(
                raw_df["Data_Ora"], format="mixed", errors='coerce'
            )
            raw_df = raw_df.dropna(subset=["Data_Ora"]).sort_values(
                "Data_Ora", ascending=False
            )

        # Usiamo solo i dati reali in Esito_EUR per il grafico
        if "Esito_EUR" not in df.columns:
            df["Esito_EUR"] = 0.0

        df["Esito_EUR"] = df["Esito_EUR"].fillna(0)

        if "Data_Ora" in df.columns:
            df["Data_Ora"] = pd.to_datetime(df["Data_Ora"], format="mixed", errors='coerce')
        else:
            df["Data_Ora"] = pd.date_range(
                start="2026-01-01", periods=len(df), freq="D"
            )

        df = df.dropna(subset=["Data_Ora"]).sort_values("Data_Ora")

        # --- RECUPERO SALDO E CAPITALE INIZIALE ---
        import time
        current_balance = 10000.0
        if "live_broker" in st.session_state and st.session_state.get("has_broker"):
            client = st.session_state["live_broker"]
            last_time = st.session_state.get("last_balance_time", 0)
            if time.time() - last_time > 60:
                try:
                    st.session_state["cached_balance"] = client.get_account_balance()
                    st.session_state["last_balance_time"] = time.time()
                except:
                    pass
            current_balance = st.session_state.get("cached_balance", 10000.0)

        total_pnl = df["Esito_EUR"].sum()
        initial_capital = current_balance - total_pnl
        # ------------------------------------------

        if not df.empty:
            df["Patrimonio_Cumulato"] = initial_capital + df["Esito_EUR"].cumsum()

            with tab_chart:
                # Controlli UI
                col_scale, col_range = st.columns([1, 3])
                with col_scale:
                    scala = st.selectbox(
                        "Scala Temporale",
                        ["Giorni", "Settimane", "Mesi", "Anni"],
                        index=0
                    )

                with col_range:
                    min_date = df["Data_Ora"].min().date()
                    max_date = df["Data_Ora"].max().date()

                    if min_date == max_date:
                        max_date = min_date + pd.Timedelta(days=1)

                    date_range = st.slider(
                        "Periodo di Visualizzazione",
                        min_value=min_date,
                        max_value=max_date,
                        value=(min_date, max_date),
                        format="YYYY-MM-DD"
                    )

                mask = (
                    (df["Data_Ora"].dt.date >= date_range[0])
                    & (df["Data_Ora"].dt.date <= date_range[1])
                )
                filtered_df = df.loc[mask].copy()

                if not filtered_df.empty:
                    filtered_df.set_index("Data_Ora", inplace=True)

                    resample_rule = "D"
                    if scala == "Settimane":
                        resample_rule = "W"
                    elif scala == "Mesi":
                        resample_rule = "ME"
                    elif scala == "Anni":
                        resample_rule = "YE"

                    # Raggruppa i dati prendendo l'ultimo valore del periodo
                    resampled_df = (
                        filtered_df["Patrimonio_Cumulato"]
                        .resample(resample_rule)
                        .last()
                        .dropna()
                    )

                    st.line_chart(resampled_df, use_container_width=True)
                else:
                    st.warning("Nessun dato nel periodo selezionato.")

            with tab_stats:
                st.markdown("### Statistiche Globali")

                # Statistiche SOLO sui trade chiusi (non NaN)
                if "Esito_EUR" in raw_df.columns:
                    closed_trades_df = (
                        raw_df.dropna(subset=["Esito_EUR"]).copy()
                    )
                else:
                    closed_trades_df = pd.DataFrame()

                total_trades = len(closed_trades_df)

                if not closed_trades_df.empty:
                    win_trades = len(
                        closed_trades_df[closed_trades_df["Esito_EUR"] > 0]
                    )
                    loss_trades = len(
                        closed_trades_df[closed_trades_df["Esito_EUR"] < 0]
                    )
                    even_trades = len(
                        closed_trades_df[closed_trades_df["Esito_EUR"] == 0]
                    )
                    total_profit = closed_trades_df["Esito_EUR"].sum()
                    avg_win = (
                        closed_trades_df[closed_trades_df["Esito_EUR"] > 0]
                        ["Esito_EUR"].mean() if win_trades > 0 else 0.0
                    )
                    avg_loss = (
                        closed_trades_df[closed_trades_df["Esito_EUR"] < 0]
                        ["Esito_EUR"].mean() if loss_trades > 0 else 0.0
                    )
                else:
                    win_trades = loss_trades = even_trades = 0
                    total_profit = avg_win = avg_loss = 0.0

                win_rate = (
                    (win_trades / total_trades * 100)
                    if total_trades > 0 else 0.0
                )
                profit_percent = (total_profit / initial_capital * 100) if initial_capital > 0 else 0.0

                stat_col1, stat_col2, stat_col3 = st.columns(3)

                stat_col1.metric(
                    "Capitale Attuale (EUR)",
                    f"€ {current_balance:,.2f}",
                    f"{profit_percent:+.2f}% vs Inizio"
                )
                stat_col2.metric(
                    "Trade Chiusi",
                    f"{total_trades}",
                    f"{win_trades} V | {loss_trades} P | {even_trades} N",
                    delta_color="off"
                )
                stat_col3.metric(
                    "Win Rate",
                    f"{win_rate:.1f}%",
                    f"{win_rate - 50:+.1f}% vs Coin Flip"
                )

                st.divider()
                stat_col4, stat_col5, stat_col6 = st.columns(3)

                stat_col4.metric(
                    "Media Profitto (Trade Vinti)",
                    f"€ {avg_win:,.2f}",
                    f"+{avg_win:,.2f} €"
                )
                stat_col5.metric(
                    "Media Perdita (Trade Persi)",
                    f"€ {avg_loss:,.2f}",
                    f"{avg_loss:,.2f} €",
                    delta_color="inverse"
                )

                rr_ratio = (
                    abs(avg_win / avg_loss) if avg_loss != 0 else 0.0
                )
                stat_col6.metric(
                    "Risk/Reward (RR) Reale",
                    f"1 : {rr_ratio:.2f}",
                    "Leva effettiva",
                    delta_color="off"
                )

        else:
            with tab_chart:
                st.info("Dati insufficienti per tracciare il grafico.")
            with tab_stats:
                st.info("Dati insufficienti per calcolare statistiche.")
    else:
        st.warning(
            "Nessun file trading_journal.csv trovato nella cartella data/"
        )

    st.divider()

    # --- ROW 4: DATA TABLES ---
    tab1, tab2 = st.tabs(["📋 Posizioni Attive", "📓 Trading Journal"])

    with tab1:
        st.markdown("### Posizioni Attive sul Broker")
        has_client = "live_broker" in st.session_state
        has_method = (
            has_client
            and hasattr(
                st.session_state["live_broker"], "get_recent_transactions"
            )
        )
        if not has_client or not has_method:
            try:
                import importlib
                if "src.interfaces.live_broker" in sys.modules:
                    importlib.reload(
                        sys.modules["src.interfaces.live_broker"]
                    )
                from src.interfaces.live_broker import LiveBrokerClient
                from src.config import load_project_env
                load_project_env()
                st.session_state["live_broker"] = LiveBrokerClient()
                st.session_state["has_broker"] = True
            except Exception as e:
                st.session_state["has_broker"] = False
                st.error(f"Errore connessione broker: {e}")

        if st.session_state.get("has_broker"):
            try:
                positions = st.session_state["live_broker"].get_open_positions()
                if positions:
                    pos_list = []
                    for p in positions:
                        pos_list.append({
                            "Ticket ID": p.get("ticket_id"),
                            "Asset": p.get("symbol"),
                            "Direzione": (
                                "BUY" if p.get("is_long") else "SELL"
                            ),
                            "Size": p.get("size"),
                            "Entry Price": p.get("entry_price"),
                            "Stop Loss": p.get("sl"),
                            "Take Profit": p.get("tp")
                        })
                    st.dataframe(
                        pd.DataFrame(pos_list), use_container_width=True
                    )
                else:
                    st.info(
                        "Nessuna posizione attualmente aperta sul broker."
                    )
            except Exception as e:
                st.error(f"Impossibile recuperare le posizioni: {e}")
        else:
            st.warning("Client Broker non disponibile.")

    with tab2:
        if os.path.exists(csv_path):
            display_df = raw_df.copy()
            if "Data_Ora" in display_df.columns:
                # Rimuoviamo gli "00:00:00" fittizi per i vecchi record
                display_df["Data_Ora"] = (
                    display_df["Data_Ora"]
                    .dt.strftime("%Y-%m-%d %H:%M:%S")
                    .str.replace(" 00:00:00", "")
                )

            # Evitiamo di mostrare 0.0, None o NaN se non c'è esito
            for col in ["Esito_EUR", "Esito_R"]:
                if col in display_df.columns:
                    display_df[col] = (
                        display_df[col]
                        .astype(str)
                        .replace('nan', '')
                        .replace('None', '')
                    )

            st.dataframe(display_df, use_container_width=True)
        else:
            st.write("Nessun dato del journal disponibile.")

    st.divider()
    st.subheader("🖥️ Terminale AI Live")
    log_file_path = os.path.join(BASE_PATH, "data", "bot_log.txt")
    if os.path.exists(log_file_path):
        try:
            with open(log_file_path, "r", encoding="utf-8") as f:
                lines = f.readlines()
                # Show last 100 lines for performance
                last_lines = "".join(lines[-100:])
            st.code(last_lines, language="text")
        except Exception as e:
            st.error(f"Impossibile leggere il log: {e}")
    else:
        st.info("Nessun log disponibile. Il bot non è ancora stato avviato o non ha prodotto output.")


if __name__ == "__main__":
    main()
