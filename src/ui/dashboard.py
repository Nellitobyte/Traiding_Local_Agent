import os
import subprocess
import sys
import time
from datetime import datetime
from datetime import time as dt_time

import pandas as pd
import psutil
import streamlit as st

try:
    import pynvml
except ImportError:
    pynvml = None

BASE_PATH = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if BASE_PATH not in sys.path:
    sys.path.append(BASE_PATH)

from src.backtest.engine import DEFAULT_SAMPLE_CSV, BacktestEngine, download_symbol_history  # noqa: E402
from src.config import get_app_config, load_project_env  # noqa: E402
from src.interfaces.broker_interface import PaperBroker  # noqa: E402
from src.models.assets import ASSET_CATALOG  # noqa: E402
from src.storage.db import DatabaseManager  # noqa: E402
from src.utils.journal_sync import sync_journal  # noqa: E402

SRC_DIR = os.path.join(BASE_PATH, "src")
LOG_FILE = os.path.join(BASE_PATH, "data", "bot_log.txt")
EXPORT_CSV_PATH = os.path.join(BASE_PATH, "data", "trading_journal.csv")


def get_db() -> DatabaseManager:
    if "db_manager" not in st.session_state:
        load_project_env()
        cfg = get_app_config()
        st.session_state["db_manager"] = DatabaseManager(initial_balance=cfg.initial_paper_balance)
    return st.session_state["db_manager"]


def _is_script_running(script_suffix: str) -> bool:
    for proc in psutil.process_iter(["cmdline"]):
        try:
            cmdline = proc.info.get("cmdline") or []
            if any(arg.endswith(script_suffix) for arg in cmdline):
                return True
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
    return False


def _start_background_workers() -> None:
    creation_flags = 0x08000000 if os.name == "nt" else 0
    if not _is_script_running("live_runner.py"):
        subprocess.Popen(
            [sys.executable, os.path.join(SRC_DIR, "live_runner.py")],
            creationflags=creation_flags,
        )
    if not _is_script_running("news_fetcher.py"):
        subprocess.Popen(
            [sys.executable, os.path.join(SRC_DIR, "tools", "news_fetcher.py")],
            creationflags=creation_flags,
        )


def _graceful_stop_workers(db: DatabaseManager) -> None:
    db.update_bot_control(status="STOPPED")
    # Give interruptible_sleep (<=2s) time to shut down cleanly before fallback terminate
    deadline = time.time() + 3.5
    while time.time() < deadline:
        if not _is_script_running("live_runner.py") and not _is_script_running("news_fetcher.py"):
            return
        time.sleep(0.3)

    for proc in psutil.process_iter(["cmdline"]):
        try:
            cmdline = proc.info.get("cmdline") or []
            if any(arg.endswith("live_runner.py") or arg.endswith("news_fetcher.py") for arg in cmdline):
                proc.terminate()
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue


def _get_gpu_metric() -> tuple[str, str]:
    if pynvml is None:
        return "N/A", "nvidia-ml-py opzionale"
    try:
        pynvml.nvmlInit()
        count = pynvml.nvmlDeviceGetCount()
        if count == 0:
            return "N/A", "Nessuna GPU NVIDIA"
        handle = pynvml.nvmlDeviceGetHandleByIndex(0)
        util = pynvml.nvmlDeviceGetUtilizationRates(handle)
        mem = pynvml.nvmlDeviceGetMemoryInfo(handle)
        pynvml.nvmlShutdown()
        return f"{util.gpu:.1f}%", f"{mem.used // (1024**2)} / {mem.total // (1024**2)} MB"
    except Exception:
        return "N/A", "Driver NVML non attivo"


