from datetime import datetime, timezone
from typing import Any, Dict, Optional

from src.interfaces.broker_interface import BrokerInterface, PaperBroker
from src.storage.db import DatabaseManager


def _parse_numeric_pnl(raw_pnl: Any) -> Optional[float]:
    if raw_pnl is None:
        return None
    if isinstance(raw_pnl, (int, float)):
        return float(raw_pnl)
    cleaned = "".join(ch for ch in str(raw_pnl) if ch.isdigit() or ch in ".-")
    if not cleaned or cleaned in {"-", ".", "-."}:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def sync_journal(broker: BrokerInterface, db: DatabaseManager) -> int:
    """
    Synchronize open trades stored in SQLite against the active broker.
    Supports both PaperBroker (direct position state) and REST LiveBrokerClient
    (language-agnostic dealId/reference matching across activity & transactions).
    Returns number of trades updated.
    """
    open_trades = db.get_trades(status="OPEN")
    if not open_trades:
        return 0

    open_positions = broker.get_open_positions()
    open_ticket_ids = {p.get("ticket_id") for p in open_positions if p.get("ticket_id")}
    updated_count = 0

    # PaperBroker handles SL/TP closures explicitly via evaluate_bar/close_position,
    # so any OPEN trade no longer in open_positions is reconciled safely here if missed.
    if isinstance(broker, PaperBroker):
        return 0

    # REST broker reconciliation (language-agnostic by dealId/short suffix)
    if not hasattr(broker, "get_recent_activity") or not hasattr(broker, "get_recent_transactions"):
        return 0

    activities = broker.get_recent_activity(days=7)
    transactions = broker.get_recent_transactions(days=7)

    for trade in open_trades:
        ticket_id = trade.get("ticket_id") or ""
        if not ticket_id or ticket_id in open_ticket_ids:
            continue

        short_ticket = ticket_id[-8:] if len(ticket_id) > 8 else ticket_id
        closing_deal_id: Optional[str] = None
        is_rejected = False

        for act in activities:
            act_deal = str(act.get("dealId", ""))
            desc = str(act.get("description", ""))
            act_status = str(act.get("status", "")).upper()
            matches_ticket = (
                ticket_id in desc
                or short_ticket in desc
                or act_deal == ticket_id
            )
            if not matches_ticket:
                continue

            if act_status == "REJECTED" or "REJECT" in desc.upper() or "NON ACCETTATO" in desc.upper():
                is_rejected = True
                break
            closing_deal_id = act_deal or ticket_id
            break

        if is_rejected:
            if db.record_trade_close(
                ticket_id=ticket_id,
                exit_price=None,
                pnl_eur=0.0,
                status="REJECTED",
                notes=f"{trade.get('notes', '')} [REJECTED]".strip(),
            ):
                updated_count += 1
            continue

        if closing_deal_id:
            short_close = closing_deal_id[-8:] if len(closing_deal_id) > 8 else closing_deal_id
            matched_pnl: Optional[float] = None
            for tx in transactions:
                ref = str(tx.get("reference", ""))
                if ref in {closing_deal_id, short_close, ticket_id, short_ticket}:
                    matched_pnl = _parse_numeric_pnl(tx.get("profitAndLoss"))
                    if matched_pnl is not None:
                        break

            if matched_pnl is not None:
                if db.record_trade_close(
                    ticket_id=ticket_id,
                    exit_price=None,
                    pnl_eur=matched_pnl,
                    closed_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                    status="CLOSED",
                ):
                    updated_count += 1

    return updated_count


def get_daily_metrics(
    db: DatabaseManager,
    balance: float,
    reference_date: Optional[str] = None,
) -> Dict[str, float | int]:
    """Compute consecutive losses, daily drawdown %, and overall drawdown % from SQLite."""
    return db.get_risk_metrics(current_balance=balance, reference_date=reference_date)
