from typing import Optional

from src.storage.db import DatabaseManager

_default_db: Optional[DatabaseManager] = None


def send_notification(
    message: str,
    type: str = "info",
    db: Optional[DatabaseManager] = None,
) -> None:
    """Write a notification into SQLite notifications table for the Dashboard."""
    global _default_db
    target_db = db
    if target_db is None:
        if _default_db is None:
            _default_db = DatabaseManager()
        target_db = _default_db
    target_db.add_notification(message=message, level=type)