@st.fragment(run_every="3s")
def render_live_status_and_telemetry(db: DatabaseManager) -> None:
    # Unread toast notifications
    for n in db.pop_unread_notifications():
        icon = {"success": "✅", "warning": "⚠️", "error": "❌"}.get(n.get("type", "info"), "🔔")
        st.toast(n["message"], icon=icon)

    ctrl = db.get_bot_control()
    status = ctrl["status"]
    h24_val = ctrl["h24"]
    try:
        start_t = datetime.strptime(ctrl["start_time"], "%H:%M").time()
        end_t = datetime.strptime(ctrl["end_time"], "%H:%M").time()
    except ValueError:
        start_t, end_t = dt_time(9, 0), dt_time(21, 0)

    now_time = datetime.now().time()
    if status == "STOPPED":
        display_status = "🔴 STOPPED"
    elif status == "PAUSED":
        display_status = "🟡 PAUSED"
    elif not h24_val and now_time > end_t:
        display_status = "🟡 RUNNING (Standby Fine Orario)"
    elif not h24_val and now_time < start_t:
        display_status = "🟡 RUNNING (Attesa Avvio)"
    else:
        display_status = "🟢 RUNNING"

    if "cpu_primed" not in st.session_state:
        psutil.cpu_percent(interval=None)
        st.session_state["cpu_primed"] = True

    cpu_pct = psutil.cpu_percent(interval=None)
    ram = psutil.virtual_memory()
    gpu_val, gpu_sub = _get_gpu_metric()
    cache = db.get_market_cache(max_age_seconds=1800)

    c1, c2, c3, c4, c5 = st.columns([1.6, 1, 1, 1, 1])
    c1.metric("Stato Bot", display_status, f"Modalità: {ctrl['broker_mode'].upper()}")
    c2.metric("CPU", f"{cpu_pct:.1f}%")
    c3.metric("RAM", f"{ram.percent:.1f}%", f"{ram.used / (1024**3):.1f}/{ram.total / (1024**3):.1f} GB")
    c4.metric("GPU", gpu_val, gpu_sub)
    c5.metric(
        "VIX Cache",
        f"{cache['vix']:.2f}",
        "News High-Impact!" if cache["high_impact_news_soon"] else ("Cache Stale" if cache["is_stale"] else "Macro OK"),
    )


@st.fragment(run_every="3s")
def render_live_positions_and_logs(db: DatabaseManager, broker_mode: str) -> None:
    col_pos, col_log = st.columns([1.2, 1])
    with col_pos:
        st.markdown("#### 📋 Posizioni Aperte")
        if broker_mode == "paper":
            positions = db.get_paper_positions()
        else:
            positions = st.session_state.get("rest_positions", [])

        if positions:
            rows = [
                {
                    "Ticket": p.get("ticket_id"),
                    "Asset": p.get("symbol"),
                    "Dir": "BUY" if p.get("is_long") else "SELL",
                    "Size": p.get("size"),
                    "Entry": p.get("entry_price"),
                    "Current": p.get("current_price"),
                    "SL": p.get("sl"),
                    "TP": p.get("tp"),
                }
                for p in positions
            ]
            st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
        else:
            st.info("Nessuna posizione attualmente aperta.")

    with col_log:
        st.markdown("#### 🖥️ Terminale AI Live")
        if os.path.exists(LOG_FILE):
            try:
                with open(LOG_FILE, "r", encoding="utf-8") as f:
                    lines = f.readlines()
                st.code("".join(lines[-40:]) or "Log vuoto.", language="text")
            except Exception as exc:
                st.error(f"Errore lettura log: {exc}")
        else:
            st.info("Log non ancora generato (avvia il bot per vedere l'output live).")


