import os
import json
import time
import uuid
from datetime import datetime

NOTIFICATIONS_FILE = os.path.join(
    os.path.dirname(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ),
    "data",
    "notifications.json"
)


def send_notification(message: str, type: str = "info"):
    """
    Scrive una notifica nel file notifications.json per essere letta
    dalla Dashboard.
    """
    os.makedirs(os.path.dirname(NOTIFICATIONS_FILE), exist_ok=True)

    notifications = []

    # Read existing notifications with retries
    for attempt in range(3):
        if not os.path.exists(NOTIFICATIONS_FILE):
            break
        try:
            with open(NOTIFICATIONS_FILE, "r", encoding="utf-8") as f:
                notifications = json.load(f)
            break
        except (PermissionError, IOError, json.JSONDecodeError) as e:
            if attempt < 2:
                time.sleep(0.1)
                continue
            else:
                print(f"[Notifications] Failed to read notifications: {e}")
        except Exception as e:
            print(f"[Notifications] Unexpected error reading: {e}")
            break

    noti = {
        "id": str(uuid.uuid4()),
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "message": message,
        "type": type,
        "read": False
    }

    notifications.append(noti)

    # Write atomically with retries
    tmp_file = NOTIFICATIONS_FILE + ".tmp"
    for attempt in range(3):
        try:
            with open(tmp_file, "w", encoding="utf-8") as f:
                json.dump(notifications, f, indent=4)
            os.replace(tmp_file, NOTIFICATIONS_FILE)
            break
        except (PermissionError, IOError) as e:
            if attempt < 2:
                time.sleep(0.1)
                continue
            else:
                print(f"[Notifications] Failed to write notifications: {e}")
        except Exception as e:
            print(f"[Notifications] Unexpected error writing: {e}")
            break