def main() -> None:
    st.set_page_config(
        page_title="Trading Agent Command Center",
        layout="wide",
        page_icon="📈",
    )
    db = get_db()
    cfg = get_app_config()

    st.title("📈 Multi-Agent Trading Command Center")
    st.caption("LangGraph Conditional DAG • SQLite WAL Persistence • Zero-Config Paper & OHLC Backtester")

    # --- LIVE STATUS & HARDWARE ---
    render_live_status_and_telemetry(db)
    st.divider()

    # --- BOT CONTROLS ---
    ctrl = db.get_bot_control()
    try:
        start_t = datetime.strptime(ctrl["start_time"], "%H:%M").time()
        end_t = datetime.strptime(ctrl["end_time"], "%H:%M").time()
    except ValueError:
        start_t, end_t = dt_time(9, 0), dt_time(21, 0)

    c_start, c_end, c_h24, c_b1, c_b2, c_b3, c_b4 = st.columns([1, 1, 0.9, 1, 0.9, 0.9, 1.1])
    with c_h24:
        st.write("")
        new_h24 = st.checkbox("Trading H24", value=ctrl["h24"])
    with c_start:
        new_start = st.time_input("Ora Inizio", value=start_t, disabled=new_h24)
    with c_end:
        new_end = st.time_input("Ora Fine", value=end_t, disabled=new_h24)

    new_start_str = new_start.strftime("%H:%M")
    new_end_str = new_end.strftime("%H:%M")
    if new_start_str != ctrl["start_time"] or new_end_str != ctrl["end_time"] or new_h24 != ctrl["h24"]:
        db.update_bot_control(start_time=new_start_str, end_time=new_end_str, h24=new_h24)
        st.rerun()

    with c_b1:
        st.write("")
        if st.button("▶️ Avvia", width="stretch", type="primary", disabled=(ctrl["status"] == "RUNNING")):
            db.update_bot_control(status="RUNNING", broker_mode=cfg.broker_mode)
            _start_background_workers()
            st.rerun()

    with c_b2:
        st.write("")
        if st.button("⏸️ Pausa", width="stretch", disabled=(ctrl["status"] != "RUNNING")):
            db.update_bot_control(status="PAUSED")
            st.rerun()

    with c_b3:
        st.write("")
        if st.button("⏹️ Stop", width="stretch", disabled=(ctrl["status"] == "STOPPED")):
            _graceful_stop_workers(db)
            st.rerun()

    with c_b4:
        st.write("")
        if st.button("🔄 Sync Broker", width="stretch"):
            with st.spinner("Sincronizzazione..."):
                try:
                    if cfg.broker_mode == "rest" and cfg.broker_base_url:
                        from src.interfaces.live_broker import LiveBrokerClient

                        client = LiveBrokerClient()
                        updated = sync_journal(client, db)
                        st.session_state["rest_positions"] = client.get_open_positions()
                    else:
                        paper = PaperBroker(initial_balance=cfg.initial_paper_balance, db=db)
                        updated = sync_journal(paper, db)
                    st.success(f"Sincronizzazione completata ({updated} trade aggiornati).")
                except Exception as exc:
                    st.error(f"Errore sincronizzazione: {exc}")

    st.divider()

    # --- MAIN TABS ---
    tab_perf, tab_markets, tab_backtest, tab_journal = st.tabs(
        [
            "📈 Equity & Performance",
            "📋 Posizioni & Mercati",
            "🧪 Backtest Strategia",
            "📓 Trading Journal & Log",
        ]
    )

    trades = db.get_trades(limit=5000)
    paper_acc = db.get_paper_account()
    current_balance = paper_acc["balance"]
    initial_capital = paper_acc["initial_balance"]

    with tab_perf:
        df_trades = pd.DataFrame(trades)
        closed_df = (
            df_trades[(df_trades["status"] == "CLOSED") & (df_trades["pnl_eur"].notna())].copy()
            if not df_trades.empty
            else pd.DataFrame()
        )

        total_trades = len(closed_df)
        if total_trades > 0:
            wins = closed_df[closed_df["pnl_eur"] > 0]["pnl_eur"]
            losses = closed_df[closed_df["pnl_eur"] < 0]["pnl_eur"]
            win_count = len(wins)
            loss_count = len(losses)
            win_rate = (win_count / total_trades) * 100.0
            gross_win = float(wins.sum()) if win_count > 0 else 0.0
            gross_loss = abs(float(losses.sum())) if loss_count > 0 else 0.0
            profit_factor = (gross_win / gross_loss) if gross_loss > 0 else gross_win
            exp_r = float(closed_df["pnl_r"].fillna(0.0).mean())
            net_pnl = float(closed_df["pnl_eur"].sum())
        else:
            win_count = loss_count = 0
            win_rate = profit_factor = exp_r = net_pnl = 0.0

        k1, k2, k3, k4, k5 = st.columns(5)
        k1.metric("Saldo Paper (EUR)", f"€ {current_balance:,.2f}", f"{(net_pnl / initial_capital * 100):+.2f}%")
        k2.metric("Trade Chiusi", f"{total_trades}", f"{win_count} V | {loss_count} P")
        k3.metric("Win Rate", f"{win_rate:.1f}%")
        k4.metric("Profit Factor", f"{profit_factor:.2f}")
        k5.metric("Expectancy Media", f"{exp_r:+.2f} R")

        if total_trades > 0:
            closed_df["Timestamp"] = pd.to_datetime(closed_df["closed_at"].fillna(closed_df["opened_at"]), errors="coerce")
            closed_df = closed_df.dropna(subset=["Timestamp"]).sort_values("Timestamp")
            closed_df["Equity"] = initial_capital + closed_df["pnl_eur"].cumsum()
            st.line_chart(closed_df.set_index("Timestamp")["Equity"], width="stretch")
        else:
            st.info("Nessun trade chiuso registrato nel database Live/Paper. Prova il Backtester nella tab '🧪 Backtest Strategia'!")

    with tab_markets:
        render_live_positions_and_logs(db, cfg.broker_mode)
        st.divider()
        st.markdown("#### 🌐 Snapshot Indicatori Multi-Asset (Cache SQLite)")
        cache = db.get_market_cache(max_age_seconds=86400)
        ind_map = cache.get("indicators") or {}
        if ind_map:
            ind_rows = [
                {
                    "Simbolo": sym,
                    "Bid": vals.get("bid"),
                    "Ask": vals.get("ask"),
                    "EMA50 D1": vals.get("d1_ema50"),
                    "Dist %": vals.get("ema50_distance_pct"),
                    "ADX(14)": vals.get("adx_14"),
                    "RSI(14)": vals.get("rsi_14"),
                    "ATR": vals.get("atr_price"),
                    "Struttura H4": vals.get("h4_structure"),
                }
                for sym, vals in ind_map.items()
            ]
            st.dataframe(pd.DataFrame(ind_rows), width="stretch", hide_index=True)
        else:
            st.info("Nessun dato di mercato in cache. Avvia il bot o esegui `src/tools/news_fetcher.py`.")

    with tab_backtest:
        st.markdown("### 🧪 Motore di Backtesting Storico OHLC")
        bc1, bc2, bc3, bc4 = st.columns([1.3, 1.2, 1, 1])
        with bc1:
            source_mode = st.selectbox(
                "Sorgente Dati",
                ["Dataset Sample Offline (Multi-Asset)", "Download Storico Live (yfinance)"],
            )
        with bc2:
            symbol_choices = (
                ["ALL", "EUR/USD", "S&P 500", "GOLD"]
                if source_mode.startswith("Dataset")
                else list(ASSET_CATALOG.keys())
            )
            chosen_symbol = st.selectbox("Simbolo", symbol_choices)
        with bc3:
            bt_capital = st.number_input("Capitale Iniziale (€)", min_value=500.0, value=10000.0, step=500.0)
        with bc4:
            st.write("")
            run_bt = st.button("🚀 Esegui Backtest", width="stretch", type="primary")

        if run_bt:
            with st.spinner("Simulazione OHLC bar-by-bar su LangGraph..."):
                try:
                    engine = BacktestEngine(initial_balance=bt_capital, use_rule_based_llm=True)
                    if source_mode.startswith("Dataset"):
                        report = engine.run_csv(DEFAULT_SAMPLE_CSV, symbol_filter=chosen_symbol)
                    else:
                        hist_df = download_symbol_history(chosen_symbol, period="60d")
                        report = engine.run_dataframe(hist_df, symbol_filter=chosen_symbol)
                    st.session_state["last_backtest_report"] = report
                except Exception as exc:
                    st.error(f"Errore durante il backtest: {exc}")

        report = st.session_state.get("last_backtest_report")
        if report is not None:
            r1, r2, r3, r4, r5, r6 = st.columns(6)
            r1.metric("Capitale Finale", f"€ {report.final_balance:,.2f}", f"{report.return_pct:+.2f}%")
            r2.metric("Trade Chiusi", f"{report.total_trades}", f"{report.winning_trades}V / {report.losing_trades}P")
            r3.metric("Win Rate", f"{report.win_rate_pct:.1f}%")
            r4.metric("Profit Factor", f"{report.profit_factor:.2f}")
            r5.metric("Max Drawdown", f"{report.max_drawdown_pct:.2f}%")
            r6.metric("Sharpe / Exp.", f"{report.sharpe_ratio:.2f}", f"{report.expectancy_r:+.2f} R")

            if report.equity_curve:
                eq_df = pd.DataFrame(report.equity_curve)
                eq_df["Step"] = range(len(eq_df))
                st.line_chart(eq_df.set_index("Step")["Equity"], width="stretch")

            if report.trades:
                st.dataframe(pd.DataFrame(report.trades), width="stretch", hide_index=True)

    with tab_journal:
        jc1, jc2 = st.columns([4, 1])
        with jc1:
            st.markdown("### 📓 Registro Completo Operazioni (SQLite WAL)")
        with jc2:
            if st.button("📥 Esporta CSV", width="stretch"):
                out_path = db.export_trades_to_csv(EXPORT_CSV_PATH)
                st.success(f"Esportato in {os.path.relpath(out_path, BASE_PATH)}")

        if trades:
            st.dataframe(pd.DataFrame(trades), width="stretch", hide_index=True)
        else:
            st.info("Nessun trade registrato nel database.")


if __name__ == "__main__":
    main()
